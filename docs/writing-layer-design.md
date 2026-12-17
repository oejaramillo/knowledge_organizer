# The Writing Layer — design archive

> **Status:** agreed design, **not yet implemented**. This document is the source
> of truth for the build. Code should follow it; if reality forces a change,
> update this file first.
>
> **Scope:** the "second brain" layer that turns the existing library (Zotero →
> claims → dashboard) into a writing instrument.
>
> **Date:** 2026-11-14 · **Audience:** future me, and anyone implementing this.

---

## 0. How to read this

- **§1–§4** are the *why*: the diagnosis, the principles, the vocabulary, and
  what the experience should feel like.
- **§5–§8** are the *engine*: the analytical model, the database, the analysis
  pipeline, citations.
- **§9–§12** are the *build*: screens, files, migration, phases.
- **§13–§15** are the decisions, open questions, and what we deliberately refuse
  to build.
- **Appendix A** has two worked examples (empirical and interpretive).

---

## 1. The problem: captured, not synthesized

The system, as audited in September 2026:

| Layer | State |
|---|---|
| Capture — Zotero → papers, collections, annotations, reading state | ✅ 251 papers, 6,942 annotations |
| Reading | ✅ 78 papers marked read (~31%) |
| Extraction — AI enrichment → claims, concepts, methods, variables | ✅ 892 claims, 252 concepts, 200 variables |
| **Connection** — claim ↔ claim, claim ↔ my argument | ❌ `evidence_links`, `idea_links`, `concept_variable_links`, `research_questions` have **no writer anywhere in the repo** |
| **Retrieval** — `paper_embeddings` | ❌ table exists, nothing populates it |
| **Synthesis** | ❌ does not exist |

**The bottleneck is not capture, compute, or model quality. It is that 892
claims never speak to each other.**

The classic second-brain failure is collection without synthesis: you accumulate
a beautiful archive and think *less*, not more. The schema was designed by
someone who understood this (`v_evidence_map` joins claims across papers), but
the feature was never built.

> **Mission:** stop adding capture. Build synthesis.

---

## 2. Principles

These are non-negotiable and every design decision below derives from them.

1. **The atom is the claim. The product is the comparison. The deliverable is an
   argument.** Nobody writes from a paper; they write from *"these four found X,
   this one found Y, nobody looked at Z."*
2. **Improve the writing, never write it.** The system retrieves, classifies,
   arranges and challenges. It never produces publishable prose. Every sentence
   you publish is yours.
3. **Only what you have studied counts.** Evidence comes exclusively from papers
   with `is_read = true` and their annotations. Unread material may appear as an
   *invitation* ("6 unread papers look relevant"), never as evidence.
4. **Absence is a finding.** "0 supports, 0 contradicts — you have not read
   anything on this" tells you whether the essay is a contribution or a gap in
   your reading. Empty results are informative and must be shown honestly.
5. **Trust is structural, not vibes.** Every evidence row carries a quote and a
   page. Nothing counts as citable until you confirm it. A second brain that
   confidently lies is worse than no second brain.
6. **Contradictions first, and always with the *why*.** A contradiction is only
   a contradiction at the same level of analysis. An ethnography does not refute
   a cross-country panel. Every row states *how* it bites.
7. **Diverse reading is the originality engine.** Retrieval is anchored to your
   claim, so breadth never becomes noise — it becomes reach. Cross-shelf
   connections are a feature to surface, not noise to filter.
8. **Pluralism.** Not all evidence is empirical. Philosophical, interpretive and
   normative writing need a different grammar of evidence (§5), not a worse
   version of the quantitative one.

---

## 3. Vocabulary

Four words that must never blur:

| Term | Meaning | Exists today? |
|---|---|---|
| **Claim** | A proposition *extracted from a source*, with quote + page | ✅ 892 |
| **Argument** | A proposition **you** assert while writing | ❌ |
| **Work** | What you are writing: tweet / essay / paper / book | ❌ |
| **Evidence link** | A judged relation between *your argument* and *their claim* | ❌ |

Claims are what the literature says. Arguments are what you say. A work is a
stack of arguments. Evidence links are the judged bridges.

