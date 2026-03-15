# Validation Checklist

This document provides a validation checklist derived from the schema. It does
not add new requirements.

## Identifier Rules

- IDs MUST be ASCII and match `[a-zA-Z0-9._-]`.
- IDs MUST be unique within their entity type.
- IDs MUST be stable and MUST NOT be reused within a dataset instance.
- Dataset instances MUST include the dataset descriptor at
  `data/core/dataset.json`.

## Referential Integrity

- All foreign keys MUST reference existing entities.
- `Verse.book_id` MUST match the book portion of `verse_id`.
- If `Chapter` entities exist, `Verse.chapter_id` and `Chapter.chapter_id`
  MUST align with `verse_id`.
- `Word.text_id` MUST reference a valid `TextSource`.
- `Morpheme.word_id` MUST reference a valid `Word`.
- `Morpheme.lemma_id` MUST reference a valid `Lemma` of the same language.
- `Alignment` MUST reference valid morphemes and text sources.

## Position Integrity

- `position` MUST start at 1 and be positive.
- `(verse_id, text_id, position)` MUST be unique per entity type.
- Word positions MUST be contiguous within each verse and text.
- Morpheme positions MUST follow the verse reading order.
- Position sequences MUST be strictly increasing by 1.

For partial/example datasets, completeness assumptions (e.g., contiguous
canon ordering across all books) SHOULD be treated as warnings, not errors.

## Alignment Constraints

- `source_text_id` and `target_text_id` MUST be different.
- `alignment.verse_id` MUST match both morpheme verse IDs.
- Confidence MUST be in `[0.0, 1.0]`.
- `alignment_group_id` identifies a relationship and MAY be shared across multiple
  records within the same `(verse_id, source_text_id, target_text_id)` scope.
- Records sharing an `alignment_group_id` SHOULD use consistent
  `alignment_type` and `confidence`.

## Optional Entities

If `Token` entities are present:

- punctuation tokens MUST NOT reference `word_id` or `morpheme_id`.
- token positions MUST be unique within `(verse_id, text_id)`.
