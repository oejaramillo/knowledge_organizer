-- ============================================================================
-- 003 — Literature works
-- ============================================================================
-- Not every item in the library argues. A novel, a poem or a chronicle does not
-- make claims; it carries themes and passages. This migration adds the minimum
-- needed to tell the two apart and to store what literature actually yields:
--
--   1. `papers.kind`            — scholarly (default) | literature
--   2. `paper_concepts.role`    — gains 'theme', so themes reuse the concept
--                                 vocabulary instead of fragmenting into a
--                                 separate free-text column
--   3. `claims.origin`          — 'ai' | 'manual', so switching a work's kind
--                                 can drop generated claims without ever
--                                 touching the ones written by hand
--
-- Idempotent: safe to re-run.
-- ============================================================================


-- ── 1. Scholarly vs literary ────────────────────────────────────────────────
ALTER TABLE papers ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'scholarly';

ALTER TABLE papers DROP CONSTRAINT IF EXISTS papers_kind_check;
ALTER TABLE papers
    ADD CONSTRAINT papers_kind_check CHECK (kind IN ('scholarly', 'literature'));

COMMENT ON COLUMN papers.kind IS
    'scholarly = argues (claims, framework, discipline); '
    'literature = does not argue (synopsis + themes only).';


-- ── 2. Themes reuse concepts ────────────────────────────────────────────────
ALTER TABLE paper_concepts DROP CONSTRAINT IF EXISTS paper_concepts_role_check;
ALTER TABLE paper_concepts
    ADD CONSTRAINT paper_concepts_role_check CHECK (role IN (
        'introduces', 'applies', 'critiques', 'extends', 'operationalizes',
        'theme'
    ));


-- ── 3. Claim provenance ─────────────────────────────────────────────────────
ALTER TABLE claims ADD COLUMN IF NOT EXISTS origin TEXT NOT NULL DEFAULT 'ai';

ALTER TABLE claims DROP CONSTRAINT IF EXISTS claims_origin_check;
ALTER TABLE claims
    ADD CONSTRAINT claims_origin_check CHECK (origin IN ('ai', 'manual'));

COMMENT ON COLUMN claims.origin IS
    'ai = extracted by the enrichment pipeline, manual = written by the user. '
    'Only ai claims are removed when a work changes kind.';
