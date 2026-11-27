import logging
import re
from urllib.parse import parse_qs, urljoin, urlsplit

import requests

from dy_apis.douyin_api import parse_aweme_id
from builder.auth import DouyinAuth


logger = logging.getLogger(__name__)
_DOUYIN_HOSTS = {"douyin.com", "www.douyin.com", "v.douyin.com", "iesdouyin.com", "www.iesdouyin.com"}


class InputError(ValueError):
    pass


class UpstreamError(RuntimeError):
    pass


def text(data, name, default=None):
    value = data.get(name, default)
    if not isinstance(value, str):
        raise InputError(f"{name} 必须为字符串")
    value = value.strip()
    if not value and default is None:
        raise InputError(f"{name} 不能为空")
    return value


def decimal(value):
    if type(value) in (str, int) and re.fullmatch(r"[0-9]{1,20}", str(value)):
        return str(value).lstrip("0") or "0"
    return None


def decimal_field(data, name, default=None):
    value = decimal(data.get(name, default))
    if value is None:
        raise InputError(f"{name} 必须为 20 位以内的非负整数或数字字符串")
    return value


def _douyin_url(url):
    try:
        parts = urlsplit(url)
    except ValueError as error:
        raise InputError("抖音链接格式错误") from error
    if parts.scheme not in ("https", "http") or parts.netloc.lower() not in _DOUYIN_HOSTS:
        raise InputError("请提供抖音的作品、主页或分享链接")
    return parts._replace(scheme="https", netloc=parts.hostname, fragment="")


def _resolve_link(url, extract_id, field):
    parts = _douyin_url(url)
    if parts.hostname != "v.douyin.com":
        target_id = extract_id(parts)
        if target_id is None:
            raise InputError(f"无法从 {field} 解析 ID")
        return target_id

    for _ in range(5):
        try:
            # 分享短链的跳转是公开的，每一跳都要先验证目标地址。
            with requests.get(parts.geturl(), allow_redirects=False, stream=True, timeout=(3, 8)) as response:
                location = response.headers["Location"] if response.is_redirect else None
        except requests.RequestException as error:
            raise UpstreamError("抖音短链请求失败") from error
        if not location:
            break
        try:
            parts = _douyin_url(urljoin(parts.geturl(), location))
        except ValueError as error:
            raise UpstreamError("抖音短链的跳转地址无效") from error
        if parts.hostname != "v.douyin.com":
            target_id = extract_id(parts)
            if target_id is not None:
                return target_id
    raise UpstreamError(f"无法从 {field} 解析 ID")


def _extract_work_id(parts):
    try:
        aweme_id, _ = parse_aweme_id(parts.geturl())
    except ValueError:
        return None
    aweme_id = decimal(aweme_id)
    return aweme_id if aweme_id != "0" else None


def work_url(data):
    if "aweme_id" in data:
        aweme_id = decimal_field(data, "aweme_id")
        if aweme_id == "0":
            raise InputError("aweme_id 必须大于 0")
    else:
        aweme_id = _resolve_link(text(data, "video_url"), _extract_work_id, "video_url")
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


def query(cookie, method, *args, **kwargs):
    auth = None
    try:
        auth = DouyinAuth.from_cookie(cookie, bootstrap_creator=False)
        return method(auth, *args, **kwargs)
    except Exception as error:
        logger.warning("抖音查询失败 (%s)", type(error).__name__)
        raise UpstreamError("抖音查询失败，请检查 Cookie 和账号状态") from error
    finally:
        if auth is not None:
            auth.close()


def check_result(result):
    if not isinstance(result, dict):
        raise UpstreamError("抖音响应格式错误")
    status = result.get("status_code", 0)
    if status not in (0, "0"):
        status_code = decimal(status)
        if status_code is not None:
            raise UpstreamError(f"抖音查询失败（status_code={status_code}）")
        raise UpstreamError("抖音返回错误状态")


def result_list(result, key):
    if key in result:
        items = result[key]
        if items is None:
            return []
        if isinstance(items, list) and all(isinstance(item, dict) for item in items):
            return items
    raise UpstreamError(f"抖音响应中的 {key} 格式错误")


def read_has_more(result):
    has_more = result.get("has_more")
    if has_more not in (0, 1, "0", "1"):
        raise UpstreamError("抖音响应中的 has_more 格式错误")
    return has_more in (1, "1")


def cursor_page(result, items_key, cursor_key, cursor):
    check_result(result)
    items = result_list(result, items_key)
    has_more = read_has_more(result)
    next_cursor = decimal(result.get(cursor_key))
    if has_more and (next_cursor is None or next_cursor == cursor):
        raise UpstreamError("抖音未返回有效的下一页游标")
    return items, has_more, next_cursor if next_cursor is not None else cursor


def user_url(data):
    if "sec_uid" in data:
        sec_uid = text(data, "sec_uid")
        if not _is_sec_uid(sec_uid):
            raise InputError("sec_uid 格式错误")
    else:
        sec_uid = _resolve_link(text(data, "user_url"), _extract_sec_uid, "user_url")
    return f"https://www.douyin.com/user/{sec_uid}"


def resolve_user_url(data):
    sec_uid = _resolve_link(text(data, "user_url"), _extract_sec_uid, "user_url")
    return {"sec_uid": sec_uid, "user_url": f"https://www.douyin.com/user/{sec_uid}"}