> **Consequence:** do **not** reuse the `claims` table for your own writing.
> `claims.paper_id` is a source anchor, and that is precisely the property your
> own propositions must not have.

---

## 4. The experience

### 4.1 The loop

> **A claim goes in; a dossier comes out. Reading fills the dossier; writing
> drains it.**

Two entry points, one structure:

- **On demand (writing):** you type a thesis sentence → the dossier shows the
  current state of *your* evidence about it.
- **Ambient (reading):** you finish and enrich a paper → it files itself against
  your active arguments ("this challenges your gang-violence thesis").

### 4.2 The worked scenario

You are writing an essay on gang violence in Ecuador and type:

> *"Violence is closely related to government abandonment."*

The system does not search. It **interrogates first**:

- *related how?* — cause, correlate, or constitute?
- *where and when?* — Ecuador, all of it, since when?
- *violence of what kind?* — homicide, extortion, disappearances?

Because "related to" is the phrase that gets an essay rejected. Then it searches
**only the 78 papers you have read**, and reports the gap out loud:

> *Searched 78 read papers and their annotations. 173 unread papers are excluded —
> 6 look relevant. Reading them would add 3 supports and 1 likely contradiction.*

That single line turns the backlog from a guilt pile into a reading list ordered
by *argumentative need*.

### 4.3 What comes back

A structured dossier — contradictions first, each with stance, reason, scope,
strength, quote and page (full examples in Appendix A):

```
YOUR CLAIM  "Violence is closely related to government abandonment"
            state absence → increases → gang violence · Ecuador · since 2010
            ⚠ too broad to defend as written — see QUALIFIES

4 support · 2 contradict · 3 qualify · 1 mechanism
Strongest objection: [paper B, 2019] ← not yet addressed

CONTRADICTS (2)   ← always first
  [paper B · panel · LatAm] "…state presence indistinguishable from zero once
   cartel rivalry is included"  p.22 · weight: high · competes for the same
   causal mechanism

QUALIFIES (3) · MECHANISMS (1) · SUPPORTS (4)

YOUR OWN WORDS (from the binnacle)
  12 Mar: "the state never arrived, but neither did the gangs — what arrived
  was a subcontractor"    ← you already had the sharper version
```

### 4.4 The payoff

Broad claim → dossier → **you change what you argue**:

*Before:* Violence is closely related to government abandonment.
*After:* In Ecuador's urban peripheries since 2010, state absence predicts gang
territorial control but not homicide rates, which track criminal-market
competition instead.

The second sentence is a paper. It came from *your own* two contradicting and
three qualifying papers arranged so the tension was visible. The tool changed
your **thinking**, not your prose.

---

## 5. The pluralist frame

The first draft of this design was too empirical. The user's writing includes
essays, philosophy, history and explanation, where evidence does not reduce to
"supports / contradicts". The data model was already pluralist
(`claims.claim_type` ∈ empirical · theoretical · conceptual · historical ·
normative · methodological), so the argument layer must be too.

### 5.1 Argument modes

Every argument has a **mode**, inferred from the statement and correctable:

| Mode | The argument says… | Interpretation slots | What "evidence" means |
|---|---|---|---|
| **Empirical** | X causes / raises / lowers Y | concept, relation, direction, population, period | tests, nulls, scope conditions |
| **Conceptual** | X should be understood as Y; the distinction matters | key concepts, the distinction drawn, lineage, contrast | lineage, rival readings, uses, critiques |
| **Historical** | this period / event is best explained as… | period, place, phenomenon, rival explanations | sources, periodisations, counter-cases |
| **Normative** | this is unjust / should be… | value or principle, object, benchmark | normative positions, tensions, implications |
| **Mixed** | (fallback when inference is unclear) | union | union |

### 5.2 Stances — one vocabulary, two families

**Family A — weighs on whether it is true**
`supports · contradicts · qualifies · mechanism`

**Family B — gives it meaning, lineage, or use**
`grounds · rivals · reframes · illustrates · extends · critiques`

Notes:
- **`reframes`** is often the most valuable hit in an essay: a source that
  re-describes your object in different terms. It has no home in a
  supports/contradicts world.
- **`rivals`** is deliberately distinct from `contradicts`: a competing
  *interpretation* is not a failed test.
