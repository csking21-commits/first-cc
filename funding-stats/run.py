"""Entry point for funding rate statistics web app."""

import logging
import sys
from pathlib import Path

from config import load_config
from collector.db import get_conn
from web.app import create_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

PROJECT_ROOT = Path(__file__).resolve().parent
config = load_config(PROJECT_ROOT)
db_conn = get_conn(config.DB_PATH)
app = create_app(config, db_conn)

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    app.run(host="0.0.0.0", port=port, debug=True)
