"""Exchange adapter ABC + CCXT implementation.

Strategy code only depends on the abstract interface; swapping between
paper-trading and live CCXT is a single line at bootstrap.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..models.enums import Side

logger = logging.getLogger(__name__)


@dataclass
class OrderResult:
    order_id: str
    filled_qty: float
    avg_price: float
    fee: float
    fee_currency: str


class ExchangeAdapter(ABC):
    """Abstract interface for order execution and balance queries."""

    name: str = "base"

    @abstractmethod
    async def place_order(
        self, symbol: str, side: Side, quantity: float,
        limit_price: float | None = None,
    ) -> OrderResult:
        ...

    @abstractmethod
    async def cancel_order(self, order_id: str, symbol: str) -> None:
        ...

    @abstractmethod
    async def get_balance(self, currency: str) -> float:
        ...

    @abstractmethod
    async def get_positions(self) -> dict[str, float]:
        """Return {symbol: net_qty} for open positions."""
        ...

    @abstractmethod
    async def close(self) -> None:
        ...


class CCXTExchangeAdapter(ExchangeAdapter):
    """Live adapter backed by ccxt.async_support.

    Not used in Phase 1 paper trading but ready for live cut-over.
    """

    def __init__(self, exchange_id: str, api_key: str = "", secret: str = ""):
        import ccxt.async_support as ccxt_async
        self.name = exchange_id
        self._client = getattr(ccxt_async, exchange_id)({
            "apiKey": api_key,
            "secret": secret,
            "enableRateLimit": True,
        })
        self._markets_loaded = False

    async def _ensure_markets(self) -> None:
        if not self._markets_loaded:
            await self._client.load_markets()
            self._markets_loaded = True

    async def place_order(
        self, symbol: str, side: Side, quantity: float,
        limit_price: float | None = None,
    ) -> OrderResult:
        await self._ensure_markets()
        order_type = "limit" if limit_price is not None else "market"
        params = {"symbol": symbol, "type": order_type, "side": side.value,
                   "amount": quantity}
        if limit_price is not None:
            params["price"] = limit_price
        result = await self._client.create_order(**params)
        fee = result.get("fee", {}) or {}
        return OrderResult(
            order_id=str(result.get("id", "")),
            filled_qty=float(result.get("filled", 0)),
            avg_price=float(result.get("average", result.get("price", 0))),
            fee=float(fee.get("cost", 0)),
            fee_currency=str(fee.get("currency", "")),
        )

    async def cancel_order(self, order_id: str, symbol: str) -> None:
        await self._ensure_markets()
        await self._client.cancel_order(order_id, symbol)

    async def get_balance(self, currency: str) -> float:
        await self._ensure_markets()
        balances = await self._client.fetch_balance()
        return float(balances.get("free", {}).get(currency, 0))

    async def get_positions(self) -> dict[str, float]:
        await self._ensure_markets()
        positions = await self._client.fetch_positions()
        return {
            p["symbol"]: float(p.get("contracts", 0)) * (1 if p["side"] == "long" else -1)
            for p in positions
        }

    async def close(self) -> None:
        await self._client.close()
