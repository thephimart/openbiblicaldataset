# Dataset Descriptor

This document describes how to record dataset-level identity metadata as
REQUIRED by the schema. It does not add new requirements beyond
[schema.md](./schema.md).

## Required Fields (Schema)

The schema defines the following dataset identity fields:

```
dataset_id: UUID (REQUIRED)
dataset_name: string (optional)
dataset_version: string (optional)
parent_dataset_id: UUID (optional)
build_timestamp: ISO 8601 datetime (optional)
dataset_license: string (optional)
dataset_copyright: string (optional)
dataset_publisher: string (optional)
dataset_url: string (optional)
```

## Descriptor Location

The dataset descriptor MUST be stored at the canonical path, relative to the
dataset root:

```
data/core/dataset.json
```

This file defines the identity of the dataset instance and is required for
correct interpretation of the corpus.

Normative dataset identity fields MUST appear only in this file.
Conforming implementations MUST treat `dataset.json` as authoritative when
conflicts occur with other metadata.

Additional descriptive metadata MAY be provided in separate files
(e.g., `dataset-metadata.json` at repository root). Such files are
informational and MUST NOT contradict the descriptor.

## Serialization

- Metadata SHOULD be stored as a single JSON object.
- UTF-8 encoding and LF (`\n`) line endings SHOULD be used.
- Timestamps SHOULD use ISO 8601 format with UTC timezone, consistent with the
  schema guidance for timestamps.

## Dataset Instance Identity

- Each dataset instance MUST have a globally unique `dataset_id`.
- `dataset_id` values MUST NOT be reused across independent dataset instances,
  even if content is identical.
- A dataset instance MAY include a subset of canonical books.
- If multiple dataset instances exist, each instance SHOULD have its own
  dataset root and unique `dataset_id`.

## Field Notes

- `dataset_version` identifies the version of the dataset instance according to
  the publisher’s versioning scheme and is independent of `schema_version`.
- `parent_dataset_id` identifies the dataset instance from which this dataset
  was derived, if applicable.
