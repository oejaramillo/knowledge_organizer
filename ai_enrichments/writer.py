"""
Writes parsed AI output to PostgreSQL.
All writes are idempotent — safe to re-run.

Two profiles share the pipeline:

* **scholarly** — summary, claims, concepts, methods, variables, framework.
* **literature** — a synopsis plus themes. A literary work does not argue, so no
  claims, methods or variables are produced for it.
"""

from zotero_sync.db import get_db_connection
from .parser import (
    clean_paper_meta,
    clean_claim,
    clean_concept,
    clean_method,
    clean_theme,
    clean_variable,
)


def write_enrichment(
    paper_id: str,
    parsed: dict,
    has_abstract: bool = True,
    kind: str = "scholarly",
) -> dict:
    if kind == "literature":
        return _write_literature(paper_id, parsed)

    meta      = clean_paper_meta(parsed.get("paper_meta", {}))
    claims    = [clean_claim(c)    for c in parsed.get("claims",    []) if c.get("claim")]
    concepts  = [clean_concept(c)  for c in parsed.get("concepts",  []) if c.get("name")]
    methods   = [clean_method(m)   for m in parsed.get("methods",   []) if m.get("name")]
    variables = [clean_variable(v) for v in parsed.get("variables", []) if v.get("name")]

    generated_abstract = meta.get("generated_abstract") if not has_abstract else None

    with get_db_connection() as conn:
        with conn.cursor() as cur:

            # ── 1. Update paper metadata ───────────────────────────────────
            if generated_abstract:
                cur.execute(
                    """
                    UPDATE papers SET
                        abstract              = %s,
                        discipline            = %s,
                        theoretical_framework = %s,
                        citation_intent       = %s,
                        language              = %s,
                        status                = 'processed',
                        updated_at            = NOW()
                    WHERE paper_id = %s
                    """,
                    (
                        generated_abstract,
                        meta["discipline"] or None,
                        meta["theoretical_framework"],
                        meta["citation_intent"] or None,
                        meta["language"],
                        paper_id,
                    ),
                )
            else:
                cur.execute(
                    """
                    UPDATE papers SET
                        discipline            = %s,
                        theoretical_framework = %s,
                        citation_intent       = %s,
                        language              = %s,
                        status                = 'processed',
                        updated_at            = NOW()
                    WHERE paper_id = %s
                    """,
                    (
                        meta["discipline"] or None,
                        meta["theoretical_framework"],
                        meta["citation_intent"] or None,
                        meta["language"],
                        paper_id,
                    ),
                )

            # ── 2. Insert claims ───────────────────────────────────────────
            # `claims` has no natural unique key, so idempotency is enforced with
            # a NOT EXISTS guard on (paper_id, claim): re-running --force never
            # duplicates the claims that are already stored for the paper.
            claim_ids = []
            for c in claims:
                cur.execute(
                    """
                    INSERT INTO claims (
                        paper_id, claim_type, claim, quote,
                        page_number, direction, effect_size,
                        population, period, confidence_level,
                        logical_form, scope_conditions,
                        historical_period, geographic_scope, tags
                    )
                    SELECT
                        %s, %s, %s, %s,
                        %s, %s, %s,
                        %s, %s, %s,
                        %s, %s,
                        %s, %s, %s
                    WHERE NOT EXISTS (
                        SELECT 1 FROM claims
                        WHERE paper_id = %s AND claim = %s
                    )
                    RETURNING claim_id
                    """,
                    (
                        paper_id,
                        c["claim_type"],
                        c["claim"],
                        c["quote"],
                        c["page_number"],
                        c["direction"],
                        c["effect_size"],
                        c["population"],
                        c["period"],
                        c["confidence_level"],
                        c["logical_form"],
                        c["scope_conditions"],
                        c["historical_period"],
                        c["geographic_scope"],
                        c["tags"] or None,
                        paper_id,
                        c["claim"],
                    ),
                )
                row = cur.fetchone()
                if row:
                    claim_ids.append(row["claim_id"])

            # ── 3. Upsert concepts + link to paper ─────────────────────────
            for concept in concepts:
                cur.execute(
                    """
                    INSERT INTO concepts (name, definition, origin, discipline)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (name) DO UPDATE SET
                        definition = COALESCE(EXCLUDED.definition, concepts.definition),
                        origin     = COALESCE(EXCLUDED.origin,     concepts.origin),
                        discipline = COALESCE(EXCLUDED.discipline,  concepts.discipline)
                    RETURNING concept_id
                    """,
                    (
                        concept["name"],
                        concept["definition"],
                        concept["origin"],
                        concept["discipline"] or None,
                    ),
                )
                concept_id = cur.fetchone()["concept_id"]

                cur.execute(
                    """
                    INSERT INTO paper_concepts (paper_id, concept_id, role, context_note)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (paper_id, concept_id, role) DO UPDATE SET
                        context_note = EXCLUDED.context_note
                    """,
                    (paper_id, concept_id, concept["role"], concept["context_note"]),
                )

            # ── 4. Upsert methods + link to paper ──────────────────────────
            for method in methods:
                cur.execute(
                    """
                    INSERT INTO methods (name, paradigm, tradition, category)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (name) DO UPDATE SET
                        paradigm  = COALESCE(EXCLUDED.paradigm,  methods.paradigm),
                        tradition = COALESCE(EXCLUDED.tradition, methods.tradition),
                        category  = COALESCE(EXCLUDED.category,  methods.category)
                    RETURNING method_id
                    """,
                    (
                        method["name"],
                        method["paradigm"],
                        method["tradition"],
                        method["category"],
                    ),
                )
                method_id = cur.fetchone()["method_id"]

                cur.execute(
                    """
                    INSERT INTO paper_methods (paper_id, method_id, context_note)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (paper_id, method_id) DO UPDATE SET
                        context_note = EXCLUDED.context_note
                    """,
                    (paper_id, method_id, method["context_note"]),
                )

            # ── 5. Upsert variables + link to paper ────────────────────────
            for variable in variables:
                cur.execute(
                    """
                    INSERT INTO variables (name, category, definition, unit)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (name) DO UPDATE SET
                        definition = COALESCE(EXCLUDED.definition, variables.definition),
                        unit       = COALESCE(EXCLUDED.unit,       variables.unit)
                    RETURNING variable_id
                    """,
                    (
                        variable["name"],
                        variable["category"],
                        variable["definition"],
                        variable["unit"],
                    ),
                )
                variable_id = cur.fetchone()["variable_id"]

                cur.execute(
                    """
                    INSERT INTO paper_variables (paper_id, variable_id, role)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (paper_id, variable_id, role) DO NOTHING
                    """,
                    (paper_id, variable_id, variable["role"]),
                )

        conn.commit()

    return {
        "claims":    len(claim_ids),
        "concepts":  len(concepts),
        "methods":   len(methods),
        "variables": len(variables),
        "themes":    0,
    }


