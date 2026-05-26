"""Rebalance manager — periodic cross-exchange balance check and rebalancing."""

from __future__ import annotations

import asyncio
import logging

from ...engine.event_bus import EventBus, CH_ALERT
from ...engine.exchange_adapter import ExchangeAdapter

logger = logging.getLogger(__name__)


class RebalanceManager:
    def __init__(
        self,
        event_bus: EventBus,
        adapters: dict[str, ExchangeAdapter],
        symbols: list[str],
        interval: int = 300,
        deviation_threshold: float = 0.20,
    ):
        self._bus = event_bus
        self._adapters = adapters
        self._symbols = symbols
        self._interval = interval
        self._threshold = deviation_threshold
        self._stop = False

    async def run(self) -> None:
        while not self._stop:
            await self._check_and_rebalance()
            await asyncio.sleep(self._interval)

    def stop(self) -> None:
        self._stop = True

    async def _check_and_rebalance(self) -> None:
        for symbol in self._symbols:
            base = symbol.split("/")[0]
            balances: dict[str, float] = {}
            for ex, adapter in self._adapters.items():
                try:
                    balances[ex] = await adapter.get_balance(base)
                except Exception:
                    logger.debug("Rebalance: failed to get %s balance on %s", base, ex)
                    continue

            if len(balances) < 2:
                continue

            total = sum(balances.values())
            target = total / len(balances)
            if target <= 0:
                continue

            for ex, bal in balances.items():
                deviation = bal - target
                if abs(deviation) > target * self._threshold:
                    logger.warning(
                        "Rebalance needed: %s on %s: %.4f vs target %.4f",
                        base, ex, bal, target,
                    )
                    self._bus.publish(CH_ALERT, {
                        "level": "info",
                        "message": f"Rebalance: {base} on {ex} off by {deviation/target*100:.1f}%",
                    })
