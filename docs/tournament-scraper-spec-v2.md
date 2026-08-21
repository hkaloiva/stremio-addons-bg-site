# Tournament Results Scraper — Spec v2 (simplified)

## What changed from v1

Dropping SDR/SDC integration entirely (no login, no API auth, no participant-mapping
automation), dropping auto-upload to Spocoto, and (as of this revision) **dropping
athlete enrichment entirely**. The tool's only job now:

**User types a tournament name. The tool finds results online and outputs a
ready-to-import CSV with exactly: Rank, Participant, Points, Comment. Nothing else.**

No DOB/gender/nationality lookup, no whoranked.com scraping, no enrichment CSV. The
CSV is the only output artifact.

Everything after that (reviewing the sheet, importing into Spocoto, mapping in SDR) stays
manual, exactly as it is today. This removes every blocked/open item from v1 (login
capture, CSV schema, SDC auth) — the tool no longer touches those systems at all.

## Pipeline

```
[User provides tournament name]
        → [Search/scrape result sources]
        → [Normalize into Rank/Name/Points rows]
        → [Dedupe/clean names]
        → [Write CSV: Rank | Participant | Points | Comment]
        → (optional) [Write to Google Sheet tab, for review only]
```

## Step-by-step behavior

### 1. Input
CLI takes **one required input: the tournament name** (e.g. "World Cup Skateboarding
Park Doha 2025"). Everything else is inferred:
- Sport/discipline should be inferred from the tournament name via search, not asked
  for separately (fall back to asking only if search can't confidently identify it)
- No source URLs required upfront — the tool always searches for candidate result
  pages itself. A user can optionally pass `--source <url>` to hint or override, but
  it's never required.

Optional flags only: `--source <url>` (repeatable), `--sheet <tab-name>` (defaults to
the tournament name).

### 2. Search + scrape results
- Use web search to find candidate result pages for the given tournament/event
  (Worldskate, Wikipedia, X Games, official federation sites, etc.)
- Scrape whichever pages look like structured result tables (rank, name, score/time)
- Because sources vary in structure, write source-specific parsers where feasible,
  and a generic "best-effort HTML table" fallback parser for anything else
- If multiple sources return overlapping data, prefer the most complete/official one;
  flag conflicts (e.g. different point values) rather than silently picking one

### 3. Normalization / cleanup
- Standardize name casing/whitespace/diacritics
- Flag likely-duplicate entries (e.g. same person appearing under slightly different
  spellings across two sources) for manual review rather than auto-merging silently

### 4. Output
- **Only output: a CSV file**, columns exactly `Rank | Participant | Points | Comment`,
  saved locally (e.g. `output/<tournament-name>.csv`) — this is what the user imports.
- No enrichment data, no companion CSV, no DOB/gender/nationality fields anywhere.
- `Comment` stays blank unless the tool has high confidence about qualifier status
  ("Q") — don't guess at qualification cutoffs.
- **Optional: also write to a Google Sheet tab** (new tab per run, never overwriting
  existing tabs) purely for convenience review — not required.

## What stays fully manual (out of scope)

- Logging into Spocoto/SDR/SDC
- Uploading the CSV into Spocoto
- Mapping/resolving participants in SDR
- Deciding qualifier cutoffs and medal assignment

## Build order

1. **Google Sheets writer** (service account, `gspread`) — optional, keep if useful
2. **Generic result-table scraper** — a fallback parser that can pull rank/name/points
   out of any reasonably-structured HTML table, used when no source-specific parser
   exists yet
3. **Source-specific scrapers** — Worldskate, Wikipedia, X Games, refined against real
   pages as they're found via search
4. **Web search integration** — to find candidate result pages when the user doesn't
   supply a URL directly
5. **Name normalization/dedupe** — cross-source dedup so the same participant found on
   two sources doesn't produce duplicate rows

## Explicitly removed from the codebase

- `sdr_client.py` (no longer needed)
- `spocoto.py` auto-upload logic (no longer needed)
- Any SDR/SDC auth/session handling
- `enrichment.py` and all whoranked.com/Wikipedia-infobox DOB/gender/nationality
  lookup logic (no longer needed)
- Companion enrichment CSV output
