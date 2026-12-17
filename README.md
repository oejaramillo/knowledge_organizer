# knowledge_organizer

A personal "second brain" on top of a Zotero library: Zotero collections are used
as projects, items (papers, books, chapters, reports…) are synced into Postgres,
enriched with an LLM, and read back through a dashboard.

---

## Architecture

```
Zotero Desktop / Zotero Web API
        │  (HTTP, Zotero API v3)
        ▼
zotero_sync/            ← incremental sync CLI
  zotero_client.py        API client: paging, retries, library-version tracking
  sync.py                 orchestrator (projects → papers → authors → attachments → annotations)
  sync_projects.py        Zotero collections  → projects (+ parent tree)
  sync_papers.py          top-level items     → papers (+ paper_projects links)
  sync_authors.py         creators            → authors (+ paper_authors, ordered by position)
  sync_attachments.py     child attachments   → attachments (+ papers.pdf_path)
  sync_annotations.py     highlights/notes    → annotations
  db.py                   psycopg3 connection + sync_state bookkeeping
        │
        ▼
Neon / PostgreSQL   ← schema_v2.sql + migrations/*.sql
        │
        ├──────────────────────────────────────────────┐
        ▼                                              ▼
ai_enrichments/                                  board/backend/  (FastAPI)
  enrich.py       CLI orchestrator                 api/*.py      CRUD routers
  extractor.py    reads papers/annotations,        routers/*.py  stats, tracker, tools
                  extracts PDF text                models/       SQLAlchemy 1.4 ORM
  prompts.py      system/user prompts              schemas/      Pydantic v2 models
  parser.py       validates the model's JSON
  writer.py       idempotent writes (claims, concepts, methods, variables)
  providers/      deepseek | openai
        │                                              │
        ▼                                              ▼
  papers.discipline / theoretical_framework /     board/frontend/  (React 19 + Vite)
  citation_intent / abstract, claims, concepts,     layouts/MainLayout.jsx  app shell
  methods, variables                                pages/                  Summary, Tracker
                                                    components/             projects, papers,
                                                                            tasks, ideas, meetings,
                                                                            binnacle
```

**Data model highlights**

* `projects.type` splits every Zotero folder into one of two kinds, and the
  dashboard renders them differently:

  | | `research` | `collection` |
  |---|---|---|
  | Meaning | a project you work on | a reading list of literature |
  | Dashboard shows | contributors + tasks, meetings, binnacle, ideas, papers | the paper list only |
  | Project tracker | included (the tracker queries `type = 'research'`) | not included |

  The type is toggled from the project header and stored in Postgres, so a
  collection can be promoted to a research project (and back) at any time.
* `papers` ↔ `projects` is many-to-many through `paper_projects`, so one item can
  belong to several Zotero collections. `sync_papers` rebuilds those links for
  every item it touches, so moving an item between collections is reflected.
* `papers.zotero_key` / `projects.zotero_collection_key` / `attachments.zotero_attachment_key`
  / `annotations.zotero_annotation_key` are the sync anchors (all UNIQUE).
* `papers.document_type` stores **Zotero's own item type verbatim** (camelCase:
  `journalArticle`, `bookSection`, `dataset`, …). The dashboard labels and colours
  are keyed on that vocabulary.
* **Two independent concepts that used to be conflated:**
  * *Reading* — `papers.is_read`, `papers.date_read`, `papers.pages_read`.
    A section of a book is its own work (e.g. a Zotero `bookSection`), so there
    is no part-level tracking: a work is read or it is not.
  * *Enrichment* — `papers.status` (`pending` | `processed`) plus the AI metadata
    columns. Only the enrichment pipeline writes it; the API does not expose it.
* `sync_state(source, last_library_version, last_sync)` drives incremental syncs.
* `n_claims` / `n_annotations` are read-only counters derived by the API
  (`column_property` in `models/core.py`) so the paper list can show which items
  already have extracted claims without an extra request per row.

**Dates.** Every date shown or entered in the dashboard is `DD/MM/YYYY`
(`src/utils/date.js` + the `DateField` component). The API exchanges calendar
dates as `YYYY-MM-DD` and timestamps as ISO-8601 UTC, so nothing depends on the
browser locale.

---

## Schema and migrations

`schema_v2.sql` is the original base schema; everything added since lives in
`migrations/` and is applied in filename order:

```bash
python app.py                      # base schema + all migrations
python tools/verify_schema.py      # diff a fresh build against the live DB
```

`tools/verify_schema.py` builds the repo's SQL in a throwaway Postgres schema and
compares columns, constraints, indexes, enums, views, triggers and functions
against the live database. It exits non-zero on any drift, so schema and code
cannot silently diverge again. **Run it after changing any `.sql` file or after
touching the database by hand.**

