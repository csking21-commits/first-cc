"""Repository classes for persisting and querying arbitrage data."""

from __future__ import annotations

import json
import sqlite3
import time

from ..models.enums import OrderStatus
from ..models.order import ArbitrageOrder
from ..models.signal import FundingRateSignal, SpreadSignal


class FundingRateRepo:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def insert(self, signal: FundingRateSignal) -> None:
        self._conn.execute(
            """INSERT OR IGNORE INTO funding_rates
               (exchange, symbol, funding_rate, annualized_return, collected_at)
               VALUES (?, ?, ?, ?, ?)""",
            (signal.exchange, signal.symbol, signal.current_rate,
             signal.annualized_return, int(time.time())),
        )
        self._conn.commit()


class OrderRepo:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def insert_order(self, order: ArbitrageOrder) -> None:
        self._conn.execute(
            """INSERT OR REPLACE INTO orders
               (id, strategy, market, status, expected_profit, expected_profit_bps,
                entry_time, close_time, close_reason, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (order.id, order.strategy.value, order.market.value, order.status.value,
             order.expected_profit, order.expected_profit_bps,
             order.entry_time.timestamp(), None, None, time.time()),
        )
        for leg in order.legs:
            self._conn.execute(
                """INSERT INTO order_legs
                   (order_id, exchange, symbol, side, quantity, filled_qty,
                    avg_fill_price, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (order.id, leg.exchange, leg.symbol, leg.side.value,
                 leg.quantity, leg.filled_qty, leg.avg_fill_price, leg.status.value),
            )
        self._conn.commit()

    def update_status(self, order_id: str, status: OrderStatus) -> None:
        self._conn.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (status.value, order_id),
        )
        self._conn.commit()

    def get_open_orders(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM orders WHERE status NOT IN ('closed', 'force_closed', 'rejected')"
        ).fetchall()
        return [dict(r) for r in rows]


class PnLRepo:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def snapshot(self, strategy: str, realized: float, unrealized: float) -> None:
        self._conn.execute(
            """INSERT INTO pnl_snapshots (timestamp, strategy, realized_pnl, unrealized_pnl, total_pnl)
               VALUES (?, ?, ?, ?, ?)""",
            (time.time(), strategy, realized, unrealized, realized + unrealized),
        )
        self._conn.commit()
