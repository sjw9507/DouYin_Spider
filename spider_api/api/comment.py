from flask import Blueprint

from ..services import comment
from .http import request_data, success_response


blueprint = Blueprint("comment", __name__, url_prefix="/api/video/comments")


@blueprint.post("/page")
def page():
    data, cookie = request_data()
    return success_response(comment.video_comments_page(data, cookie))
