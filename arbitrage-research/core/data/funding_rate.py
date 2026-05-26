"""Funding rate monitor — polls CCXT REST for real-time funding rates.

Emits FundingRateSignal events to the EventBus on each update.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

import ccxt.async_support as ccxt_async

from .orderbook_manager import OrderBookManager
from ..engine.event_bus import EventBus, CH_FUNDING_RATE
from ..models.signal import FundingRateSignal

logger = logging.getLogger(__name__)

# Exchange-specific symbol format normalization
EXCHANGE_CLASSES = {
    "binance": ccxt_async.binance,
    "bybit": ccxt_async.bybit,
    "okx": ccxt_async.okx,
}


class FundingRateMonitor:
    def __init__(
        self,
        event_bus: EventBus,
        symbols: list[str],
        exchanges: list[str],
        interval: int = 60,
    ):
        self._bus = event_bus
        self._symbols = symbols  # CCXT format: "BTC/USDT"
        self._exchanges = exchanges
        self._interval = interval
        self._ex_clients: dict[str, ccxt_async.Exchange] = {}
        self._stop = False

    async def run(self) -> None:
        await self._init_clients()
        while not self._stop:
            try:
                await self._poll_all()
            except Exception:
                logger.exception("FundingRateMonitor poll error")
            await asyncio.sleep(self._interval)

    def stop(self) -> None:
        self._stop = True

    async def close(self) -> None:
        self._stop = True
        for client in self._ex_clients.values():
            await client.close()

    # ---- internal ---------------------------------------------------

    async def _init_clients(self) -> None:
        for ex in self._exchanges:
            cls = EXCHANGE_CLASSES.get(ex)
            if cls is None:
                logger.warning("FundingRateMonitor: unsupported exchange %s", ex)
                continue
            for attempt in range(3):
                client = cls({"enableRateLimit": True})
                try:
                    await asyncio.wait_for(client.load_markets(), timeout=10)
                    self._ex_clients[ex] = client
                    logger.info("FundingRateMonitor: %s markets loaded", ex)
                    break
                except (asyncio.TimeoutError, Exception) as e:
                    logger.warning("FundingRateMonitor: %s init attempt %d failed (%s)", ex, attempt + 1, e)
                    await client.close()
                    if attempt < 2:
                        await asyncio.sleep(2 ** attempt)

    async def _poll_all(self) -> None:
        for ex_name, client in self._ex_clients.items():
            for symbol in self._symbols:
                try:
                    await self._poll_one(client, ex_name, symbol)
                except Exception:
                    logger.debug("FundingRateMonitor: %s %s fetch failed", ex_name, symbol)

    def _perp_symbol(self, ex_name: str, symbol: str) -> str:
        """Convert spot 'BTC/USDT' to perpetual swap symbol."""
        if ex_name == "okx":
            return symbol.replace("/", "-") + "-SWAP"  # BTC-USDT-SWAP
        return symbol + ":USDT"  # binance, bybit: BTC/USDT:USDT

    async def _poll_one(self, client: ccxt_async.Exchange, ex_name: str, symbol: str) -> None:
        perp = self._perp_symbol(ex_name, symbol)
        info = await client.fetch_funding_rate(perp)
        rate = info.get("fundingRate") or 0.0
        mark = info.get("markPrice") or 0.0
        index = info.get("indexPrice") or 0.0

        annualized = rate * 3 * 365  # 3 settlements/day

        signal = FundingRateSignal(
            exchange=ex_name,
            symbol=symbol,
            current_rate=rate,
            predicted_rate=rate,  # raw; predictor overrides
            annualized_return=annualized,
            spot_price=index,
            perp_price=mark,
        )
        self._bus.publish(CH_FUNDING_RATE, signal)
