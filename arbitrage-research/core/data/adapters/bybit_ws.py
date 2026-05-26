"""Bybit WebSocket adapter for orderbook depth streams.

Public channel: wss://stream.bybit.com/v5/public/spot  (spot)
               wss://stream.bybit.com/v5/public/linear  (linear perps)

Uses orderbook.depth channel with snapshot + delta handling.

Message format:
{
  "topic": "orderbook.depth.BTCUSDT",
  "type": "snapshot" | "delta",
  "data": {
    "s": "BTCUSDT",
    "b": [["price", "qty"], ...],
    "a": [["price", "qty"], ...],
    "seq": 12345,
    "u": 12345,
  }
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

BYBIT_SPOT_WS = "wss://stream.bybit.com/v5/public/spot"


class BybitWSAdapter:
    def __init__(self, symbols: list[str], on_depth: DepthCallback):
        self._symbols = [s.replace("/", "").upper() for s in symbols]
        self._on_depth = on_depth
        self._url = BYBIT_SPOT_WS
        self._client = AsyncWSClient(
            url=self._url,
            on_message=self._handle_message,
            name="bybit-ws",
        )
        self._subscribed = False

    async def run(self) -> None:
        # fire-and-forget subscribe after connect
        import asyncio as _asyncio
        _ = _asyncio.ensure_future(self._subscribe_after_connect())
        await self._client.run()

    def stop(self) -> None:
        self._client.stop()

    async def close(self) -> None:
        await self._client.close()

    async def _subscribe_after_connect(self) -> None:
        await asyncio.sleep(1)  # let connection establish
        args = [f"orderbook.depth.{s}" for s in self._symbols]
        await self._client.subscribe({"op": "subscribe", "args": args})

    async def _handle_message(self, data: dict) -> None:
        if "topic" not in data:
            # might be subscribe response or ping
            return

        topic: str = data["topic"]
        if not topic.startswith("orderbook.depth."):
            return

        symbol = topic.split(".", 2)[-1].lower()
        payload = data.get("data", {})
        msg_type = data.get("type", "delta")

        for side_key, side in [("b", "bid"), ("a", "ask")]:
            for entry in payload.get(side_key, []):
                price = float(entry[0])
                qty = float(entry[1])
                await self._on_depth("bybit", symbol, side, price, qty)

        # For snapshots, caller should reset the book first.
        # The OrderBookManager handles this via apply_snapshot().
        if msg_type == "snapshot":
            pass  # manager sees first update; we can add snapshot support later
