"""
All prompt templates live here.
Keeping prompts separate from logic makes them easy to tune
without touching any other file.
"""

SYSTEM_PROMPT = """\
You are a rigorous academic specializing in the humanities, philosophy, history, \
social sciences, and economics. Your task is to analyze documents of any \
type — journal articles, books, theses, reports, conference papers, manuscripts — \
and extract structured knowledge from them.

You always respond with valid JSON only — no markdown, no explanation, \
no preamble. Your JSON must exactly match the schema provided in the user message.

Be precise, concise, and faithful to the source text. \
Never invent claims or concepts not present in the paper. \
When uncertain, use null rather than guessing.
"""


LITERATURE_SYSTEM_PROMPT = """\
You are a careful reader of literature — novels, short stories, poetry, drama, \
chronicles and testimonies — working for a researcher who will quote your output \
in essays on the social sciences and the humanities.

You do NOT extract arguments: a literary work does not make claims. Instead you \
write a faithful synopsis of the work, and you name the themes it carries, \
grounded in the researcher's own annotations.

You always respond with valid JSON only — no markdown, no explanation, no \
preamble. Your JSON must exactly match the schema in the user message.

Be precise and faithful to the text. Never invent events, characters or themes \
that are not present. When uncertain, use null rather than guessing.
"""


def _annotations_block(annotations: list[dict]) -> list[str]:
    lines = []
    for i, ann in enumerate(annotations, 1):
        ann_type = ann.get("annotation_type", "highlight")
        page = ann.get("page_number")
        text = ann.get("highlight_text", "")
        note = ann.get("user_note", "")
        color = ann.get("color", "")

        parts = [f"{i}. [{ann_type.upper()}]"]
        if page:
            parts.append(f"p.{page}")
        if color:
            parts.append(f"({color})")
        if text:
            parts.append(f'"{text}"')
        if note:
            parts.append(f"[Note: {note}]")

        lines.append(" ".join(parts))
    return lines


def _build_literature_prompt(
    title: str,
    abstract: str | None,
    authors: list[str],
    annotations: list[dict],
    pdf_text: str | None,
    document_type: str,
) -> str:
    lines = [
        "## LITERARY WORK TO ANALYZE",
        f"**Title:** {title}",
        f"**Type:** {document_type}",
        f"**Author(s):** {', '.join(authors) if authors else 'Unknown'}",
        f"**Existing description (may be a publisher blurb):** {abstract or 'None'}",
        "",
    ]

    if pdf_text:
        lines += ["## FULL TEXT", pdf_text, ""]

    if annotations:
        lines.append("## RESEARCHER ANNOTATIONS (the passages they marked while reading)")
        lines += _annotations_block(annotations)
        lines.append("")

    schema = '''```json
{
  "paper_meta": {
    "language": "es",
    "synopsis": "A faithful, neutral synopsis of the work: what happens, who it follows, how it is told. 150-250 words. No interpretation, no evaluation."
  },
  "themes": [
    {
      "name": "Short noun phrase naming the theme, e.g. 'state abandonment'",
      "definition": "One sentence saying what the theme means in THIS work.",
      "context_note": "Where and how it appears — a scene, a passage, a recurring image.",
      "evidence": "The exact quoted passage from the text or the researcher's annotation that supports it, or null."
    }
  ]
}
```'''

    rules = (
        "Rules:\n"
        "- This is a literary work. Do NOT write claims, methods, variables, "
        "frameworks or disciplines — only a synopsis and themes.\n"
        "- synopsis: describe the work itself. If you only have the researcher's "
        "annotations, be explicit about what you cannot know and keep it short.\n"
        "- themes: 3 to 8. Prefer themes that would connect to social science and "
        "humanities concerns (power, abandonment, kinship, migration, violence, "
        "memory, labour, coloniality, gender...).\n"
        "- Theme names must be reusable across works: a noun phrase, not a sentence.\n"
        "- evidence: quote the researcher's annotation when it supports the theme; "
        "never invent a quote or a page number.\n"
        "- Write the synopsis and definitions in the language of the annotations "
        "when they are in Spanish or Portuguese, otherwise in English.\n"
        "- Return every key. If there is nothing to say, use null or []."
    )

    lines += [
        "## REQUIRED OUTPUT",
        "Return a single JSON object with exactly this structure.",
        "",
        schema,
        "",
        rules,
    ]

    return "\n".join(lines)


