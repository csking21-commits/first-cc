"""Funding rate predictor — heuristic weighted average of last 3 periods.

EXEC-001 sec 2.2: 0.5 * lag1 + 0.3 * lag2 + 0.2 * lag3
When not enough history, falls back to the current rate.
"""

from __future__ import annotations

from collections import deque


class FundingRatePredictor:
    def __init__(self, history_size: int = 50):
        self._history: dict[str, deque[float]] = {}  # "exchange:symbol" -> history
        self._history_size = history_size

    def feed(self, exchange: str, symbol: str, rate: float) -> None:
        key = f"{exchange}:{symbol}"
        q = self._history.get(key)
        if q is None:
            q = deque(maxlen=self._history_size)
            self._history[key] = q
        q.appendleft(rate)

    def predict(self, exchange: str, symbol: str) -> float:
        key = f"{exchange}:{symbol}"
        q = self._history.get(key)
        if q is None or len(q) == 0:
            return 0.0

        if len(q) == 1:
            return q[0]
        if len(q) == 2:
            return 0.6 * q[0] + 0.4 * q[1]

        # Weighted: 0.5 * latest + 0.3 * prev + 0.2 * prev-prev
        return 0.5 * q[0] + 0.3 * q[1] + 0.2 * q[2]
