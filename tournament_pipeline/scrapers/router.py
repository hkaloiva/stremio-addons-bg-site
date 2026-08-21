"""Routes a result-page URL to the right scraper: a source-specific parser
by domain when one exists, otherwise the generic table fallback.
"""

from __future__ import annotations

from urllib.parse import urlparse

from .base import ResultRow, ResultsScraper
from .generic import GenericTableScraper
from .wikipedia import WikipediaScraper
from .worldskate import WorldskateScraper
from .xgames import XGamesScraper

_DOMAIN_SCRAPERS: dict[str, type[ResultsScraper]] = {
    "worldskate.org": WorldskateScraper,
    "wikipedia.org": WikipediaScraper,
    "xgames.com": XGamesScraper,
}


def scraper_for_url(url: str) -> ResultsScraper:
    domain = urlparse(url).netloc.lower()
    for suffix, scraper_cls in _DOMAIN_SCRAPERS.items():
        if domain == suffix or domain.endswith(f".{suffix}"):
            return scraper_cls()
    return GenericTableScraper()


def scrape_url(url: str) -> list[ResultRow]:
    """Fetch + parse one result page, routing to the right scraper by domain."""
    return scraper_for_url(url).scrape(url)
