"""Paper trading adapter — simulates fills against live OrderBook snapshots.

Shares the identical interface with ExchangeAdapter so strategy and risk
code runs unchanged between paper and live modes.
"""

from __future__ import annotations

import logging
import time
import uuid

from .exchange_adapter import ExchangeAdapter, OrderResult
from ..data.orderbook_manager import OrderBookManager
from ..models.enums import Side

logger = logging.getLogger(__name__)

# Realistic fee schedules (taker fees)
DEFAULT_FEE_SCHEDULE = {
    "binance": 0.00075,
    "bybit": 0.001,
    "okx": 0.001,
}


class PaperExchangeAdapter(ExchangeAdapter):
    def __init__(
        self,
        exchange: str,
        orderbook_manager: OrderBookManager,
        initial_balances: dict[str, float] | None = None,
    ):
        self.name = exchange
        self._obm = orderbook_manager
        self._balances: dict[str, float] = initial_balances or {"USDT": 100_000.0}
        self._positions: dict[str, float] = {}  # symbol -> net_qty
        self._fee_rate = DEFAULT_FEE_SCHEDULE.get(exchange, 0.001)
        self._lock = __import__("asyncio").Lock()

    async def place_order(
        self, symbol: str, side: Side, quantity: float,
        limit_price: float | None = None,
    ) -> OrderResult:
        async with self._lock:
            return await self._fill_order(symbol, side, quantity, limit_price)

    async def cancel_order(self, order_id: str, symbol: str) -> None:
        logger.info("Paper %s cancel %s %s", self.name, symbol, order_id)

    async def get_balance(self, currency: str) -> float:
        return self._balances.get(currency.upper(), 0.0)

    async def get_positions(self) -> dict[str, float]:
        return dict(self._positions)

    async def close(self) -> None:
        pass

    # ---- fill simulation --------------------------------------------

    def _norm(self, symbol: str) -> str:
        return symbol.replace("/", "").lower()

    async def _fill_order(
        self, symbol: str, side: Side, quantity: float, limit_price: float | None
    ) -> OrderResult:
        orderbook = self._obm.get(self.name, self._norm(symbol))
        if orderbook is None:
            logger.warning("Paper %s: no orderbook for %s, rejecting", self.name, symbol)
            return OrderResult(order_id="", filled_qty=0.0, avg_price=0.0, fee=0.0, fee_currency="")

        if side == Side.BUY:
            fill_price = self._fill_buy(orderbook, limit_price)
        else:
            fill_price = self._fill_sell(orderbook, limit_price)

        if fill_price is None or fill_price <= 0:
            return OrderResult(order_id="", filled_qty=0.0, avg_price=0.0, fee=0.0, fee_currency="")

        fee = fill_price * quantity * self._fee_rate
        notional = fill_price * quantity

        base_currency = symbol.split("/")[0]
        quote_currency = symbol.split("/")[1] if "/" in symbol else "USDT"

        if side == Side.BUY:
            if self._balances.get(quote_currency, 0) < notional + fee:
                logger.warning("Paper %s: insufficient %s for buy", self.name, quote_currency)
                return OrderResult(order_id="", filled_qty=0.0, avg_price=0.0, fee=0.0, fee_currency="")
            self._balances[quote_currency] = self._balances.get(quote_currency, 0) - (notional + fee)
            self._balances[base_currency] = self._balances.get(base_currency, 0) + quantity
            self._positions[base_currency] = self._positions.get(base_currency, 0) + quantity
        else:
            if self._balances.get(base_currency, 0) < quantity:
                logger.warning("Paper %s: insufficient %s for sell", self.name, base_currency)
                return OrderResult(order_id="", filled_qty=0.0, avg_price=0.0, fee=0.0, fee_currency="")
            self._balances[base_currency] = self._balances.get(base_currency, 0) - quantity
            self._balances[quote_currency] = self._balances.get(quote_currency, 0) + (notional - fee)
            self._positions[base_currency] = self._positions.get(base_currency, 0) - quantity

        oid = str(uuid.uuid4())[:12]
        logger.info("Paper %s %s %s qty=%.4f @ %.2f fee=%.2f",
                    self.name, side.value.upper(), symbol, quantity, fill_price, fee)

        return OrderResult(order_id=oid, filled_qty=quantity, avg_price=fill_price,
                           fee=fee, fee_currency=quote_currency)

    def _fill_buy(self, ob, limit_price: float | None) -> float | None:
        if ob.best_ask is None:
            return None
        price = ob.best_ask
        if limit_price is not None:
            price = min(price, limit_price)
        return price

    def _fill_sell(self, ob, limit_price: float | None) -> float | None:
        if ob.best_bid is None:
            return None
        price = ob.best_bid
        if limit_price is not None:
            price = max(price, limit_price)
        return price
