# Tournament Results Scraper

A command-line tool that turns a tournament name into a ready-to-import results
CSV. It searches the web for result pages, scrapes whichever ones look like
structured result tables, enriches participant names with DOB/gender/
nationality where it can find them, flags likely duplicates, and writes the
CSV. Nothing more — importing that CSV into Spocoto or the MDE sheet,
resolving SDR mappings, and deciding medals/qualifier cutoffs all stay manual.

Kicked off manually per tournament — there is no background watcher. See
[`docs/tournament-scraper-spec-v2.md`](docs/tournament-scraper-spec-v2.md) for
the full spec (the original, more ambitious SDR/SDC/Spocoto-integrated version
is kept for history at
[`docs/tournament-automation-spec-v1-superseded.md`](docs/tournament-automation-spec-v1-superseded.md)).

## Why

The slow parts of running a tournament are (a) creating/mapping new
participants — looking up DOB, gender, nationality — and (b) hunting for
results across inconsistent sources. This tool automates finding and
enriching that data while keeping every judgment call (which source to
trust, ambiguous name matches, qualifier cutoffs, the actual Spocoto import)
with a human.

## Pipeline

```
tournament name -> [web search for result pages] -> [scrape + merge across sources]
                 -> [enrich names: whoranked.com, Wikipedia fallback]
                 -> [flag likely duplicates]
                 -> results.csv (+ enrichment.csv, + optional Google Sheet tab)
```

## Project layout

```
tournament_pipeline/
  config.py       Environment-based settings (Sheets/enrichment/search)
  search.py       Web search (no API key by default) + sport/discipline inference
  scrapers/
    base.py         ResultRow + abstract scraper + generic <table> parser
    generic.py       Fallback: picks the best-looking table on any page
    worldskate.py    Worldskate-specific parser
    wikipedia.py     Wikipedia results-table parser
    xgames.py        X Games-specific parser
    router.py        Picks a scraper by domain, else falls back to generic
  merge.py        Cross-source dedup: prefers the most complete/official source,
                  flags conflicts (e.g. differing points) instead of silently picking
  enrichment.py   DOB/gender/nationality lookup: whoranked.com, Wikipedia infobox fallback
  matching.py     Name normalization + fuzzy duplicate detection
  output.py       Writes the results CSV + companion enrichment CSV
  sheets.py       Optional: writes a new Google Sheet tab per run (never overwrites)
  pipeline.py     Orchestrates the whole run
  cli.py          `tp` command-line entrypoint
docs/                                 Build specs (v2 current, v1 superseded)
tests/                                pytest suite (network calls are mocked)
```

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
pip install -e .   # installs the `tp` command
```

Google Sheets output is optional. If you want it: create a Google Cloud
service account, enable the Sheets API, share the target spreadsheet with
the service account's email (Editor access), then set
`GOOGLE_SERVICE_ACCOUNT_FILE` and `MDE_SHEET_ID` in `.env`. Without those set,
just pass `--no-sheet` (or leave the sheet write to fail harmlessly after the
CSV is already written — the CSV is the deliverable either way).

## Usage

```bash
# The one required input is the tournament name — everything else is inferred
tp run "World Cup Skateboarding Park Doha 2025"

# Optional: hint/override which pages to scrape, and the sheet tab name
tp run "World Cup Skateboarding Park Doha 2025" \
  --source https://www.worldskate.org/results/... \
  --sheet "Doha 2025" \
  --no-sheet   # skip the Google Sheet write

# Diagnostic utilities
tp enrich "Rayssa Leal" --sport skateboarding
tp match-dupes "José Núñez" "Jose Nunez" "Someone Else"
```

Each run writes, under `OUTPUT_DIR` (defaults to `./output/`):
- `<tournament-name>.csv` — the importable `Rank | Participant | Points | Comment` file
- `<tournament-name>-enrichment.csv` — DOB/gender/nationality found (or not) per participant

Run the test suite:

```bash
pip install -e ".[dev]"
pytest
```

## Notes on the built-in web search

The default search client scrapes DuckDuckGo's HTML results page — no API
key required, but best-effort and can get rate-limited for heavy use. Swap
in a paid provider (Bing/Google Custom Search/SerpAPI) by writing another
`SearchClient` subclass in `search.py` if that becomes a problem.

## What stays fully manual (out of scope)

- Logging into Spocoto/SDR/SDC
- Uploading the CSV into Spocoto
- Mapping/resolving participants in SDR
- Deciding qualifier cutoffs and medal assignment
