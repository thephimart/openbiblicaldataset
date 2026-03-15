# Canonical Reference Data

This document clarifies the canonical reference collections that form the
dataset backbone. It restates schema requirements without adding new ones.

## Canonical Collections

The following collections are canonical reference structures:

- `languages.json`
- `books.json`
- `chapters.json` (optional)
- `verses.json`
- `traditions.json`
- `sources.json`
- `strongs.json` (optional)

Each file SHOULD contain a JSON array of entities of a single type.

## Coverage Rules

From the schema:

- Every referenced `Book.book_id` MUST exist in `books.json`.
- Every referenced `Language.language_id` MUST exist in `languages.json`.
- If `Chapter` entities are present, they MUST be consistent with `Verse`
  identifiers.
- `Verse` entities define canonical reference locations and MUST NOT contain
  textual content.

## Ordering Guidance

For deterministic builds:

- `books.json` SHOULD be ordered by `canon_order`.
- `chapters.json` SHOULD be ordered by `(book_id, chapter)`.
- `verses.json` SHOULD be ordered by `(book_id, chapter, verse)`.

## Strong's Entries

`strongs.json` is OPTIONAL and SHOULD be used when `Lemma.strongs_id` values are
present. If used, each `strongs_id` MUST be unique within the dataset.
