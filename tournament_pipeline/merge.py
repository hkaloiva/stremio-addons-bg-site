"""Cross-source result merging.

When multiple sources return overlapping data for a tournament, prefer
the most complete/official source per participant rather than silently
picking whichever was scraped first — and flag it when sources disagree
(e.g. different point values) instead of quietly choosing one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .matching import normalize_name
from .scrapers.base import ResultRow

# Rough structural-reliability order from the spec. "generic" (the
# fallback table parser) is least trusted since it's guessing at layout.
DEFAULT_SOURCE_PRIORITY = ["worldskate", "wikipedia", "xgames", "generic"]


@dataclass
class MergedRow:
    rank: str | None
    name: str
    points_or_time: str | None
    chosen_source: str
    all_sources: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


def _priority_index(source_name: str, priority: list[str]) -> int:
    try:
        return priority.index(source_name)
    except ValueError:
        return len(priority)


def _rank_sort_key(row: MergedRow) -> tuple[int, str]:
    if row.rank:
        digits = re.match(r"\d+", row.rank)
        if digits:
            return (0, f"{int(digits.group()):06d}")
    return (1, row.name.lower())


def merge_results(rows: list[ResultRow], priority: list[str] | None = None) -> list[MergedRow]:
    """Group scraped rows by normalized name and pick one "winning" row per
    participant, flagging disagreements between sources rather than
    silently discarding them.
    """
    priority = priority or DEFAULT_SOURCE_PRIORITY

    groups: dict[str, list[ResultRow]] = {}
    order: list[str] = []
    for row in rows:
        key = normalize_name(row.name)
        if not key:
            continue
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(row)

    merged: list[MergedRow] = []
    for key in order:
        candidates = groups[key]
        candidates_sorted = sorted(candidates, key=lambda r: _priority_index(r.source_name, priority))
        chosen = candidates_sorted[0]

        conflicts: list[str] = []
        for other in candidates_sorted[1:]:
            if (
                other.points_or_time
                and chosen.points_or_time
                and other.points_or_time != chosen.points_or_time
            ):
                conflicts.append(
                    f"points/time mismatch for {chosen.name!r}: "
                    f"{chosen.source_name}={chosen.points_or_time!r} vs "
                    f"{other.source_name}={other.points_or_time!r}"
                )
            if other.rank and chosen.rank and other.rank != chosen.rank:
                conflicts.append(
                    f"rank mismatch for {chosen.name!r}: "
                    f"{chosen.source_name}={chosen.rank!r} vs {other.source_name}={other.rank!r}"
                )

        merged.append(
            MergedRow(
                rank=chosen.rank,
                name=chosen.name,
                points_or_time=chosen.points_or_time,
                chosen_source=chosen.source_name,
                all_sources=[c.source_name for c in candidates_sorted],
                conflicts=conflicts,
            )
        )

    merged.sort(key=_rank_sort_key)
    return merged


def format_conflicts_report(rows: list[MergedRow]) -> str:
    conflicts = [c for row in rows for c in row.conflicts]
    if not conflicts:
        return "No conflicts between sources."
    lines = [f"{len(conflicts)} conflict(s) between sources:", ""]
    lines.extend(f"- {c}" for c in conflicts)
    return "\n".join(lines)
