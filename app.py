import re
from urllib.parse import parse_qs, urljoin, urlsplit

import requests
from flask import Flask, jsonify, request

from dy_apis.douyin_api import DouyinAPI, parse_aweme_id
from builder.auth import DouyinAuth


app = Flask(__name__)
app.json.ensure_ascii = False

_DOUYIN_HOSTS = {"douyin.com", "www.douyin.com", "v.douyin.com", "iesdouyin.com", "www.iesdouyin.com"}


class _InputError(ValueError):
    pass


class _UpstreamError(RuntimeError):
    pass


@app.errorhandler(_InputError)
@app.errorhandler(_UpstreamError)
def _error_response(error):
    return jsonify(code=-1, msg=str(error), data=None)


def _success_response(data):
    return jsonify(code=0, msg="success", data=data)


def _text(data, name, default=None):
    value = data.get(name, default)
    if not isinstance(value, str):
        raise _InputError(f"{name} 必须为字符串")
    value = value.strip()
    if not value and default is None:
        raise _InputError(f"{name} 不能为空")
    return value


def _request_data():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise _InputError("请求体必须为 JSON 对象")
    cookie = _text(data, "cookie")
    if "=" not in cookie or "\n" in cookie or "\r" in cookie:
        raise _InputError("cookie 格式错误")
    return data, cookie


def _decimal(value):
    if type(value) in (str, int) and re.fullmatch(r"[0-9]{1,20}", str(value)):
        return str(value).lstrip("0") or "0"
    return None


def _decimal_field(data, name, default=None):
    value = _decimal(data.get(name, default))
    if value is None:
        raise _InputError(f"{name} 必须为 20 位以内的非负整数或数字字符串")
    return value


def _douyin_url(url):
    try:
        parts = urlsplit(url)
    except ValueError as error:
        raise _InputError("抖音链接格式错误") from error
    if parts.scheme not in ("https", "http") or parts.netloc.lower() not in _DOUYIN_HOSTS:
        raise _InputError("请提供抖音的作品、主页或分享链接")
    return parts._replace(scheme="https", netloc=parts.hostname, fragment="")


def _resolve_link(url, extract_id, field):
    parts = _douyin_url(url)
    if parts.hostname != "v.douyin.com":
        target_id = extract_id(parts)
        if target_id is None:
            raise _InputError(f"无法从 {field} 解析 ID")
        return target_id

    for _ in range(5):
        try:
            # 分享短链的跳转是公开的，每一跳都要先验证目标地址。
            with requests.get(parts.geturl(), allow_redirects=False, stream=True, timeout=(3, 8)) as response:
                location = response.headers["Location"] if response.is_redirect else None
        except requests.RequestException as error:
            raise _UpstreamError("抖音短链请求失败") from error
        if not location:
            break
        try:
            parts = _douyin_url(urljoin(parts.geturl(), location))
        except ValueError as error:
            raise _UpstreamError("抖音短链的跳转地址无效") from error
        if parts.hostname != "v.douyin.com":
            target_id = extract_id(parts)
            if target_id is not None:
                return target_id
    raise _UpstreamError(f"无法从 {field} 解析 ID")


def _extract_work_id(parts):
    try:
        aweme_id, _ = parse_aweme_id(parts.geturl())
    except ValueError:
        return None
    aweme_id = _decimal(aweme_id)
    return aweme_id if aweme_id != "0" else None


def _work_url(data):
    if "aweme_id" in data:
        aweme_id = _decimal_field(data, "aweme_id")
        if aweme_id == "0":
            raise _InputError("aweme_id 必须大于 0")
    else:
        aweme_id = _resolve_link(_text(data, "video_url"), _extract_work_id, "video_url")
    return f"https://www.douyin.com/video/{aweme_id}"


def _is_sec_uid(value):
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+", value)) and not value.isdecimal()


def _extract_sec_uid(parts):
    match = re.fullmatch(r"/(?:share/)?user/([A-Za-z0-9_-]+)/?", parts.path)
    if not match:
        return None
    sec_uid = match.group(1)
    if sec_uid.isdecimal():
        query = parse_qs(parts.query)
        sec_uid = query.get("sec_uid", query.get("sec_user_id", [""]))[0]
    return sec_uid if _is_sec_uid(sec_uid) else None


def _query(cookie, method, *args, **kwargs):
    auth = None
    try:
        auth = DouyinAuth.from_cookie(cookie, bootstrap_creator=False)
        return method(auth, *args, **kwargs)
    except Exception as error:
        app.logger.warning("抖音查询失败 %s (%s)", request.path, type(error).__name__)
        raise _UpstreamError("抖音查询失败，请检查 Cookie 和账号状态") from error
    finally:
        if auth is not None:
            auth.close()