- For empirical arguments, Family A is shown first; for conceptual/historical,
  Family B leads. Same engine, different grammar.

### 5.3 Argument status

Stored values: `draft | supported | contested | abandoned` (`abandoned` is manual
only). The **label** and the **derivation** are mode-aware:

| Mode | "supported" displays as | "contested" when |
|---|---|---|
| Empirical | supported | ≥1 confirmed contradiction **not addressed** |
| Conceptual | grounded | ≥1 confirmed rival or critique **not addressed** |
| Historical | grounded | ≥1 unaddressed rival explanation |
| Normative | grounded | ≥1 unaddressed critique |

**Opposition / foundation sets:**

| Mode | Opposition (→ contested) | Foundation (→ supported/grounded) |
|---|---|---|
| empirical | contradicts | supports, mechanism |
| conceptual | rivals, critiques | grounds, reframes, extends |
| historical | rivals | grounds, illustrates |
| normative | critiques, contradicts | grounds, illustrates |
| mixed | union | union |

**Addressed** is the key refinement: an evidence row is *addressed* when it is
cited in the draft (`[@c:…]`) or manually marked handled.

> **Contested = you have rivals or contradictions you have not engaged with.**

That works equally for a regression table and for an essay — an essay that
ignores its strongest rival reading looks naive, and now the tool says so.

`status_override` (nullable) always wins over the derived status.

---

## 6. Data model

### 6.1 `works`

```sql
work_id        UUID PRIMARY KEY
title          TEXT NOT NULL
work_type      TEXT CHECK (work_type IN ('tweet','essay','paper','book','note'))
status         TEXT CHECK (status IN ('idea','drafting','review','published')) DEFAULT 'idea'
register       TEXT CHECK (register IN ('technical','interpretive','normative','mixed')) DEFAULT 'mixed'
thesis         TEXT                       -- one sentence the whole work defends
project_id     UUID REFERENCES projects(project_id) ON DELETE SET NULL
last_evidence_seen_at TIMESTAMPTZ         -- drives the "new evidence" badge
created_at, updated_at
```

`project_id` is optional and provides **project bias**, never a hard filter.

### 6.2 `arguments`

```sql
argument_id    UUID PRIMARY KEY
work_id        UUID NOT NULL REFERENCES works(work_id) ON DELETE CASCADE
position       INTEGER NOT NULL              -- outline order
statement      TEXT NOT NULL                 -- your sentence
mode           TEXT CHECK (mode IN ('empirical','conceptual','historical','normative','mixed'))
mode_source    TEXT CHECK (mode_source IN ('inferred','manual')) DEFAULT 'inferred'
proposition    JSONB                         -- interpreted slots, editable
draft_markdown TEXT DEFAULT ''               -- your prose for this argument
status_override TEXT CHECK (status_override IN ('draft','supported','contested','abandoned'))
last_analysed_at TIMESTAMPTZ
created_at, updated_at
```

`proposition` shape per mode:

```
empirical:   { concepts[], relation, direction, outcome, population, period, geography }
conceptual:  { concepts[], distinction, lineage, contrast, scope_note }
historical:  { phenomenon, period, place, rival_explanations[] }
normative:   { principle, object, benchmark, scope_note }
plus:        { confidence, interpreter_model, prompt_version, reformulations[] }
```

`reformulations` (ES/EN/synonyms) are generated at interpretation time and reused
by retrieval.

### 6.3 `argument_evidence`

```sql
evidence_id    UUID PRIMARY KEY
argument_id    UUID NOT NULL REFERENCES arguments(argument_id) ON DELETE CASCADE
claim_id       UUID REFERENCES claims(claim_id) ON DELETE CASCADE
annotation_id  UUID REFERENCES annotations(annotation_id) ON DELETE CASCADE
paper_id       UUID NOT NULL REFERENCES papers(paper_id) ON DELETE CASCADE
stance         TEXT CHECK (stance IN (
                 'supports','contradicts','qualifies','mechanism',
                 'grounds','rivals','reframes','illustrates','extends','critiques'))
reason         TEXT            -- why it bears on the argument (the "how")
scope_note     TEXT            -- population/period/geography compatibility
strength       SMALLINT CHECK (strength BETWEEN 1 AND 5)
confidence     REAL CHECK (confidence BETWEEN 0 AND 1)
quote          TEXT            -- snapshot, so the dossier is stable
page_number    SMALLINT
judged_mode    TEXT            -- the mode the stance was judged under
origin         TEXT CHECK (origin IN ('manual','on_demand','ambient'))
review_status  TEXT CHECK (review_status IN ('auto','confirmed','rejected')) DEFAULT 'auto'
addressed      BOOLEAN DEFAULT FALSE
stale          BOOLEAN DEFAULT FALSE
model          TEXT
prompt_version TEXT
created_at
```

