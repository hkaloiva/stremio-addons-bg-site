"""Web search integration + lightweight sport inference.

No-API-key default: scrapes DuckDuckGo's HTML endpoint
(``https://html.duckduckgo.com/html/``) for candidate result pages. This
is best-effort and can be rate-limited/blocked by DuckDuckGo — swap in a
paid provider (Bing/Google Custom Search/SerpAPI) by writing another
``SearchClient`` subclass if that becomes a problem.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

import requests
from bs4 import BeautifulSoup

from .config import SearchSettings, get_settings

logger = logging.getLogger(__name__)

# Keyword -> sport, checked in order. Extend as new sports/tournaments show up.
SPORT_KEYWORDS: dict[str, list[str]] = {
    "skateboarding": ["skateboard", "skateboarding", "skate park", "street skating"],
    "bmx": ["bmx"],
    "roller sports": ["roller sports", "inline skating", "quad skating", "roller derby"],
    "surfing": ["surfing", "surf"],
    "snowboarding": ["snowboard", "snowboarding"],
    "climbing": ["sport climbing", "bouldering", "climbing world cup"],
    "breaking": ["breaking", "breakdancing", "b-boy", "b-girl"],
}


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


@dataclass
class SportInference:
    sport: str | None
    confidence: str  # "name" | "search" | "none"


class SearchClient:
    def search(self, query: str, max_results: int | None = None) -> list[SearchResult]:
        raise NotImplementedError


class DuckDuckGoSearchClient(SearchClient):
    """Scrapes the DuckDuckGo HTML results page — no API key required."""

    ENDPOINT = "https://html.duckduckgo.com/html/"

    def __init__(self, settings: SearchSettings | None = None):
        self.settings = settings or get_settings().search
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "tournament-pipeline/0.1"})

    def search(self, query: str, max_results: int | None = None) -> list[SearchResult]:
        max_results = max_results or self.settings.max_results
        try:
            resp = self.session.post(
                self.ENDPOINT, data={"q": query}, timeout=self.settings.request_timeout
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            logger.warning("search request failed for %r: %s", query, exc)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        results: list[SearchResult] = []
        for result in soup.select("div.result"):
            link = result.select_one("a.result__a")
            if not link or not link.get("href"):
                continue
            snippet_el = result.select_one(".result__snippet")
            results.append(
                SearchResult(
                    title=link.get_text(strip=True),
                    url=_unwrap_ddg_redirect(link["href"]),
                    snippet=snippet_el.get_text(strip=True) if snippet_el else "",
                )
            )
            if len(results) >= max_results:
                break
        return results


def _unwrap_ddg_redirect(href: str) -> str:
    """DuckDuckGo's HTML results wrap targets as /l/?uddg=<url>&...; unwrap it."""
    if href.startswith("//"):
        href = f"https:{href}"
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and "uddg" in parsed.query:
        qs = parse_qs(parsed.query)
        if qs.get("uddg"):
            return qs["uddg"][0]
    return href


def find_result_pages(
    tournament_name: str,
    client: SearchClient | None = None,
    settings: SearchSettings | None = None,
) -> list[SearchResult]:
    """Search for candidate results pages for a tournament."""
    client = client or DuckDuckGoSearchClient(settings)
    return client.search(f"{tournament_name} results")


def infer_sport_from_name(tournament_name: str) -> str | None:
    lowered = tournament_name.lower()
    for sport, keywords in SPORT_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return sport
    return None


def infer_sport(tournament_name: str, search_results: list[SearchResult] | None = None) -> SportInference:
    """Infer sport/discipline from the tournament name, falling back to
    scanning search result titles/snippets. Returns confidence="none" if
    neither source confidently identifies it — callers should prompt the
    user in that case rather than guessing.
    """
    sport = infer_sport_from_name(tournament_name)
    if sport:
        return SportInference(sport=sport, confidence="name")

    if search_results:
        combined = " ".join(f"{r.title} {r.snippet}" for r in search_results).lower()
        for sport, keywords in SPORT_KEYWORDS.items():
            if any(kw in combined for kw in keywords):
                return SportInference(sport=sport, confidence="search")

    return SportInference(sport=None, confidence="none")
