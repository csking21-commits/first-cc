"""Position tracker — aggregates order fills into strategy-level positions."""

from __future__ import annotations

import logging
from collections.abc import Callable

from .event_bus import EventBus, CH_ORDER_UPDATE, CH_POSITION_UPDATE
from ..models.enums import OrderStatus, Side
from ..models.order import ArbitrageOrder
from ..models.position import Position, StrategyPosition

logger = logging.getLogger(__name__)


class PositionTracker:
    def __init__(self, event_bus: EventBus):
        self._bus = event_bus
        self._positions: dict[str, Position] = {}  # key: "strategy:exchange:symbol"
        self._stop = False

    async def run(self) -> None:
        async for event in self._bus.subscribe(CH_ORDER_UPDATE):
            if self._stop:
                break
            if isinstance(event, ArbitrageOrder) and event.status == OrderStatus.FILLED:
                self._apply_fill(event)
            elif isinstance(event, ArbitrageOrder) and event.status == OrderStatus.CLOSED:
                self._apply_close(event)

    def stop(self) -> None:
        self._stop = True

    def get(self, strategy: str, exchange: str, symbol: str) -> Position | None:
        key = f"{strategy}:{exchange}:{symbol}"
        return self._positions.get(key)

    def all_positions(self) -> list[Position]:
        return list(self._positions.values())

    def strategy_summary(self) -> list[StrategyPosition]:
        grouped: dict[str, list[Position]] = {}
        for pos in self._positions.values():
            grouped.setdefault(pos.strategy.value, []).append(pos)

        summaries = []
        for strategy, positions in grouped.items():
            sp = StrategyPosition(strategy=positions[0].strategy, legs=positions)
            sp.net_delta = sum(p.net_qty for p in positions)
            sp.total_pnl = sum(p.realized_pnl + p.unrealized_pnl for p in positions)
            summaries.append(sp)
        return summaries

    # ---- internal ---------------------------------------------------

    def _make_key(self, strategy: str, exchange: str, symbol: str) -> str:
        return f"{strategy}:{exchange}:{symbol}"

    def _apply_fill(self, order: ArbitrageOrder) -> None:
        for leg in order.legs:
            key = self._make_key(order.strategy.value, leg.exchange, leg.symbol)
            pos = self._positions.get(key)
            if pos is None:
                pos = Position(
                    strategy=order.strategy,
                    symbol=leg.symbol,
                    exchange=leg.exchange,
                )
                self._positions[key] = pos

            signed_qty = leg.filled_qty if leg.side == Side.BUY else -leg.filled_qty
            price = leg.avg_fill_price or 0

            if (pos.net_qty > 0 and signed_qty < 0) or (pos.net_qty < 0 and signed_qty > 0):
                # closing or reducing
                close_qty = min(abs(pos.net_qty), abs(signed_qty))
                close_pnl = close_qty * (price - pos.avg_entry)
                if pos.net_qty > 0:
                    close_pnl = close_qty * (price - pos.avg_entry)
                else:
                    close_pnl = close_qty * (pos.avg_entry - price)
                pos.realized_pnl += close_pnl
                pos.net_qty += signed_qty
            else:
                total = abs(pos.net_qty) * pos.avg_entry + abs(signed_qty) * price
                pos.net_qty += signed_qty
                if abs(pos.net_qty) > 0:
                    pos.avg_entry = total / abs(pos.net_qty)

            if abs(pos.net_qty) < 1e-8:
                self._positions.pop(key, None)

            self._bus.publish(CH_POSITION_UPDATE, pos)

    def _apply_close(self, order: ArbitrageOrder) -> None:
        for leg in order.legs:
            key = self._make_key(order.strategy.value, leg.exchange, leg.symbol)
            pos = self._positions.get(key)
            if pos:
                pos.realized_pnl += pos.unrealized_pnl
                pos.net_qty = 0.0
                pos.unrealized_pnl = 0.0
                self._positions.pop(key, None)
                self._bus.publish(CH_POSITION_UPDATE, pos)
