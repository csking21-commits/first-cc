"""REST-based orderbook poller — fallback when WebSocket is blocked.

Uses CCXT REST to fetch orderbook snapshots at configurable intervals.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

import ccxt.async_support as ccxt_async

logger = logging.getLogger(__name__)

DepthCallback = Callable[[str, str, str, float, float], Awaitable[None]]


class RestOrderBookPoller:
    """Polls exchange REST orderbook endpoints at regular intervals."""

    def __init__(
        self,
        exchange_id: str,
        symbols: list[str],
        on_depth: DepthCallback,
        interval: float = 1.0,
        depth_limit: int = 20,
    ):
        self._exchange_id = exchange_id
        self._symbols = symbols
        self._on_depth = on_depth
        self._interval = interval
        self._depth_limit = depth_limit
        self._client: ccxt_async.Exchange | None = None
        self._stop = False

    async def run(self) -> None:
        cls = getattr(ccxt_async, self._exchange_id)
        self._client = cls({"enableRateLimit": True})
        await self._client.load_markets()
        logger.info("RestPoller %s: markets loaded, %d symbols, interval=%.1fs",
                    self._exchange_id, len(self._symbols), self._interval)

        while not self._stop:
            try:
                await self._poll_all()
            except Exception:
                logger.exception("RestPoller %s poll error", self._exchange_id)
            await asyncio.sleep(self._interval)

    def stop(self) -> None:
        self._stop = True

    async def close(self) -> None:
        self._stop = True
        if self._client:
            await self._client.close()

    async def _poll_all(self) -> None:
        for symbol in self._symbols:
            try:
                await self._poll_one(symbol)
            except Exception as e:
                logger.debug("RestPoller %s %s: %s", self._exchange_id, symbol, e)

    async def _poll_one(self, symbol: str) -> None:
        assert self._client is not None
        book = await self._client.fetch_order_book(symbol, limit=self._depth_limit)
        ex = self._exchange_id
        sym = symbol.replace("/", "").lower()

        for price, qty in book.get("bids", []):
            await self._on_depth(ex, sym, "bid", price, qty if qty > 0 else 0)
        for price, qty in book.get("asks", []):
            await self._on_depth(ex, sym, "ask", price, qty if qty > 0 else 0)
