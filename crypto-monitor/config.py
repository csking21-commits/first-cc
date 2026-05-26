"""Configuration management for Crypto Monitor (行情提醒)."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(Exception):
    """Raised when required configuration is missing or invalid."""
    pass


@dataclass
class Config:
    # ── Binance API ──
    BINANCE_REST_URL: str = "https://api.binance.com"
    BINANCE_WS_URL: str = "wss://stream.binance.com:9443/ws"

    # ── Phone Alert ──
    PHONE_NUMBER: str = ""
    ALERT_PROVIDER: str = "log"  # "log" | "twilio" | "aliyun"
    ALERT_COOLDOWN_SECONDS: int = 300

    # ── Twilio ──
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    # ── Aliyun Voice ──
    ALIYUN_ACCESS_KEY_ID: str = ""
    ALIYUN_ACCESS_KEY_SECRET: str = ""
    ALIYUN_CALLED_SHOW_NUMBER: str = ""
    ALIYUN_TTS_CODE: str = ""

    # ── WeChat Work Bot ──
    WECHAT_WEBHOOK_URL: str = ""

    # ── DingTalk Bot ──
    DINGTALK_WEBHOOK_URL: str = ""

    # ── Derived paths ──
    PROJECT_ROOT: Path = field(default_factory=Path)
    DATA_DIR: Path = field(default_factory=Path)
    WATCHLIST_PATH: Path = field(default_factory=Path)


def load_config(project_root: Path) -> Config:
    """Load configuration from .env file and return a validated Config object."""
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    data_dir = project_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    config = Config(
        BINANCE_REST_URL=os.getenv("BINANCE_REST_URL", "https://api.binance.com"),
        BINANCE_WS_URL=os.getenv("BINANCE_WS_URL", "wss://stream.binance.com:9443/ws"),
        PHONE_NUMBER=os.getenv("PHONE_NUMBER", ""),
        ALERT_PROVIDER=os.getenv("ALERT_PROVIDER", "log"),
        ALERT_COOLDOWN_SECONDS=int(os.getenv("ALERT_COOLDOWN_SECONDS", "300")),
        TWILIO_ACCOUNT_SID=os.getenv("TWILIO_ACCOUNT_SID", ""),
        TWILIO_AUTH_TOKEN=os.getenv("TWILIO_AUTH_TOKEN", ""),
        TWILIO_FROM_NUMBER=os.getenv("TWILIO_FROM_NUMBER", ""),
        ALIYUN_ACCESS_KEY_ID=os.getenv("ALIYUN_ACCESS_KEY_ID", ""),
        ALIYUN_ACCESS_KEY_SECRET=os.getenv("ALIYUN_ACCESS_KEY_SECRET", ""),
        ALIYUN_CALLED_SHOW_NUMBER=os.getenv("ALIYUN_CALLED_SHOW_NUMBER", ""),
        ALIYUN_TTS_CODE=os.getenv("ALIYUN_TTS_CODE", ""),
        WECHAT_WEBHOOK_URL=os.getenv("WECHAT_WEBHOOK_URL", ""),
        DINGTALK_WEBHOOK_URL=os.getenv("DINGTALK_WEBHOOK_URL", ""),
        PROJECT_ROOT=project_root,
        DATA_DIR=data_dir,
        WATCHLIST_PATH=data_dir / "watchlist.json",
    )

    _validate(config)
    return config


def _validate(config: Config):
    """Validate required configuration. Raises ConfigError on problems."""
    if config.ALERT_PROVIDER == "twilio":
        missing = []
        if not config.TWILIO_ACCOUNT_SID:
            missing.append("TWILIO_ACCOUNT_SID")
        if not config.TWILIO_AUTH_TOKEN:
            missing.append("TWILIO_AUTH_TOKEN")
        if not config.TWILIO_FROM_NUMBER:
            missing.append("TWILIO_FROM_NUMBER")
        if missing:
            raise ConfigError(
                f"ALERT_PROVIDER=twilio requires: {', '.join(missing)}"
            )
        if not config.PHONE_NUMBER:
            raise ConfigError("PHONE_NUMBER is required for twilio alerts")

    elif config.ALERT_PROVIDER == "aliyun":
        missing = []
        if not config.ALIYUN_ACCESS_KEY_ID:
            missing.append("ALIYUN_ACCESS_KEY_ID")
        if not config.ALIYUN_ACCESS_KEY_SECRET:
            missing.append("ALIYUN_ACCESS_KEY_SECRET")
        if not config.ALIYUN_CALLED_SHOW_NUMBER:
            missing.append("ALIYUN_CALLED_SHOW_NUMBER")
        if not config.ALIYUN_TTS_CODE:
            missing.append("ALIYUN_TTS_CODE")
        if missing:
            raise ConfigError(
                f"ALERT_PROVIDER=aliyun requires: {', '.join(missing)}"
            )
        if not config.PHONE_NUMBER:
            raise ConfigError("PHONE_NUMBER is required for aliyun alerts")