Constraints that matter:

- Partial unique indexes on `(argument_id, claim_id)` and
  `(argument_id, annotation_id)` — a pair cannot be judged twice.
- **Rejected rows are never deleted.** They are memory: re-analysis must not
  resurrect a pair you dismissed.
- Exactly one of `claim_id` / `annotation_id` should be set (CHECK).
- `judged_mode` flags rows produced under a different mode.

### 6.4 `embeddings` (replaces the unused `paper_embeddings`)

```sql
embedding_id  UUID PRIMARY KEY
source_type   TEXT CHECK (source_type IN ('claim','annotation','abstract','argument'))
source_id     UUID NOT NULL
model         TEXT NOT NULL
dimensions    INTEGER NOT NULL
content_hash  TEXT NOT NULL
embedding     vector(1536)
created_at
UNIQUE (source_type, source_id, model, content_hash)
```

- HNSW index, cosine, `m=16`, `ef_construction=64`.
- **Why replace `paper_embeddings`:** it is empty and unread, and its
  `UNIQUE (paper_id, content_type)` can hold only one vector per paper per type —
  claim-level embedding would be impossible. Verify it is empty before dropping;
  if not, migrate its rows as `abstract` embeddings.
- **Model choice:** start with OpenAI `text-embedding-3-small` (1536 dims; the key
  already exists, ~8k vectors costs cents). Store `model` + `dimensions` so a
  later switch to a multilingual-native model (BGE-M3, 1024 dims — better for a
  Spanish-heavy library) is a re-index, not a rewrite. Note: **DeepSeek has no
  embeddings endpoint**, so generation and embedding use different providers.

### 6.5 Changes to existing tables

```sql
ALTER TABLE claims ADD COLUMN review_status TEXT
    CHECK (review_status IN ('auto','confirmed','rejected')) DEFAULT 'auto';
ALTER TABLE claims ADD COLUMN reviewed_at TIMESTAMPTZ;
```

Confirming an evidence link also confirms its claim — so a claim you have checked
is never asked about twice.

`evidence_links` is **left untouched**. It is a different relation: claim ↔ claim
(disagreements *inside* the literature). `argument_evidence` is
your-claim ↔ their-claim. Conflating them would be a mistake.

---

## 7. The analysis engine

### 7.1 On demand — one argument

| Step | What happens |
|---|---|
| **1. Interpret** | LLM turns the sentence into the mode's slots + reformulations (EN/ES/synonyms) + an inferred mode. Output is **shown to you for correction.** |
| **2. Retrieve** | Vector top-25 per reformulation → union → dedupe → cap ~60. Hard filter `papers.is_read = true`. Boost same-project, shared concepts, type-compatible claims, verified claims. Reserve ~10 slots for cross-shelf hits. |
| **3. Judge** | Batches of ~20. The prompt carries *your* scope and the claim's `direction`/`population`/`period`, and **is explicitly allowed to answer "no relation"**. Returns stance, reason, scope compatibility, strength, confidence. |
| **4. Persist** | Upsert evidence rows (never overwrite confirmed/rejected), stamp `prompt_version`, `judged_mode`. |
| **5. Render** | Dossier, ordered: contradictions/rivals → qualifies/complicates → mechanisms/illustrates → supports/grounds → background. |

**Cost:** ~1 interpretation call + 3 judge calls per argument ≈ 10–20 s, under
~$0.01. Cached on `(argument, candidate set, prompt_version)` so re-opening is
instant.

### 7.2 Scope modes

| Mode | Behaviour |
|---|---|
| `project` | filter to the work's project only |
| `balanced` **(default)** | whole library; same-project claims boosted |
| `explore` | whole library; **cross-project claims boosted**, to force bridges |

