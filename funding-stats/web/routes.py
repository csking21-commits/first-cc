"""API routes for funding rate statistics."""

import logging
import time
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, render_template, request

from collector.db import get_coverage, query_sums, upsert_rates
from collector.exchanges import BinanceAPI, BybitAPI, OkxAPI

logger = logging.getLogger(__name__)


def create_bp(config, db_conn):
    bp = Blueprint("funding", __name__)

    @bp.route("/")
    def index():
        return render_template("index.html", symbols=config.SYMBOLS)

    @bp.route("/api/rates")
    def get_rates():
        try:
            days = int(request.args.get("days", "7"))
        except ValueError:
            days = 7

        days = min(days, 90)

        now_ms = int(time.time() * 1000)
        start_ms = now_ms - days * 24 * 3600 * 1000

        data = query_sums(db_conn, config.SYMBOLS, start_ms, now_ms)
        coverage = get_coverage(db_conn, config.SYMBOLS, start_ms, now_ms)

        return jsonify({
            "days": days,
            "symbols": config.SYMBOLS,
            "rates": data,
            "coverage": coverage,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })

    @bp.route("/api/collect", methods=["POST"])
    def trigger_collect():
        count = collect_history(config, db_conn)
        return jsonify({"message": f"已采集 {count} 条新记录", "new_records": count})

    return bp


def collect_history(config, db_conn) -> int:
    """Fetch historical funding rates from all exchanges and store in DB."""
    binance = BinanceAPI()
    bybit = BybitAPI()
    okx = OkxAPI()

    now_ms = int(time.time() * 1000)
    # Fetch up to 90 days of history
    start_ms = now_ms - 90 * 24 * 3600 * 1000

    total = 0
    for symbol in config.SYMBOLS:
        sym = symbol.upper()

        binance_data = binance.funding_rate_history(sym, start_ms, now_ms)
        if binance_data:
            n = upsert_rates(db_conn, binance_data)
            logger.info("Binance %s: %d new records", sym, n)
            total += n

        bybit_data = bybit.funding_rate_history(sym, start_ms, now_ms)
        if bybit_data:
            n = upsert_rates(db_conn, bybit_data)
            logger.info("Bybit %s: %d new records", sym, n)
            total += n

        okx_data = okx.funding_rate_history(sym, start_ms, now_ms)
        if okx_data:
            n = upsert_rates(db_conn, okx_data)
            logger.info("OKX %s: %d new records", sym, n)
            total += n

    return total
