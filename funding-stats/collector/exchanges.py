"""Public REST clients for historical funding rates."""

import logging
import time
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

EXCHANGE_NAMES = {"binance": "Binance", "bybit": "Bybit", "okx": "OKX"}


class ExchangeClient:
    def __init__(self):
        self._session = requests.Session()
        self._session.headers["Accept"] = "application/json"

    def _get(self, url: str, params: dict = None, timeout: int = 15) -> Optional[dict]:
        for attempt in range(3):
            try:
                resp = self._session.get(url, params=params, timeout=timeout)
                resp.raise_for_status()
                return resp.json()
            except requests.RequestException as e:
                if attempt == 2:
                    logger.warning("Request failed %s: %s", url, e)
                    return None
                time.sleep(2 ** attempt)
        return None


class BinanceAPI(ExchangeClient):
    FUTURES = "https://fapi.binance.com"

    def funding_rate_history(
        self, symbol: str, start_ms: int, end_ms: int
    ) -> List[Dict]:
        data = self._get(
            f"{self.FUTURES}/fapi/v1/fundingRate",
            params={
                "symbol": symbol,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": 1000,
            },
        )
        if not data:
            return []
        return [
            {
                "exchange": "binance",
                "symbol": symbol,
                "funding_rate": float(d["fundingRate"]),
                "funding_time": d["fundingTime"],
            }
            for d in data
        ]


class BybitAPI(ExchangeClient):
    BASE = "https://api.bybit.com"

    def funding_rate_history(
        self, symbol: str, start_ms: int, end_ms: int
    ) -> List[Dict]:
        data = self._get(
            f"{self.BASE}/v5/market/funding/history",
            params={
                "category": "linear",
                "symbol": symbol,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": 200,
            },
        )
        if not data or data.get("retCode") != 0:
            return []
        return [
            {
                "exchange": "bybit",
                "symbol": symbol,
                "funding_rate": float(d["fundingRate"]),
                "funding_time": int(d["fundingRateTimestamp"]),
            }
            for d in data.get("result", {}).get("list", [])
        ]


class OkxAPI(ExchangeClient):
    BASE = "https://www.okx.com"

    @staticmethod
    def _to_swap_id(symbol: str) -> str:
        s = symbol.upper()
        if s.endswith("USDT"):
            return f"{s[:-4]}-USDT-SWAP"
        return s

    def funding_rate_history(
        self, symbol: str, begin_ms: int, end_ms: int
    ) -> List[Dict]:
        inst_id = self._to_swap_id(symbol)
        data = self._get(
            f"{self.BASE}/api/v5/public/funding-rate-history",
            params={
                "instId": inst_id,
                "begin": str(begin_ms),
                "end": str(end_ms),
                "limit": "100",
            },
        )
        if not data or data.get("code") != "0":
            return []
        return [
            {
                "exchange": "okx",
                "symbol": symbol,
                "funding_rate": float(d["fundingRate"]),
                "funding_time": int(d["fundingTime"]),
            }
            for d in data.get("data", [])
        ]
