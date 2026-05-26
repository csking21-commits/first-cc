"""SQLite database connection — WAL mode (pattern from funding-stats)."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)


def get_conn(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_schema(conn: sqlite3.Connection, schema_path: str | Path) -> None:
    sql = Path(schema_path).read_text()
    conn.executescript(sql)
    conn.commit()
    logger.info("Schema initialized from %s", schema_path)