`migrations/` is append-only — never edit a migration that has already been
applied; add a new one.


---

## Setup

```bash
python -m venv amb && source amb/bin/activate
pip install -r requirements.txt

cp .env.example .env      # then fill in DATABASE_URL and your AI provider key
python app.py             # base schema + migrations/*
```

Frontend dependencies:

```bash
cd board/frontend && npm install
```

---

## Zotero sync

Runs against the Zotero **local API** by default (`ZOTERO_URL=http://localhost:23119/api`),
so Zotero Desktop must be running. Point `ZOTERO_URL` at `https://api.zotero.org`
to use the web API instead.

```bash
cd zotero_sync

python sync.py                       # incremental (library version, or timestamp fallback)
python sync.py --force               # reset sync state and re-sync everything
python sync.py --full                # ignore the version check, keep sync state
python sync.py --only projects papers  # re-run selected steps only
```

Steps run in order: `projects → papers → authors → attachments → annotations`.
`--only` always fetches the full item list for the selected steps and does not
advance the cursor.

### How the change cursor works (and its Zotero trap)

The sync fetches only what changed, using whichever cursor the Zotero API can
actually honour:

| API | Cursor |
|---|---|
| Zotero **web** API | library version — `since=<Last-Modified-Version>` |
| Zotero **local** API | timestamp — everything modified since the previous run started |

**The Zotero local API (10.x) advertises a `Last-Modified-Version` header but
ignores `since=`**, answering an empty list for every value. Trusting that header
turns an "incremental" sync into a silent no-op that still exits 0. The client
probes for real `since` support once per run (`ZoteroClient.supports_since`) and
falls back to the timestamp cursor when it is not usable, so a Zotero version
that lies about `since` can never make items disappear.

Every run ends with a summary and a machine-readable line:

```
SYNC COMPLETE — incremental from 2026-09-19T00:00:00Z (library version 4)
  projects     1
  papers       3
  annotations  382
SYNC_SUMMARY {"mode": "timestamp", "counts": {...}, "total": 421}
```

`POST /api/tools/zotero-sync` parses that line and returns it as `summary`, and
the dashboard reports *what changed* (“✅ Synced 3 papers · 382 annotations”)
instead of a bare “completed” that hides a no-op.

**If newly added items do not appear, run `python sync.py --force` once.** It
resets the cursor and rebuilds everything from scratch — safe and idempotent,
just slower.

## AI enrichment

```bash
# Annotation-driven mode (default) — fast and cheap
python -m ai_enrichments.enrich

# Full-text mode — thorough, uses more tokens (requires readable PDFs)
python -m ai_enrichments.enrich --full-text

# Force re-process already processed papers
python -m ai_enrichments.enrich --force

# Process a single paper by zotero_key
python -m ai_enrichments.enrich --key ABCD1234

# Use a different provider
python -m ai_enrichments.enrich --provider openai

# Dry run — shows what would be processed, writes nothing
python -m ai_enrichments.enrich --dry-run
```

Only papers with `is_read = true` are picked up; reading is tracked independently
of enrichment. `papers.status` starts as `pending` and becomes `processed` once a
paper has been enriched, and papers already in `processed` are skipped unless
`--force` is used.

## Dashboard

```bash
# Backend  → http://127.0.0.1:8000  (docs at /docs)
cd board/backend && uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# Frontend → http://127.0.0.1:5173
cd board/frontend && npm run dev
```

Both at once:

```bash
just        # or: just start
```

The sidebar's **Sync Zotero** and **AI Enrichment** buttons call
`POST /api/tools/zotero-sync` and `POST /api/tools/ai-enrichment`, which shell out
to the two CLIs above. The AI button opens a small options modal (full-text,
force, single zotero key, provider).

### Project pages: keeping them fast

The database lives on Neon, so **every SQL query costs a network round-trip
(~200 ms)**. Query *count* is therefore what decides how fast a project page
opens. Three things follow from that:

* **No N+1.** Paper counts (`n_claims`, `n_annotations`) are computed in SQL,
  and related rows are eager-loaded in batches. Loading a paper's related rows
  lazily during serialisation alone used to cost one query per paper — 39 papers
  meant 48 queries and ~8 seconds.
* **Panels load when you open them.** A project page returns the project, its
  contributors and its papers. Tasks, meetings, binnacle and ideas come from
  `GET /api/projects/{id}/sections`, fetched the first time you click one of
  those buttons. A collection never requests them at all. Inside a paper, claims
  and annotations are each fetched only when their tab is opened.
