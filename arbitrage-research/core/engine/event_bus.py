"""EventBus: typed in-process message channels.

Every long-lived component communicates exclusively through named
asyncio.Queue channels.  This avoids direct coupling and makes it
trivial to swap a queue for Redis Streams later.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

logger = logging.getLogger(__name__)

# Well-known channel names
CH_SIGNAL = "signal"
CH_ORDER_REQUEST = "order_request"
CH_ORDER_UPDATE = "order_update"
CH_RISK_CHECK = "risk_check"
CH_RISK_APPROVAL = "risk_approval"
CH_RISK_REJECTION = "risk_rejection"
CH_FUNDING_RATE = "funding_rate"
CH_POSITION_UPDATE = "position_update"
CH_ALERT = "alert"


class EventBus:
    def __init__(self, maxsize: int = 1000):
        self._queues: dict[str, asyncio.Queue] = {}
        self._maxsize = maxsize

    def channel(self, name: str) -> asyncio.Queue:
        q = self._queues.get(name)
        if q is None:
            q = asyncio.Queue(maxsize=self._maxsize)
            self._queues[name] = q
        return q

    def publish(self, channel: str, event: Any) -> None:
        q = self.channel(channel)
        if q.full():
            # drop oldest to make room
            try:
                q.get_nowait()
            except asyncio.QueueEmpty:
                pass
            logger.warning("EventBus channel %s full, dropped oldest message", channel)
        q.put_nowait(event)

    async def publish_async(self, channel: str, event: Any) -> None:
        q = self.channel(channel)
        await q.put(event)

    async def subscribe(self, channel: str):
        """Async generator yielding events from the channel."""
        q = self.channel(channel)
        while True:
            event = await q.get()
            yield event

    def channel_names(self) -> list[str]:
        return list(self._queues.keys())

    def queue_sizes(self) -> dict[str, int]:
        return {name: q.qsize() for name, q in self._queues.items()}