def _check_result(result):
    if not isinstance(result, dict):
        raise _UpstreamError("抖音响应格式错误")
    status = result.get("status_code", 0)
    if status not in (0, "0"):
        status_code = _decimal(status)
        if status_code is not None:
            raise _UpstreamError(f"抖音查询失败（status_code={status_code}）")
        raise _UpstreamError("抖音返回错误状态")


def _result_list(result, key):
    if key in result:
        items = result[key]
        if items is None:
            return []
        if isinstance(items, list) and all(isinstance(item, dict) for item in items):
            return items
    raise _UpstreamError(f"抖音响应中的 {key} 格式错误")


def _has_more(result):
    has_more = result.get("has_more")
    if has_more not in (0, 1, "0", "1"):
        raise _UpstreamError("抖音响应中的 has_more 格式错误")
    return has_more in (1, "1")


def _cursor_page(result, items_key, cursor_key, cursor):
    _check_result(result)
    items = _result_list(result, items_key)
    has_more = _has_more(result)
    next_cursor = _decimal(result.get(cursor_key))
    if has_more and (next_cursor is None or next_cursor == cursor):
        raise _UpstreamError("抖音未返回有效的下一页游标")
    return items, has_more, next_cursor if next_cursor is not None else cursor


@app.post("/api/video/search")
def search_videos():
    data, cookie = _request_data()
    query = _text(data, "query")
    offset = _decimal_field(data, "offset", "0")
    count = _decimal_field(data, "count", "16")
    sort_type = _decimal_field(data, "sort_type", "0")
    publish_time = _decimal_field(data, "publish_time", "0")
    search_id = _text(data, "search_id", "")
    if count == "0":
        raise _InputError("count 必须大于 0")
    if sort_type not in ("0", "1", "2") or publish_time not in ("0", "1", "7", "180"):
        raise _InputError("sort_type 可选 0、1、2，publish_time 可选 0、1、7、180")
    if offset != "0" and not search_id:
        raise _InputError("搜索翻页必须传入上一页的 search_id")

    next_search_id, _, result = _query(
        cookie, DouyinAPI.search_video_work, query,
        offset=offset, count=count, sort_type=sort_type,
        publish_time=publish_time, search_id=search_id,
    )
    _check_result(result)
    entries = _result_list(result, "data")
    videos = [entry["aweme_info"] for entry in entries if isinstance(entry.get("aweme_info"), dict)]
    has_more = _has_more(result)
    next_offset = _decimal(result.get("cursor"))
    if has_more:
        if not next_search_id:
            raise _UpstreamError("抖音未返回下一页的 search_id")
        if next_offset is None or int(next_offset) <= int(offset):
            if not entries:
                raise _UpstreamError("抖音未返回有效的下一页偏移量")
            next_offset = str(int(offset) + len(entries))

    return _success_response({
        "videos": videos,
        "has_more": has_more,
        "offset": next_offset if next_offset is not None else offset,
        "search_id": next_search_id,
    })


@app.post("/api/user/videos/page")
def user_videos_page():
    data, cookie = _request_data()
    cursor = _decimal_field(data, "cursor", "0")
    if "sec_uid" in data:
        sec_uid = _text(data, "sec_uid")
        if not _is_sec_uid(sec_uid):
            raise _InputError("sec_uid 格式错误")
    else:
        sec_uid = _resolve_link(_text(data, "user_url"), _extract_sec_uid, "user_url")
    user_url = f"https://www.douyin.com/user/{sec_uid}"
    result = _query(cookie, DouyinAPI.get_user_work_info, user_url, cursor)
    videos, has_more, next_cursor = _cursor_page(result, "aweme_list", "max_cursor", cursor)
    return _success_response({"videos": videos, "has_more": has_more, "cursor": next_cursor})


@app.post("/api/video/info")
def video_info():
    data, cookie = _request_data()
    result = _query(cookie, DouyinAPI.get_work_info, _work_url(data))
    _check_result(result)
    video = result.get("aweme_detail")
    if not isinstance(video, dict) or not video.get("aweme_id"):
        raise _UpstreamError("抖音响应缺少作品详情")
    return _success_response(video)


@app.post("/api/video/comments/page")
def video_comments_page():
    data, cookie = _request_data()
    cursor = _decimal_field(data, "cursor", "0")
    result = _query(cookie, DouyinAPI.get_work_out_comment, _work_url(data), cursor)
    comments, has_more, next_cursor = _cursor_page(result, "comments", "cursor", cursor)
    return _success_response({"comments": comments, "has_more": has_more, "cursor": next_cursor})


@app.post("/api/user/resolve")
def resolve_user():
    data, _ = _request_data()
    sec_uid = _resolve_link(_text(data, "user_url"), _extract_sec_uid, "user_url")
    return _success_response({"sec_uid": sec_uid, "user_url": f"https://www.douyin.com/user/{sec_uid}"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
