"""Signal models for strategy opportunity detection."""

import time
from dataclasses import dataclass, field

from .enums import StrategyType


@dataclass
class Signal:
    strategy: StrategyType
    timestamp: float = field(default_factory=time.time)


@dataclass
class FundingRateSignal(Signal):
    exchange: str = ""
    symbol: str = ""
    current_rate: float = 0.0
    predicted_rate: float = 0.0
    annualized_return: float = 0.0
    spot_price: float = 0.0
    perp_price: float = 0.0
    strategy: StrategyType = StrategyType.FUNDING_RATE


@dataclass
class SpreadSignal(Signal):
    symbol: str = ""
    buy_exchange: str = ""
    sell_exchange: str = ""
    buy_price: float = 0.0
    sell_price: float = 0.0
    gross_bps: float = 0.0
    cost_bps: float = 0.0
    net_bps: float = 0.0
    trade_size: float = 0.0
    expected_profit: float = 0.0
    strategy: StrategyType = StrategyType.CROSS_EXCHANGE_SPOT