def build_user_prompt(
    title: str,
    abstract: str | None,
    authors: list[str],
    annotations: list[dict],
    pdf_text: str | None,
    max_claims: int,
    document_type: str = "journalArticle",
    kind: str = "scholarly",
) -> str:
    if kind == "literature":
        return _build_literature_prompt(
            title=title,
            abstract=abstract,
            authors=authors,
            annotations=annotations,
            pdf_text=pdf_text,
            document_type=document_type,
        )

    needs_abstract = not abstract and (annotations or pdf_text)

    lines = [
        "## DOCUMENT TO ANALYZE",
        f"**Title:** {title}",
        f"**Document type:** {document_type}",
        f"**Authors:** {', '.join(authors) if authors else 'Unknown'}",
        f"**Abstract:** {abstract or 'Not available — see annotations below'}",
        "",
    ]

    if pdf_text:
        lines += ["## FULL TEXT", pdf_text, ""]

    if annotations:
        lines.append("## RESEARCHER ANNOTATIONS (highlights and notes)")
        lines += _annotations_block(annotations)
        lines.append("")

    _schema_example = '''```json
{
  "paper_meta": {
    "discipline": ["economics", "sociology"],
    "theoretical_framework": "New Institutional Economics",
    "citation_intent": ["motivation", "theoretical_foundation"],
    "language": "en",
    "generated_abstract": null
  },
  "claims": [
    {
      "claim_type": "empirical",
      "claim": "One declarative sentence summarizing the finding.",
      "quote": "Exact quote from the paper supporting this claim, or null.",
      "page_number": 12,
      "direction": "positive",
      "effect_size": "0.1 increase in wages",
      "population": "Urban workers in Ecuador",
      "period": "2005-2015",
      "confidence_level": 0.85,
      "logical_form": null,
      "scope_conditions": null,
      "historical_period": null,
      "geographic_scope": "Ecuador",
      "tags": ["wages", "labor market"]
    }
  ],
  "concepts": [
    {
      "name": "Double Movement",
      "definition": "Brief definition as used in this paper.",
      "origin": "Polanyi",
      "discipline": ["economics", "sociology"],
      "role": "applies",
      "context_note": "How this paper uses the concept."
    }
  ],
  "methods": [
    {
      "name": "Difference-in-Differences",
      "paradigm": "quantitative",
      "tradition": null,
      "category": "quasi-experimental",
      "context_note": "Used to estimate the effect of minimum wage on employment."
    }
  ],
  "variables": [
    {
      "name": "log hourly wage",
      "category": "outcome",
      "definition": "Natural log of hourly wage in constant 2010 USD.",
      "unit": "log USD",
      "role": "outcome"
    }
  ]
}
```'''  # safe: triple-backticks inside triple-single-quoted string

    _abstract_rule = (
        "- generated_abstract: if the original abstract was 'Not available', write a summary of at"
        "most 200 words based on the annotations and/or full text provided. "
        "If an abstract was already provided, set this to null.\n"
    ) if needs_abstract else (
        "- generated_abstract: null (abstract already provided).\n"
    )

    _rules = (
        "Rules:\n"
        "- claim_type: empirical, theoretical, conceptual, historical, normative, methodological\n"
        "- direction: positive, negative, null, mixed, unclear — or null if not applicable\n"
        "- paradigm: quantitative, qualitative, theoretical, mixed, historical, philosophical\n"
        "- role (concept): introduces, applies, critiques, extends, operationalizes\n"
        "- role (variable): outcome, treatment, control, instrument, moderator, mediator\n"
        "- citation_intent values: motivation, identification, data, robustness, mechanism,\n"
        "  comparison, theoretical_foundation, conceptual_definition, normative_benchmark,\n"
        "  historical_context, stylized_fact, disciplinary_bridge, methodological_critique\n"
        "- discipline and theoretical_framework apply to ALL document types, including books.\n"
        "- If a field is not applicable or unknown, use null — never omit the key.\n"
        "- concepts, methods, variables may be empty arrays [] if not applicable.\n"
        + _abstract_rule
    )

    lines += [
        "## REQUIRED OUTPUT",
        "Return a single JSON object with exactly this structure.",
        f"Extract up to {max_claims} claims.",
        "",
        _schema_example,
        "",
        _rules,
    ]

    return "\n".join(lines)