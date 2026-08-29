"""Fuzzy name matching / normalization.

Pre-flags likely-duplicate participant names before they ever reach SDR,
so fewer names need the manual "pick from suggestions" step: diacritics,
capitalization mismatches, punctuation/spacing differences, and name
order (e.g. "Smith, John" vs "John Smith").
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from rapidfuzz import fuzz

# Common country-name variants seen across scraped sources / SDR records.
# Extend as new mismatches turn up.
COUNTRY_ALIASES: dict[str, str] = {
    "cote d'ivoire": "ivory coast",
    "côte d'ivoire": "ivory coast",
    "ivory coast": "ivory coast",
    "usa": "united states",
    "u.s.a.": "united states",
    "united states of america": "united states",
    "uk": "united kingdom",
    "great britain": "united kingdom",
    "south korea": "korea, republic of",
    "republic of korea": "korea, republic of",
    "north korea": "korea, democratic people's republic of",
    "russia": "russian federation",
    "czechia": "czech republic",
}


def strip_diacritics(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_name(name: str) -> str:
    """Lowercase, diacritic-stripped, whitespace-collapsed form of a name.

    Also flips "Last, First" order to "First Last" so name-order
    differences don't register as distinct names.
    """
    name = normalize_whitespace(name)
    if "," in name:
        parts = [p.strip() for p in name.split(",", 1)]
        if len(parts) == 2 and all(parts):
            name = f"{parts[1]} {parts[0]}"
    name = strip_diacritics(name).lower()
    name = re.sub(r"[^\w\s'-]", "", name)
    return normalize_whitespace(name)


def normalize_country(country: str) -> str:
    key = strip_diacritics(country).strip().lower()
    return COUNTRY_ALIASES.get(key, key)


@dataclass
class DuplicateCandidate:
    name_a: str
    name_b: str
    score: float


def find_likely_duplicates(names: list[str], threshold: float = 90.0) -> list[DuplicateCandidate]:
    """Pairwise-compare normalized names, flagging pairs above ``threshold``
    (rapidfuzz token_sort_ratio, 0-100) as likely duplicates.

    Exact matches after normalization (diacritics/case/order) always score
    100 and are always included.
    """
    normalized = [(name, normalize_name(name)) for name in names]
    candidates: list[DuplicateCandidate] = []

    for i in range(len(normalized)):
        for j in range(i + 1, len(normalized)):
            orig_a, norm_a = normalized[i]
            orig_b, norm_b = normalized[j]
            if not norm_a or not norm_b:
                continue
            score = fuzz.token_sort_ratio(norm_a, norm_b)
            if score >= threshold:
                candidates.append(DuplicateCandidate(name_a=orig_a, name_b=orig_b, score=score))

    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates
