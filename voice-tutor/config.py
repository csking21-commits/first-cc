"""Configuration management for Voice Tutor."""

import os
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(Exception):
    """Configuration error."""
    pass


def load_config(project_root: Path) -> dict:
    """Load configuration from .env file and return as dict."""
    env_file = project_root / ".env"
    if env_file.exists():
        load_dotenv(env_file)
    elif (project_root / ".env.example").exists():
        print("提示: 请复制 .env.example 为 .env 并填入你的 DEEPSEEK_API_KEY")

    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise ConfigError(
            "请在 .env 文件中设置 DEEPSEEK_API_KEY。\n"
            "从 https://platform.deepseek.com/ 注册获取。\n"
            "参考 .env.example 文件。"
        )

    return {
        "DEEPSEEK_API_KEY": api_key,
        "PORT": int(os.getenv("PORT", "5003")),
        "DATA_DIR": project_root / "data",
        "RECORDS_DIR": project_root / "data" / "records",
        "MODEL": os.getenv("MODEL", "deepseek-chat"),
    }
