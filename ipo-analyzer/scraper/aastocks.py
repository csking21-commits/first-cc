"""AAStocks IPO data scraper.

Attempts to scrape HK IPO information from aastocks.com.
This is a best-effort scraper — website structure may change.
"""

import re
import logging
from datetime import datetime, date as dt_date
from typing import List, Optional
from .base import BaseScraper, IpoData

logger = logging.getLogger(__name__)


class AAStocksScraper(BaseScraper):
    """Scraper for aastocks.com HK IPO section."""

    BASE_URL = "https://www.aastocks.com"

    def fetch_active_ipos(self) -> List[IpoData]:
        """Scrape IPO list from aastocks."""
        ipos = []

        # Try the IPO center page
        url = f"{self.BASE_URL}/tc/stocks/market/ipo/ipo-calendar"
        resp = self._get(url)
        if not resp:
            logger.warning("Failed to fetch aastocks IPO page")
            return ipos

        soup = self._parse_html(resp.text)

        # Look for IPO table rows
        ipo_rows = soup.select("table.ipoCalendarTbl tr, div.ipo-list table tr")
        if not ipo_rows:
            # Try alternative selectors
            ipo_rows = soup.select("tr[class*=ipo], tr[class*=Ipo], .ipo-row")

        for row in ipo_rows:
            try:
                ipo = self._parse_ipo_row(row)
                if ipo and ipo.stock_code:
                    ipos.append(ipo)
            except Exception as e:
                logger.debug(f"Failed to parse IPO row: {e}")
                continue

        # If nothing found, try the IPO listing page
        if not ipos:
            ipos = self._scrape_listing_page()

        return ipos

    def _parse_ipo_row(self, row) -> Optional[IpoData]:
        """Parse a single IPO table row."""
        cells = row.find_all("td")
        if not cells or len(cells) < 4:
            return None

        ipo = IpoData(data_source="aastocks")

        for i, cell in enumerate(cells):
            text = cell.get_text(strip=True)

            # Stock code (usually first column)
            if i == 0 and re.match(r"\d{4,5}", text):
                ipo.stock_code = text
            # Stock name (usually second column)
            elif i == 1 and not re.match(r"\d", text) and len(text) > 1:
                ipo.stock_name_cn = text

        return ipo

    def _scrape_listing_page(self) -> List[IpoData]:
        """Fallback: scrape upcoming IPO list page."""
        ipos = []

        url = f"{self.BASE_URL}/tc/stocks/market/ipo/listing/upcoming"
        resp = self._get(url)
        if not resp:
            return ipos

        soup = self._parse_html(resp.text)
        rows = soup.select("table tr, .ipo-list-item, div[class*=ipo]")

        for row in rows:
            cells = row.find_all("td")
            if not cells or len(cells) < 3:
                continue

            ipo = IpoData(data_source="aastocks_listing")
            texts = [c.get_text(strip=True) for c in cells]

            for t in texts:
                code_match = re.match(r"^(\d{4,5})$", t)
                if code_match:
                    ipo.stock_code = code_match.group(1)

                # Look for dates
                date_match = re.match(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})", t)
                if date_match:
                    y, m, d = int(date_match.group(1)), int(date_match.group(2)), int(date_match.group(3))
                    parsed_date = dt_date(y, m, d)
                    # First date is usually listing date
                    if not ipo.listing_date:
                        ipo.listing_date = parsed_date

            if ipo.stock_code:
                ipo.stock_name_cn = texts[1] if len(texts) > 1 else ""
                ipos.append(ipo)

        return ipos
