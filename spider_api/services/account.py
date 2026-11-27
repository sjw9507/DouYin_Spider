import requests

from builder.header import HeaderBuilder
from utils.dy_util import trans_cookies

from .common import UpstreamError


def check_login(cookie):
    try:
        response = requests.get(
            "https://creator.douyin.com/web/api/media/user/info/",
            headers={
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": HeaderBuilder.accept_language,
                "Referer": "https://creator.douyin.com/creator-micro/home",
                "User-Agent": HeaderBuilder.ua,
            },
            cookies=trans_cookies(cookie),
            timeout=(3, 8),
            allow_redirects=False,
        )
        if response.status_code == 401:
            return False
        response.raise_for_status()
        if response.status_code != 200:
            raise UpstreamError("抖音未返回登录状态")
        result = response.json()
    except (requests.RequestException, ValueError) as error:
        raise UpstreamError("抖音登录状态查询失败") from error

    if isinstance(result, dict):
        message = result.get("status_msg") or result.get("message")
        if message in ("未登录", "请先登录", "请登录", "登录已过期", "登录已失效"):
            return False
        user = result.get("user")
        if result.get("status_code") in (None, 0, "0") and isinstance(user, dict) and user.get("sec_uid"):
            return True
    raise UpstreamError("抖音未返回可确认的登录状态")
