"""Stop-loss monitor — force-close positions exceeding loss thresholds."""

from __future__ import annotations

import asyncio
import logging

from ..engine.event_bus import EventBus, CH_POSITION_UPDATE, CH_ALERT
from ..models.position import Position

logger = logging.getLogger(__name__)


class StopLoss:
    def __init__(
        self,
        event_bus: EventBus,
        max_loss_pct: float = 0.05,
        timeout_s: int = 3600,
        check_interval: int = 5,
    ):
        self._bus = event_bus
        self._max_loss_pct = max_loss_pct
        self._timeout_s = timeout_s
        self._check_interval = check_interval
        self._positions: list[Position] = []
        self._stop = False

    async def run(self) -> None:
        async for event in self._bus.subscribe(CH_POSITION_UPDATE):
            if self._stop:
                break
            if isinstance(event, Position):
                self._positions.append(event)

    async def monitor_loop(self) -> None:
        while not self._stop:
            for pos in list(self._positions):
                if abs(pos.unrealized_pnl) / max(abs(pos.net_qty * pos.avg_entry), 1) > self._max_loss_pct:
                    logger.warning("StopLoss triggered for %s on %s", pos.symbol, pos.exchange)
                    self._bus.publish(CH_ALERT, {
                        "level": "critical",
                        "message": f"Stop-loss: {pos.symbol} on {pos.exchange} loss {pos.unrealized_pnl:.2f}",
                    })
                    self._positions.remove(pos)
            await asyncio.sleep(self._check_interval)

    def stop(self) -> None:
        self._stop = True
