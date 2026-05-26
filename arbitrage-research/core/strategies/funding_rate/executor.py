"""Funding rate executor — builds spot+perp delta-neutral orders.

Consumes risk-approved signals, builds ArbitrageOrder(spot buy + perp sell),
and submits to OMS via event bus.
"""

from __future__ import annotations

import logging

from ..base import BaseStrategy
from ...engine.event_bus import EventBus, CH_RISK_APPROVAL, CH_ORDER_REQUEST
from ...models.enums import StrategyType, MarketType, Side, PriceType
from ...models.order import ArbitrageOrder, OrderLeg
from ...models.signal import FundingRateSignal

logger = logging.getLogger(__name__)

def _perp_symbol(exchange: str, spot_symbol: str) -> str:
    """Convert spot symbol to perpetual swap symbol per exchange."""
    if exchange == "okx":
        return spot_symbol.replace("/", "-") + "-SWAP"  # BTC-USDT-SWAP
    return spot_symbol + ":USDT"  # binance, bybit: BTC/USDT:USDT


class FundingRateExecutor(BaseStrategy):
    def __init__(
        self,
        event_bus: EventBus,
        total_capital: float = 100_000.0,
        max_position_pct: float = 0.20,
        slippage_tolerance: float = 0.0005,
    ):
        super().__init__(event_bus, name="funding_rate_executor")
        self._total_capital = total_capital
        self._max_position_pct = max_position_pct
        self._slippage = slippage_tolerance

    async def run(self) -> None:
        async for signal in self._bus.subscribe(CH_RISK_APPROVAL):
            if self._stop:
                break
            if not isinstance(signal, FundingRateSignal):
                continue
            await self._execute(signal)

    async def _execute(self, signal: FundingRateSignal) -> None:
        max_notional = self._total_capital * self._max_position_pct
        qty = max_notional / signal.spot_price if signal.spot_price > 0 else 0

        if qty <= 0:
            logger.warning("FundingRateExecutor: invalid qty for %s", signal.symbol)
            return

        # Leg 1: Buy spot
        spot_leg = OrderLeg(
            exchange=signal.exchange,
            symbol=signal.symbol,
            side=Side.BUY,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=signal.spot_price * (1 + self._slippage),
        )

        # Leg 2: Short perpetual
        perp_symbol = _perp_symbol(signal.exchange, signal.symbol)

        perp_leg = OrderLeg(
            exchange=signal.exchange,
            symbol=perp_symbol,
            side=Side.SELL,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=signal.perp_price * (1 - self._slippage),
        )

        expected_profit = qty * signal.spot_price * signal.annualized_return
        expected_profit_bps = signal.annualized_return / 3 * 10000  # per settlement

        order = ArbitrageOrder(
            strategy=StrategyType.FUNDING_RATE,
            market=MarketType.CRYPTO,
            legs=[spot_leg, perp_leg],
            expected_profit=expected_profit,
            expected_profit_bps=expected_profit_bps,
            timeout_s=10,
        )

        logger.info(
            "FundingRateOrder %s: %s spot x %.4f + perp short, ann=%.1f%%",
            order.id, signal.symbol, qty, signal.annualized_return * 100,
        )
        self._bus.publish(CH_ORDER_REQUEST, order)
