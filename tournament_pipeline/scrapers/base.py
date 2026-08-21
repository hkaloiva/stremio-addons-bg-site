"""Shared base for per-source results scrapers.

Each source (Worldskate, Wikipedia, X Games, ...) is structurally
inconsistent, so scrapers are built defensively: a row that can't be
parsed is logged and skipped rather than silently dropped or allowed to
crash the whole scrape. Every scraper normalizes to the common
``ResultRow`` shape regardless of source.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)


@dataclass
class ResultRow:
    rank: str | None
    name: str
    points_or_time: str | None
    source_url: str
    source_name: str = "unknown"


class ResultsScraper(ABC):
    """One instance per event/page being scraped."""

    source_name: str = "unknown"

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "tournament-pipeline/0.1"})

    def fetch(self, url: str) -> str:
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        return resp.text

    @abstractmethod
    def parse(self, html: str, source_url: str) -> list[ResultRow]:
        """Parse a fetched page into normalized result rows."""
        raise NotImplementedError

    def scrape(self, url: str) -> list[ResultRow]:
        html = self.fetch(url)
        rows = self.parse(html, url)
        logger.info("%s: parsed %d result row(s) from %s", self.source_name, len(rows), url)
        return rows


def parse_html_table(
    table: Tag,
    *,
    rank_col: int = 0,
    name_col: int = 1,
    points_col: int | None = 2,
    source_url: str = "",
    source_name: str = "unknown",
    skip_header_rows: int = 1,
) -> list[ResultRow]:
    """Best-effort generic <table> parser shared by multiple scrapers.

    Column indices vary per source/page, so callers pass the layout they've
    identified for that page. Rows that don't have enough cells are logged
    and skipped rather than raising.
    """
    rows: list[ResultRow] = []
    trs = table.find_all("tr")[skip_header_rows:]
    for i, tr in enumerate(trs):
        cells = tr.find_all(["td", "th"])
        needed = max(rank_col, name_col, points_col or 0) + 1
        if len(cells) < needed:
            logger.warning(
                "%s: skipping row %d — expected >= %d cells, got %d", source_url, i, needed, len(cells)
            )
            continue

        name = cells[name_col].get_text(strip=True)
        if not name:
            logger.warning("%s: skipping row %d — empty name cell", source_url, i)
            continue

        rows.append(
            ResultRow(
                rank=cells[rank_col].get_text(strip=True) or None,
                name=name,
                points_or_time=cells[points_col].get_text(strip=True) if points_col is not None else None,
                source_url=source_url,
                source_name=source_name,
            )
        )
    return rows


def first_table(html: str) -> Tag | None:
    soup = BeautifulSoup(html, "lxml")
    return soup.find("table")


def all_tables(html: str) -> list[Tag]:
    soup = BeautifulSoup(html, "lxml")
    return soup.find_all("table")
