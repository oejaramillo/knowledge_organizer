-- ============================================================================
-- 004 — Remove paper_parts
-- ============================================================================
-- "Parts" (chapter-level reading progress inside a single work) turned out not
-- to earn its complexity: a section of a book is simply its own work.
--
-- Removing the feature removes, in order:
--
--   1. the trigger  trg_sync_paper_is_read   (it derived papers.is_read from parts)
--   2. the function sync_paper_is_read()
--   3. the table    paper_parts              (and its index, dropped with it)
--
-- The 164 existing rows were exported first to
--   backups/paper_parts_<date>.json
--
-- `papers.is_read` / `papers.date_read` / `papers.pages_read` are untouched:
-- they are now set directly and no longer derived from anything.
--
-- Idempotent: safe to re-run, and safe if the table never existed.
-- ============================================================================

-- DROP TRIGGER ... ON <table> fails when the table is already gone, so guard it.
-- `to_regclass` resolves through search_path (no hardcoded schema), which keeps
-- this migration usable from the schema-verification tool that builds the SQL
-- into a throwaway schema.
DO $$
BEGIN
    IF to_regclass('paper_parts') IS NOT NULL THEN
        EXECUTE 'DROP TRIGGER IF EXISTS trg_sync_paper_is_read ON paper_parts';
    END IF;
END
$$;

DROP FUNCTION IF EXISTS sync_paper_is_read();

DROP TABLE IF EXISTS paper_parts;

-- The comment on papers.status (set in 002) still mentions paper_parts.
COMMENT ON COLUMN papers.status IS
    'AI enrichment state: pending (not enriched yet) or processed. '
    'Reading progress is tracked by is_read / date_read / pages_read.';
