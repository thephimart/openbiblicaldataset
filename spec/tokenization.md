# Tokenization and Segmentation

This document captures the project’s segmentation guidance consistent with the
schema. It does not introduce new requirements.

## Word vs. Token

- Word entities represent lexical words and MUST NOT include punctuation.
- Token entities are optional legacy units used for punctuation or historical
  corpora.
- New datasets SHOULD prefer Word and Morpheme; Token is legacy-only.
- Deterministic segmentation rules SHOULD be documented when derivations are
  applied (see derivation-policy.md).

## Punctuation Handling

If Token entities are used:

- Punctuation MUST be represented as separate tokens.
- Tokens with `token_type = punctuation` MUST NOT link to Word or Morpheme.
- Token positions are independent of Word and Morpheme positions.

## Word Segmentation

- Segmentation follows the conventions of the specific TextSource.
- For scripts without whitespace-delimited words, segmentation is editorial and
  SHOULD remain consistent within a TextSource.
  - Examples include Chinese, Japanese, Thai, and Lao.
  - The segmentation approach SHOULD be documented
    (e.g., dictionary-based vs. model-based).

## Morpheme Segmentation

- Morpheme segmentation is optional but SHOULD be preferred for Hebrew and Greek.
- `position_in_word` SHOULD be contiguous within a word when present.

## Script-Specific Punctuation Guidance

- Full-width punctuation in CJK scripts MUST be treated as punctuation tokens
  when Token entities are used (e.g., `。` `，` `、` `；` `？` `！` `「」` `『』`
  `《》`).
- Word surfaces MUST NOT include punctuation even when punctuation is
  attached typographically in the source.
- Orthographic marks intrinsic to the script (as defined by the TextSource)
  are not considered punctuation and MAY remain in word surfaces.

## Examples (CJK)

```
他對你說話。
```

Tokenization with tokens:

```
他 | 對 | 你 | 說話 | 。
```
