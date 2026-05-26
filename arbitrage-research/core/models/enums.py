"""Strategy and order enums shared across all modules."""

from enum import Enum


class StrategyType(str, Enum):
    FUNDING_RATE = "funding_rate"
    CROSS_EXCHANGE_SPOT = "cross_exchange_spot"
    TRIANGULAR = "triangular"
    DEX_CEX = "dex_cex"
    CROSS_CHAIN = "cross_chain"
    STAT_ARB = "stat_arb"
    ETF_ARB = "etf_arb"
    CONVERTIBLE_BOND = "convertible_bond"
    MERGER_ARB = "merger_arb"
    ADR_ARB = "adr_arb"
    INDEX_FUTURES = "index_futures"
    ECOM_CROSS_PLATFORM = "ecom_cross_platform"
    ECOM_WHOLESALE = "ecom_wholesale"


class MarketType(str, Enum):
    CRYPTO = "crypto"
    TRADFI = "tradfi"
    ECOM = "ecom"


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"

    def opposite(self) -> "Side":
        return Side.SELL if self == Side.BUY else Side.BUY


class PriceType(str, Enum):
    LIMIT = "limit"
    MARKET = "market"
    TWAP = "twap"


class OrderStatus(str, Enum):
    IDLE = "idle"
    SCANNING = "scanning"
    SIGNAL_DETECTED = "signal_detected"
    RISK_CHECK = "risk_check"
    EXECUTING = "executing"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    MONITORING = "monitoring"
    CLOSING = "closing"
    CLOSED = "closed"
    LEG_FAILED = "leg_failed"
    TIMEOUT = "timeout"
    FORCE_CLOSED = "force_closed"
    REJECTED = "rejected"


class LegStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    FAILED = "failed"


class CloseReason(str, Enum):
    FUNDING_RATE_DROPPED = "funding_rate_dropped"
    ROTATION = "rotation"
    STOP_LOSS = "stop_loss"
    TIMEOUT = "timeout"
    MANUAL = "manual"
    SPREAD_GONE = "spread_gone"
    REBALANCE = "rebalance"
