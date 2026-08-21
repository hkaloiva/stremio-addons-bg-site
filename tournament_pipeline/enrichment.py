"""Athlete enrichment lookups (DOB / gender / nationality).

Primary source: whoranked.com. Never blocks the pipeline — a lookup that
finds nothing (or only partial data) returns a partially-filled
``EnrichmentResult`` with ``found=False`` / missing fields left as
``None``, rather than raising, so callers can flag it for manual
follow-up instead of failing the whole run.

NOTE: whoranked.com's actual search/profile page structure hasn't been
sampled yet (this mirrors the spec's Phase 3 scope). The selectors below
are a best-effort starting point based on common athlete-profile page
conventions — adjust ``_parse_profile`` once real pages are available.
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
