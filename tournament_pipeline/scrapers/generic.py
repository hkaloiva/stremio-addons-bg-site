"""Generic best-effort HTML table scraper.

Used as a fallback when no source-specific parser exists for a given
results page. Heuristically picks the table on the page that most looks
like a results table (a rank-like first column, a handful of data rows)
rather than assuming the first or only table on the page is the right one.
"""

from __future__ import annotations

import re

from bs4 import Tag

from .base import ResultRow, ResultsScraper, all_tables, parse_html_table

_RANK_RE = re.compile(r"^\d{1,3}(st|nd|rd|th)?\.?$", re.IGNORECASE)


def _score_table(table: Tag) -> int:
    trs = table.find_all("tr")
    if len(trs) < 2:
        return 0

    data_rows = 0
    rank_like = 0
    for tr in trs[1:]:
        cells = tr.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        data_rows += 1
        if _RANK_RE.match(cells[0].get_text(strip=True)):
            rank_like += 1

    if data_rows == 0:
        return 0
    return data_rows + rank_like * 2


def pick_best_table(html: str) -> Tag | None:
    """Return the highest-scoring <table> on the page, or None if nothing
    looks like a results table at all."""
    scored = [(t, _score_table(t)) for t in all_tables(html)]
    scored = [(t, s) for t, s in scored if s > 0]
    if not scored:
        return None
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[0][0]


class GenericTableScraper(ResultsScraper):
    """Fallback parser used when no source-specific scraper matches a URL."""

    source_name = "generic"

    def __init__(self, *, rank_col: int = 0, name_col: int = 1, points_col: int | None = 2, **kwargs):
        super().__init__(**kwargs)
        self.rank_col = rank_col
        self.name_col = name_col
        self.points_col = points_col

    def parse(self, html: str, source_url: str) -> list[ResultRow]:
        table = pick_best_table(html)
        if table is None:
            return []
        return parse_html_table(
            table,
            rank_col=self.rank_col,
            name_col=self.name_col,
            points_col=self.points_col,
            source_url=source_url,
            source_name=self.source_name,
        )