* **The frontend caches per session.** `hooks/useProject.js` keeps opened
  projects in memory, so going back to one renders instantly — but it still
  **revalidates on every selection**, and the cache is read synchronously during
  render so the previous project's data is never shown under the new project's
  URL. The same hook discards stale responses, so switching A → B
  quickly can never leave B showing A's data.

Measured on the largest projects (median of 5 warm runs):

| Project | Before | After |
|---|---|---|
| SUTCORE — collection, 39 papers | 7.7 s / 48 queries | **1.2 s / 5 queries** |
| “Un recorrido por la historia fiscal” — research, 32 papers | 6.3 s / 44 queries | **1.2 s / 6 queries** |
| “Pensamiento latinoamericano” — collection, 25 papers | 6.0 s / 34 queries | **0.9 s / 5 queries** |

Revisiting a project re-fetches it in the background; the cached copy is shown
first so the switch feels immediate.

One rule keeps this correct: **`PaperList` derives its rows from props** and
applies inline edits as small per-paper overrides. Capturing the paper array in
`useState` (as it used to) makes a refresh invisible — the list keeps whatever it
saw on mount, which is how a project used to keep showing the *previous*
project's papers after you navigated back to it.

### Project tracker

`/tracker` answers one question: *what am I working on, and what am I leaving
behind?* Only `research` projects appear (collections are reading lists).

Three things count as **work**, and all three weigh the same:

* a **binnacle** entry,
* a **meeting**,
* a **reading** — a paper marked read, or a chapter of a paper in progress
  (the same definition the reading summary uses).

**"Working now" is derived, never stored**: it is the research project with the
most recent work event, so there is always exactly one and it always matches what
you actually touched last. Every project row shows a colour-coded recency dot and
an 8-week sparkline, which makes the "worked on it one week, not the next" rhythm
visible.

The deliberate decision is kept separate from the accidental one:

| Group | Meaning |
|---|---|
| Working now | the project with the most recent work |
| Also active | worked within the last 14 days |
| Cooling off | 15–45 days since the last work |
| On hold | `status = 'paused'` — set aside **on purpose** |
| Left behind | no work for 45+ days, or never worked |

**⏸ Hold** / **▶ Resume** write `projects.status`, so an intentional pause
survives restarts and never looks like neglect. Archived projects are hidden
entirely.

### Literature

Not everything in the library argues. A novel, a poem or a chronicle does not make
claims, so every work carries a `kind`:

| | `scholarly` (default) | `literature` |
|---|---|---|
| Enrichment produces | Summary, claims, concepts, methods, variables, framework, discipline | **Synopsis + themes** |
| Never produces | — | claims, methods, variables, framework, discipline |
| Work page tabs | Overview · Parts · **Claims** · Annotations | Overview · Parts · **Themes** · Annotations |
| Overview label | Abstract | Synopsis |

Flip the kind with the **Scholarly / Literature** toggle in the work header. A
literary work still counts as reading everywhere else (progress, heatmap,
tracker), and the paper list has an **All kinds / Scholarly / Literature** filter
so literature is easy to spot.

**Themes reuse the concept vocabulary** (`paper_concepts.role = 'theme'`), so a
novel's theme and a paper's concept are the same kind of object — that shared
vocabulary is what will let them meet later.

**Switching kind is destructive on purpose.** Moving a work to `literature`
removes its AI-extracted claims, methods, variables and scholarly concept links
and queues it for re-enrichment; moving it back removes the themes. Claims you
wrote yourself are marked `origin = 'manual'` and are **never** removed. You can
edit any claim in place from the Claims tab — that is the review step after
enrichment.

### Reading summary

`/summary` is a live view of reading activity. `GET /api/stats/` computes it in a
handful of aggregate queries and the page refreshes itself every 30 seconds while
the tab is visible, plus immediately whenever the tab becomes visible or the
window regains focus (a hidden tab polls nothing, which keeps the Neon compute
bill down). The header shows the last update time and a manual **⟳ Refresh**.

It answers four questions:

| Panel | Question it answers |
|---|---|
| Pulse | current / longest reading streak, last finished paper, unread backlog, pages per paper |
| In progress now | papers with chapters marked read but not finished, with a progress bar |
| KPI cards | this month vs last month (with % delta), this year, library progress, backlog |
| Reading activity | 26-week heatmap (pages per day) to spot trends at a glance |
| Monthly trend | 12-month bars, toggle between papers and pages; empty months are kept as zero so gaps are visible |
| By document type | what kind of material you are reading |
| Most read authors | who you keep returning to — toggle between **pages** (default) and papers read |
| Where the reading happens | the 8 projects with the most papers read |
| Recently read | the last 10 finished papers, with project and relative date |

