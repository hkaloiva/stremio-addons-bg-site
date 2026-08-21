"""Spocoto CSV staging (pending upload-schema confirmation).

Builds the CSV file from reviewed MDE sheet rows for manual upload via
Spocoto's per-event "UPLOAD CSV" button. The exact column schema Spocoto
expects (Open Item #1) hasn't been confirmed yet — in particular whether
it wants a Participant *name* or a Participant *ID*. Until a test upload
confirms it, this targets the sheet's own confirmed schema
(``Rank | Participant | Points | Comment``); adjust ``DEFAULT_COLUMNS``
once the real schema is known.

Actually uploading the CSV stays a manual step in the Spocoto GUI: a
human review checkpoint stays before every upload by design (see
Non-goals in the spec), so this module only ever produces a file for
review, never POSTs it anywhere.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable

DEFAULT_COLUMNS = ["Rank", "Participant", "Points", "Comment"]

MEDALS = {1: "Gold", 2: "Silver", 3: "Bronze"}


def apply_progression_comments(
    rows: list[dict[str, Any]],
    *,
    is_final_event: bool,
    qualifying_places: int | None = None,
) -> list[dict[str, Any]]:
    """Fill in the Comment column per workflow step 5:

    - Final event: top-3 ranks get a medal label (Gold/Silver/Bronze).
    - Non-final event: ranks within ``qualifying_places`` (if given) get
      a ``Q`` comment.

    Never overwrites a comment that's already set (e.g. a manual note).
    """
    updated = []
    for row in rows:
        row = dict(row)
        existing = str(row.get("Comment", "")).strip()
        if existing:
            updated.append(row)
            continue

        try:
            rank = int(str(row.get("Rank", "")).strip())
        except ValueError:
            updated.append(row)
            continue

        if is_final_event:
            if rank in MEDALS:
                row["Comment"] = MEDALS[rank]
        elif qualifying_places is not None and rank <= qualifying_places:
            row["Comment"] = "Q"

        updated.append(row)
    return updated


def write_results_csv(
    rows: Iterable[dict[str, Any]],
    path: str | Path,
    columns: list[str] = DEFAULT_COLUMNS,
) -> Path:
    """Write reviewed rows to a CSV ready for manual upload into Spocoto.

    NOTE: column schema is Open Item #1 — confirm with a 1-row test
    upload in Spocoto before relying on this for anything but staging.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})
    return path
