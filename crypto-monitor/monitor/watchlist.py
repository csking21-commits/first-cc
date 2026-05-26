"""Watchlist CRUD with JSON file persistence."""

import json
import logging
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class WatchEntry:
    symbol: str
    threshold_above: Optional[float] = None
    threshold_below: Optional[float] = None
    enabled: bool = True
    last_price: Optional[float] = None
    last_alerted_at: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "threshold_above": self.threshold_above,
            "threshold_below": self.threshold_below,
            "enabled": self.enabled,
            "last_price": self.last_price,
            "last_alerted_at": self.last_alerted_at,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "WatchEntry":
        return cls(
            symbol=d.get("symbol", "").upper(),
            threshold_above=d.get("threshold_above"),
            threshold_below=d.get("threshold_below"),
            enabled=d.get("enabled", True),
            last_price=d.get("last_price"),
            last_alerted_at=d.get("last_alerted_at"),
            created_at=d.get("created_at", datetime.now().isoformat()),
        )


class WatchlistManager:
    """Manages the watchlist, persisted as a JSON array file."""

    def __init__(self, data_dir: Path, binance_client=None):
        self._file = data_dir / "watchlist.json"
        self._binance = binance_client
        self._entries: List[WatchEntry] = self._load()

    def get_all(self) -> List[WatchEntry]:
        return self._entries

    def get(self, symbol: str) -> Optional[WatchEntry]:
        sym = symbol.upper()
        for e in self._entries:
            if e.symbol == sym:
                return e
        return None

    def add(self, entry: WatchEntry) -> WatchEntry:
        entry.symbol = entry.symbol.upper()
        if self.get(entry.symbol):
            raise ValueError(f"交易对 {entry.symbol} 已在监控列表中")
        if self._binance:
            try:
                self._binance.get_price(entry.symbol)
            except Exception:
                raise ValueError(f"交易对 {entry.symbol} 不存在或无法获取价格")
        self._entries.append(entry)
        self._save()
        logger.info("已添加监控: %s (高于=%s, 低于=%s)", entry.symbol, entry.threshold_above, entry.threshold_below)
        return entry

    def remove(self, symbol: str) -> bool:
        sym = symbol.upper()
        for i, e in enumerate(self._entries):
            if e.symbol == sym:
                self._entries.pop(i)
                self._save()
                logger.info("已移除监控: %s", sym)
                return True
        return False

    def update(self, symbol: str, **kwargs) -> WatchEntry:
        entry = self.get(symbol)
        if entry is None:
            raise ValueError(f"交易对 {symbol} 不在监控列表中")
        for key in ("threshold_above", "threshold_below", "enabled"):
            if key in kwargs:
                setattr(entry, key, kwargs[key])
        self._save()
        return entry

    def update_price(self, symbol: str, price: float):
        """Update last_price only (called frequently by monitor loop, no disk write)."""
        entry = self.get(symbol)
        if entry:
            entry.last_price = price

    def record_alert(self, symbol: str):
        """Record that an alert was sent for this symbol and persist."""
        entry = self.get(symbol)
        if entry:
            entry.last_alerted_at = datetime.now().isoformat()
            self._save()

    # ── Internal ──────────────────────────────────────────────────

    def _load(self) -> List[WatchEntry]:
        if not self._file.exists():
            return []
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            return [WatchEntry.from_dict(d) for d in data]
        except (json.JSONDecodeError, TypeError) as e:
            logger.error("监控列表文件损坏: %s — 备份后重新开始", e)
            bak = self._file.with_suffix(".json.bak")
            shutil.copy2(self._file, bak)
            logger.info("已备份到: %s", bak)
            return []

    def _save(self):
        data = [e.to_dict() for e in self._entries]
        self._file.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
