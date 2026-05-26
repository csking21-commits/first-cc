"""Dashboard API routes per EXEC-000 sec 6."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from pathlib import Path

TEMPLATE_DIR = Path(__file__).parent / "templates"


def create_router() -> APIRouter:
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    async def index():
        html_path = TEMPLATE_DIR / "index.html"
        if html_path.exists():
            return html_path.read_text(encoding="utf-8")
        return "<h1>Arbitrage Dashboard</h1><p>Template not found.</p>"

    @router.get("/api/v1/strategies")
    async def get_strategies(request: Request):
        pt = request.app.state.position_tracker
        summaries = pt.strategy_summary()
        return {
            "strategies": [
                {
                    "id": s.strategy.value,
                    "status": "running",
                    "positions": len(s.legs),
                    "total_pnl_usd": round(s.total_pnl, 2),
                    "net_delta": round(s.net_delta, 4),
                }
                for s in summaries
            ]
        }

    @router.get("/api/v1/positions")
    async def get_positions(request: Request):
        pt = request.app.state.position_tracker
        return {
            "positions": [
                {
                    "strategy": p.strategy.value,
                    "symbol": p.symbol,
                    "exchange": p.exchange,
                    "net_qty": round(p.net_qty, 8),
                    "avg_entry": round(p.avg_entry, 4),
                    "mark_price": round(p.mark_price, 4),
                    "unrealized_pnl": round(p.unrealized_pnl, 2),
                    "realized_pnl": round(p.realized_pnl, 2),
                }
                for p in pt.all_positions()
            ]
        }

    @router.get("/api/v1/status")
    async def get_status(request: Request):
        eb = request.app.state.event_bus
        pt = request.app.state.position_tracker
        return {
            "positions_count": len(pt.all_positions()),
            "queue_sizes": eb.queue_sizes(),
            "channels": eb.channel_names(),
        }

    @router.get("/api/v1/pnl")
    async def get_pnl(request: Request):
        pt = request.app.state.position_tracker
        positions = pt.all_positions()
        total_realized = sum(p.realized_pnl for p in positions)
        total_unrealized = sum(p.unrealized_pnl for p in positions)
        return {
            "total_realized": round(total_realized, 2),
            "total_unrealized": round(total_unrealized, 2),
            "total_pnl": round(total_realized + total_unrealized, 2),
        }

    @router.get("/api/v1/risk/limits")
    async def get_risk_limits(request: Request):
        # Placeholder; in production this reads from live config
        return {
            "max_position_pct": 0.20,
            "max_single_exchange_pct": 0.15,
            "stop_loss_pct": 0.05,
        }

    return router
