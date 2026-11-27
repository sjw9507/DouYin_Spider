from dy_apis.douyin_api import DouyinAPI

from .common import InputError, UpstreamError, check_result, decimal, decimal_field, read_has_more
from .common import query as call_douyin
from .common import result_list, text, work_url


def search_videos(data, cookie):
    query = text(data, "query")
    offset = decimal_field(data, "offset", "0")
    count = decimal_field(data, "count", "16")
    sort_type = decimal_field(data, "sort_type", "0")
    publish_time = decimal_field(data, "publish_time", "0")
    search_id = text(data, "search_id", "")
    if count == "0":
        raise InputError("count 必须大于 0")
    if sort_type not in ("0", "1", "2") or publish_time not in ("0", "1", "7", "180"):
        raise InputError("sort_type 可选 0、1、2，publish_time 可选 0、1、7、180")
    if offset != "0" and not search_id:
        raise InputError("搜索翻页必须传入上一页的 search_id")

    next_search_id, _, result = call_douyin(
        cookie, DouyinAPI.search_video_work, query,
        offset=offset, count=count, sort_type=sort_type,
        publish_time=publish_time, search_id=search_id,
    )
    check_result(result)
    entries = result_list(result, "data")
    videos = [entry["aweme_info"] for entry in entries if isinstance(entry.get("aweme_info"), dict)]
    has_more = read_has_more(result)
    next_offset = decimal(result.get("cursor"))
    if has_more:
        if not next_search_id:
            raise UpstreamError("抖音未返回下一页的 search_id")
        if next_offset is None or int(next_offset) <= int(offset):
            if not entries:
                raise UpstreamError("抖音未返回有效的下一页偏移量")
            next_offset = str(int(offset) + len(entries))

    return {
        "videos": videos,
        "has_more": has_more,
        "offset": next_offset if next_offset is not None else offset,
        "search_id": next_search_id,
    }


def video_info(data, cookie):
    result = call_douyin(cookie, DouyinAPI.get_work_info, work_url(data))
    check_result(result)
    video = result.get("aweme_detail")
    if not isinstance(video, dict) or not video.get("aweme_id"):
        raise UpstreamError("抖音响应缺少作品详情")
    return video
