"""OrderBookManager: multi-exchange, multi-symbol OrderBook registry.

Receives depth updates from exchange adapters and maintains per-symbol
OrderBook snapshots. Strategies register callbacks to be notified on
each update for specific symbols.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Awaitable

from .orderbook import OrderBook

logger = logging.getLogger(__name__)

UpdateCallback = Callable[[str, str, OrderBook], Awaitable[None]]
"""async callback(exchange, symbol, orderbook)"""


class OrderBookManager:
    def __init__(self, max_depth: int = 100):
        self._books: dict[str, dict[str, OrderBook]] = {}
        self._callbacks: list[UpdateCallback] = []
        self._max_depth = max_depth

    # ---- public API -------------------------------------------------

    def get(self, exchange: str, symbol: str) -> OrderBook | None:
        return self._books.get(exchange, {}).get(symbol)

    def get_all_exchanges(self, symbol: str) -> dict[str, OrderBook]:
        result: dict[str, OrderBook] = {}
        for ex, books in self._books.items():
            if symbol in books:
                result[ex] = books[symbol]
        return result

    def all_symbols(self) -> list[str]:
        symbols: set[str] = set()
        for books in self._books.values():
            symbols.update(books.keys())
        return list(symbols)

    def exchanges(self) -> list[str]:
        return list(self._books.keys())

    def subscribe(self, callback: UpdateCallback) -> None:
        self._callbacks.append(callback)

    async def on_depth(self, exchange: str, symbol: str, side: str, price: float, qty: float) -> None:
        book = self._ensure_book(exchange, symbol)
        book.apply_update(side, price, qty)
        await self._notify(exchange, symbol, book)

    async def on_snapshot(
        self, exchange: str, symbol: str,
        bids: list[tuple[float, float]], asks: list[tuple[float, float]],
    ) -> None:
        book = self._ensure_book(exchange, symbol)
        book.apply_snapshot("bid", bids)
        book.apply_snapshot("ask", asks)
        await self._notify(exchange, symbol, book)

    # ---- internal ---------------------------------------------------

    def _ensure_book(self, exchange: str, symbol: str) -> OrderBook:
        if exchange not in self._books:
            self._books[exchange] = {}
        book = self._books[exchange].get(symbol)
        if book is None:
            book = OrderBook(max_depth=self._max_depth)
            book.exchange = exchange
            book.symbol = symbol
            self._books[exchange][symbol] = book
        return book

    async def _notify(self, exchange: str, symbol: str, book: OrderBook) -> None:
        for cb in self._callbacks:
            try:
                await cb(exchange, symbol, book)
            except Exception:
                logger.exception("OrderBook callback error")
