from flask import jsonify, request

from ..services.common import InputError, text


def request_data(require_cookie=True):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise InputError("请求体必须为 JSON 对象")
    if not require_cookie and "cookie" not in data:
        return data, None
    cookie = text(data, "cookie")
    if "=" not in cookie or "\n" in cookie or "\r" in cookie:
        raise InputError("cookie 格式错误")
    return data, cookie


def success_response(data):
    return jsonify(code=0, msg="success", data=data)


def error_response(error):
    return jsonify(code=-1, msg=str(error), data=None)