def _write_literature(paper_id: str, parsed: dict) -> dict:
    """Write the literary profile: a synopsis and theme links, nothing else."""
    meta   = clean_paper_meta(parsed.get("paper_meta", {}))
    themes = [clean_theme(t) for t in parsed.get("themes", []) if t.get("name")]

    synopsis = meta.get("synopsis")

    with get_db_connection() as conn:
        with conn.cursor() as cur:

            # ── 1. Synopsis + language ─────────────────────────────────────
            # A literary work always gets a synopsis, even when Zotero already
            # carries a publisher blurb: the blurb is marketing copy, the
            # synopsis is what the researcher needs. Only overwrite when the
            # model actually produced one.
            if synopsis:
                cur.execute(
                    """
                    UPDATE papers SET
                        abstract   = %s,
                        language   = %s,
                        status     = 'processed',
                        updated_at = NOW()
                    WHERE paper_id = %s
                    """,
                    (synopsis, meta["language"], paper_id),
                )
            else:
                cur.execute(
                    """
                    UPDATE papers SET
                        language   = %s,
                        status     = 'processed',
                        updated_at = NOW()
                    WHERE paper_id = %s
                    """,
                    (meta["language"], paper_id),
                )

            # ── 2. Themes, reusing the concept vocabulary ──────────────────
            # `role = 'theme'` is what marks a literary link. Names are unique in
            # `concepts`, so a theme shared with another work is reused rather
            # than duplicated — that is the point of putting them here.
            for theme in themes:
                cur.execute(
                    """
                    INSERT INTO concepts (name, definition)
                    VALUES (%s, %s)
                    ON CONFLICT (name) DO UPDATE SET
                        definition = COALESCE(EXCLUDED.definition, concepts.definition)
                    RETURNING concept_id
                    """,
                    (theme["name"], theme["definition"]),
                )
                concept_id = cur.fetchone()["concept_id"]

                cur.execute(
                    """
                    INSERT INTO paper_concepts (paper_id, concept_id, role, context_note)
                    VALUES (%s, %s, 'theme', %s)
                    ON CONFLICT (paper_id, concept_id, role) DO UPDATE SET
                        context_note = EXCLUDED.context_note
                    """,
                    (paper_id, concept_id, theme["context_note"]),
                )

        conn.commit()

    return {
        "claims":    0,
        "concepts":  0,
        "methods":   0,
        "variables": 0,
        "themes":    len(themes),
    }