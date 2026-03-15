# Identifier Rules

This document restates the identifier rules from the schema and adds a few
project conventions to keep IDs deterministic. When in doubt, the schema
in [schema.md](./schema.md) is authoritative.

## Core Requirements (from the Schema)

- IDs are stable, deterministic, human readable, and globally unique within a
  dataset instance.
- IDs MUST be ASCII and match `[a-zA-Z0-9._-]`.
- IDs MUST NOT be reused once assigned.
- IDs MUST NOT encode semantic interpretation.
- Book IDs use uppercase. Alignment IDs use the lowercase `align` prefix.

## Project Conventions

- TextSource IDs SHOULD be lowercase ASCII to avoid filesystem portability
  issues. This is consistent with the schema recommendation.
- Use the schema-prescribed formats verbatim for Verse, Chapter, Word, Morpheme,
  Token, Lemma, and Alignment IDs.
- When ambiguity exists for lemma transliteration, append a numeric
  disambiguator to preserve uniqueness (as allowed by the schema).

## Format Reference

```
Verse:     BOOK.CHAPTER.VERSE
Chapter:   BOOK.CHAPTER
Word:      VERSE.TEXTID.w#
Morpheme:  VERSE.TEXTID.m#
Token:     VERSE.TEXTID.t#
Lemma:     lemma.<language>.<transliteration>.<strongs_id?>
Alignment: align.<VERSE>.<source_text_id>-<target_text_id>.<number>
```

Note: `text_id` values SHOULD be lowercase ASCII. This line uses
lowercase placeholders to avoid implying uppercase text IDs.

Use the schema examples for concrete illustrations.
