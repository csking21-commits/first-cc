"""Async WebSocket base client with exponential-backoff reconnect.

Reconnection logic adapted from crypto-monitor/monitor/binance_client.py.
"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Callable, Awaitable

import websockets
from websockets.exceptions import ConnectionClosed

logger = logging.getLogger(__name__)


class AsyncWSClient:
    """Base-class for exchange WebSocket feed adapters.

    Parameters
    ----------
    url: WebSocket endpoint URL.
    on_message: async callback(raw_json: dict) called for each parsed message.
    name: Human-readable label used in log lines.
    ping_interval: seconds between keep-alive pings (None = skip).
    ping_timeout: seconds to wait for pong before reconnect.
    """

    def __init__(
        self,
        url: str,
        on_message: Callable[[dict], Awaitable[None]],
        *,
        name: str = "ws-client",
        ping_interval: int | None = 20,
        ping_timeout: int = 10,
    ):
        self._url = url
        self._on_message = on_message
        self._name = name
        self._ping_interval = ping_interval
        self._ping_timeout = ping_timeout
        self._ws: websockets.WebSocketClientProtocol | None = None
        self._stop = False

    # ---- public API -------------------------------------------------

    async def run(self) -> None:
        """Connect (with forever-retry) and process messages until stop()."""
        attempt = 0
        while not self._stop:
            try:
                async for ws in self._connect_forever():
                    self._ws = ws
                    attempt = 0
                    logger.info("%s connected to %s", self._name, self._url)
                    await self._read_loop(ws)
            except asyncio.CancelledError:
                break
            except Exception:
                delay = self._backoff(attempt)
                logger.warning(
                    "%s reconnect attempt %d in %.1fs",
                    self._name, attempt + 1, delay, exc_info=True,
                )
                await asyncio.sleep(delay)
                attempt += 1

    def stop(self) -> None:
        self._stop = True

    async def close(self) -> None:
        self._stop = True
        if self._ws is not None:
            await self._ws.close()
            self._ws = None

    async def subscribe(self, params: dict) -> None:
        """Send a subscribe message over the active connection."""
        if self._ws is None:
            logger.warning("%s cannot subscribe: not connected", self._name)
            return
        import json
        await self._ws.send(json.dumps(params))

    # ---- internal ---------------------------------------------------

    async def _connect_forever(self):
        """Yield websocket connections, retrying forever on failure."""
        kwargs = {"ping_interval": None}  # we handle pings ourselves
        if self._ping_interval:
            kwargs["ping_interval"] = self._ping_interval
            kwargs["ping_timeout"] = self._ping_timeout

        while not self._stop:
            try:
                ws = await websockets.connect(self._url, **kwargs)
                yield ws
            except Exception:
                delay = 1 + random.random() * 2
                logger.debug("%s connection failed, sleeping %.1fs", self._name, delay)
                if not self._stop:
                    await asyncio.sleep(delay)

    async def _read_loop(self, ws: websockets.WebSocketClientProtocol) -> None:
        import json
        while not self._stop:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=60)
            except asyncio.TimeoutError:
                try:
                    await ws.ping()
                except ConnectionClosed:
                    break
                continue
            except ConnectionClosed:
                break

            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            try:
                await self._on_message(data)
            except Exception:
                logger.exception("%s on_message error", self._name)

    @staticmethod
    def _backoff(attempt: int) -> float:
        # exponential backoff capped at 30s, with jitter
        delay = min(2 ** min(attempt, 6), 30)
        return delay + random.random()
