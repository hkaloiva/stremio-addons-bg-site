"""Command-line entrypoint for the tournament results scraper.

Kicked off manually, per tournament — there is no background watcher.
One required input, everything else inferred:

    tp run "World Cup Skateboarding Park Doha 2025"
    tp run "World Cup Skateboarding Park Doha 2025" --source https://... --sheet "Doha 2025"

Everything after the CSV is written stays manual: reviewing it, importing
into Spocoto or the MDE sheet, mapping participants in SDR.
"""

from __future__ import annotations

import json
import logging

import click

from .enrichment import enrich_name
from .matching import find_likely_duplicates
from .pipeline import run_pipeline

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@click.group()
def cli() -> None:
    """Tournament results scraper: tournament name in, importable CSV out."""


@cli.command("run")
@click.argument("tournament_name")
@click.option("--source", "sources", multiple=True, help="Hint/override a result page URL (repeatable). Optional — search is used otherwise.")
@click.option("--sheet", "sheet_tab", default=None, help="Also write a new Google Sheet tab (defaults to the tournament name).")
@click.option("--no-sheet", is_flag=True, default=False, help="Skip the Google Sheet write even if configured.")
@click.option("--output-dir", default=None, help="Overrides OUTPUT_DIR.")
@click.option("--dup-threshold", default=90.0, show_default=True, help="Similarity score (0-100) above which two names are flagged as likely duplicates.")
def run(tournament_name, sources, sheet_tab, no_sheet, output_dir, dup_threshold) -> None:
    """Search, scrape, enrich, and write the results CSV for one tournament."""
    result = run_pipeline(
        tournament_name,
        source_urls=list(sources) or None,
        sheet_tab_name=sheet_tab,
        write_to_sheet=not no_sheet,
        output_dir=output_dir,
        dup_threshold=dup_threshold,
    )

    click.echo(f"\nTournament: {result.tournament_name}")
    click.echo(f"Sport/discipline: {result.sport or '(not confidently inferred)'} (confidence: {result.sport_confidence})")
    click.echo(f"Sources scraped: {', '.join(result.sources_used) or '(none)'}")
    click.echo(f"Rows written: {len(result.merged_rows)}")
    click.echo(f"CSV: {result.csv_path}")
    click.echo(f"Enrichment report: {result.enrichment_csv_path}")
    if result.sheet_tab:
        click.echo(f"Google Sheet tab: {result.sheet_tab}")

    if result.duplicates:
        click.echo(f"\n{len(result.duplicates)} likely-duplicate name pair(s) — review before import:")
        for d in result.duplicates:
            click.echo(f"  {d.score:5.1f}  {d.name_a!r}  <->  {d.name_b!r}")

    click.echo("\nReview the CSV before importing into Spocoto or the MDE sheet.")


@cli.command("enrich")
@click.argument("name")
@click.option("--sport", default=None)
@click.option("--nationality-hint", default=None)
def enrich(name, sport, nationality_hint) -> None:
    """Look up DOB/gender/nationality for one athlete (diagnostic utility)."""
    result = enrich_name(name, sport=sport, nationality_hint=nationality_hint)
    click.echo(json.dumps(result.__dict__, indent=2))


@cli.command("match-dupes")
@click.argument("names", nargs=-1, required=True)
@click.option("--threshold", default=90.0, show_default=True, help="Similarity score (0-100) above which a pair is flagged.")
def match_dupes(names, threshold) -> None:
    """Flag likely-duplicate names among the given arguments (diagnostic utility)."""
    candidates = find_likely_duplicates(list(names), threshold=threshold)
    if not candidates:
        click.echo("No likely duplicates found.")
        return
    for c in candidates:
        click.echo(f"{c.score:5.1f}  {c.name_a!r}  <->  {c.name_b!r}")


def main() -> None:
    cli(prog_name="tp")


if __name__ == "__main__":
    main()
