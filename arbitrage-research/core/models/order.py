"""Unified arbitrage order and leg models per EXEC-000 sec 3.1."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from .enums import StrategyType, MarketType, OrderStatus, LegStatus, Side, PriceType


@dataclass
class OrderLeg:
    exchange: str
    symbol: str
    side: Side
    quantity: float
    price_type: PriceType = PriceType.LIMIT
    limit_price: float | None = None
    filled_qty: float = 0.0
    avg_fill_price: float | None = None
    status: LegStatus = LegStatus.PENDING


@dataclass
class ArbitrageOrder:
    strategy: StrategyType
    market: MarketType
    legs: list[OrderLeg]
    expected_profit: float
    expected_profit_bps: float
    timeout_s: int = 10
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    status: OrderStatus = OrderStatus.IDLE
    entry_time: datetime = field(default_factory=datetime.now)
    close_time: datetime | None = None
    close_reason: str | None = None

    @property
    def is_filled(self) -> bool:
        return all(leg.status == LegStatus.FILLED for leg in self.legs)

    @property
    def is_partial(self) -> bool:
        return any(leg.status == LegStatus.PARTIALLY_FILLED for leg in self.legs)

    @property
    def any_failed(self) -> bool:
        return any(leg.status == LegStatus.FAILED for leg in self.legs)

    @property
    def min_filled_qty(self) -> float:
        return min(leg.filled_qty for leg in self.legs)