The active scope is displayed on the interpretation line, so you always know what
you asked for.

### 7.3 Mode-aware retrieval

- Claims whose `claim_type` matches the argument's mode are boosted.
- In conceptual/historical modes, **annotations get more weight** — in philosophy
  and history the *quote* is the evidence, not the extracted claim.

### 7.4 Re-analysis semantics

- Keeps `confirmed` links.
- Keeps `rejected` links as memory (never re-proposes them).
- Refreshes `auto` links, adds new ones.
- **Editing a statement marks its evidence `stale`** — rows grey out, the header
  shows *"evidence judged against a previous version — re-analyse"*. Nothing
  silently disappears.
- Changing the argument's mode flags rows whose `judged_mode` differs.

### 7.5 Ambient linking (reading fills the dossier)

After each enrichment run, for works with `status = 'drafting'`:

1. Embed the new paper's claims and annotations.
2. Cheap vector pre-filter against each active argument (no LLM).
3. Only promising pairs go to the judge.
4. Links land as `auto`. The work shows **"● 2 new pieces of evidence since
   12 Nov"**; viewing marks `last_evidence_seen_at`.

This is the half that makes it a second brain rather than a writing aid.

---

## 8. Citations and export

### 8.1 Tokens

The draft is markdown with opaque citation tokens; you will almost never type one.

```
In Ecuador, state absence predicts territorial control [@c:4d6925a9], but the
homicide relationship is contested [@c:8a1f02bb:p22].
```

- **Cite** on any evidence row inserts the token at the cursor.
- **Preview** renders `(Card, 2018)`, clickable → opens the paper at the claim.
- **Coverage:** scanning the draft tells the app which confirmed evidence you have
  actually used — powering *"support you haven't cited"* and
  *"you are asserting this without citing anything"*.
- **Addressed** is derived from citation presence, or set manually.

### 8.2 Export

`Copy as Markdown with citations` produces:

```markdown
# Ecuador's gang violence

## 1. Introduction
<your draft>

## 2. <argument statement>
<your draft>

…

## References
- Card, D. (2018). *Firms and labor market inequality…* doi:10.…
```

References are built automatically from Zotero metadata (`doi`, `url`,
`zotero_key`) — citations correct by construction, not by copy-paste.

For a **tweet**, the same work type collapses: one argument, a "sharpest claims"
ranking, and a character counter.

### 8.3 Markdown renderer — decision

**Use `react-markdown` + `remark-gfm`, lazy-loaded on the writing route only.**

| | Hand-rolled (~150 lines) | react-markdown + remark-gfm |
|---|---|---|
| Bundle | ~2–5 KB | ~25–35 KB gzipped (estimate), writing route only |
| Correctness | subset only; nested lists/tables bite | CommonMark + GFM |
| Security | you escape everything yourself | raw HTML not rendered by default |
| Maintenance | yours forever | upstream |

The writing is long-form research prose where tables, nested lists and
blockquotes are routine; correctness and safe-by-default HTML are worth the cost
on a locally served personal app. Independently of the parser, **citation tokens
need a custom rendering layer anyway.**

---

## 9. Screens and behaviours

### 9.1 Entry points

1. **Sidebar** → `✍️ Writing` (alongside Reading Summary and Project Tracker).
2. **Research project** page → *"Start writing from this project"* (pre-fills
   `project_id` → project bias).
3. **Any claim card** in a paper → *"Add to argument…"* (pick work → argument).
4. **Any binnacle entry** → *"Promote to argument"* — your own thinking becomes a
   draft argument, and a dossier is generated for it.
5. **After enrichment** → the work shows *"2 new since 12 Nov"*.

### 9.2 `/writing` — works list

```
Writing                                          [+ New work]
──────────────────────────────────────────────────────────────
Ecuador's gang violence          essay · drafting      ● 2 new
4 arguments · 5 supported · 2 contested · 2 unaddressed
──────────────────────────────────────────────────────────────
State capacity in the Andes      paper · drafting
9 arguments · 8 supported · 1 contested
```

### 9.3 `/writing/:id` — the desk

