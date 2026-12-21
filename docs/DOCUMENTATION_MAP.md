# Documentation Map

This document describes the structure of documentation within the
OpenBiblicalDataset repository and the role of each component.

Different documents serve different purposes and have varying levels
of authority.

---

## Normative Specification (Authoritative)

These documents define the data model, requirements, and rules for
conformant datasets.

- [spec/schema.md](/spec/schema.md) — Formal schema definition
- Other files in `spec/` — Supplemental normative specifications
  (tokenization, alignment, serialization, validation, etc.)

If any conflict exists, specification documents take precedence.

---

## Repository-Level Documentation

These files describe the project itself rather than the dataset format.

- [README.md](/README.md) — Project overview and usage guidance
- [VERSION](/VERSION) — Repository version identifier
- [CHANGELOG.md](/CHANGELOG.md) — Release history
- [CONTRIBUTING.md](/CONTRIBUTING.md) — Contribution policy
- [SUPPORT.md](/SUPPORT.md) — Guidance to support this project
- [DERIVATION.md](/DERIVATION.md) — Derivative work policy
- [ATTRIBUTION.md](/ATTRIBUTION.md) — Attribution requirements
- [CITATION.cff](/CITATION.cff) — Citation metadata
- [LICENSE](/LICENSE) — Repository license

---

## Dataset Structure Documentation

Documentation embedded within data directories explains the structure
and contents of dataset components.

- [data/README.md](/data/README.md) — Canonical dataset layout
- Subdirectory READMEs — Component-specific details

---

## Example Datasets (Non-Normative)

Concrete sample datasets demonstrating schema usage.

- [examples/README.md](/examples/README.md) — Description of example datasets
- `examples/*` — Chapter-level example corpora

Examples illustrate schema application but do not constitute official
dataset releases.

---

## Source and Provenance Documentation

Materials describing upstream sources used to construct datasets.

- `source_texts/*/SOURCE.md` — Detailed provenance and licensing
- [docs/SOURCE_INDEX.md](/docs/SOURCE_INDEX.md) — Catalog of primary upstream materials
- [ATTRIBUTION.md](/ATTRIBUTION.md) — Required attribution statements

Raw source materials may be subject to separate licensing terms.

---

## Supporting Documentation

Non-spec materials that provide context or operational guidance.

- [docs/README.md](/docs/README.md) — Overview of supplemental documentation
- [docs/DERIVATION-v1.0.md](/docs/DERIVATION-v1.0.md) — Canonical
  derivation record for the v1.0 full build (finalized 2026-12-21;
  additive — the root `DERIVATION.md` remains the record for shipped
  builds); records the frozen decision-2 assets under
  `scripts/obd/assets/`
- Additional files in `docs/` as needed

---

## Tooling and Build Infrastructure

Documentation related to scripts and utilities.

- [scripts/README.md](/scripts/README.md) — Data preparation and generation
  scripts, including the v1.0 full-build pipeline (`scripts/obd_build.py`,
  `scripts/obd/`, fixture tests in `scripts/tests/`)
- [tools/README.md](/tools/README.md) — Validation tools and auxiliary utilities

These components support reproducible workflows but do not define
normative dataset requirements.

---

## Raw Source Materials

Upstream texts and lexical resources used for dataset construction.

- [source_texts/README.md](/source_texts/README.md) — Overview of source holdings
- Individual source directories — Artifacts and provenance records

Raw sources may not be redistributed in compiled dataset form.

---

## Reproducibility

Datasets are intended to be reproducible from documented upstream
sources using deterministic processing pipelines.

[← Back to README](../README.md)

---
