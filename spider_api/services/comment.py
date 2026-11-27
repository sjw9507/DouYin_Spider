from dy_apis.douyin_api import DouyinAPI

from .common import cursor_page, decimal_field, query, work_url


def video_comments_page(data, cookie):
    cursor = decimal_field(data, "cursor", "0")
    result = query(cookie, DouyinAPI.get_work_out_comment, work_url(data), cursor)
    comments, has_more, next_cursor = cursor_page(result, "comments", "cursor", cursor)
    return {"comments": comments, "has_more": has_more, "cursor": next_cursor}
