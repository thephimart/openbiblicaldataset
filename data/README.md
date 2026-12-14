# Data Directory

⚠️ **Status: Structural Placeholder — No complete dataset is included.**

This directory defines the canonical layout for dataset files as specified by
[/spec/schema.md](/spec/schema.md).

## Current State

The repository does **not yet contain a fully built dataset**.

Files present here are structural placeholders intended to:

* Document the expected organization of a complete dataset
* Support tooling and schema development
* Enable future dataset builds to be committed without restructuring

The remaining placeholder files should not be interpreted as valid
data. One exception: `core/books.json` now contains the populated
canonical 66-book registry (39 OT + 27 NT, canonical order) prepared
for dataset production. It is canonical reference metadata, not
corpus content; this directory still does not contain a complete
dataset.

## Example Outputs

Validated example data generated from real source texts is provided in:

```
/examples/
```

These examples demonstrate the intended structure and content of a
schema-conformant dataset.

## Dataset Build Status

Scripts in `/scripts/` currently support example generation and are
**not yet validated for full-scale dataset construction**.

A complete dataset release will occur only after:

* Full ingestion pipeline development
* End-to-end build testing
* Schema validation against the complete corpus
* Licensing verification

## Future Releases

The first official dataset release (planned as v0.1.0) will be published
after a successful full build and validation.

## Schema Authority

All structures in this directory are governed by:

[spec/schema.md](/spec/schema.md)
