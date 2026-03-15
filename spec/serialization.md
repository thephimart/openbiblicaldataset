# Serialization and Determinism

This document captures deterministic serialization guidance consistent with the
schema. It does not introduce new requirements.

## Encoding

- UTF-8 encoding SHOULD be used.
- LF (`\n`) line endings SHOULD be used.
- Unicode NFC normalization SHOULD be used.

## File Structure

- One entity type per file SHOULD be used.
- JSON arrays of objects for entity collections SHOULD be used.
- Deterministic ordering within each file SHOULD be used.

## Recommended Sort Orders

These follow schema guidance:

- Word: `(text_id, verse_id, position)`
- Morpheme: `(text_id, verse_id, position)`
- Alignment: `(verse_id)`
- Lemma: `(language_id, transliteration)`

Canonical ordering for verses:

```
(Book.canon_order, Chapter.chapter, Verse.verse)
```

## Numeric Precision

Where numeric serialization is specified by the schema (e.g., alignment
confidence), values SHOULD be serialized with at most two decimal places using
standard half-up rounding.

## Stability Expectations

Deterministic serialization SHOULD produce stable diffs when no semantic data
changes occur. Avoid reordering entities or reformatting without cause.
