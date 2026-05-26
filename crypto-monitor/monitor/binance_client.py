"""Binance API client — REST + WebSocket for real-time price data."""

import json
import logging
import threading
import time
from typing import Callable, Dict, List, Optional

import requests
import websocket

logger = logging.getLogger(__name__)


class BinanceClient:
    """Wraps Binance public REST and WebSocket APIs for price monitoring."""

    def __init__(self, config):
        self._rest_url = config.BINANCE_REST_URL.rstrip("/")
        self._ws_url = config.BINANCE_WS_URL.rstrip("/")
        self._session = requests.Session()
        self._session.headers.update({"Accept": "application/json"})
        self._exchange_info_cache: Optional[dict] = None
        self._cache_time: float = 0

    # ── REST methods ──────────────────────────────────────────────

    def get_price(self, symbol: str) -> float:
        """Get the latest price for a single symbol. Returns float price."""
        url = f"{self._rest_url}/api/v3/ticker/price"
        resp = self._request("GET", url, params={"symbol": symbol.upper()})
        return float(resp["price"])

    def get_prices(self, symbols: List[str]) -> Dict[str, float]:
        """Get latest prices for multiple symbols. Returns {SYMBOL: price}."""
        url = f"{self._rest_url}/api/v3/ticker/price"
        if len(symbols) == 1:
            resp = self._request("GET", url, params={"symbol": symbols[0].upper()})
            return {symbols[0].upper(): float(resp["price"])}

        # Binance returns all tickers when no symbol is given; filter client-side
        resp = self._request("GET", url)
        upper_symbols = {s.upper() for s in symbols}
        result = {}
        for item in resp:
            sym = item.get("symbol", "")
            if sym in upper_symbols:
                result[sym] = float(item["price"])
        return result

    def get_exchange_info(self) -> dict:
        """Get exchange info (all symbols, filters, etc.). Cached for 1 hour."""
        now = time.time()
        if self._exchange_info_cache and (now - self._cache_time) < 3600:
            return self._exchange_info_cache
        url = f"{self._rest_url}/api/v3/exchangeInfo"
        self._exchange_info_cache = self._request("GET", url)
        self._cache_time = now
        return self._exchange_info_cache

    def get_all_symbols(self) -> List[str]:
        """Return a list of all trading pair symbols."""
        info = self.get_exchange_info()
        return [s["symbol"] for s in info.get("symbols", [])]

    def search_symbols(self, query: str) -> List[str]:
        """Search symbols matching a query string (case-insensitive)."""
        q = query.upper()
        return [s for s in self.get_all_symbols() if q in s][:50]

    # ── WebSocket methods ─────────────────────────────────────────

    def subscribe_symbols(
        self,
        symbols: List[str],
        on_price: Callable[[str, float], None],
        stop_event: threading.Event,
    ):
        """Subscribe to real-time trade streams for the given symbols.

        Opens a single combined WebSocket stream. Calls `on_price(symbol, price)`
        for each trade. Blocks until the connection drops or `stop_event` is set.
        On disconnect, returns — the caller should re-subscribe.
        """
        if not symbols:
            return

        streams = "/".join(f"{s.lower()}@trade" for s in symbols)
        url = f"{self._ws_url}/stream?streams={streams}"
        attempt = 0

        while not stop_event.is_set():
            try:
                ws = websocket.WebSocketApp(
                    url,
                    on_message=lambda _ws, msg: self._parse_trade(msg, on_price),
                    on_error=lambda _ws, err: logger.warning("WebSocket error: %s", err),
                    on_open=lambda _ws: logger.info(
                        "WebSocket connected — %d symbols", len(symbols)
                    ),
                )
                attempt = 0  # reset on successful connection
                ws.run_forever()
            except Exception as e:
                logger.error("WebSocket exception: %s", e)

            if stop_event.is_set():
                break

            attempt += 1
            delay = min(2 ** min(attempt, 6), 30)  # 1s, 2s, 4s, 8s, 16s, 30s...
            logger.info("WebSocket disconnected, reconnecting in %ds (attempt %d)", delay, attempt)
            stop_event.wait(delay)

    def _parse_trade(self, raw_msg: str, on_price: Callable[[str, float], None]):
        """Parse a combined-stream trade message and forward to callback."""
        try:
            msg = json.loads(raw_msg)
            data = msg.get("data", {})
            stream = msg.get("stream", "")
            price_str = data.get("p")
            if stream and price_str:
                symbol = stream.split("@")[0].upper()
                on_price(symbol, float(price_str))
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.debug("Failed to parse WS message: %s", e)

    # ── Internal helpers ──────────────────────────────────────────

    def _request(self, method: str, url: str, **kwargs) -> dict:
        """Make an HTTP request with retry and backoff."""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                resp = self._session.request(method, url, timeout=10, **kwargs)
                resp.raise_for_status()
                return resp.json()
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    raise
                delay = 2 ** attempt
                logger.warning("Request failed (attempt %d/%d): %s — retrying in %ds",
                               attempt + 1, max_retries, e, delay)
                time.sleep(delay)
        raise RuntimeError("Unreachable")
