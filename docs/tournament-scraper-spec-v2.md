# Tournament Results Scraper — Spec v2 (simplified)

## What changed from v1

Dropping SDR/SDC integration entirely (no login, no API auth, no participant-mapping
automation) and dropping auto-upload to Spocoto. The tool's only job now:

**User types a tournament name. The tool finds results online, fills in whatever
missing participant data it can (DOB/gender/nationality), and outputs a ready-to-import
CSV — nothing more.**

The CSV is the actual deliverable the user imports elsewhere (Spocoto or the MDE
sheet). Writing it into a Google Sheet tab as well is a nice-to-have for review, not
a substitute for the CSV file on disk.

Everything after that (reviewing the sheet, importing into Spocoto, mapping in SDR) stays
manual, exactly as it is today. This removes every blocked/open item from v1 (login
capture, CSV schema, SDC auth) — the tool no longer touches those systems at all.

## Pipeline

```
[User provides tournament + event info] 
        → [Search/scrape result sources] 
        → [Normalize into Rank/Name/Points rows] 
        → [Enrich names with DOB/gender/nationality where found] 
        → [Dedupe/clean names]
        → [Write to Google Sheet: Rank | Participant | Points | Comment]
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

### 3. Enrichment
- For each participant name in the results, try to look up DOB, gender, nationality
  via whoranked.com (primary) and fall back to Wikipedia infobox scraping if not found
- Missing data is fine — leave blank rather than guessing. Never fabricate DOB/nationality.

### 4. Normalization / cleanup
- Standardize name casing/whitespace/diacritics
- Flag likely-duplicate entries (e.g. same person appearing under slightly different
  spellings across two sources) for manual review rather than auto-merging silently

### 5. Output
- **Primary output: a CSV file**, columns exactly `Rank | Participant | Points | Comment`,
  saved locally (e.g. `output/<tournament-name>.csv`) — this is what the user imports.
- Any enrichment fields found (DOB, gender, nationality) that don't fit the 4-column
  CSV schema should still be surfaced somewhere the user can see them before import —
  e.g. a companion `<tournament-name>-enrichment.csv` or printed to console — so
  missing/found data is visible even though it's not part of the importable file.
- `Comment` stays blank unless the tool has high confidence about qualifier status
  ("Q") — don't guess at qualification cutoffs.
- **Secondary/optional: also write to a Google Sheet tab** (new tab per run, never
  overwriting existing tabs) purely for convenience review — not required for the
  CSV to be considered "done."

## What stays fully manual (out of scope)

- Logging into Spocoto/SDR/SDC
- Uploading the CSV into Spocoto
- Mapping/resolving participants in SDR
- Deciding qualifier cutoffs and medal assignment

## Build order

1. **Google Sheets writer** (service account, `gspread`) — keep from v1, it already works
2. **Generic result-table scraper** — a fallback parser that can pull rank/name/points
   out of any reasonably-structured HTML table, used when no source-specific parser
   exists yet
3. **Source-specific scrapers** — Worldskate, Wikipedia, X Games, refined against real
   pages as they're found via search
4. **whoranked.com enrichment scraper** — keep from v1
5. **Web search integration** — to find candidate result pages when the user doesn't
   supply a URL directly
6. **Name normalization/dedupe** — keep matching.py logic from v1, repurposed for
   cross-source dedup instead of SDR mapping

## Explicitly removed from the codebase

- `sdr_client.py` (Phase 1 — no longer needed)
- `spocoto.py` auto-upload logic (Phase 6 — no longer needed)
- Any SDR/SDC auth/session handling
