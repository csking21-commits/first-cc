"""Configuration for funding rate statistics."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class Config:
    SYMBOLS: list = field(default_factory=list)
    PROJECT_ROOT: Path = field(default_factory=Path)
    DATA_DIR: Path = field(default_factory=Path)
    DB_PATH: Path = field(default_factory=Path)


def load_config(project_root: Path) -> Config:
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    symbols_raw = os.getenv(
        "FUNDING_SYMBOLS",
        "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT,DOGEUSDT,ADAUSDT,AVAXUSDT,DOTUSDT,LINKUSDT",
    )
    symbols = [s.strip().upper() for s in symbols_raw.split(",") if s.strip()]

    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "funding.db"

    return Config(
        SYMBOLS=symbols,
        PROJECT_ROOT=project_root,
        DATA_DIR=data_dir,
        DB_PATH=db_path,
    )
