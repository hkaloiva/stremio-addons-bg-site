# Tournament Data Pipeline Automation

A command-line pipeline that automates the manual tournament workflow across
four systems: **SDR** (participant/team mapping), **SDC** (event/stage
mapping), a Google Sheet ("MDE sheet", the staging area for event creation
and results), and **Spocoto** (the system of record where tournaments,
events, and final results live).

Kicked off manually per tournament — there is no background watcher, and no
fully autonomous upload into Spocoto. A human review checkpoint always sits
before results go live. See [`docs/tournament-automation-spec.md`](docs/tournament-automation-spec.md)
for the full build spec this project implements.

## Why

The slow parts of running a tournament are (a) creating/mapping new
participants in SDR/SDC — looking up DOB, gender, nationality — and (b)
hunting for results across inconsistent sources. This pipeline automates
the plumbing around those two chores while keeping every judgment call
(ambiguous name matches, which CSV to actually upload) with a human.

## Architecture

```
[Source Scrapers] -> [Normalizer / Name Matcher] -> [Google Sheet Writer] -> (human review) -> [Spocoto CSV]
                              ^
                    [SDR API client: fetch unmapped, enrich, map]
                              ^
                  [Enrichment scraper: whoranked.com, federation sites, Wikipedia]
```

## Project layout

```
tournament_pipeline/
  config.py       Environment-based settings (SDR/SDC/Spocoto/Sheets/enrichment)
  sdr_client.py   Phase 1 - SDR API client (auth, external-objects, unmapped report)
  sheets.py       Phase 2 - Google Sheets reader/writer (Rank|Participant|Points|Comment)
  enrichment.py   Phase 3 - whoranked.com athlete lookup (DOB/gender/nationality)
  scrapers/       Phase 4 - per-source results scrapers (Worldskate, Wikipedia, X Games)
  matching.py     Phase 5 - name normalization + fuzzy duplicate detection
  spocoto.py      Phase 6 - CSV builder + medal/Q progression-comment logic
  cli.py          `tp` command-line entrypoint wiring it all together
docs/tournament-automation-spec.md   Original build spec
tests/                               pytest suite for the network-free logic
```

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in credentials
```

Google Sheets access needs a one-time service account setup:
1. Create a Google Cloud project and enable the Sheets API.
2. Create a service account, generate a JSON key, save it locally.
3. Share the target MDE sheet with the service account's email (Editor access).
4. Set `GOOGLE_SERVICE_ACCOUNT_FILE` and `MDE_SHEET_ID` in `.env`.

Install the `tp` command (editable install):

```bash
pip install -e .
```

## Usage

```bash
# Report unmapped SDR participants, with the mappingLog explaining why
tp sdr-report --status unmapped --sport skateboarding

# Look up DOB/gender/nationality for one athlete
tp enrich "Rayssa Leal" --sport skateboarding

# Flag likely-duplicate names before they reach SDR
tp match-dupes --input names.txt --threshold 90

# Pull the human-reviewed MDE sheet back down
tp sheets-pull --sheet-id <id> --output rows.json

# Push normalized rows up to the MDE sheet for review
tp sheets-push --input rows.json --sheet-id <id>

# Build the reviewed CSV for manual upload into Spocoto
tp build-csv --input rows.json --output out/event.csv --final-event
tp build-csv --input rows.json --output out/event.csv --qualifying-places 8
```

Run the test suite:

```bash
pip install -e ".[dev]"
pytest
```

## Implementation status vs. the spec's build order

| Phase | Status |
|---|---|
| 1 — SDR API client | External-objects fetch + pagination + report implemented. Login endpoint/payload is a best-effort guess (standard Laravel form login) — **Open Item #3**: confirm the real request via DevTools and update `SDRClient.login`. |
| 2 — Google Sheets integration | Implemented (`sheets.py`, `tp sheets-pull` / `tp sheets-push`). |
| 3 — Enrichment scraper (whoranked.com) | Implemented with best-effort selectors; **needs validation** against real whoranked.com pages and adjustment of `_parse_profile` in `enrichment.py`. |
| 4 — Results source scrapers | Base classes + generic table parser implemented; per-source scrapers (Worldskate, Wikipedia, X Games) are wired up but use generic first-table parsing — **Open Item #4**: sample real pages per source and set the correct column indices / table selector. |
| 5 — Fuzzy name matching / normalization | Implemented and tested (`matching.py`). |
| 6 — Spocoto CSV upload | CSV generation + medal/Q progression logic implemented (`spocoto.py`, `tp build-csv`). Column schema is a placeholder pending **Open Item #1** (a real test upload in Spocoto); actual upload stays a manual GUI step by design. |

See the spec's **Open Items** section for what's still needed from a live
login/DevTools session to close out Phases 1, 3, 4, and 6.

## Non-goals

- No autonomous tournament discovery/watching — always started manually.
- No fully autonomous Spocoto upload — human review stays before every upload.
- No auto-resolution of SDR mapping conflicts that require judgment (e.g.
  multiple same-name candidates) — those stay manual, just faster to see.
