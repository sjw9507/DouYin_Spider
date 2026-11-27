from flask import Blueprint

from ..services.account import check_login
from .http import request_data, success_response


blueprint = Blueprint("account", __name__, url_prefix="/api")


@blueprint.post("/checkLogin")
def login_status():
    _, cookie = request_data()
    return success_response({"loggedIn": check_login(cookie)})
