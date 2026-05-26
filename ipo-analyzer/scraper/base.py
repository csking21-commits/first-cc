"""Abstract base scraper with retry logic and HTML parsing utilities."""

import time
import random
import logging
from abc import ABC, abstractmethod
from typing import List, Optional
from dataclasses import dataclass, field
from datetime import date, datetime

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# Rotating user agents to reduce blocking risk
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
]


@dataclass
class IpoData:
    """Complete IPO data model."""
    # Identity
    stock_code: str = ""
    stock_name_cn: str = ""
    stock_name_en: str = ""

    # Offer details
    offer_price_low: Optional[float] = None
    offer_price_high: Optional[float] = None
    lot_size: Optional[int] = None
    total_shares_offered: Optional[int] = None
    market_cap_low: Optional[float] = None
    market_cap_high: Optional[float] = None

    # Timeline
    subscription_start: Optional[date] = None
    subscription_end: Optional[date] = None
    listing_date: Optional[date] = None

    # Subscription (dynamic)
    margin_subscription_hkd: Optional[float] = None
    subscription_multiple: Optional[float] = None

    # Parties
    underwriters: List[str] = field(default_factory=list)
    cornerstones: List[dict] = field(default_factory=list)

    # Financials
    revenue_history: List[float] = field(default_factory=list)
    net_profit_history: List[float] = field(default_factory=list)
    revenue_cagr: Optional[float] = None
    pe_ratio_low: Optional[float] = None
    pe_ratio_high: Optional[float] = None
    industry_sector: str = ""
    use_of_proceeds: str = ""

    # Meta
    last_updated: Optional[datetime] = None
    data_source: str = ""

    def to_dict(self) -> dict:
        """Convert to dict for JSON serialization and scorer input."""
        return {
            "stock_code": self.stock_code,
            "stock_name_cn": self.stock_name_cn,
            "stock_name_en": self.stock_name_en,
            "offer_price_low": self.offer_price_low,
            "offer_price_high": self.offer_price_high,
            "lot_size": self.lot_size,
            "total_shares_offered": self.total_shares_offered,
            "market_cap_low": self.market_cap_low,
            "market_cap_high": self.market_cap_high,
            "subscription_start": self.subscription_start.isoformat() if self.subscription_start else None,
            "subscription_end": self.subscription_end.isoformat() if self.subscription_end else None,
            "listing_date": self.listing_date.isoformat() if self.listing_date else None,
            "margin_subscription_hkd": self.margin_subscription_hkd,
            "subscription_multiple": self.subscription_multiple,
            "underwriters": self.underwriters,
            "cornerstones": self.cornerstones,
            "revenue_history": self.revenue_history,
            "net_profit_history": self.net_profit_history,
            "revenue_cagr": self.revenue_cagr,
            "pe_ratio_low": self.pe_ratio_low,
            "pe_ratio_high": self.pe_ratio_high,
            "industry_sector": self.industry_sector,
            "use_of_proceeds": self.use_of_proceeds,
        }


class BaseScraper(ABC):
    """Abstract base class for IPO data scrapers."""

    def __init__(self, retry_count: int = 3, timeout: int = 15):
        self.session = requests.Session()
        self.retry_count = retry_count
        self.timeout = timeout
        self._init_session()

    def _init_session(self):
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-HK,zh-CN;q=0.9,zh;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
        })

    @abstractmethod
    def fetch_active_ipos(self) -> List[IpoData]:
        """Scrape current IPO list. Must be implemented per source."""
        ...

    def _get(self, url: str, **kwargs) -> Optional[requests.Response]:
        """GET with exponential backoff retry and random UA."""
        for attempt in range(self.retry_count):
            try:
                headers = kwargs.pop("headers", {})
                headers["User-Agent"] = random.choice(USER_AGENTS)
                resp = self.session.get(
                    url, timeout=self.timeout, headers=headers, **kwargs
                )
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                logger.warning(f"Request failed (attempt {attempt + 1}/{self.retry_count}): {e}")
                if attempt < self.retry_count - 1:
                    sleep_time = 2 ** attempt + random.uniform(0, 1)
                    time.sleep(sleep_time)
        return None

    def _parse_html(self, html: str) -> BeautifulSoup:
        """Parse HTML string with lxml parser."""
        return BeautifulSoup(html, "lxml")
