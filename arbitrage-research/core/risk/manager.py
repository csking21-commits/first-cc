"""Risk manager — orchestrates all checks before execution."""

from __future__ import annotations

import logging

from .limits import PositionLimits
from .balance import BalanceChecker
from .stop_loss import StopLoss
from ..engine.event_bus import EventBus, CH_RISK_CHECK, CH_RISK_APPROVAL, CH_RISK_REJECTION, CH_ALERT
from ..models.signal import Signal

logger = logging.getLogger(__name__)


class RiskManager:
    def __init__(
        self,
        event_bus: EventBus,
        limits: PositionLimits,
        balance: BalanceChecker,
    ):
        self._bus = event_bus
        self._limits = limits
        self._balance = balance
        self._current_exposure: dict[str, float] = {}  # exchange -> total notional
        self._stop = False

    async def run(self) -> None:
        async for signal in self._bus.subscribe(CH_RISK_CHECK):
            if self._stop:
                break
            await self._evaluate(signal)

    def stop(self) -> None:
        self._stop = True

    async def _evaluate(self, signal: Signal) -> None:
        # 1. Position limits
        ok, reason = self._limits.check(signal, self._current_exposure)
        if not ok:
            logger.info("Risk rejected: %s — signal %s", reason, self._signal_key(signal))
            self._bus.publish(CH_RISK_REJECTION, {"signal": signal, "reason": reason})
            return

        # 2. Balance check
        ok, reason = await self._balance.check(signal)
        if not ok:
            logger.info("Risk rejected: %s — signal %s", reason, self._signal_key(signal))
            self._bus.publish(CH_RISK_REJECTION, {"signal": signal, "reason": reason})
            return

        logger.info("Risk approved: %s", self._signal_key(signal))
        self._bus.publish(CH_RISK_APPROVAL, signal)

    def _signal_key(self, signal: Signal) -> str:
        from ..models.signal import FundingRateSignal, SpreadSignal
        if isinstance(signal, FundingRateSignal):
            return f"FR:{signal.exchange}:{signal.symbol}"
        if isinstance(signal, SpreadSignal):
            return f"SPREAD:{signal.symbol}:{signal.buy_exchange}->{signal.sell_exchange}"
        return str(signal)
