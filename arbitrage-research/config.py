"""Configuration for arbitrage research engine."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Config:
    PROJECT_ROOT: Path = field(default_factory=Path)
    OUTPUT_DIR: Path = field(default_factory=Path)
    REPORTS_DIR: Path = field(default_factory=Path)
    DOCS_DIR: Path = field(default_factory=Path)

    # Profit thresholds
    MIN_SPREAD_PCT: float = 0.3        # minimum % spread to flag
    MIN_ANNUALIZED_RETURN: float = 5.0  # minimum annualized return %
    MAX_EXECUTION_DELAY_S: int = 30     # max acceptable execution delay
    TRADE_SIZE_USD: float = 1000.0      # assumed trade size for profit calc

    # Exchanges to scan
    CEX_EXCHANGES: list = field(default_factory=lambda: ["binance", "bybit", "okx"])
    DEX_CHAINS: list = field(default_factory=lambda: ["ethereum", "bsc", "polygon", "arbitrum", "solana"])

    # Scan targets
    CRYPTO_SYMBOLS: list = field(default_factory=lambda: [
        "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "AVAX",
        "DOT", "LINK", "MATIC", "UNI", "ATOM", "LTC", "ETC", "OP",
        "ARB", "APT", "NEAR", "FIL", "PEPE", "WIF", "BONK",
    ])


def load_config(project_root: Path) -> Config:
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    output_dir = project_root / "output"
    reports_dir = output_dir / "reports"
    docs_dir = output_dir / "docs"
    output_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    symbols_raw = os.getenv("ARBITRAGE_SYMBOLS", "")
    symbols = [s.strip().upper() for s in symbols_raw.split(",") if s.strip()] if symbols_raw else []

    return Config(
        PROJECT_ROOT=project_root,
        OUTPUT_DIR=output_dir,
        REPORTS_DIR=reports_dir,
        DOCS_DIR=docs_dir,
        MIN_SPREAD_PCT=float(os.getenv("MIN_SPREAD_PCT", "0.3")),
        MIN_ANNUALIZED_RETURN=float(os.getenv("MIN_ANNUALIZED_RETURN", "5.0")),
        MAX_EXECUTION_DELAY_S=int(os.getenv("MAX_EXECUTION_DELAY_S", "30")),
        TRADE_SIZE_USD=float(os.getenv("TRADE_SIZE_USD", "1000")),
        CRYPTO_SYMBOLS=symbols if symbols else [
            "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "AVAX",
            "DOT", "LINK", "MATIC", "UNI", "ATOM", "LTC", "ETC", "OP",
            "ARB", "APT", "NEAR", "FIL", "PEPE", "WIF", "BONK",
        ],
    )
