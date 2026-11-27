from flask import Blueprint

from ..services import video
from .http import request_data, success_response


blueprint = Blueprint("video", __name__, url_prefix="/api/video")


@blueprint.post("/search")
def search():
    data, cookie = request_data()
    return success_response(video.search_videos(data, cookie))


@blueprint.post("/info")
def info():
    data, cookie = request_data()
    return success_response(video.video_info(data, cookie))
