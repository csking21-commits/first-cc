"""Local JSON cache for scraped IPO data with TTL-based expiry."""

import json
import time
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from .base import IpoData

logger = logging.getLogger(__name__)

# TTL in seconds
DYNAMIC_TTL = 2 * 60 * 60     # 2 hours for subscription multiples, margin amounts
STATIC_TTL = 24 * 60 * 60     # 24 hours for offer details, company info


class IpoCache:
    """File-based JSON cache for IPO data."""

    def __init__(self, cache_dir: Path):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._list_file = self.cache_dir / "_index.json"
        self._data_file = self.cache_dir / "ipo_data.json"

    def get_all(self) -> List[dict]:
        """Get all cached IPO data dicts that haven't fully expired."""
        if not self._data_file.exists():
            return []

        try:
            with open(self._data_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"Cache read error: {e}")
            return []

        now = time.time()
        valid = []
        for entry in cached:
            timestamp = entry.get("_cached_at", 0)
            ttl = entry.get("_ttl", STATIC_TTL)
            if now - timestamp < ttl:
                valid.append(entry)

        return valid

    def get(self, stock_code: str) -> Optional[dict]:
        """Get cached data for a specific stock code."""
        all_data = self.get_all()
        for entry in all_data:
            if entry.get("stock_code") == stock_code:
                return entry
        return None

    def set_all(self, ipos: List[IpoData], ttl: int = None):
        """Cache a list of IPOs."""
        entries = []
        now = time.time()

        for ipo in ipos:
            d = ipo.to_dict()
            d["_cached_at"] = now
            d["_ttl"] = ttl or STATIC_TTL
            entries.append(d)

        try:
            with open(self._data_file, "w", encoding="utf-8") as f:
                json.dump(entries, f, ensure_ascii=False, indent=2, default=str)
        except OSError as e:
            logger.error(f"Cache write error: {e}")

    def update_dynamic(self, stock_code: str, updates: dict):
        """Update dynamic fields for a single IPO with short TTL."""
        all_data = self.get_all()
        now = time.time()

        for entry in all_data:
            if entry.get("stock_code") == stock_code:
                entry.update(updates)
                entry["_cached_at"] = now
                entry["_ttl"] = DYNAMIC_TTL
                break

        try:
            with open(self._data_file, "w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2, default=str)
        except OSError as e:
            logger.error(f"Cache write error: {e}")

    def clear(self):
        """Clear all cached data."""
        for f in [self._list_file, self._data_file]:
            if f.exists():
                f.unlink(missing_ok=True)
