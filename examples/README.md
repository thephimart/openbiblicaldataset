# Examples

This directory contains non-normative, schema-aligned example datasets derived from real textual sources.

These examples are intended for demonstration, testing, validation, and tooling development.

They illustrate how the schema is applied in practice but do not constitute an official or complete corpus.

Examples are not normative specifications and must not be treated as authoritative data releases.

## Scope

Each example provides a fully structured dataset for a limited portion of the canon (typically one or two chapters), including tokens, lemmas, alignments, and metadata as defined by the schema.

Examples are designed to be reproducible from publicly documented sources using deterministic processing pipelines.

## Current Examples

- `gen1_jhn1/` — Genesis 1 (Hebrew) and John 1 (Greek) with English (KJV 1769), including Hebrew/English and Greek/English morpheme alignments.

## Purpose

These datasets are provided to:

- Demonstrate real-world schema usage
- Support validator and pipeline development
- Enable experimentation and integration testing
- Provide reference material for implementers
- Illustrate alignment and annotation structures

They are not intended to represent the complete dataset or a canonical release.

Future examples may be added as development progresses.

## Known Limitations

- Source-side alignment is complete: every Hebrew (690/690) and Greek
  (826/826) morpheme has an alignment record.
- English target-side alignment is partial. In `gen1_jhn1`, the John 1
  Greek/English alignments cover 773 of 1006 English morphemes (77%). The
  unaligned English words are mostly function words the KJV adds over the
  Greek (verb-embedded subjects, case-marked "of"/"unto", auxiliaries), plus
  English idiom/particle words that a single Greek word renders in several
  English words ("taketh away", "the next day", "bare witness") and a small
  set of content words stranded by the first-match-wins matcher. Some
  `none`-type pairings are structurally closest rather than semantically
  exact (notably G3588 articles). See the main README and the project
  backlog for the recovery plan.

---
