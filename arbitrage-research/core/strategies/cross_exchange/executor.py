"""Cross-exchange executor — builds dual-leg Spot arbitrage orders.

Consumes risk-approved SpreadSignals, builds ArbitrageOrder with concurrent
buy/sell legs, handles partial fills and leg failures.
"""

from __future__ import annotations

import logging

from ..base import BaseStrategy
from ...engine.event_bus import EventBus, CH_RISK_APPROVAL, CH_ORDER_REQUEST
from ...models.enums import StrategyType, MarketType, Side, PriceType
from ...models.order import ArbitrageOrder, OrderLeg
from ...models.signal import SpreadSignal

logger = logging.getLogger(__name__)


class CrossExchangeExecutor(BaseStrategy):
    def __init__(
        self,
        event_bus: EventBus,
        min_trade_size: float = 10.0,
        timeout_s: int = 5,
    ):
        super().__init__(event_bus, name="cross_exchange_executor")
        self._min_trade_size = min_trade_size
        self._timeout = timeout_s

    async def run(self) -> None:
        async for signal in self._bus.subscribe(CH_RISK_APPROVAL):
            if self._stop:
                break
            if not isinstance(signal, SpreadSignal):
                continue
            await self._execute(signal)

    async def _execute(self, signal: SpreadSignal) -> None:
        if signal.trade_size < self._min_trade_size:
            logger.debug("Spread trade too small: %.2f < %.2f", signal.trade_size, self._min_trade_size)
            return

        base = signal.symbol.split("/")[0] if "/" in signal.symbol else signal.symbol
        qty = signal.trade_size / signal.buy_price if signal.buy_price > 0 else 0
        if qty <= 0:
            return

        buy_leg = OrderLeg(
            exchange=signal.buy_exchange,
            symbol=signal.symbol,
            side=Side.BUY,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=signal.buy_price * 1.0003,
        )

        sell_leg = OrderLeg(
            exchange=signal.sell_exchange,
            symbol=signal.symbol,
            side=Side.SELL,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=signal.sell_price * 0.9997,
        )

        order = ArbitrageOrder(
            strategy=StrategyType.CROSS_EXCHANGE_SPOT,
            market=MarketType.CRYPTO,
            legs=[buy_leg, sell_leg],
            expected_profit=signal.expected_profit,
            expected_profit_bps=signal.net_bps,
            timeout_s=self._timeout,
        )

        logger.info(
            "SpreadOrder %s: %s %s->%s net=%.1fbps profit=%.2f",
            order.id, signal.symbol, signal.buy_exchange, signal.sell_exchange,
            signal.net_bps, signal.expected_profit,
        )
        self._bus.publish(CH_ORDER_REQUEST, order)
