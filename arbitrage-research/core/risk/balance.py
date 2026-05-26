"""Balance checker — ensures sufficient funds before execution."""

from __future__ import annotations

import logging

from ..engine.exchange_adapter import ExchangeAdapter
from ..models.signal import Signal, FundingRateSignal, SpreadSignal

logger = logging.getLogger(__name__)


class BalanceChecker:
    def __init__(self, adapters: dict[str, ExchangeAdapter], min_balance: float = 10.0):
        self._adapters = adapters
        self._min_balance = min_balance

    async def check(self, signal: Signal) -> tuple[bool, str]:
        if isinstance(signal, SpreadSignal):
            return await self._check_spread_signal(signal)
        elif isinstance(signal, FundingRateSignal):
            return await self._check_funding_signal(signal)
        return True, "ok"

    async def _check_spread_signal(self, signal: SpreadSignal) -> tuple[bool, str]:
        buy_adapter = self._adapters.get(signal.buy_exchange)
        sell_adapter = self._adapters.get(signal.sell_exchange)

        if buy_adapter is None:
            return False, f"No adapter for {signal.buy_exchange}"
        if sell_adapter is None:
            return False, f"No adapter for {signal.sell_exchange}"

        quote = signal.symbol.split("/")[1] if "/" in signal.symbol else "USDT"
        base = signal.symbol.split("/")[0]

        buy_quote = await buy_adapter.get_balance(quote)
        sell_base = await sell_adapter.get_balance(base)

        needed_quote = signal.buy_price * (signal.trade_size / signal.buy_price)
        if buy_quote < needed_quote + self._min_balance:
            return False, f"Insufficient {quote} on {signal.buy_exchange}: {buy_quote:.2f} < {needed_quote:.2f}"

        needed_base = signal.trade_size / signal.buy_price
        if sell_base < needed_base:
            return False, f"Insufficient {base} on {signal.sell_exchange}: {sell_base:.4f} < {needed_base:.4f}"

        return True, "ok"

    async def _check_funding_signal(self, signal: FundingRateSignal) -> tuple[bool, str]:
        adapter = self._adapters.get(signal.exchange)
        if adapter is None:
            return False, f"No adapter for {signal.exchange}"

        quote = signal.symbol.split("/")[1] if "/" in signal.symbol else "USDT"
        balance = await adapter.get_balance(quote)
        if balance < self._min_balance:
            return False, f"Insufficient {quote} on {signal.exchange}: {balance:.2f}"

        return True, "ok"
