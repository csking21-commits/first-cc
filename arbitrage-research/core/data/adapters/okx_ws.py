"""OKX WebSocket adapter for orderbook depth (books channel).

Public URL: wss://ws.okx.com:8443/ws/v5/public

Channel: books

Message format:
{
  "arg": {"channel": "books", "instId": "BTC-USDT"},
  "action": "snapshot" | "update",
  "data": [{
    "asks": [["price", "qty", ...], ...],
    "bids": [["price", "qty", ...], ...],
    "ts": "1597026383085",
    "checksum": -1
  }]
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

OKX_PUBLIC_WS = "wss://ws.okx.com:8443/ws/v5/public"


class OkxWSAdapter:
    def __init__(self, symbols: list[str], on_depth: DepthCallback):
        # OKX format: "BTC-USDT", "ETH-USDT"
        self._inst_ids = [s.replace("/", "-").upper() for s in symbols]
        self._on_depth = on_depth
        self._url = OKX_PUBLIC_WS
        self._client = AsyncWSClient(
            url=self._url,
            on_message=self._handle_message,
            name="okx-ws",
        )
        self._subscribed = False

    async def run(self) -> None:
        asyncio.ensure_future(self._subscribe_after_connect())
        await self._client.run()

    def stop(self) -> None:
        self._client.stop()

    async def close(self) -> None:
        await self._client.close()

    async def _subscribe_after_connect(self) -> None:
        await asyncio.sleep(1)
        args = [{"channel": "books", "instId": iid} for iid in self._inst_ids]
        await self._client.subscribe({"op": "subscribe", "args": args})

    async def _handle_message(self, data: dict) -> None:
        if "arg" not in data:
            # event message (subscribe response / error)
            return

        arg = data["arg"]
        if arg.get("channel") != "books":
            return

        inst_id: str = arg["instId"]
        symbol = inst_id.replace("-", "").lower()
        action = data.get("action", "update")

        for book_data in data.get("data", []):
            for side_key, side in [("bids", "bid"), ("asks", "ask")]:
                for entry in book_data.get(side_key, []):
                    price = float(entry[0])
                    qty = float(entry[1])
                    await self._on_depth("okx", symbol, side, price, qty)

            if action == "snapshot":
                pass  # OrderBookManager can differentiate
