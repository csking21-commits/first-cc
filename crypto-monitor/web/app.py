"""Flask application factory for Crypto Monitor."""

from flask import Flask

from web.routes import create_blueprint


def create_app(config, binance_client, watchlist, monitor, alerter):
    app = Flask(__name__)
    bp = create_blueprint(config, binance_client, watchlist, monitor, alerter)
    app.register_blueprint(bp)
    return app