"Most read authors" defaults to **pages read by that author** (the sum of
`pages_read` over the papers you have finished), because one 600-page book is
more reading than two 20-page articles. The API returns a shortlist from *both*
rankings in a single payload, so switching the toggle is instant and both lists
are correct — the top 10 by papers is not necessarily the top 10 by pages.

All reading metrics share one definition of an "event" (a finished paper, or a
chapter of a paper still in progress — never both), so the panels can't disagree.

### Security model

This is a single-user tool, and the trust boundary is the loopback interface, not
the API itself. That means:

| Layer | Setting | Why |
|---|---|---|
| API binding | `uvicorn --host 127.0.0.1` | Nothing outside the machine can reach it. Never use `0.0.0.0` for this app. |
| Database | Neon `sslmode=require` | The only network hop that leaves the machine is the encrypted Postgres connection. |
| CORS | explicit origin list in `CORS_ORIGINS` | Stops other websites you visit from calling the local API. Avoid `*`. |
| Auth | `API_AUTH_ENABLED=false` (default) | Unnecessary while bound to loopback. |

If you ever expose the API (LAN, tunnel, reverse proxy), set
`API_AUTH_ENABLED=true` and `API_TOKEN=<random>`, then give the frontend the same
value as `VITE_API_TOKEN`. Only state-changing requests are checked; reads stay
open. `python -c "import secrets; print(secrets.token_urlsafe(32))"` generates a
token.

### Dates

All dates in the UI are `DD/MM/YYYY`, entered through the shared `DateField`
(D / M / Y numeric fields) rather than the locale-dependent native date picker.

### Styling

The dashboard is styled with plain CSS (`src/index.css`) plus inline styles —
there is no Tailwind in the build. `postcss.config.js` runs Autoprefixer only.
If you want Tailwind, add `@tailwindcss/postcss` and `@import "tailwindcss";` to
`src/index.css`; do not leave it half-installed as it was before.


### Environment variables

| Variable | Used by | Notes |
|---|---|---|
| `DATABASE_URL` | all | Postgres/Neon connection string (`sslmode=require`) |
| `ZOTERO_URL` | sync | local API by default |
| `DEEPSEEK_API_KEY` / `_BASE_URL` / `_MODEL` | enrichment | default provider |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | enrichment | alternative provider |
| `CORS_ORIGINS` | backend | comma-separated origins; defaults to the dev servers |
| `API_AUTH_ENABLED` / `API_TOKEN` | backend | opt-in token on write endpoints |
| `VITE_API_URL` | frontend | overrides the default API base URL |
| `VITE_API_TOKEN` | frontend | sent as `X-API-Token` when auth is enabled |

---

## Repository layout

```
app.py                  schema bootstrap (schema_v2.sql + migrations/)
schema_v2.sql           base schema
migrations/             idempotent, append-only schema updates
tools/verify_schema.py  drift detector: repo SQL vs live database
zotero_sync/            Zotero → Postgres
ai_enrichments/         LLM enrichment
board/backend/          FastAPI dashboard API
board/frontend/         React dashboard
docs/                   design documents (see below)
Justfile                dev shortcut (backend + frontend)
```

### Design documents

| Document | Covers |
|---|---|
| [Writing layer design](docs/writing-layer-design.md) | The planned "second brain" layer: claims ↔ arguments, evidence dossiers, the pluralist stance model, the analysis pipeline, schema, screens and phased build plan. **Agreed, not yet implemented.** |

---

## Known gaps / open questions

These are pre-existing and were deliberately **not** changed, because the fix
would alter behaviour or is a product decision rather than a bug:

1. **`annotations.claim_id` has an FK without `ON DELETE`.** Deleting a claim
   that an annotation points at will fail. No annotation currently sets
   `claim_id`, so it is latent — but linking annotations to claims will hit it.
2. **Enrichment retries forever.** A paper whose AI call keeps failing stays
   `pending` and is retried on every run (burning tokens). A `failed` state with
   a retry counter would fix that.
3. **`contributors.role` uses its own vocabulary** (`lead`/`coauthor`/`ra`/`advisor`)
   while `project_contributors.project_role` is free text.
4. **Deletions in Zotero are not propagated.** The sync is upsert-only, so an
   item you delete in Zotero stays in the database (with its claims, annotations
   and reading history). Detecting it needs a full key-set comparison, and
   removing a paper cascades destructively — it should be an opt-in
   `--prune`/`--report-orphans` step, not the default.
5. **Collections are re-sent on every sync.** Zotero exposes no `dateModified`
   for collections, so all of them are checked each run (only real changes are
   written). Harmless at 31 collections; it would need pagination-aware
   handling at thousands.
6. **`board/frontend/src/pages/ProjectsPage.jsx`, `components/projects/ProjectList.jsx`
   and `ProjectCard.jsx` are not routed** — they are dead code kept for reference.

