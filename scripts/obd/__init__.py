"""OpenBiblicalDataset full-build v1.0 — production build package.

Implements the approved Act A design (`obd-ir-1` representation),
filed at the Archivum-data collection
`projects/data/openbiblicaldataset/planning/act-a-design/`
(approved 2026-12-17), under the Act B implementation authorization
(knowledge/decisions/act-b-implementation-authorization.md,
approved 2026-12-17).

Module map (component names per the finalized delegated
specifications, Act B authorization record):

- ``normalize``   DR-2 normalization contract (Greek/Hebrew/English).
- ``books``       books.json access — sole book authority (IA-1).
- ``ids``         deterministic identifier functions (IR and output).
- ``q10``         the contracted KJV orthographic-word split rule.
- ``cache``       D-17 acquisition-cache contract.
- ``manifest``    build-manifest skeleton (Appendix M field contract).
- ``harness``     S0 build harness and provenance foundation.
- ``ingest_kjv`` / ``ingest_morphgnt`` / ``ingest_oshb`` /
  ``ingest_lexicon``   the four S1 ingesters (parse layers).
- ``join``        the decision-3 four-step join machinery.
- ``align``       S2 alignment builder (tiers, evidence, IDs).
- ``morphemes``   S3 morpheme-entity layer (1:1, C3 anchors + P1,
                  KJV derivation).
- ``serialize``   deterministic serializer (single FIELD_ORDER table).
- ``emit``        S3 output generation orchestration.
- ``validate``    production validator — the §10.2 check inventory.
- ``repro``       S5 reproducibility (double-build) harness.

This package is production code: it is executed only under a
separate Act C (execution) authorization. Importing or unit-testing
it does not execute any pipeline stage.
"""

__all__ = [
    "normalize", "books", "ids", "q10", "cache", "manifest", "harness",
    "ingest_kjv", "ingest_morphgnt", "ingest_oshb", "ingest_lexicon",
    "join", "align", "morphemes", "serialize", "emit", "validate", "repro",
]
