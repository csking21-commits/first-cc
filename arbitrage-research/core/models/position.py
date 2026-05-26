"""Position models per EXEC-000 sec 3.2."""

from dataclasses import dataclass, field
from datetime import datetime

from .enums import StrategyType


@dataclass
class Position:
    strategy: StrategyType
    symbol: str
    exchange: str
    net_qty: float = 0.0
    avg_entry: float = 0.0
    mark_price: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0
    updated_at: datetime = field(default_factory=datetime.now)


@dataclass
class StrategyPosition:
    strategy: StrategyType
    legs: list[Position] = field(default_factory=list)
    net_delta: float = 0.0
    net_gamma: float = 0.0
    net_theta: float = 0.0
    total_pnl: float = 0.0

    @property
    def is_delta_neutral(self) -> bool:
        return abs(self.net_delta) < 0.01
