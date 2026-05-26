"""Binance WebSocket adapter for diff-depth streams.

Stream URL: wss://stream.binance.com:9443/ws (global)
           wss://stream.binanceapi.com/ws   (China mirror)

Per-symbol stream: <symbol>@depth@100ms

Message format (diff-depth):
{
  "e": "depthUpdate", "E": 123456789,
  "s": "BNBBTC", "U": 157, "u": 160,
  "b": [["0.0024", "10"]], "a": [["0.0026", "100"]]
}
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable, Awaitable

from ..ws_client import AsyncWSClient

logger = logging.getLogger(__name__)

DepthCallback = Callable[[str, str, str, float, float], Awaitable[None]]

# Prioritize mirror URLs that work from China
_BINANCE_WS_CANDIDATES = [
    "wss://stream.binanceapi.com/ws",
    "wss://stream.binance.com:9443/ws",
    "wss://fstream.binance.com/ws",
]


class BinanceWSAdapter:
    def __init__(self, symbols: list[str], on_depth: DepthCallback):
        self._symbols = [s.replace("/", "").lower() for s in symbols]
        self._on_depth = on_depth
        self._streams = [f"{s}@depth@100ms" for s in self._symbols]
        self._client: AsyncWSClient | None = None
        self._last_update_id: dict[str, int] = {}

    async def run(self) -> None:
        # Try China mirror first, fall back to global
        for url in _BINANCE_WS_CANDIDATES:
            stream_url = f"{url}?streams={'/'.join(self._streams)}"
            self._client = AsyncWSClient(
                url=stream_url,
                on_message=self._handle_message,
                name=f"binance-ws({url.split('/')[2]})",
            )
            logger.info("Binance WS trying: %s", url)
            try:
                await asyncio.wait_for(self._client.run(), timeout=8)
                break  # connected, keep using this client
            except asyncio.TimeoutError:
                logger.warning("Binance WS %s timed out, trying next...", url)
            except Exception as e:
                logger.warning("Binance WS %s failed: %s", url, e)
        # If we get here with no working connection, run() returned but
        # the background _connect_forever loop in AsyncWSClient will
        # keep retrying the last URL forever.

    def stop(self) -> None:
        if self._client:
            self._client.stop()

    async def close(self) -> None:
        if self._client:
            await self._client.close()

    async def _handle_message(self, raw: dict) -> None:
        if "stream" in raw and "data" in raw:
            await self._handle_depth(raw["data"])
        else:
            await self._handle_depth(raw)

    async def _handle_depth(self, data: dict) -> None:
        if data.get("e") != "depthUpdate":
            return
        symbol = data["s"].lower()
        for side_key, side in [("b", "bid"), ("a", "ask")]:
            for entry in data.get(side_key, []):
                price = float(entry[0])
                qty = float(entry[1])
                await self._on_depth("binance", symbol, side, price, qty)
        self._last_update_id[symbol] = data["u"]
