"""Funding rate scanner — consumes funding rate updates, predicts next rate,
and generates FundingRateSignal when annualized return exceeds threshold.
"""

from __future__ import annotations

import logging

from ..base import BaseStrategy
from .predictor import FundingRatePredictor
from ...engine.event_bus import EventBus, CH_FUNDING_RATE, CH_RISK_CHECK
from ...models.signal import FundingRateSignal

logger = logging.getLogger(__name__)


class FundingRateScanner(BaseStrategy):
    def __init__(
        self,
        event_bus: EventBus,
        min_annualized_return: float = 0.15,
    ):
        super().__init__(event_bus, name="funding_rate_scanner")
        self._min_annualized = min_annualized_return
        self._predictor = FundingRatePredictor()

    async def run(self) -> None:
        async for signal in self._bus.subscribe(CH_FUNDING_RATE):
            if self._stop:
                break
            if not isinstance(signal, FundingRateSignal):
                continue

            self._predictor.feed(signal.exchange, signal.symbol, signal.current_rate)
            predicted = self._predictor.predict(signal.exchange, signal.symbol)
            signal.predicted_rate = predicted if predicted != 0 else signal.current_rate
            signal.annualized_return = signal.predicted_rate * 3 * 365

            if signal.annualized_return >= self._min_annualized:
                logger.info(
                    "FundingRateSignal: %s %s rate=%.4f%% ann=%.1f%%",
                    signal.exchange, signal.symbol,
                    signal.current_rate * 100, signal.annualized_return * 100,
                )
                self._bus.publish(CH_RISK_CHECK, signal)
