"""Order Management System — concurrent multi-leg execution.

Consumes order_request events.  Submits each leg to the configured
ExchangeAdapter, handles partial fills, leg failures, and emergency
hedges.  Publishes order_update events after every state change.
"""

from __future__ import annotations

import asyncio
import logging
import time

from .event_bus import EventBus, CH_ORDER_REQUEST, CH_ORDER_UPDATE, CH_ALERT
from .exchange_adapter import ExchangeAdapter
from .state_machine import OrderStateMachine, InvalidTransitionError
from ..models.enums import OrderStatus, LegStatus, Side
from ..models.order import ArbitrageOrder, OrderLeg

logger = logging.getLogger(__name__)


class OrderManager:
    def __init__(self, event_bus: EventBus, adapters: dict[str, ExchangeAdapter]):
        self._bus = event_bus
        self._adapters = adapters  # exchange_name -> adapter
        self._active_orders: dict[str, ArbitrageOrder] = {}
        self._stop = False

    async def run(self) -> None:
        async for event in self._bus.subscribe(CH_ORDER_REQUEST):
            if self._stop:
                break
            try:
                await self._process(event)
            except Exception:
                logger.exception("OMS process error")

    def stop(self) -> None:
        self._stop = True

    # ---- order processing -------------------------------------------

    async def _process(self, order: ArbitrageOrder) -> None:
        order.status = OrderStatus.EXECUTING
        self._active_orders[order.id] = order
        self._bus.publish(CH_ORDER_UPDATE, order)

        adapter_lookup = {}
        for leg in order.legs:
            adapter_lookup[leg.exchange] = self._adapters.get(leg.exchange)
            if adapter_lookup[leg.exchange] is None:
                logger.error("No adapter for exchange %s", leg.exchange)
                order.status = OrderStatus.LEG_FAILED
                self._bus.publish(CH_ORDER_UPDATE, order)
                return

        start = time.time()
        tasks = []
        for leg in order.legs:
            adapter = adapter_lookup[leg.exchange]
            coro = adapter.place_order(
                symbol=leg.symbol,
                side=leg.side,
                quantity=leg.quantity,
                limit_price=leg.limit_price,
            )
            tasks.append(self._execute_leg(leg, coro))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        elapsed = time.time() - start

        # Aggregate results
        for i, result in enumerate(results):
            leg = order.legs[i]
            if isinstance(result, Exception):
                logger.error("OMS leg %d (%s) failed: %s", i, leg.exchange, result)
                leg.status = LegStatus.FAILED
            elif result is None:
                leg.status = LegStatus.FAILED
            else:
                leg.filled_qty = result.filled_qty
                leg.avg_fill_price = result.avg_price
                leg.status = LegStatus.FILLED if result.filled_qty >= leg.quantity * 0.999 else LegStatus.PARTIALLY_FILLED

        # Handle partial / leg failure
        if order.any_failed:
            order.status = OrderStatus.LEG_FAILED
            await self._emergency_hedge(order)
        elif order.is_partial:
            order.status = OrderStatus.PARTIALLY_FILLED
            await self._handle_partial_fill(order)
        else:
            order.status = OrderStatus.FILLED

        self._bus.publish(CH_ORDER_UPDATE, order)

        if order.is_filled:
            logger.info("OMS %s filled in %.0fms, profit=%.2f",
                        order.id, elapsed * 1000, order.expected_profit)

    async def _execute_leg(self, leg: OrderLeg, coro) -> object:
        return await coro

    async def _handle_partial_fill(self, order: ArbitrageOrder) -> None:
        min_fill = order.min_filled_qty
        for leg in order.legs:
            if leg.filled_qty > min_fill:
                adapter = self._adapters.get(leg.exchange)
                if adapter:
                    try:
                        await adapter.cancel_order("", leg.symbol)
                    except Exception:
                        pass
            leg.filled_qty = min_fill
            leg.status = LegStatus.FILLED
        order.status = OrderStatus.FILLED

    async def _emergency_hedge(self, order: ArbitrageOrder) -> None:
        """Hedge filled legs: reverse the position in the same exchange."""
        filled_legs = [l for l in order.legs if l.status == LegStatus.FILLED and l.filled_qty > 0]
        for leg in filled_legs:
            adapter = self._adapters.get(leg.exchange)
            if adapter is None:
                continue
            hedge_qty = leg.filled_qty
            hedge_side = leg.side.opposite()
            logger.warning("OMS emergency hedge: %s %s %s %s qty=%.4f",
                           leg.exchange, hedge_side.value, leg.symbol, order.id, hedge_qty)
            try:
                await adapter.place_order(
                    symbol=leg.symbol,
                    side=hedge_side,
                    quantity=hedge_qty,
                    limit_price=None,  # market
                )
            except Exception:
                logger.exception("Emergency hedge failed for %s", leg.exchange)

        self._bus.publish(CH_ALERT, {
            "level": "warning",
            "message": f"Arb order {order.id} leg failed, emergency hedged",
        })
        order.status = OrderStatus.CLOSED
