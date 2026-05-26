"""Cross-exchange spread scanner — registered as OrderBookManager callback.

On every orderbook update, computes spread for all exchange-pairs per symbol.
Generates SpreadSignal when net_bps > threshold.
"""

from __future__ import annotations

import logging
import time
from itertools import combinations

from ...data.orderbook import OrderBook
from ...engine.event_bus import EventBus, CH_RISK_CHECK
from ...models.signal import SpreadSignal

logger = logging.getLogger(__name__)

# Default fee schedule (taker); override via config
DEFAULT_FEES = {
    "binance": 0.00075,
    "bybit": 0.001,
    "okx": 0.001,
    "kucoin": 0.001,
    "gate": 0.001,
}


class CrossExchangeScanner:
    def __init__(
        self,
        event_bus: EventBus,
        symbols: list[str],
        exchanges: list[str],
        min_spread_bps: float = 5.0,
        cooldown_sec: float = 5.0,
    ):
        self._bus = event_bus
        self._symbols = set(symbols)
        self._exchanges = exchanges
        self._min_spread_bps = min_spread_bps
        self._cooldown = cooldown_sec
        self._recent: dict[str, float] = {}  # key -> timestamp

    async def on_orderbook_update(self, exchange: str, symbol: str, book: OrderBook) -> None:
        if symbol not in self._symbols:
            return
        if book.best_bid is None or book.best_ask is None:
            return

        # Compare this exchange's orderbook against all others for the same symbol
        # We don't have direct access to OrderBookManager here — the flow is:
        # Scanner subscribes to OrderBookManager which passes (exchange, symbol, book)
        # on every update.  We store the latest book per exchange.
        # For efficiency, we only evaluate the pair when BOTH sides update.
        # The caller (OrderBookManager callback) provides the single update;
        # we compare against stored state.
        pass  # Actual pairing happens in the manager integration

    def evaluate_pair(
        self, symbol: str, ex1: str, ex2: str, book1: OrderBook, book2: OrderBook,
    ) -> SpreadSignal | None:
        """Compute spread for ex1 buy -> ex2 sell direction."""
        buy_price = book1.best_ask
        sell_price = book2.best_bid
        if buy_price is None or sell_price is None or buy_price <= 0:
            return None

        # Direction 1: ex1 buy, ex2 sell
        signal = self._calc_spread(symbol, ex1, ex2, buy_price, sell_price)
        if signal is not None:
            return signal

        # Direction 2: ex2 buy, ex1 sell
        buy_price2 = book2.best_ask
        sell_price2 = book1.best_bid
        if buy_price2 is None or sell_price2 is None or buy_price2 <= 0:
            return None
        return self._calc_spread(symbol, ex2, ex1, buy_price2, sell_price2)

    def _calc_spread(
        self, symbol: str, buy_ex: str, sell_ex: str,
        buy_price: float, sell_price: float,
    ) -> SpreadSignal | None:
        buy_fee = DEFAULT_FEES.get(buy_ex, 0.001)
        sell_fee = DEFAULT_FEES.get(sell_ex, 0.001)

        gross_bps = (sell_price - buy_price) / buy_price * 10000
        total_cost = buy_price * buy_fee + sell_price * sell_fee
        cost_bps = total_cost / buy_price * 10000
        net_bps = gross_bps - cost_bps

        if net_bps < self._min_spread_bps:
            return None

        # Cooldown check
        key = f"{symbol}:{buy_ex}:{sell_ex}"
        now = time.time()
        last = self._recent.get(key, 0)
        if now - last < self._cooldown:
            return None

        self._recent[key] = now
        return SpreadSignal(
            symbol=symbol,
            buy_exchange=buy_ex,
            sell_exchange=sell_ex,
            buy_price=buy_price,
            sell_price=sell_price,
            gross_bps=gross_bps,
            cost_bps=cost_bps,
            net_bps=net_bps,
        )