```
← Writing   Ecuador's gang violence            essay · drafting    [export ▾]
            4 arguments · 5 supported · 2 contested · ⚠ 2 unaddressed
──────────────────────────────────────────────────────────────────────────────
● 2 new pieces of evidence since 12 Nov: 1 qualifies, 1 contradicts   [review]

OUTLINE              ARGUMENT 2 — contested ⚠          EVIDENCE TRAY
1 Introduction       "Violence is closely related       Pinned · 7
▸ 2 shown            to government abandonment"          ▸ Card 2018 ✓
3 Case study         [edit] [re-analyse]   analysed 3d   ▸ Acemoglu 2011 ✓
4 Conclusion
                     INTERPRETATION (editable)            Support you
                     mode: empirical                      haven't cited · 4
                     state absence → increases → gang      ▸ …
                     violence · Ecuador · since 2010
                     scope: (balanced) project · library   Unread, relevant · 6
                     ────────────────────────────────       ▸ …  [read]
                     CONTRADICTS (2)   ← always first
                     ┌──────────────────────────────────┐
                     │ [paper B · 2019 · panel · LatAm] │
                     │ "…state presence indistinguishable│
                     │  from zero once cartel rivalry is │
                     │  included"               p. 22    │
                     │ why: competing mechanism          │
                     │ strength ▮▮▮▮▯     [✓ confirm]     │
                     └──────────────────────────────────┘
                     QUALIFIES (3) · MECHANISMS (1) · SUPPORTS (5)

                     YOUR TEXT
                     ┌───────────────────────────[write|preview]┐
                     │ In Ecuador, state absence predicts…      │
                     │ [@c:4d6925a9]                            │
                     └──────────────────────────────────────────┘
                     214 words · 2 citations · 3 supports unused
```

**Outline** = the essay skeleton (drag to reorder; export follows). A status dot
per argument makes contested claims visible before clicking.

**Centre** = interpretation (editable), then the dossier grouped by stance family
and ordered by mode, then your markdown prose for that argument.

**Right** = the evidence tray: pinned · *support you haven't cited* · *unread,
relevant* (invitation only) · *from another shelf* (cross-project hits).

### 9.4 Behaviours worth specifying

- Rows below `confidence < 0.35` are hidden behind a **"show weak"** toggle.
- **Unread papers never appear as citation rows**, only as invitations with a
  count.
- Work status flows `idea → drafting → review → published`; `published` is
  read-only with a "reopen" action.
- Empty states are findings: *"Nothing in your read library bears on this claim
  yet"* + the unread candidates.
- Argument rows show a **mode badge**; the dossier section order depends on it.

---

## 10. Module map and API

### 10.1 Backend

```
migrations/003_writing_layer.sql
ai_enrichments/embeddings.py      incremental indexer
ai_enrichments/arguments.py       interpret · retrieve · judge · persist
board/backend/models/writing.py
board/backend/schemas/writing.py
board/backend/api/writing.py      works / arguments / evidence CRUD
board/backend/routers/writing.py  analyse, export, health, mark-seen
```

**Interactive analysis runs in-process** in the backend (not a subprocess like
enrichment) — 2–4 s of interpreter startup would be unbearable in a writing loop.

### 10.2 Endpoints (draft)

```
GET    /api/works                          list (with health)
POST   /api/works                          create
GET    /api/works/{id}                     work + arguments + health
PATCH  /api/works/{id}                     title/thesis/status/register
POST   /api/works/{id}/arguments           add (runs interpretation)
POST   /api/works/{id}/mark-seen           clear the "new evidence" badge
GET    /api/works/{id}/export              markdown + references

PATCH  /api/arguments/{id}                 statement/mode/draft/status_override
DELETE /api/arguments/{id}
POST   /api/arguments/{id}/analyse         interpret + retrieve + judge
GET    /api/arguments/{id}/evidence        dossier rows

POST   /api/evidence                       manual pin
PATCH  /api/evidence/{id}                  confirm / reject / addressed
DELETE /api/evidence/{id}
```

### 10.3 Frontend

