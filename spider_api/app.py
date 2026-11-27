from flask import Flask

from .api import account, comment, user, video
from .api.http import error_response
from .services.common import InputError, UpstreamError


app = Flask(__name__)
app.json.ensure_ascii = False
app.register_error_handler(InputError, error_response)
app.register_error_handler(UpstreamError, error_response)
app.register_blueprint(video.blueprint)
app.register_blueprint(user.blueprint)
app.register_blueprint(comment.blueprint)
app.register_blueprint(account.blueprint)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
