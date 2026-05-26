"""Flask application factory for Voice Tutor."""

from flask import Flask

from web.routes import create_blueprint


def create_app(config: dict, ai_client, record_store):
    app = Flask(__name__)
    bp = create_blueprint(config, ai_client, record_store)
    app.register_blueprint(bp)
    return app
