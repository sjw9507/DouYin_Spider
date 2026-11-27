from flask import Blueprint

from ..services import user
from ..services.common import resolve_user_url
from .http import request_data, success_response


blueprint = Blueprint("user", __name__, url_prefix="/api/user")


@blueprint.post("/videos/page")
def videos_page():
    data, cookie = request_data()
    return success_response(user.user_videos_page(data, cookie))


@blueprint.post("/resolve")
def resolve():
    data, _ = request_data(require_cookie=False)
    return success_response(resolve_user_url(data))
