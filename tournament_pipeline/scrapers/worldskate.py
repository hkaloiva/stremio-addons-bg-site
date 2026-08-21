"""Worldskate (skateboarding & roller sports) results scraper.

Page structure not yet sampled against real Worldskate result pages (Open
Item #4). Defaults to parsing the first results table on the page as
``rank, name, points`` — pass ``rank_col``/``name_col``/``points_col`` to
override once real pages show a different layout.
"""

from __future__ import annotations

from .base import ResultRow, ResultsScraper, first_table, parse_html_table


class WorldskateScraper(ResultsScraper):
    source_name = "worldskate"

    def __init__(self, *, rank_col: int = 0, name_col: int = 1, points_col: int | None = 2, **kwargs):
        super().__init__(**kwargs)
        self.rank_col = rank_col
        self.name_col = name_col
        self.points_col = points_col

    def parse(self, html: str, source_url: str) -> list[ResultRow]:
        table = first_table(html)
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
