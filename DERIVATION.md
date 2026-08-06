# Derivation Record

This document records dataset-specific derivations and transformations used
to produce the published data. It is informational and does not define schema
requirements.

This record applies to a specific dataset build. Future releases may use
different sources, tooling, or transformation rules.

## Sources

List authoritative sources and versions used to build this dataset instance.

## Transformations

Describe deterministic transformations applied to the sources. Include:

- Input source and version
- Transformation rule or algorithm
- Tooling and version (if applicable)
- Output artifacts affected

Current example build notes:

- Hebrew lemma surfaces are derived from OSHB morpheme surfaces with
  cantillation marks removed while preserving vowel points.
- dataset_id is a UUIDv5 derived from a SHA-256 digest of the built dataset
  files, so identical builds produce an identical identifier.
- build_timestamp records the source snapshot state (2026-03-14, the shared
  retrieval date of the source archives) and is therefore deterministic
  across rebuilds.

All transformations described here are deterministic given the same input
sources and tool versions.

## Build Environment (Optional)

Reproducibility may depend on the execution environment.

- Operating system
- Runtime version (e.g., Python)
- Dependency versions
- Locale and Unicode settings (if relevant)

## Limitations

Document known limitations, omissions, or partial coverage.

Lemma.gloss fields (per schema v0.2.0):

```json
{
  "gloss": ["beginning", "chief", "first", "principal thing"],
  "gloss_detail": {
    "source": "strongs",
    "raw": ["beginning", "chief(-est)", "first(-fruits, part, time)", "principal thing"],
    "expanded": ["beginning", "chief", "chief-est", "first", "first-fruits", "first-part", "first-time", "principal thing"]
  }
}
```

- **gloss**: Normalized semantic senses. Derived from raw by removing parenthetical variants (e.g., `chief(-est)` → `chief`). Deduplicated. Preserves source capitalization.
- **gloss_detail.raw**: Exact source segments from Strong's, split at top-level commas. Preserves original notation including parentheses.
- **gloss_detail.expanded**: Algorithmic expansions using pattern `BASE(-A, B)` → `BASE`, `BASE-A`, `BASE-B`. No semantic interpretation.

**Gloss Derivation Pipeline:**
1. Split Strong's gloss string at top-level commas (respecting parentheses)
2. Normalize each segment by removing parenthetical suffixes to produce `gloss`
3. Expand each segment algorithmically to produce `expanded`

Normalized gloss entries preserve the original order of the source segments.

**Known Limitations:**
- Strong's format is inconsistent; some entries contain nested parentheses, multi-line definitions, and editorial notes that the heuristic may not handle correctly.
- The cross-field consistency (gloss ⊆ expanded) is enforced as a SHOULD, not MUST, due to edge cases.
- Some gloss values may include artifacts from Strong's formatting (e.g., `+`, `see HEBREW for...`).

This approach ensures losslessness while providing both human-readable meanings and machine-friendly search forms.
