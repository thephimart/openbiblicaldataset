# Scripts

This directory contains auxiliary scripts used for data preparation,
validation, and example dataset generation.

These scripts support reproducible workflows but are not required for
understanding the schema itself. Generated artifacts are typically not
tracked in version control and can be rebuilt from documented sources.

Some scripts depend on external tools (such as the SWORD Project utilities).

---

## obd_build.py — full-build pipeline (v1.0)

Entry point for the v1.0 full-build pipeline. The production package
lives in `scripts/obd/`; stage execution is owner-gated (manifest
verification and acquisition precede every content stage).

```
python3 scripts/obd_build.py manifest      # write the build manifest skeleton
python3 scripts/obd_build.py verify        # verify manifest checksum pins
python3 scripts/obd_build.py checksums     # per-script SHA-256 record
python3 scripts/obd_build.py stages        # list stages + prerequisites
python3 scripts/obd_build.py build ...     # S0→S4 execution (Act C;
                                           # requires explicit
                                           # authorization — see below)
python3 scripts/obd_build.py repro ...     # S5 double-build comparison
python3 scripts/obd_build.py coverage ...  # S4 designed-absence
                                           # registry + coverage report
```

The `build`/`repro`/`coverage` commands are the Act C execution entry
points
(`scripts/obd/stages.py`: checksum-gated S0, S1 ingestion with corpus
reconciliation against the pinned baselines, S2 alignment under the
filed Q9 fixing record, S3 emission with the structural-tier gate, S4
designed-absence registry + coverage reporting, and the S5 comparison
entry). Providing the commands is implementation,
not authorization: executing a corpus build requires the standing Act C
execution authorization and the prerequisites `stages` prints.

Package layout (`scripts/obd/`):

| Module | Role |
| --- | --- |
| `normalize.py` | DR-2 normalization (per language) |
| `books.py`, `ids.py` | Book registry, ID construction |
| `q10.py` | Q10 English tokenization rules |
| `cache.py`, `manifest.py` | Ingestion cache (D-17), manifest validation |
| `harness.py` | S0 verification, checksums, retry |
| `ingest_kjv.py`, `ingest_morphgnt.py`, `ingest_oshb.py`, `ingest_lexicon.py` | S1 ingestion (fail-closed parsers) |
| `join.py` | Decision-3 evidence joins |
| `align.py` | S2 alignment tiers, Q9 assertion, classification |
| `morphemes.py` | S3 morpheme/entity layer, C3 anchors, P1 extension, decision-2 English lemma contract |
| `serialize.py`, `emit.py` | Deterministic serialization, output-tree emission, core tables, dataset.json |
| `validate.py` | §10.2 validator inventory |
| `repro.py` | S5 build comparison |
| `stages.py` | Act C stage orchestration: S0→S4 entry sequence, OSHB osisID↔book_id bridge, corpus reconciliation, S5 comparison entry |
| `coverage.py` | S4 designed-absence registry (design §3.4) + coverage reporting (design §10.3) |

Tests are fixture-based (synthetic fixtures only — no corpus content):

```
python3 -m unittest discover -s scripts/tests -t .
```

287 tests (154 ingestion/alignment + 66 serialization/emit + 22
validator/repro + 6 CLI + 17 stage orchestration + 11 S4 coverage +
11 chapter correction).

Derivation documentation draft: `docs/DERIVATION-draft-v1.0.md`.

---

## prepare_sword_modules.sh

Builds a local SWORD workspace containing the modules required for
text extraction and lexicon access.

The workspace is created under:

```
tools/sword_modules/
```

Upstream module archives are read from:

```
source_texts/
```

The workspace directory is not tracked and can be regenerated at any time.

---

## extract_oshb.sh

Extracts the OSHB source archive into per-book XML files under:

```
source_texts/oshb/xml-extracted/
```

The example build reads `source_texts/oshb/xml-extracted/Gen.xml` directly,
so run this script before `build_example_chapters.py`.

---

## diatheke_strongs.sh

Convenience wrapper for querying the Strong’s Hebrew lexicon module using
the `diatheke` command-line tool.

The script normalizes keys by stripping any leading `H`.

Example:

```
scripts/diatheke_strongs.sh StrongsHebrew H7225
```

The Greek lexicon is not a SWORD module; it is read directly from
`source_texts/strongs-dictionary-xml/strongsgreek.xml` by the example builder.

---

## build_example_chapters.py

Generates the chapter-length example dataset for Genesis 1 and John 1
located under:

```
examples/gen1_jhn1/
```

The script:

- Reads OSHB XML source text (Hebrew)
- Reads MorphGNT (SBLGNT Edition) TSV source text (Greek)
- Reads strongs-dictionary-xml (Greek lexicon)
- Uses `diatheke` to retrieve KJV verse text and Strong’s Hebrew entries
- Produces schema-aligned JSON output

A prepared SWORD workspace is required at:

```
tools/sword_modules/
```

---

## Preparation sequence

To reproduce the example build from the source artifacts:

1. Obtain the source artifacts per the SOURCE.md files under `source_texts/`.
2. Run `scripts/extract_oshb.sh`.
3. Run `scripts/prepare_sword_modules.sh`.
4. Run `scripts/build_example_chapters.py`.

---

## Notes

- Scripts are provided for convenience and reproducibility.
- Outputs may change if upstream sources or tool versions differ.
- These utilities do not define normative dataset requirements.
- The authoritative specification is located under `spec/`.
