"""Base strategy class — all strategies inherit from this."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from ..engine.event_bus import EventBus

logger = logging.getLogger(__name__)


class BaseStrategy(ABC):
    def __init__(self, event_bus: EventBus, name: str = ""):
        self._bus = event_bus
        self.name = name or self.__class__.__name__
        self._stop = False

    @abstractmethod
    async def run(self) -> None:
        ...

    def stop(self) -> None:
        self._stop = True
