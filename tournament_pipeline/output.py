"""Output writer: the importable results CSV.

The CSV (``Rank | Participant | Points | Comment``) is the only output
artifact — nothing in this module uploads it anywhere. ``Comment`` stays
blank unless the caller passes an explicit high-confidence value; this
module never guesses at qualification cutoffs or medal assignment (that
stays manual).
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from .merge import MergedRow

RESULTS_COLUMNS = ["Rank", "Participant", "Points", "Comment"]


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
