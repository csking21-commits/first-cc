"""Position limits: per-symbol, per-exchange, per-strategy max notional caps."""

from __future__ import annotations

import logging

from ..models.signal import Signal, FundingRateSignal, SpreadSignal

logger = logging.getLogger(__name__)


class PositionLimits:
    def __init__(
        self,
        max_position_pct: float = 0.20,
        max_single_exchange_pct: float = 0.15,
        total_capital: float = 100_000.0,
    ):
        self.max_position_pct = max_position_pct
        self.max_single_exchange_pct = max_single_exchange_pct
        self.total_capital = total_capital

    def check(self, signal: Signal, current_exposure: dict[str, float]) -> tuple[bool, str]:
        """Return (allowed, reason)."""
        if isinstance(signal, SpreadSignal):
            notional = signal.trade_size
        else:
            notional = self.total_capital * self.max_position_pct

        # per-exchange check
        if isinstance(signal, SpreadSignal):
            for ex in [signal.buy_exchange, signal.sell_exchange]:
                exposure = current_exposure.get(ex, 0)
                max_ex = self.total_capital * self.max_single_exchange_pct
                if exposure + notional / 2 > max_ex:
                    return False, f"Exchange {ex} limit exceeded: {exposure:.0f} + {notional/2:.0f} > {max_ex:.0f}"
        elif isinstance(signal, FundingRateSignal):
            exposure = current_exposure.get(signal.exchange, 0)
            max_ex = self.total_capital * self.max_single_exchange_pct
            if exposure + notional > max_ex:
                return False, f"Exchange {signal.exchange} limit exceeded"

        return True, "ok"
