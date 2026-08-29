"""Wikipedia event-results-table scraper.

Wikipedia result tables are the least structurally consistent source in
the spec — column layout and which of the page's several ``wikitable``s
holds the actual results varies per page and needs per-page judgment.
This scraper lets the caller pick the table index and column layout
rather than guessing; it does not try to auto-detect "the" results table.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from .base import ResultRow, ResultsScraper, parse_html_table


class WikipediaScraper(ResultsScraper):
    source_name = "wikipedia"

    def __init__(
        self,
        *,
        table_index: int = 0,
        rank_col: int = 0,
        name_col: int = 1,
        points_col: int | None = 2,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.table_index = table_index
        self.rank_col = rank_col
        self.name_col = name_col
        self.points_col = points_col

    def parse(self, html: str, source_url: str) -> list[ResultRow]:
        soup = BeautifulSoup(html, "lxml")
        tables = soup.select("table.wikitable")
        if self.table_index >= len(tables):
            return []
        return parse_html_table(
            tables[self.table_index],
            rank_col=self.rank_col,
            name_col=self.name_col,
            points_col=self.points_col,
            source_url=source_url,
            source_name=self.source_name,
        )
