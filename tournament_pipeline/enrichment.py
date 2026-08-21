"""Athlete enrichment lookups (DOB / gender / nationality).

Primary source: whoranked.com, falling back to Wikipedia infobox scraping
when whoranked has no match. Never blocks the pipeline — a lookup that
finds nothing (or only partial data) returns a partially-filled
``EnrichmentResult`` with ``found=False`` / missing fields left as
``None``, rather than raising or guessing. Missing data (e.g. no DOB) is
fine and expected; nothing here fabricates a value.

NOTE: whoranked.com's actual search/profile page structure hasn't been
sampled yet. The selectors below are a best-effort starting point based
on common athlete-profile page conventions — adjust ``_parse_profile``
once real pages are available.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

from .config import EnrichmentSettings, get_settings

logger = logging.getLogger(__name__)


@dataclass
class EnrichmentResult:
    name: str
    found: bool
    dob: str | None = None
    gender: str | None = None
    nationality: str | None = None
    profile_url: str | None = None
    notes: str | None = None


class WhoRankedClient:
    def __init__(self, settings: EnrichmentSettings | None = None):
        self.settings = settings or get_settings().enrichment
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "tournament-pipeline/0.1"})

    def lookup(self, name: str, sport: str | None = None, nationality_hint: str | None = None) -> EnrichmentResult:
        try:
            profile_url = self._find_profile_url(name, sport=sport)
        except requests.RequestException as exc:
            logger.warning("whoranked search failed for %r: %s", name, exc)
            return EnrichmentResult(name=name, found=False, notes=f"search request failed: {exc}")

        if not profile_url:
            return EnrichmentResult(name=name, found=False, notes="no matching profile found")

        try:
            return self._parse_profile(name, profile_url)
        except requests.RequestException as exc:
            logger.warning("whoranked profile fetch failed for %r: %s", name, exc)
            return EnrichmentResult(name=name, found=False, profile_url=profile_url, notes=f"profile request failed: {exc}")

    def _find_profile_url(self, name: str, sport: str | None = None) -> str | None:
        search_url = f"{self.settings.whoranked_base_url}/search?q={quote(name)}"
        resp = self.session.get(search_url, timeout=self.settings.request_timeout)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "lxml")
        result_link = soup.select_one("a.search-result, a[href*='/athlete/'], a[href*='/profile/']")
        if not result_link or not result_link.get("href"):
            return None

        href = result_link["href"]
        if href.startswith("http"):
            return href
        return f"{self.settings.whoranked_base_url.rstrip('/')}/{href.lstrip('/')}"

    def _parse_profile(self, name: str, profile_url: str) -> EnrichmentResult:
        resp = self.session.get(profile_url, timeout=self.settings.request_timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        def field(label: str) -> str | None:
            node = soup.find(string=lambda s: bool(s) and label.lower() in s.lower())
            if not node:
                return None
            container = node.find_parent()
            sibling = container.find_next_sibling() if container else None
            text = sibling.get_text(strip=True) if sibling else None
            return text or None

        dob = field("date of birth") or field("born")
        gender = field("gender") or field("sex")
        nationality = field("nationality") or field("country")

        found = any([dob, gender, nationality])
        return EnrichmentResult(
            name=name,
            found=found,
            dob=dob,
            gender=gender,
            nationality=nationality,
            profile_url=profile_url,
            notes=None if found else "profile page had no recognizable DOB/gender/nationality fields",
        )


class WikipediaEnrichmentClient:
    """Fallback enrichment source: Wikipedia's infobox for the athlete's page."""

    API_URL = "https://en.wikipedia.org/w/api.php"

    def __init__(self, settings: EnrichmentSettings | None = None):
        self.settings = settings or get_settings().enrichment
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "tournament-pipeline/0.1"})

    def lookup(self, name: str, sport: str | None = None) -> EnrichmentResult:
        try:
            page_url = self._find_page_url(name, sport=sport)
        except requests.RequestException as exc:
            logger.warning("wikipedia search failed for %r: %s", name, exc)
            return EnrichmentResult(name=name, found=False, notes=f"wikipedia search failed: {exc}")

        if not page_url:
            return EnrichmentResult(name=name, found=False, notes="no matching Wikipedia page found")

        try:
            return self._parse_infobox(name, page_url)
        except requests.RequestException as exc:
            logger.warning("wikipedia page fetch failed for %r: %s", name, exc)
            return EnrichmentResult(
                name=name, found=False, profile_url=page_url, notes=f"wikipedia page request failed: {exc}"
            )

    def _find_page_url(self, name: str, sport: str | None = None) -> str | None:
        query = f"{name} {sport}" if sport else name
        params = {"action": "opensearch", "search": query, "limit": 1, "namespace": 0, "format": "json"}
        resp = self.session.get(self.API_URL, params=params, timeout=self.settings.request_timeout)
        resp.raise_for_status()
        data = resp.json()
        urls = data[3] if len(data) > 3 else []
        return urls[0] if urls else None

    def _parse_infobox(self, name: str, page_url: str) -> EnrichmentResult:
        resp = self.session.get(page_url, timeout=self.settings.request_timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        infobox = soup.select_one("table.infobox")
        if not infobox:
            return EnrichmentResult(
                name=name, found=False, profile_url=page_url, notes="no infobox found on Wikipedia page"
            )

        def field(*labels: str) -> str | None:
            for th in infobox.select("th"):
                label = th.get_text(strip=True).lower()
                if any(l in label for l in labels):
                    td = th.find_next_sibling("td")
                    if td:
                        return td.get_text(" ", strip=True) or None
            return None

        dob = field("born", "date of birth")
        nationality = field("nationality", "country", "represents")
        # Wikipedia infoboxes rarely label gender explicitly enough to trust
        # without guessing (e.g. from pronouns/categories) — leave blank.
        gender = None

        found = any([dob, nationality])
        return EnrichmentResult(
            name=name,
            found=found,
            dob=dob,
            gender=gender,
            nationality=nationality,
            profile_url=page_url,
            notes=None if found else "infobox had no recognizable DOB/nationality fields",
        )


def enrich_name(
    name: str,
    sport: str | None = None,
    nationality_hint: str | None = None,
    whoranked_client: WhoRankedClient | None = None,
    wikipedia_client: WikipediaEnrichmentClient | None = None,
) -> EnrichmentResult:
    """Look up DOB/gender/nationality for one participant: whoranked.com
    first, Wikipedia infobox as a fallback when whoranked has no match.
    Missing fields stay blank — never fabricated.
    """
    whoranked_client = whoranked_client or WhoRankedClient()
    result = whoranked_client.lookup(name, sport=sport, nationality_hint=nationality_hint)
    if result.found:
        return result

    wikipedia_client = wikipedia_client or WikipediaEnrichmentClient()
    fallback = wikipedia_client.lookup(name, sport=sport)
    if fallback.found:
        fallback.notes = f"whoranked: {result.notes}; used wikipedia fallback"
        return fallback

    return EnrichmentResult(
        name=name,
        found=False,
        notes=f"not found via whoranked ({result.notes}) or wikipedia ({fallback.notes})",
    )
