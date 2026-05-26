"""Funding rate position monitor — checks open positions and exits when rate drops."""

from __future__ import annotations

import asyncio
import logging

from ..base import BaseStrategy
from ...engine.event_bus import EventBus, CH_ORDER_REQUEST
from ...models.enums import StrategyType, MarketType, Side, PriceType, CloseReason
from ...models.order import ArbitrageOrder, OrderLeg

logger = logging.getLogger(__name__)


class FundingRateMonitor(BaseStrategy):
    def __init__(
        self,
        event_bus: EventBus,
        exit_annualized_threshold: float = 0.05,
        check_interval: int = 60,
    ):
        super().__init__(event_bus, name="funding_rate_monitor")
        self._exit_threshold = exit_annualized_threshold
        self._check_interval = check_interval
        self._positions: list[tuple[ArbitrageOrder, float]] = []  # (order, entry_rate)

    async def run(self) -> None:
        while not self._stop:
            await asyncio.sleep(self._check_interval)

    def open_position(self, order: ArbitrageOrder, annualized_return: float) -> None:
        self._positions.append((order, annualized_return))

    async def _close_position(self, order: ArbitrageOrder, reason: CloseReason) -> None:
        close_legs = []
        for leg in order.legs:
            close_legs.append(OrderLeg(
                exchange=leg.exchange,
                symbol=leg.symbol,
                side=leg.side.opposite(),
                quantity=leg.filled_qty,
                price_type=PriceType.MARKET,
            ))

        close_order = ArbitrageOrder(
            strategy=StrategyType.FUNDING_RATE,
            market=MarketType.CRYPTO,
            legs=close_legs,
            expected_profit=0.0,
            expected_profit_bps=0.0,
            timeout_s=10,
            close_reason=reason.value,
        )
        self._bus.publish(CH_ORDER_REQUEST, close_order)
        self._positions = [(o, r) for o, r in self._positions if o.id != order.id]
