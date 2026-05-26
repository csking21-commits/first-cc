"""In-memory orderbook snapshot per EXEC-002 sec 3.

Uses sortedcontainers.SortedDict for O(log n) bid/ask updates.
"""

from __future__ import annotations

import time
from sortedcontainers import SortedDict


class OrderBook:
    __slots__ = (
        "bids", "asks", "max_depth", "sequence",
        "exchange", "symbol", "last_update",
    )

    def __init__(self, max_depth: int = 100):
        self.bids: SortedDict[float, float] = SortedDict()
        self.asks: SortedDict[float, float] = SortedDict()
        self.max_depth = max_depth
        self.sequence = 0
        self.exchange = ""
        self.symbol = ""
        self.last_update = 0.0

    # ---- public API -------------------------------------------------

    @property
    def best_bid(self) -> float | None:
        if not self.bids:
            return None
        return self.bids.peekitem(-1)[0]

    @property
    def best_ask(self) -> float | None:
        if not self.asks:
            return None
        return self.asks.peekitem(0)[0]

    @property
    def mid(self) -> float | None:
        bb, ba = self.best_bid, self.best_ask
        if bb is not None and ba is not None:
            return (bb + ba) / 2.0
        return None

    @property
    def spread_bps(self) -> float | None:
        m = self.mid
        if m is None or m == 0:
            return None
        return (self.best_ask - self.best_bid) / m * 10000

    def apply_update(self, side: str, price: float, qty: float) -> None:
        book = self.bids if side == "bid" else self.asks
        if qty == 0.0 or qty <= 0:
            book.pop(price, None)
        else:
            book[price] = qty
        self._trim(book)
        self.sequence += 1
        self.last_update = time.time()

    def apply_snapshot(self, side: str, entries: list[tuple[float, float]]) -> None:
        book = self.bids if side == "bid" else self.asks
        book.clear()
        for price, qty in entries:
            if qty > 0:
                book[price] = qty
        self._trim(book)
        self.sequence += 1
        self.last_update = time.time()

    def get_vwap(self, side: str, qty: float) -> float | None:
        book = self.bids if side == "buy" else self.asks
        remaining = qty
        total_cost = 0.0
        # bids are descending, iterate reversed for highest-first
        items = reversed(book.items()) if side == "buy" else book.items()
        for price, size in items:
            filled = remaining if remaining < size else size
            total_cost += filled * price
            remaining -= filled
            if remaining <= 0:
                break
        filled_qty = qty - remaining
        return total_cost / filled_qty if filled_qty > 0 else None

    def depth_at_price(self, side: str, price: float) -> float:
        """Return total volume available at or better than `price`."""
        book = self.bids if side == "buy" else self.asks
        total = 0.0
        # bids: we want all prices >= price.  asks: <= price.
        if side == "buy":
            for p, q in reversed(book.items()):
                if p >= price:
                    total += q
                else:
                    break
        else:
            for p, q in book.items():
                if p <= price:
                    total += q
                else:
                    break
        return total

    # ---- internal ---------------------------------------------------

    def _trim(self, book: SortedDict[float, float]) -> None:
        while len(book) > self.max_depth:
            book.popitem(0)
