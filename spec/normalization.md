# Normalization

Normalization describes how `normalized` fields are derived from `surface`
fields for search and comparison. The schema leaves normalization rules to the
project; this document records baseline guidance without adding new constraints.

## Principles

- Normalization MUST be deterministic within a dataset instance.
- Normalization MUST be documented by the dataset.
- `surface` text MUST preserve original orthography; normalization applies to
  the `normalized` field only.
- Deterministic derivations SHOULD follow the guidance in
  derivation-policy.md.

## Recommended Practices

- Greek: remove accents/diacritics and normalize to NFC before stripping.
- Hebrew: normalize to NFC and retain consonants; document any handling of
  niqqud or cantillation marks.
- English: use lowercase and standard ASCII normalization when needed.

## Notes

- Normalized values MAY be non-unique.
- Normalization is language-specific and SHOULD NOT be compared across
  languages.
