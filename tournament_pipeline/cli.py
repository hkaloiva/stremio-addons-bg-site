"""Command-line entrypoint for the tournament data pipeline.

Everything here is kicked off manually, per tournament — there is no
background watcher (see Non-goals in the spec). Typical flow:

    tp sdr-report --status unmapped --sport skateboarding
    tp enrich "Rayssa Leal" --sport skateboarding
    tp match-dupes --input names.txt
    tp build-csv --input reviewed_rows.json --output out/event.csv --final-event
    tp sheets-push --input rows.json --sheet-id ...
    tp sheets-pull --sheet-id ... --output rows.json
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click

from .enrichment import WhoRankedClient
from .matching import find_likely_duplicates
from .sdr_client import SDRClient, build_unmapped_report, format_unmapped_report
from .sheets import SheetsClient
from .spocoto import apply_progression_comments, write_results_csv

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@click.group()
def cli() -> None:
    """Tournament data pipeline automation."""


@cli.command("sdr-report")
@click.option("--status", default=None, help="Filter by mapping status (e.g. unmapped).")
@click.option("--provider", default=None, help="Filter by data provider.")
@click.option("--sport", default=None, help="Filter by sport.")
@click.option("--participant-type", default=None, help="Filter by participant type.")
@click.option("--country", default=None, help="Filter by country.")
@click.option("--per-page", default=50, show_default=True, help="Page size for the underlying API calls.")
@click.option("--json-out", "json_out", type=click.Path(dir_okay=False), default=None, help="Also write raw entries as JSON.")
def sdr_report(status, provider, sport, participant_type, country, per_page, json_out) -> None:
    """Print a human-readable report of SDR external-objects (with mappingLog)."""
    client = SDRClient()
    objects = list(
        client.iter_external_objects(
            per_page=per_page,
            status=status,
            provider=provider,
            sport=sport,
            participant_type=participant_type,
            country=country,
        )
    )
    entries = build_unmapped_report(objects)
    click.echo(format_unmapped_report(entries))

    if json_out:
        Path(json_out).write_text(json.dumps([e.__dict__ for e in entries], indent=2, default=str))
        click.echo(f"\nWrote {len(entries)} entries to {json_out}")


@cli.command("enrich")
@click.argument("name")
@click.option("--sport", default=None)
@click.option("--nationality-hint", default=None)
def enrich(name, sport, nationality_hint) -> None:
    """Look up DOB/gender/nationality for one athlete via whoranked.com."""
    client = WhoRankedClient()
    result = client.lookup(name, sport=sport, nationality_hint=nationality_hint)
    click.echo(json.dumps(result.__dict__, indent=2))


@cli.command("match-dupes")
@click.option("--input", "input_path", type=click.Path(exists=True, dir_okay=False), required=True, help="Text file, one name per line.")
@click.option("--threshold", default=90.0, show_default=True, help="Similarity score (0-100) above which a pair is flagged.")
def match_dupes(input_path, threshold) -> None:
    """Flag likely-duplicate names in a list before they reach SDR."""
    names = [line.strip() for line in Path(input_path).read_text(encoding="utf-8").splitlines() if line.strip()]
    candidates = find_likely_duplicates(names, threshold=threshold)
    if not candidates:
        click.echo("No likely duplicates found.")
        return
    for c in candidates:
        click.echo(f"{c.score:5.1f}  {c.name_a!r}  <->  {c.name_b!r}")


@cli.command("sheets-pull")
@click.option("--sheet-id", default=None, help="Overrides MDE_SHEET_ID.")
@click.option("--worksheet", "worksheet_name", default=None)
@click.option("--output", "output_path", type=click.Path(dir_okay=False), required=True)
def sheets_pull(sheet_id, worksheet_name, output_path) -> None:
    """Pull the (possibly human-edited) sheet back down as JSON rows."""
    client = SheetsClient()
    rows = client.read_rows(sheet_id=sheet_id, worksheet_name=worksheet_name)
    Path(output_path).write_text(json.dumps(rows, indent=2))
    click.echo(f"Wrote {len(rows)} rows to {output_path}")


@cli.command("sheets-push")
@click.option("--input", "input_path", type=click.Path(exists=True, dir_okay=False), required=True, help="JSON file: list of {rank, participant, points, comment} dicts.")
@click.option("--sheet-id", default=None, help="Overrides MDE_SHEET_ID.")
@click.option("--worksheet", "worksheet_name", default=None)
def sheets_push(input_path, sheet_id, worksheet_name) -> None:
    """Push normalized rows up to the MDE Google Sheet for human review."""
    rows = json.loads(Path(input_path).read_text(encoding="utf-8"))
    client = SheetsClient()
    client.write_rows(rows, sheet_id=sheet_id, worksheet_name=worksheet_name)
    click.echo(f"Wrote {len(rows)} rows to the sheet.")


@cli.command("build-csv")
@click.option("--input", "input_path", type=click.Path(exists=True, dir_okay=False), required=True, help="JSON file: list of {Rank, Participant, Points, Comment} dicts (e.g. from sheets-pull).")
@click.option("--output", "output_path", type=click.Path(dir_okay=False), required=True)
@click.option("--final-event/--no-final-event", default=False, help="Final event: top-3 get medals instead of Q.")
@click.option("--qualifying-places", type=int, default=None, help="Non-final events: ranks <= this get a Q comment.")
def build_csv(input_path, output_path, final_event, qualifying_places) -> None:
    """Build the reviewed CSV for manual upload into Spocoto (schema pending confirmation)."""
    rows = json.loads(Path(input_path).read_text(encoding="utf-8"))
    rows = apply_progression_comments(rows, is_final_event=final_event, qualifying_places=qualifying_places)
    out = write_results_csv(rows, output_path)
    click.echo(f"Wrote {len(rows)} rows to {out}. Review before uploading to Spocoto.")


def main() -> None:
    cli(prog_name="tp")


if __name__ == "__main__":
    main()
