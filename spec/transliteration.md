# Transliteration Standard

This document records the project transliteration conventions used to construct
deterministic lemma identifiers. It aligns with the schema guidance and does not
modify schema requirements.

## Standard

The project uses SBL transliteration as the default standard:

- Greek: SBL Greek transliteration
- Hebrew: SBL Hebrew transliteration

This matches the schema recommendation and promotes deterministic lemma IDs.

## Determinism Rules

- Use a single transliteration scheme per language within a dataset instance.
- Avoid mixing schemes across files or text sources.
- If a lemma lacks a Strong's ID, omit the Strong's component from the lemma ID.
- If two lemmas would otherwise collide, append a numeric disambiguator.
- Transliteration SHOULD be generated deterministically from lemma surface
  forms using the declared standard.

## Documentation

If an alternate scheme is needed for a specific dataset instance, document
the chosen scheme and its scope clearly in the dataset descriptor or
informational metadata.
