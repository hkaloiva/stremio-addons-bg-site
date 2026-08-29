"""End-to-end pipeline: tournament name -> results CSV.

Orchestrates search, scraping, cross-source merging, and duplicate
flagging, then writes the output CSV (+ optional Google Sheet tab). No
enrichment lookup — the CSV is the only output artifact. Everything after
that — reviewing the CSV, importing into Spocoto, mapping in SDR — stays
manual.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from .config import get_settings
from .matching import DuplicateCandidate, find_likely_duplicates
from .merge import MergedRow, format_conflicts_report, merge_results
from .output import write_results_csv
from .scrapers.base import ResultRow
from .scrapers.router import scrape_url
from .search import SearchResult, find_result_pages, infer_sport
from .sheets import SheetsClient

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    tournament_name: str
    sport: str | None
    sport_confidence: str
    sources_used: list[str]
    merged_rows: list[MergedRow]
    duplicates: list[DuplicateCandidate]
    csv_path: Path
    sheet_tab: str | None = None


def run_pipeline(
    tournament_name: str,
    source_urls: list[str] | None = None,
    sheet_tab_name: str | None = None,
    write_to_sheet: bool = False,
    output_dir: str | Path | None = None,
    dup_threshold: float = 90.0,
) -> PipelineResult:
    settings = get_settings()
    output_dir = Path(output_dir) if output_dir else settings.output_dir

    search_results: list[SearchResult] = []
    urls = list(source_urls or [])
    if not urls:
        search_results = find_result_pages(tournament_name)
        urls = [r.url for r in search_results]
        if not urls:
            logger.warning("No candidate result pages found via search for %r", tournament_name)

    sport_inference = infer_sport(tournament_name, search_results)
    if sport_inference.confidence == "none":
        logger.warning(
            "Could not confidently infer sport/discipline for %r — proceeding without it.",
            tournament_name,
        )

    all_rows: list[ResultRow] = []
    for url in urls:
        try:
            all_rows.extend(scrape_url(url))
        except Exception as exc:  # noqa: BLE001 - one bad source shouldn't kill the run
            logger.warning("Failed to scrape %s: %s", url, exc)

    merged = merge_results(all_rows)
    if any(row.conflicts for row in merged):
        logger.warning(format_conflicts_report(merged))

    duplicates = find_likely_duplicates([row.name for row in merged], threshold=dup_threshold)
    if duplicates:
        logger.warning("%d likely-duplicate name pair(s) found — review before import.", len(duplicates))

    csv_path = write_results_csv(merged, output_dir, tournament_name)

    sheet_tab = None
    if write_to_sheet:
        sheet_client = SheetsClient(settings.sheets)
        rows_for_sheet = [
            {"Rank": r.rank or "", "Participant": r.name, "Points": r.points_or_time or "", "Comment": ""}
            for r in merged
        ]
        sheet_tab = sheet_client.write_new_tab(rows_for_sheet, sheet_tab_name or tournament_name)

    return PipelineResult(
        tournament_name=tournament_name,
        sport=sport_inference.sport,
        sport_confidence=sport_inference.confidence,
        sources_used=sorted({row.source_name for row in all_rows}),
        merged_rows=merged,
        duplicates=duplicates,
        csv_path=csv_path,
        sheet_tab=sheet_tab,
    )
