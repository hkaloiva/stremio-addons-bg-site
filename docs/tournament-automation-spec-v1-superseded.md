> **Superseded by [`tournament-scraper-spec-v2.md`](tournament-scraper-spec-v2.md).**
> v2 drops all SDR/SDC/Spocoto integration (login, API auth, participant
> mapping, auto-upload) — kept here only for history on why the codebase
> looks the way it does.

# Tournament Data Pipeline Automation — Build Spec (v1)

## Context

I'm a Service Delivery Manager at an MSP-adjacent sports data operation. I manually run
tournaments through a 5-step pipeline across four internal systems. This is slow because
of manual participant creation/mapping and manual results-hunting across inconsistent
sources. I want to automate as much as possible, run from the command line, kicked off
manually per tournament (not a background watcher).

## Systems involved

| System | Purpose | Access |
|---|---|---|
| **SDR** (Smart Data Relation) — `sdr.enetpulse.com` | Maps scraped participants/teams to internal IDs (country, gender, DOB) | Laravel app with a real JSON API under `/api/...`. Session auth via `laravel_session` cookie + `XSRF-TOKEN` cookie echoed as `X-XSRF-TOKEN` header. Confirmed working endpoint: `GET /api/external-objects` (paginated, filterable by status/provider/sport/etc, returns `mappingLog` explaining *why* auto-map failed). |
| **SDC** (Smart Data Collection) | Similar mapping/processing UI for events/stages, "Force Mapping" / "Force Processing" | Also has a JSON API (confirmed via Network tab: `internal-objects`, `external-objects`, `manual-map-objects` XHR calls). Auth mechanism to be confirmed — check same cookie pattern. |
| **Spocoto** — `spocoto.enetpulse.com` | Final admin system: creates tournaments/events, uploads results via CSV | Classic server-rendered PHP admin. Has a per-event "UPLOAD CSV" button. Exact column schema NOT YET CONFIRMED — needs a test upload (see Open Items). |
| **Google Sheets ("MDE sheet")** | Manual staging area for event creation and results entry before Spocoto upload | Confirmed 4-column schema: `Rank \| Participant \| Points \| Comment`. Comment holds `Q` for qualifiers (blank at final events, since those get medals instead). Row colors have no semantic meaning — ignore them. |

## The 5-step manual workflow being automated

1. Create a new tournament template in Spocoto (95% of the time this doesn't exist yet
   and must be created from scratch).
2. Create separate men's and women's tournaments.
3. Create events within the tournament — fastest current method is the MDE Google Sheet.
4. Once events exist, enter results — again mainly via MDE sheet or CSV upload into
   Spocoto.
5. At the final event of a tournament, add medals to all podium tournaments, and add a
   `Q` comment to participants continuing on in non-final events (final events get
   medals instead of comments).

**Delays come from:** (a) mapping/creating participants in SDR/SDC, (b) sometimes having
to force-process events in SDC, (c) missing/inconsistent sources for a given tournament.

**Confirmed single biggest time sink:** new-participant creation (looking up DOB/gender/
nationality) and hunting for game results across inconsistent sources.

## Target architecture

```
[Source Scrapers] → [Normalizer / Name Matcher] → [Google Sheet Writer] → (human review) → [Spocoto CSV Upload]
                              ↑
                    [SDR API client: fetch unmapped, enrich, map]
                              ↑
                  [Enrichment scraper: whoranked.com, federation sites, Wikipedia]
```

Human checkpoint is explicitly **before** the Spocoto CSV upload — I always want to
review the final CSV before it goes live, to avoid having to fix things in the Spocoto
GUI after the fact.

## Data sources for results (in rough order of structural reliability — to confirm per sport)

- Worldskate — Skateboarding & Roller Sports results
- Wikipedia (event result tables — inconsistent structure, needs per-page judgment)
- Skateboarding and BMX Competition Results (site TBD/needs URL)
- X Games Competition Results

## Data sources for athlete enrichment (DOB / gender / nationality)

