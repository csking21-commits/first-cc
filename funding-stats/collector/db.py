"""SQLite storage for funding rate history."""

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS funding_rates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    funding_rate REAL NOT NULL,
    funding_time INTEGER NOT NULL,
    UNIQUE(exchange, symbol, funding_time)
);

CREATE INDEX IF NOT EXISTS idx_lookup
    ON funding_rates(exchange, symbol, funding_time);
"""


def get_conn(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(SCHEMA)
    return conn


def upsert_rates(conn: sqlite3.Connection, rows: List[Dict]) -> int:
    inserted = 0
    for r in rows:
        try:
            cur = conn.execute(
                "INSERT OR IGNORE INTO funding_rates(exchange, symbol, funding_rate, funding_time) "
                "VALUES (?, ?, ?, ?)",
                (r["exchange"], r["symbol"], r["funding_rate"], r["funding_time"]),
            )
            if cur.rowcount and cur.rowcount > 0:
                inserted += 1
        except Exception:
            conn.rollback()
    conn.commit()
    return inserted


def query_sums(
    conn: sqlite3.Connection, symbols: List[str], start_ms: int, end_ms: int
) -> Dict:
    placeholders = ",".join("?" for _ in symbols)
    rows = conn.execute(
        f"SELECT exchange, symbol, SUM(funding_rate) AS total_rate "
        f"FROM funding_rates "
        f"WHERE symbol IN ({placeholders}) "
        f"  AND funding_time >= ? AND funding_time <= ? "
        f"GROUP BY exchange, symbol",
        [*symbols, start_ms, end_ms],
    ).fetchall()

    result = {}
    for exchange, symbol, total in rows:
        if symbol not in result:
            result[symbol] = {}
        result[symbol][exchange] = round(total * 100, 4)
    return result


def get_coverage(
    conn: sqlite3.Connection, symbols: List[str], start_ms: int, end_ms: int
) -> Dict:
    """Return min/max funding_time per exchange to show data range."""
    placeholders = ",".join("?" for _ in symbols)
    rows = conn.execute(
        f"SELECT exchange, MIN(funding_time), MAX(funding_time), COUNT(*) "
        f"FROM funding_rates "
        f"WHERE symbol IN ({placeholders}) "
        f"  AND funding_time >= ? AND funding_time <= ? "
        f"GROUP BY exchange",
        [*symbols, start_ms, end_ms],
    ).fetchall()

    result = {}
    for exchange, tmin, tmax, cnt in rows:
        result[exchange] = {
            "min_time": tmin,
            "max_time": tmax,
            "count": cnt,
        }
    return result
