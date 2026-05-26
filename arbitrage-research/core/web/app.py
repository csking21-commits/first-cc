"""FastAPI application factory for the arbitrage dashboard."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from ..engine.event_bus import EventBus
from ..engine.position_tracker import PositionTracker

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"
TEMPLATE_DIR = Path(__file__).parent / "templates"


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    # Cleanup done in main.py


def create_app(
    event_bus: EventBus,
    position_tracker: PositionTracker,
) -> FastAPI:
    app = FastAPI(title="Arbitrage Dashboard", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.event_bus = event_bus
    app.state.position_tracker = position_tracker

    from .routes import create_router
    app.include_router(create_router())

    if TEMPLATE_DIR.exists() and STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    return app
