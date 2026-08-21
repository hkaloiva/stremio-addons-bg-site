from bs4 import BeautifulSoup

from tournament_pipeline.scrapers.base import parse_html_table
from tournament_pipeline.scrapers.generic import pick_best_table
from tournament_pipeline.scrapers.router import scraper_for_url
from tournament_pipeline.scrapers.wikipedia import WikipediaScraper
from tournament_pipeline.scrapers.worldskate import WorldskateScraper
from tournament_pipeline.scrapers.xgames import XGamesScraper
from tournament_pipeline.scrapers.generic import GenericTableScraper

RESULTS_TABLE_HTML = """
<html><body>
<table id="nav"><tr><td>Home</td><td>About</td></tr></table>
<table id="results">
  <tr><th>Rank</th><th>Name</th><th>Points</th></tr>
  <tr><td>1</td><td>Alice</td><td>100</td></tr>
  <tr><td>2</td><td>Bob</td><td>90</td></tr>
  <tr><td>3</td><td>Carol</td><td>80</td></tr>
</table>
</body></html>
"""


def test_parse_html_table_skips_short_rows_and_tags_source():
    soup = BeautifulSoup(RESULTS_TABLE_HTML, "lxml")
    table = soup.find("table", id="results")
    rows = parse_html_table(table, source_url="https://example.com", source_name="worldskate")

    assert len(rows) == 3
    assert rows[0].rank == "1"
    assert rows[0].name == "Alice"
    assert rows[0].points_or_time == "100"
    assert rows[0].source_name == "worldskate"


def test_pick_best_table_prefers_rank_like_results_table_over_nav_table():
    best = pick_best_table(RESULTS_TABLE_HTML)
    assert best is not None
    assert best.get("id") == "results"


def test_pick_best_table_returns_none_when_nothing_looks_like_results():
    html = "<table><tr><td>foo</td></tr></table>"
    assert pick_best_table(html) is None


def test_scraper_for_url_routes_by_domain():
    assert isinstance(scraper_for_url("https://www.worldskate.org/results/event-1"), WorldskateScraper)
    assert isinstance(scraper_for_url("https://en.wikipedia.org/wiki/Some_Event"), WikipediaScraper)
    assert isinstance(scraper_for_url("https://xgames.com/results/2025"), XGamesScraper)
    assert isinstance(scraper_for_url("https://unknown-federation-site.example/results"), GenericTableScraper)


def test_generic_table_scraper_parse_uses_best_table():
    scraper = GenericTableScraper()
    rows = scraper.parse(RESULTS_TABLE_HTML, "https://example.com")
    assert [r.name for r in rows] == ["Alice", "Bob", "Carol"]
    assert all(r.source_name == "generic" for r in rows)
