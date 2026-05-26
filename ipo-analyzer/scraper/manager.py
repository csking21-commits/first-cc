"""Scraper orchestrator with fallback chain: aastocks -> cache -> sample data."""

import json
import logging
from pathlib import Path
from datetime import date, datetime
from typing import List, Optional

from .base import IpoData
from .aastocks import AAStocksScraper
from .cache import IpoCache, STATIC_TTL, DYNAMIC_TTL

logger = logging.getLogger(__name__)


class ScraperManager:
    """Orchestrate scraping with fallback chain."""

    def __init__(self, cache_dir: Path, manual_dir: Path):
        self.cache = IpoCache(cache_dir)
        self.manual_dir = Path(manual_dir)
        self.manual_dir.mkdir(parents=True, exist_ok=True)
        self.aastocks = AAStocksScraper()

    def get_active_ipos(self) -> List[dict]:
        """Get current active IPOs. Falls back through: scraped -> cache -> manual -> sample."""
        # 1. Try live scrape
        try:
            ipos = self.aastocks.fetch_active_ipos()
            if ipos:
                logger.info(f"Scraped {len(ipos)} IPOs from aastocks")
                self.cache.set_all(ipos)
                return self._enrich_with_manual([ipo.to_dict() for ipo in ipos])
        except Exception as e:
            logger.warning(f"Live scrape failed: {e}")

        # 2. Try cache
        cached = self.cache.get_all()
        if cached:
            logger.info(f"Using {len(cached)} IPOs from cache")
            return self._enrich_with_manual(cached)

        # 3. Try manual entries
        manual = self._load_manual()
        if manual:
            logger.info(f"Using {len(manual)} IPOs from manual entries")
            return manual

        # 4. Return sample data for demo
        logger.info("No data sources available, returning sample data")
        return self._get_sample_data()

    def refresh_subscription_status(self, stock_code: str) -> Optional[dict]:
        """Refresh dynamic subscription fields for a single IPO."""
        try:
            ipos = self.aastocks.fetch_active_ipos()
            for ipo in ipos:
                if ipo.stock_code == stock_code:
                    self.cache.update_dynamic(stock_code, {
                        "subscription_multiple": ipo.subscription_multiple,
                        "margin_subscription_hkd": ipo.margin_subscription_hkd,
                    })
                    return ipo.to_dict()
        except Exception as e:
            logger.error(f"Refresh failed for {stock_code}: {e}")

        # Fallback to cache
        return self.cache.get(stock_code)

    def save_manual(self, ipo_data: dict) -> dict:
        """Save a manually entered IPO."""
        ipo_data["data_source"] = "manual"
        ipo_data["last_updated"] = datetime.now().isoformat()

        manual_ipos = self._load_manual_raw()
        # Replace if same code exists
        existing_idx = None
        for i, existing in enumerate(manual_ipos):
            if existing.get("stock_code") == ipo_data.get("stock_code"):
                existing_idx = i
                break

        if existing_idx is not None:
            manual_ipos[existing_idx] = ipo_data
        else:
            manual_ipos.append(ipo_data)

        self._save_manual_raw(manual_ipos)
        # Also update cache
        self.cache.set_all(
            [self._dict_to_ipodata(ipo_data)],
            ttl=STATIC_TTL,
        )
        return ipo_data

    def _enrich_with_manual(self, ipos: List[dict]) -> List[dict]:
        """Merge automatic data with manual overrides."""
        manual = {m.get("stock_code"): m for m in self._load_manual()}
        for ipo in ipos:
            code = ipo.get("stock_code", "")
            if code in manual:
                # Manual entry takes priority for specified fields
                manual_entry = manual[code]
                for key in manual_entry:
                    if manual_entry[key] is not None and manual_entry[key] != "":
                        ipo[key] = manual_entry[key]
        return ipos

    def _load_manual(self) -> List[dict]:
        return self._load_manual_raw()

    def _load_manual_raw(self) -> List[dict]:
        manual_file = self.manual_dir / "entries.json"
        if not manual_file.exists():
            return []
        try:
            with open(manual_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []

    def _save_manual_raw(self, data: List[dict]):
        manual_file = self.manual_dir / "entries.json"
        with open(manual_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    def _dict_to_ipodata(self, d: dict) -> IpoData:
        """Convert dict to IpoData for cache storage."""
        ipo = IpoData()
        for key, val in d.items():
            if hasattr(ipo, key):
                setattr(ipo, key, val)
        return ipo

    def _get_sample_data(self) -> List[dict]:
        """Provide sample IPO data for demonstration/testing."""
        today = date.today()
        return [
            {
                "stock_code": "09999",
                "stock_name_cn": "示例科技集团",
                "stock_name_en": "Demo Tech Group",
                "offer_price_low": 12.50,
                "offer_price_high": 14.80,
                "lot_size": 200,
                "total_shares_offered": 100_000_000,
                "market_cap_low": 25_000_000_000,
                "market_cap_high": 29_600_000_000,
                "subscription_start": today.isoformat(),
                "subscription_end": today.replace(day=today.day + 3).isoformat() if today.day < 26 else today.isoformat(),
                "listing_date": today.replace(day=today.day + 10).isoformat() if today.day < 21 else today.isoformat(),
                "margin_subscription_hkd": 12_000_000_000,
                "subscription_multiple": 18.5,
                "underwriters": ["中金公司", "高盛", "海通国际"],
                "cornerstones": [
                    {"name": "红杉", "pct": 15},
                    {"name": "淡马锡", "pct": 8},
                ],
                "revenue_history": [5_200_000_000, 7_800_000_000, 10_500_000_000],
                "net_profit_history": [-500_000_000, 200_000_000, 1_100_000_000],
                "revenue_cagr": 42.0,
                "pe_ratio_low": 22.7,
                "pe_ratio_high": 26.9,
                "industry_sector": "人工智能",
                "use_of_proceeds": "约45%用于研发投入及技术升级，约25%用于市场拓展及品牌建设，约15%用于潜在收购，约10%用于补充营运资金，约5%用于偿还银行贷款",
                "data_source": "sample",
                "last_updated": datetime.now().isoformat(),
            },
            {
                "stock_code": "08888",
                "stock_name_cn": "测试消费品牌",
                "stock_name_en": "Test Consumer Brand",
                "offer_price_low": 8.00,
                "offer_price_high": 9.50,
                "lot_size": 500,
                "total_shares_offered": 50_000_000,
                "market_cap_low": 8_000_000_000,
                "market_cap_high": 9_500_000_000,
                "subscription_start": today.isoformat(),
                "subscription_end": today.replace(day=today.day + 4).isoformat() if today.day < 25 else today.isoformat(),
                "listing_date": today.replace(day=today.day + 12).isoformat() if today.day < 19 else today.isoformat(),
                "margin_subscription_hkd": 500_000_000,
                "subscription_multiple": 2.3,
                "underwriters": ["摩根士丹利", "招银国际"],
                "cornerstones": [],
                "revenue_history": [1_800_000_000, 2_100_000_000, 2_400_000_000],
                "net_profit_history": [300_000_000, 350_000_000, 420_000_000],
                "revenue_cagr": 15.5,
                "pe_ratio_low": 19.0,
                "pe_ratio_high": 22.6,
                "industry_sector": "消费品牌",
                "use_of_proceeds": "约60%用于开设新门店及渠道扩张，约25%用于品牌营销推广，约15%用于一般公司用途",
                "data_source": "sample",
                "last_updated": datetime.now().isoformat(),
            },
        ]
