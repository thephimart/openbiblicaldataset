# Data Layout

This document summarizes the recommended file layout described in the schema.
It does not introduce new requirements beyond
[schema.md](./schema.md).

## Goals

- Deterministic, diff-friendly serialization
- Clear separation between canonical reference structures and text-specific data
- Simple partitioning for scalability

## Recommended Layout

```
data/
  core/
       languages.json
       books.json
       chapters.json          # optional
       verses.json
       traditions.json
       sources.json
       strongs.json           # optional
       dataset.json           # normative dataset descriptor

  texts/
       <language_id>/         # e.g., heb, grc, eng
          <text_id>/
              words.json
              morphemes.json
              tokens.json      # optional (legacy)
              verse_text.json  # optional helper

  lemmas/
       lemmas_<language_id>.json

  alignments/
       <source_text_id>-<target_text_id>.json
```

## Notes

- `core/` holds canonical reference entities that are text-independent.
- `dataset.json` defines the dataset instance identity and is required for
  schema conformance.
- `texts/` holds text-specific annotations scoped to a `text_id`.
- `lemmas/` is partitioned by language to prevent cross-language collisions.
- `alignments/` is keyed by text source pairs, not language pairs.
- Partitioning by book/chapter/text source is allowed as long as referential
  integrity and identifier stability are preserved.

## Serialization Conventions

- Each file SHOULD contain a single entity type serialized as a JSON array of
  objects.
- Ordering SHOULD follow deterministic rules in the schema to keep diffs stable.
- UTF-8 encoding, LF line endings, and NFC normalization SHOULD be used
  consistently with schema guidance.
