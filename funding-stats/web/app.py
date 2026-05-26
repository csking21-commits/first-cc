"""Flask application factory."""

from flask import Flask


def create_app(config, db_conn) -> Flask:
    app = Flask(__name__, template_folder="templates")
    app.config["FUNDING_CONFIG"] = config
    app.config["FUNDING_DB"] = db_conn

    from .routes import create_bp

    app.register_blueprint(create_bp(config, db_conn))
    return app