- **whoranked.com** — primary source, used often, good coverage
- Official sport federation sites — secondary/fallback
- DOB is NOT always required — some clients don't need it, others insist on it. Design
  the pipeline to gracefully handle partial data (missing DOB, etc.) rather than
  blocking on it.

## Build order (cheapest / highest-impact first)

### Phase 1 — SDR API client (foundation)
- [ ] Reverse-engineer the login flow (find the login POST endpoint + payload shape by
      watching Network tab during a manual login at sdr.enetpulse.com)
- [ ] Build a Python `requests.Session`-based client that logs in once and reuses the
      authenticated session (cookie jar + `X-XSRF-TOKEN` header) for subsequent calls
- [ ] Wrap `GET /api/external-objects` with the filters seen in the UI (status, provider,
      sport, participant type, country) and pagination handling
- [ ] Output a clean, human-readable report of unmapped participants including the
      `mappingLog` field (this alone removes the need to browse the SDR UI to see
      what's stuck and why)

### Phase 2 — Google Sheets integration
- [ ] Set up a Google Cloud service account (I'll do the 5-minute setup: create project,
      enable Sheets API, generate service account JSON key, share target sheet(s) with
      the service account email)
- [ ] Build a `gspread`-based writer that can populate the
      `Rank | Participant | Points | Comment` columns from a normalized internal data
      structure (list of dicts: rank, name, points, comment)
- [ ] Build a reader too, so the pipeline can pull back a human-edited sheet for the
      next stage (e.g. after I've manually resolved ambiguous mappings)

### Phase 3 — Enrichment scraper (whoranked.com)
- [ ] Scraper that takes an athlete name (+ ideally sport/nationality hint) and returns
      DOB, gender, nationality if found
- [ ] Handle "not found" gracefully — return partial data, flag for manual lookup,
      never block the pipeline

### Phase 4 — Results source scrapers
- [ ] One scraper module per source (Worldskate, Wikipedia, X Games, etc.), each
      normalizing to a common internal format: `{rank, name, points/time, source_url}`
- [ ] Because sources are structurally inconsistent, build each scraper defensively
      (expect table layout to vary, log what it couldn't parse rather than silently
      dropping rows)

### Phase 5 — Fuzzy name matching / normalization layer
- [ ] Pre-flag likely-duplicate names before they ever reach SDR (e.g. diacritics,
      capitalization mismatches, "Cote d'Ivoire" vs "Côte d'Ivoire", name order)
- [ ] Goal: reduce the volume of names that need the SDR manual "pick from suggestions"
      step

### Phase 6 — Spocoto CSV upload (pending schema confirmation)
- [ ] Confirm exact CSV column schema Spocoto's "UPLOAD CSV" expects (see Open Items)
- [ ] Build the CSV generator from the reviewed Google Sheet data
- [ ] Manual human review step remains before actual upload (per my explicit preference)

## Open items I still need to resolve

1. **Spocoto CSV schema** — next time I'm in Spocoto, do a 1-row test upload with a
   guessed schema based on the visible sheet columns (`Rank, Participant, Points,
   Comment`, possibly needing a Participant ID rather than name) and report what
   happens (success or specific error message).
2. **SDC auth mechanism** — confirm whether it uses the same Laravel session/XSRF
   pattern as SDR, or something different.
3. **SDR login endpoint** — capture the exact login POST request (URL + payload) via
   DevTools Network tab during a normal login.
4. **Worldskate / X Games / "Skateboarding and BMX Competition Results" page structures**
   — sample a few actual result pages per source so the scraper can be built against
   real HTML rather than guessed structure.

## Non-goals (explicitly out of scope for now)

- No autonomous tournament discovery/watching — tournaments are always started manually
  by me.
- No fully autonomous Spocoto upload — human review checkpoint stays before every
  upload.
- No attempt to auto-resolve SDR mapping conflicts that require judgment (e.g. multiple
  same-name candidates) — those stay manual, just faster to see and act on.