```
src/pages/WritingPage.jsx
src/pages/WorkDetailPage.jsx
src/components/writing/WorkCard.jsx
src/components/writing/OutlinePanel.jsx
src/components/writing/ArgumentPanel.jsx
src/components/writing/InterpretationBlock.jsx
src/components/writing/EvidenceRow.jsx
src/components/writing/EvidenceTray.jsx
src/components/writing/MarkdownEditor.jsx
src/components/writing/CitationToken.jsx
src/hooks/useWork.js
src/utils/citations.js
```

Plus: register the routes in `App.jsx`, add the sidebar entry in
`MainLayout.jsx`, add "Add to argument…" to `PaperClaimsTab.jsx`, add "Promote to
argument" to `BinnacleList.jsx`.

---

## 11. Migration and rollout

**`migrations/003_writing_layer.sql`** — append-only, idempotent:

1. `CREATE TABLE works / arguments / argument_evidence / embeddings`
2. Partial unique indexes + HNSW index
3. `ALTER TABLE claims ADD review_status, reviewed_at`
4. Verify `paper_embeddings` is empty → drop it (else migrate rows as abstracts)
5. Apply to Neon, then run `python tools/verify_schema.py` → must report zero drift
6. Apply the same migration to the throwaway schema check before touching Neon

**Seed/indexing:** a one-off `python -m ai_enrichments.embeddings --backfill`
embeds all existing claims + annotations (~8k vectors).

---

## 12. Phases, MVP, definition of done

| Phase | Deliverable |
|---|---|
| **A — Index** | migration + `embeddings` + indexer + backfill. No UI. Cheapest step, unlocks everything. |
| **B — The desk (MVP)** | `works`/`arguments`/`argument_evidence` + Writing section + 3-pane desk + on-demand analysis + markdown draft + citations. |
| **C — Ambient** | auto-link after enrichment, "what's new", pin-from-claim, promote-from-binnacle. |
| **D — Production** | export polish, tweet distiller, claim-verification UX, cross-shelf reserve tuning. |

**MVP definition of done:** open a new essay, type one sentence, and within 20
seconds see at least one contradiction and one qualifier from papers you actually
read — each with a quote and a page — and cite them into the draft in one click.

**Not in the MVP:** ambient linking, export polish, tweet distiller.

---

## 13. Decisions locked

| # | Decision | Answer |
|---|---|---|
| 1 | Where does the draft live? | In-app, **per argument**, markdown, `[write\|preview]`, autosave |
| 2 | Claim space | **Library-wide**, with project **bias** (never a hard filter) |
| 3 | Auto-linking | Ambient links created as `auto`, shown, **never citable until confirmed** |
| 4 | Argument status | `draft → supported → contested` (+ `abandoned`), **derived**, with manual override |
| 5 | Work thesis | **Yes** — one sentence the whole work defends |
| 6 | Work register | `technical \| interpretive \| normative \| mixed` |
| 7 | Argument mode | **Inferred and correctable** (`mode_source`) |
| 8 | Stance vocabulary | 10 stances, two families (§5.2) |
| 9 | "Addressed" | Cited in the draft or marked handled → drives `contested` |
| 10 | Markdown renderer | **`react-markdown` + `remark-gfm`**, lazy-loaded on the writing route |
| 11 | Embeddings | Generic `embeddings` table; start `text-embedding-3-small`; model/dims stored for future swap |
| 12 | Evidence scope | Only `is_read = true` papers + annotations; unread = invitations only |
| 13 | Citation tokens | `[@c:<claim_id_short>]`, optional `:p<page>`; references auto-built |
| 14 | Re-analysis | Keeps confirmed, remembers rejected, refreshes auto |
| 15 | Statement edits | Mark evidence `stale`; never silently drop it |

---

## 14. Open questions

1. **Markdown bundle**: lazy-load the writing route (planned) — confirm it keeps
   the main dashboard bundle unchanged.
2. **Ambient cadence**: run auto-linking at the end of every enrichment, or only
   on demand via a "Refresh links" action? (Current plan: at the end, for
   `drafting` works only.)
3. **Concept canonicalisation** (see §15) — is it a prerequisite, or a parallel
   cleanup?
4. **Claim verification at scale**: 892 claims are `auto`. Do we ask for a
   verification pass, or rely on link-level confirmation? (Current plan:
   link-level; confirming a link confirms its claim.)

