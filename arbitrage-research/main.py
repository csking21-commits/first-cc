#!/usr/bin/env python3
"""Arbitrage Trading System — Phase 1 Bootstrap.

Startup order:
  1. Load config + DB schema
  2. Create EventBus
  3. Start data layer (WS feeds → OrderBookManager, FundingRateMonitor)
  4. Start engine layer (OMS, PositionTracker, RiskManager)
  5. Start strategy layer (FundingRate, CrossExchange)
  6. Start Web dashboard (FastAPI via uvicorn)

Usage:
  python main.py                  # paper trading (default)
  python main.py --live           # live trading (requires API keys)
  python main.py --port 8000      # custom dashboard port
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys
from pathlib import Path

import uvicorn

from config import load_config, Config

# ---- Logging --------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logging.getLogger("websockets").setLevel(logging.WARNING)
logging.getLogger("ccxt").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("core.data.rest_poller").setLevel(logging.WARNING)
logger = logging.getLogger("main")


# ---- Bootstrap ------------------------------------------------------
async def main(config: Config, args: argparse.Namespace) -> None:
    from core.models.enums import Side
    from core.engine.event_bus import EventBus
    from core.engine.exchange_adapter import ExchangeAdapter, CCXTExchangeAdapter
    from core.engine.paper_engine import PaperExchangeAdapter
    from core.engine.oms import OrderManager
    from core.engine.position_tracker import PositionTracker
    from core.engine.state_machine import OrderStateMachine

    from core.data.orderbook_manager import OrderBookManager
    from core.data.funding_rate import FundingRateMonitor
    from core.data.rest_poller import RestOrderBookPoller

    from core.risk import PositionLimits, BalanceChecker, RiskManager

    from core.strategies.funding_rate import (
        FundingRateScanner, FundingRateExecutor, FundingRateMonitor as FRMonitor,
    )
    from core.strategies.cross_exchange import (
        CrossExchangeScanner, CrossExchangeExecutor, RebalanceManager,
    )

    from core.storage import get_conn, init_schema, FundingRateRepo, OrderRepo
    from core.web import create_app

    # ----------------------------------------------------------------
    logger.info("=== Arbitrage System Bootstrap ===")
    logger.info("Mode: %s", "LIVE" if args.live else "PAPER TRADING")

    # Normalize symbols to CCXT format: "BTC" -> "BTC/USDT"
    ccxt_symbols = [f"{s}/USDT" for s in config.CRYPTO_SYMBOLS[:6]]

    # 1. Storage
    db_path = config.OUTPUT_DIR / "arbitrage.db"
    conn = get_conn(db_path)
    schema_path = Path(__file__).parent / "core" / "storage" / "schema.sql"
    init_schema(conn, schema_path)
    fr_repo = FundingRateRepo(conn)
    order_repo = OrderRepo(conn)

    # 2. EventBus
    bus = EventBus()

    # 3. Data Layer — OrderBookManager
    obm = OrderBookManager(max_depth=100)

    # 4. Exchange Adapters
    adapters: dict[str, ExchangeAdapter] = {}
    for ex_name in config.CEX_EXCHANGES:
        if args.live:
            api_key = getattr(config, f"{ex_name.upper()}_API_KEY", "")
            secret = getattr(config, f"{ex_name.upper()}_API_SECRET", "")
            adapters[ex_name] = CCXTExchangeAdapter(ex_name, api_key, secret)
        else:
            adapters[ex_name] = PaperExchangeAdapter(
                ex_name, obm,
                initial_balances={"USDT": 1_000_000.0, "BTC": 5.0, "ETH": 50.0, "SOL": 500.0,
                                  "BNB": 100.0, "XRP": 50000.0, "DOGE": 1000000.0},
            )

    # 5. Engine Layer
    oms = OrderManager(bus, adapters)
    position_tracker = PositionTracker(bus)

    limits = PositionLimits(
        max_position_pct=0.20,
        max_single_exchange_pct=0.50,
        total_capital=config.TRADE_SIZE_USD * 100,
    )
    balance_checker = BalanceChecker(adapters)
    risk_manager = RiskManager(bus, limits, balance_checker)

    # 6. Strategy Layer
    fr_scanner = FundingRateScanner(
        bus, min_annualized_return=0.01,  # 1% annualized for testing
    )
    fr_executor = FundingRateExecutor(
        bus,
        total_capital=config.TRADE_SIZE_USD * 100,
        max_position_pct=config.MIN_SPREAD_PCT or 0.20,
    )
    fr_monitor = FRMonitor(bus)

    ce_scanner = CrossExchangeScanner(
        bus,
        symbols=ccxt_symbols,
        exchanges=config.CEX_EXCHANGES,
        min_spread_bps=config.MIN_SPREAD_PCT * 100,
    )
    ce_executor = CrossExchangeExecutor(bus)
    rebalance = RebalanceManager(bus, adapters, ccxt_symbols)

    # 7. Register cross-exchange scanner as OrderBook callback
    #    This is the hot path: every orderbook update triggers spread check
    async def on_book_update(exchange: str, symbol: str, book) -> None:
        # Evaluate all exchange pairs for this symbol
        from itertools import combinations
        books = obm.get_all_exchanges(symbol)
        for ex1, ex2 in combinations(books.keys(), 2):
            sig = ce_scanner.evaluate_pair(symbol, ex1, ex2, books[ex1], books[ex2])
            if sig:
                from core.engine.event_bus import CH_RISK_CHECK
                bus.publish(CH_RISK_CHECK, sig)

    obm.subscribe(on_book_update)

    # 8. OrderBook Data — REST polling (WebSocket blocked in current network)
    #    Build both spot and perp symbols per exchange for full book coverage
    _perp_formats = {
        "binance": lambda s: f"{s}:USDT",
        "bybit": lambda s: f"{s}:USDT",
        "okx": lambda s: s.replace("/", "-") + "-SWAP",
    }
    ob_pollers: list[RestOrderBookPoller] = []
    for _ex in config.CEX_EXCHANGES:
        _fmt = _perp_formats.get(_ex)
        if _fmt is None:
            continue
        _perp_symbols = [_fmt(s) for s in ccxt_symbols]
        _all_symbols = ccxt_symbols + _perp_symbols
        ob_pollers.append(
            RestOrderBookPoller(_ex, _all_symbols, obm.on_depth, interval=1.0),
        )

    # 9. Funding Rate Monitor
    fr_data = FundingRateMonitor(
        bus, ccxt_symbols, config.CEX_EXCHANGES, interval=20,
    )

    # ----------------------------------------------------------------
    # Launch all async tasks
    tasks: list[asyncio.Task] = []

    def _launch(name: str, coro) -> asyncio.Task:
        task = asyncio.create_task(coro, name=name)
        tasks.append(task)
        logger.info("  Started %s", name)
        return task

    logger.info("Starting components...")

    # Data layer
    for poller in ob_pollers:
        _launch(f"ob_poller_{poller._exchange_id}", poller.run())
    _launch("funding_rate_monitor", fr_data.run())

    # Engine layer
    _launch("oms", oms.run())
    _launch("position_tracker", position_tracker.run())
    _launch("risk_manager", risk_manager.run())

    # Strategy layer
    _launch("fr_scanner", fr_scanner.run())
    _launch("fr_executor", fr_executor.run())
    _launch("ce_executor", ce_executor.run())
    _launch("rebalance", rebalance.run())

    # ----------------------------------------------------------------
    # Web Dashboard
    app = create_app(bus, position_tracker)

    class UvicornTask:
        """Wrapper so we can cancel uvicorn cleanly."""
        def __init__(self):
            self._server = None

        async def run(self):
            cfg = uvicorn.Config(app, host="0.0.0.0", port=args.port, log_level="info")
            self._server = uvicorn.Server(cfg)
            try:
                await self._server.serve()
            except SystemExit:
                logger.warning("Web server port %d unavailable — dashboard disabled", args.port)

        async def stop(self):
            if self._server:
                self._server.should_exit = True

    uvicorn_runner = UvicornTask()
    _launch("web_dashboard", uvicorn_runner.run())

    logger.info("=== System running (PID: %d) ===", __import__("os").getpid())
    logger.info("Dashboard: http://localhost:%d", args.port)
    logger.info("Paper trading: %s", "DISABLED" if args.live else "ENABLED")

    # ----------------------------------------------------------------
    # Graceful shutdown
    stop_event = asyncio.Event()

    def _sig_handler(signum, frame):
        logger.info("Signal %s received, shutting down...", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, _sig_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sig_handler)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _sig_handler)

    await stop_event.wait()

    logger.info("Shutting down components...")
    for comp in [fr_scanner, fr_executor, ce_executor, oms, position_tracker,
                 risk_manager, fr_data]:
        try:
            comp.stop()
        except Exception:
            pass

    await uvicorn_runner.stop()
    await fr_data.close()
    for poller in ob_pollers:
        try:
            await poller.close()
        except Exception:
            pass

    for task in tasks:
        task.cancel()

    await asyncio.gather(*tasks, return_exceptions=True)

    for adapter in adapters.values():
        try:
            await adapter.close()
        except Exception:
            pass

    conn.close()
    logger.info("=== Shutdown complete ===")


# ---- Entry point ----------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Arbitrage Trading System")
    parser.add_argument("--live", action="store_true", help="Enable live trading")
    parser.add_argument("--port", type=int, default=8000, help="Dashboard port")
    args = parser.parse_args()

    project_root = Path(__file__).parent
    config = load_config(project_root)

    try:
        asyncio.run(main(config, args))
    except KeyboardInterrupt:
        pass
