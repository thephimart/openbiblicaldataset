# Alignment Guidance

This document summarizes alignment expectations described in the schema.
It does not add new requirements.

## Scope

- Alignments MUST occur within a verse.
- Alignments are directional from `source_text_id` to `target_text_id`.
- Cross-verse alignment MUST NOT be used in schema v0.2.0 datasets.

## Granularity

- Alignments operate at the morpheme level.
- TextSources lacking Morpheme entities MUST NOT participate in alignments.
- Derivations used to create morphemes SHOULD be documented when applicable
  (see derivation-policy.md).

## Many-to-Many

- Many-to-many alignments SHOULD be represented by multiple alignment records.
- Use `alignment_group_id` to group phrase-level alignments when needed (SHOULD).

## Confidence

- Confidence values MUST be in the range [0.0, 1.0] and are ordinal indicators.
- Confidence values SHOULD be serialized with at most two decimal places.

## Alignment Types

Common values include:

```
translation
semantic
note
paraphrase
functional
grammatical
none
```

`none` indicates the referenced morphemes were evaluated and determined to
have no direct translational or lexical correspondence. It represents an
explicit absence of alignment, not missing data.
The referenced morphemes SHOULD represent the closest structural
correspondence within the verse.