---

## 15. Non-goals and risks

### Non-goals

- No **chat with your library**. It requires you to know what to ask; insight
  comes from questions you did not know to ask.
- No **AI writing**. The system classifies and arranges; you write.
- No **word processor**. Markdown prose + citations + export, not formatting.
- No **unread-paper evidence**, ever.
- No **multi-user** concerns.

### Risks

| Risk | Mitigation |
|---|---|
| **LLM judge false positives** (the killer risk) | Judge may answer "no relation"; every row shows quote + page; confirm before cite; `judged_mode` and `prompt_version` recorded |
| **Embeddings cannot see negation** | Embeddings only *generate candidates*; the LLM always adjudicates stance |
| **Cross-domain nonsense** (philosophy concept matched to an empirical claim) | Explicit rejection path; stance sets; "show weak" hidden by default |
| **Concept fragmentation**, worsened by bilingualism: `concepts.name` is UNIQUE, so "Double Movement" and "Doble Movimiento" are two concepts forever | Recommended cleanup before the link layer multiplies the error — canonical bilingual concept vocabulary |
| **Cost drift** from ambient linking | Vector pre-filter before any LLM call; only `drafting` works; caching |
| **Silent staleness** | `stale` flag + "re-analyse" prompt; no auto-overwrite of confirmed rows |
| **Privacy** | Claims/annotations are sent to the generation provider (as enrichment already does); documents stay local |

---

## Appendix A — two worked dossiers

### A.1 Empirical argument

> *"Violence is closely related to government abandonment."*

```
mode: empirical
state absence → increases → gang violence · Ecuador · since 2010

CONTRADICTS (2)
  [paper B · 2019 · panel · LatAm]
    "…the coefficient on state presence is indistinguishable from zero once
     cartel rivalry is included."   p.22
    why it bites: a competing causal mechanism, same level of analysis
    strength ▮▮▮▮▯   confidence 0.81

  [paper C · 2016 · ethnography · Medellín]
    state arrived, violence persisted
    why it does not refute you: different level of analysis — but it bounds
    what "arrival" can mean
    strength ▮▮▯▯▯   confidence 0.64

QUALIFIES (3)   e.g. same direction only in urban peripheries with a criminal economy
MECHANISMS (1)  absence → no territorial monopoly → armed governance
SUPPORTS (4)    e.g. [your paper on the Ecuadorian state crisis, 2026] p.14
```

### A.2 Conceptual argument (interpretive essay)

> *"What Ecuador calls 'state absence' is better understood as outsourced
> sovereignty — the state did not fail to arrive; it arrived through
> intermediaries."*

```
mode: conceptual
concepts: state sovereignty · territorial control · delegation
contrast: "absence" vs "delegated presence"
lineage: state theory · Latin American state formation

GROUNDS (3)
  [Pensamiento latinoamericano] the state that never achieved a monopoly over
  territory · quote · p.41

RIVALS (2)  ⚠ 1 unaddressed
  [paper B] explains violence through criminal-market competition, not the form
  of the state · why it bites: a different causal story for the same outcome

REFRAMES (1)
  [paper E] re-describes "absence" as fragmented, contested presence
  → close to your thesis: do you extend it or differ from it?

ILLUSTRATES (2)   [your Ecuador state-crisis paper] p.14 · your highlight
COMPLICATES (1)   ethnography where intermediaries act with autonomy
CRITIQUES (1)     argues "delegation" smuggles in a state-centric view
```

---

## Appendix B — quick glossary

| Word | Meaning |
|---|---|
| **Work** | What you are writing (tweet/essay/paper/book/note) |
| **Argument** | A proposition you assert; one row in a work's outline |
| **Claim** | A proposition extracted from a source (paper + quote + page) |
| **Evidence link** | A judged relation between an argument and a claim/annotation |
| **Stance** | The nature of that relation (10 values, 2 families) |
| **Mode** | The register of an argument: empirical / conceptual / historical / normative / mixed |
| **Addressed** | Evidence you have cited or marked as engaged with |
| **Contested** | You have unaddressed opposition |
| **Scope mode** | `project` / `balanced` (default) / `explore` |
| **Ambient link** | Evidence added automatically after a new paper is enriched |
