"""Output writers: the importable results CSV plus a companion enrichment
report so DOB/gender/nationality findings stay visible even though they
don't fit the 4-column CSV schema.

The CSV (``Rank | Participant | Points | Comment``) is the actual
deliverable the user imports into Spocoto or the MDE sheet — nothing in
this module uploads it anywhere. ``Comment`` stays blank unless the
caller passes an explicit high-confidence value; this module never
guesses at qualification cutoffs or medal assignment (that stays manual).
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from .enrichment import EnrichmentResult
from .merge import MergedRow

RESULTS_COLUMNS = ["Rank", "Participant", "Points", "Comment"]
ENRICHMENT_COLUMNS = ["Participant", "DOB", "Gender", "Nationality", "Found", "Notes"]


def slugify_filename(name: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in " -_" else "" for ch in name)
    return "-".join(keep.split()).lower() or "tournament"


def write_results_csv(
    rows: Iterable[MergedRow],
    output_dir: str | Path,
    tournament_name: str,
    comments: dict[str, str] | None = None,
) -> Path:
    """Write the importable Rank|Participant|Points|Comment CSV.

    ``comments`` optionally maps participant name -> a comment the caller
    is already confident about (e.g. "Q"); this function never infers one.
    """
    comments = comments or {}
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{slugify_filename(tournament_name)}.csv"

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULTS_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "Rank": row.rank or "",
                    "Participant": row.name,
                    "Points": row.points_or_time or "",
                    "Comment": comments.get(row.name, ""),
                }
            )
    return path


def write_enrichment_csv(
    results: Iterable[EnrichmentResult],
    output_dir: str | Path,
    tournament_name: str,
) -> Path:
    """Write the companion enrichment report next to the results CSV."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{slugify_filename(tournament_name)}-enrichment.csv"

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=ENRICHMENT_COLUMNS)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "Participant": r.name,
                    "DOB": r.dob or "",
                    "Gender": r.gender or "",
                    "Nationality": r.nationality or "",
                    "Found": "yes" if r.found else "no",
                    "Notes": r.notes or "",
                }
            )
    return path


def format_enrichment_summary(results: Iterable[EnrichmentResult]) -> str:
    results = list(results)
    found = sum(1 for r in results if r.found)
    missing = [r.name for r in results if not r.found]
    lines = [f"Enrichment: {found}/{len(results)} participant(s) had DOB/gender/nationality data found."]
    if missing:
        lines.append("Missing (needs manual lookup): " + ", ".join(missing))
    return "\n".join(lines)
