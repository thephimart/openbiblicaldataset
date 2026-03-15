# Derivation Policy (Non-Normative)

Status: Non-normative supplemental guidance.
This document does not modify schema requirements.
Applies to schema v0.2.0.

This document defines project guidance for deterministic, reproducible
derivations used to build datasets. It is non-normative and does not add
new requirements beyond the locked schema.

## Policy Statement

Dataset content SHOULD be derived from authoritative sources (e.g., published
critical texts, lexicons, or publicly available corpora) or deterministic
transformations thereof. Transformations SHOULD be reproducible, documented,
and non-interpretive.

## Allowed Derivations (Guidance)

- Deterministic normalization (see normalization.md)
- Deterministic transliteration for lemma identifiers (see transliteration.md)
- Deterministic segmentation/tokenization rules (see tokenization.md)
- Integration of authoritative open lexical resources when mapping is
  reproducible and documented.

## Disallowed Derivations (Guidance)

- Guesswork or manual annotation without provenance
- Heuristic tagging without validation or documentation
- Interpretive or theological enrichment

## Documentation Expectations (Guidance)

- Dataset-specific derivations SHOULD be recorded in a human-readable
  document such as DERIVATION.md at the repository root.
- Machine-readable metadata MAY reference derivation tooling and versions
  where supported by the schema.

## Examples (Informational)

- Transliteration SHOULD be generated deterministically from lemma surface
  forms using a declared standard (e.g., SBL).
- If a source provides multi-word markup containers, a dataset MAY split
  surfaces into orthographic words using a documented, deterministic rule.
