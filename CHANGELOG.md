# Changelog

All notable repository-level changes are documented in this file.

The format loosely follows Keep a Changelog principles.

## Unreleased

_No changes yet._

## 0.2.0 — 2026-03-15
First documentation-complete release with validation tooling and reference examples.

### Added

- Initial documentation set under `spec/` to supplement the locked schema
- Placeholder data files and README stubs across directories
- Complete specification suite covering metadata, validation, serialization,
  licensing, canonical references, and alignment grouping
- Complete Genesis Chapter 1 Hebrew/English reference dataset demonstrating schema usage
- Complete John Chapter 1 Greek/English reference dataset demonstrating schema usage
- Reference examples expanded to include tokens, verse_text, and Strong’s data
- Alignment group examples including NONE alignments and punctuation handling
- Hebrew punctuation token example (sof pasuq)
- Token examples covering marker/number types and morpheme-only word tokens
- Schema-aligned validation tool in `tools/validate.py`
- `--partial` flag to suppress complete-canon warnings
- Global ID character rules and position uniqueness checks in validator
- Attribution file, data source summary, and dataset metadata stub
- CITATION.cff and README citation guidance
- Gloss and `gloss_detail` fields added to Lemma entity for lossless semantic indexing
- Repository-layout and canonical-id-rules specifications

### Changed

- Specification supplements audited to align strictly with schema requirements
- RFC 2119 keyword usage standardized across all supplemental documents
- Validation checklist language aligned with schema keyword semantics
- Keyword casing normalized across documentation
- Specification documents renamed for academic rigor
- Path references corrected (absolute → relative)
- Project Status updated to Phase 3 (Dataset Production)

### Fixed

- README attribution link corrected
- Dataset metadata updated with versions, retrieval dates, and checksums

### Documentation

- Defined Future Versions terminology in schema
- Clarified RFC 2119 usage in supplemental specifications

## 0.1.0 — 2026-03-13
Initial repository bootstrap.

### Added

- Initial repository structure
- Initial schema specifications