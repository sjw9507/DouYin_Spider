from dy_apis.douyin_api import DouyinAPI

from .common import cursor_page, decimal_field, query, user_url


def user_videos_page(data, cookie):
    cursor = decimal_field(data, "cursor", "0")
    result = query(cookie, DouyinAPI.get_user_work_info, user_url(data), cursor)
    videos, has_more, next_cursor = cursor_page(result, "aweme_list", "max_cursor", cursor)
    return {"videos": videos, "has_more": has_more, "cursor": next_cursor}
