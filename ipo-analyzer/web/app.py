"""Flask application factory for HK IPO Analyzer."""

import logging
from pathlib import Path
from flask import Flask


def create_app(
    cache_dir: Path = None,
    manual_dir: Path = None,
) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__, template_folder="templates")

    # Resolve data directories
    if cache_dir is None:
        cache_dir = Path(__file__).parent.parent / "data" / "cache"
    if manual_dir is None:
        manual_dir = Path(__file__).parent.parent / "data" / "manual"

    app.config["CACHE_DIR"] = Path(cache_dir)
    app.config["MANUAL_DIR"] = Path(manual_dir)

    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Register routes
    from .routes import create_bp
    bp = create_bp()
    app.register_blueprint(bp)

    return app
