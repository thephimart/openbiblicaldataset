# OpenBiblicalDataset

A unified, open, linguistically structured framework for constructing multilingual Biblical text datasets under a canonical, machine-readable schema.

It defines a canonical data model and supporting tooling for producing interoperable, linguistically annotated Biblical text corpora.

The initial focus is on Hebrew, Greek, and English, but the schema is designed to support additional languages and textual traditions.

The project is designed as a neutral foundation that can serve as a common standard for Biblical text computing.

**Project Version:** 0.2.0

> ⚠️ **Dataset Status:**
> No complete corpus is currently distributed. This repository provides the schema, tooling, documentation, and validated examples required to produce conformant datasets.

---
<a id="contents"></a>
## Contents

* [Getting Started](#getting-started)
* [Documentation](#documentation)
* [Versioning](#versioning)
* [Purpose](#purpose)
* [Intended Audience](#intended-audience)
* [Design Goals](#design-goals)
* [Non-Goals](#non-goals)
* [Architecture Overview](#architecture-overview)
* [Repository Layout](#repository-layout)
* [Project Status](#project-status)
* [Reference Datasets](#reference-datasets)
* [Data Sources](#data-sources)
* [Data Provenance](#data-provenance)
* [Citation](#citation)
* [FAQ](#frequently-asked-questions)
* [Contributing](#contributing)
* [Project Sustainability](#project-sustainability)
* [License](#license)
* [Source Data Licensing](#source-data-licensing)
* [Planned Initial Data Stack](#planned-initial-data-stack)

---

## Getting Started

Although no full dataset is currently distributed, you can:
* Review the formal schema in `/spec/schema.md`
* Examine validated example outputs in `/examples/`
* Run the validation tool on the example dataset:
```
  python tools/validate.py examples/gen1_jhn1
```
* Use the schema to design or convert your own datasets
* Prepare tooling for future corpus releases

[↑ Back to contents](#contents)

---

## Documentation

For an overview of repository structure and documentation roles,
see the [Documentation Map](docs/DOCUMENTATION_MAP.md).

[↑ Back to contents](#contents)

---

## Versioning

This project tracks three independent version axes.

| Component  | Current Version      | Scope                        | Changes When                         |
| ---------- | -------------------- | ---------------------------- | ------------------------------------ |
| Schema     | 0.2.0                | Data structure specification | Structure or validation rules change |
| Dataset    | 0.1.0 (development baseline) | Corpus content     | Data is added, corrected, or rebuilt |
| Repository | 0.2.0                | Documentation and tooling    | Project files change                 |

Datasets declare the schema version they conform to. These evolve independently and should not be assumed to move in lockstep.

The 0.1.0 dataset line is the development baseline (owner direction 2027-01-01). The earlier release-candidate build was emitted under dataset version 1.0.0 and is preserved unchanged as historical evidence; its version and provenance are never rewritten.

⚠️ No official dataset release is currently included in this repository.
Validated example outputs are provided in `/examples/`.

[↑ Back to contents](#contents)

---

## Purpose

This project provides a foundational data infrastructure layer for Biblical computing that supports:

* Linguistic analysis
* Cross-language alignment
* Translation studies
* Bible software development
* Digital humanities research
* AI training datasets

This project is **not** a translation, commentary, or theological resource. It models textual structure only.

[↑ Back to contents](#contents)

---

## Intended Audience

This project is primarily intended for:
* Biblical scholars and textual researchers
* Computational linguists
* Digital humanities practitioners
* Bible software developers
* AI/ML researchers working with religious texts

[↑ Back to contents](#contents)

---

## Design Goals

* **Open and Redistributable** - All datasets are legally redistributable (public domain or open academic resources)
* **Canonical Verse Anchoring** - Verse IDs are stable across all languages and editions
* **Separation of Concerns** - Canonical structure separated from edition-specific text segmentation
* **Deterministic Identifiers** - Stable, machine-safe IDs for all entities
* **Language-Scoped Lemmas** - Prevent cross-language collisions
* **External References as Metadata** - Strong’s numbers attached to lemmas, not replacing them
* **Morpheme-Level Modeling** - Supports Hebrew prefixes, suffixes, and Greek compounds
* **Interpretation-Neutral** - No theology, semantics, or doctrinal tagging in the core dataset

[↑ Back to contents](#contents)

---

## Non-Goals

The core dataset does not aim to provide:
* Theological interpretation or doctrinal tagging
* Commentary or study notes
* New translations of Biblical texts
* Manuscript transcription or paleographic data (future extension)
* End-user Bible software features

These may be built as separate layers on top of the core schema.

[↑ Back to contents](#contents)

---

## Architecture Overview

The data flows through layered entities:

```
TextSource (edition)
   ↓
Verse (canonical anchor)
   ↓
Word (orthographic unit)
   ↓
Morpheme (linguistic unit)
   ↓
Lemma (dictionary form)
   ↓
Alignment (cross-language mapping)
```

Each layer represents a progressively more abstract linguistic unit derived from the underlying textual source.

Notes:

* Verses exist independently of any specific text edition
* Words and morphemes are edition-specific
* Alignment operates primarily at the morpheme level (or word level where morphemes are not modeled) within a verse.

[↑ Back to contents](#contents)

---

## Repository Layout

```
.
├── ATTRIBUTION.md
├── CHANGELOG.md
├── CITATION.cff
├── LICENSE
├── README.md
├── SUPPORT.md
├── VERSION
│
├── data/
│   ├── core/
│   ├── texts/
│   ├── lemmas/
│   └── alignments/
│
├── examples/
│
├── spec/
│   └── schema.md
│
├── tools/
│   └── validate.py
│
├── scripts/
└── docs/
```

The `data/` directory defines the canonical dataset structure but does not currently contain a complete corpus.

[↑ Back to contents](#contents)

---

## Project Status

**Phase 1 — Core Dataset Architecture (Complete)**

The foundational data model and conformance rules are finalized.

* Schema v0.2.0 finalized and locked
* Canonical reference system defined
* Word and morpheme segmentation model defined
* Lemma system defined
* Alignment specification defined
* Conformance rules established

Schema v0.1.0 served as the initial architectural baseline.
Schema v0.2.0 introduces clarifications, refinements, and supporting specifications without altering the core design.

**Phase 2 — Supporting Infrastructure (Substantially Complete)**

Materials required to produce conformant datasets have been developed:

* Detailed specification documents (complete)
* Reference examples (complete)
* Validation rules and tooling (complete)
* Repository documentation (complete)

Automated production pipelines are currently under development.

**Phase 3 — Dataset Production (Beginning)**

Focus is shifting toward generating the first fully conformant datasets:

* Data production pipelines (in development)
* Reference corpus construction (pending)
* Quality assurance workflows (pending)
* Reproducible build processes (in development)

No canonical dataset release exists yet. The first conformant reference corpus is planned as the primary deliverable for the next milestone.

### Reproducibility

Datasets produced by this project are intended to be reproducible from documented upstream sources using deterministic build pipelines.

[↑ Back to contents](#contents)

---

## Reference Datasets

This repository includes complete Chapter 1 reference datasets for selected
biblical texts. These are provided as authoritative examples of the schema in
practice and as validation targets for tooling.

### Included Reference Sets

- **Genesis Chapter 1 (Hebrew/English)**  
  Hebrew: Westminster Leningrad Codex (WLC)  
  English: King James Version (1769)  
  Full coverage: Hebrew and English tokens, words, morphemes, and lemmas;
  Hebrew/English morpheme alignments.

- **John Chapter 1 (Greek/English)**  
  Greek: SBL Greek New Testament (SBLGNT) via MorphGNT (text + morphology
  + lemmatization)  
  English: King James Version (1769)  
  Full coverage: Greek tokens, words, morphemes, and lemmas (joined to
  Strong’s Greek identifiers and glosses); Greek/English morpheme
  alignments. English side is full coverage.

Each reference dataset includes, for the coverage level stated above:

- Structured verse text
- Tokenized text with positions
- Morphological and lexical annotations where modeled
- Strong’s identifiers where applicable
- Alignment groups between languages where modeled
- Explicit handling of punctuation and markers

### Purpose

These datasets are intended to:

- Demonstrate correct schema usage across realistic text spans
- Provide reproducible examples for documentation and study
- Serve as test fixtures for validators and downstream tools
- Illustrate alignment behavior across languages
- Enable early experimentation before the full corpus is released

They are not intended to represent the complete dataset or a canonical release.

### Limitations

Reference datasets may differ from the eventual full corpus in:

- Coverage (limited to Chapter 1 only)
- Source normalization details
- Annotation completeness
- Alignment refinements
- Metadata richness

#### Alignment coverage: English target side is partial

The Greek and Hebrew source sides are fully aligned (every source morpheme
has an alignment record), but the English target side is not: in the John 1
Greek/English alignments (`alignments/sblgnt-kjv1769.json`), 773 of 1006
English morphemes (77%) receive an alignment. The shortfall comes from three
causes:

- Translationese: the KJV has more words than the Greek per verse (subjects
  embedded in Greek verbs, "of"/"unto" expressed by Greek case, auxiliaries
  such as "was"/"were"). These English words have no one-to-one Greek
  counterpart.
- Greedy matching: alignments are claimed per Greek morpheme with
  first-match-wins, so English idiom and particle words from a single Greek
  word ("taketh away" for αἴρων, "the next day" for τῇ ἐπαύριον, "bare
  witness" for μαρτυρέω) can be stranded.
- KJV Raw G-code quirks: a code occasionally spans several English words or
  bleeds across verses, so some English words carry a code with no Greek
  counterpart in that verse.

Some `none`-type alignments pair a Greek word to the structurally closest
English word and are therefore not semantically exact (notably G3588
articles, which match by position rather than referent). Completing the
English target side is tracked as a backlog item; the schema permits richer
grouping and is not affected.

Future releases may update or replace these examples as the dataset
production pipeline matures.

### Location

Reference datasets are stored within the `examples/` directory following the
standard repository layout. See the `examples/README` for details.

[↑ Back to contents](#contents)

---

## Data Sources

The planned initial dataset will incorporate material derived from multiple third-party textual resources, including:

* Open Scriptures Hebrew Bible (OSHB)
* SBL Greek New Testament (SBLGNT) via MorphGNT
* King James Version (1769) with Strong’s numbers
* Strong’s Hebrew Dictionary (1890)
* Strong’s Greek Dictionary (1890)
* Strong’s Greek Dictionary XML (strongs-dictionary-xml)

Several of these resources are distributed via modules from the CrossWire Bible Society (SWORD Project). The SBLGNT text, morphology, and lemmatization come from the MorphGNT project; the Greek lexicon is the public-domain strongs-dictionary-xml (CC0) rather than a SWORD module.

Comprehensive source attribution, provenance, licensing terms, and required acknowledgments are documented in [ATTRIBUTION.md](ATTRIBUTION.md).

[↑ Back to contents](#contents)

---

## Data Provenance

Upstream sources are documented in:

* docs/SOURCE_INDEX.md
* source_texts/*/SOURCE.md

Raw source artifacts are not stored in this repository due to licensing, size, and reproducibility considerations.

[↑ Back to contents](#contents)

---

## Citation

If you use this dataset in research, please cite it using the information provided in [CITATION.cff](CITATION.cff).

If referencing the schema or framework without a dataset release, cite the repository itself.

[↑ Back to contents](#contents)

---

## Frequently Asked Questions

### Why verse-level anchoring?

The verse is the smallest textual unit that is:

* Stable across manuscript traditions
* Widely recognized by humans
* Used by nearly all Biblical software
* Practical for cross-language alignment

Smaller units (sentences, clauses) vary significantly across editions and languages.

---

### Why morpheme-level modeling instead of word-level only?

Many Biblical languages encode meaning within word-internal elements:

* Hebrew prefixes and suffixes
* Greek inflectional endings
* Compound constructions

Morpheme-level modeling allows accurate linguistic analysis and precise cross-language alignment.

---

### Why not include theology, semantics, or interpretation?

The goal is a neutral base layer describing textual facts only.

Interpretive datasets can be built on top without constraining the core schema or introducing bias.

---

### Why are alignments restricted to within a verse?

Verse-level alignment provides a consistent, tractable scope while still capturing the vast majority of translation correspondences.

Cross-verse alignment introduces substantial ambiguity and complexity and can be layered on in future extensions if needed.

---

### Why is there no manuscript layer yet?

Version 0.2.0 focuses on a clean foundation using established scholarly editions.

Manuscript-level modeling is planned as a future extension once the core structure is stable.

---

### Why is the Chapter entity optional?

Chapters are derivable from verse identifiers and are not strictly required for most computational tasks.

Making Chapter optional simplifies lightweight datasets while allowing materialization when useful for navigation or storage.

---

### Why attach Strong’s numbers to lemmas instead of using them as IDs?

Strong’s numbers are a valuable reference system but:

* Not language-neutral
* Not comprehensive
* Not stable across scholarly traditions

Treating them as metadata preserves usefulness without constraining the dataset design.

---

### How are punctuation and non-word tokens handled?

Datasets may include an optional Token layer (separate from Word/Morpheme entities) for punctuation and legacy compatibility.

Word-Morpheme datasets may omit punctuation entirely.

---

### Is this intended to replace existing Biblical texts or editions?

No.

This project provides a structured representation of texts, not new textual content or translations.

[↑ Back to contents](#contents)

---

## Contributing

External code and data contributions are not currently being accepted while
the project architecture stabilizes.

The core schema (v0.2.0) is locked. Any future changes will follow a formal
versioning and review process.

Feedback is welcome and encouraged. You can contribute by:

- Reporting bugs or errors
- Requesting clarifications
- Suggesting improvements
- Discussing design decisions

Please use:

- GitHub Issues for specific problems
- GitHub Discussions for questions or broader ideas

External contributions may be opened once the project reaches a stable
architecture and governance model.

For full details, see [CONTRIBUTING.md](CONTRIBUTING.md).

[↑ Back to contents](#contents)

---

## Project Sustainability

OpenBiblicalDataset is maintained as an independent open data infrastructure project.

Organizations or individuals interested in supporting its development, maintenance, or dataset production efforts are invited to review [SUPPORT.md](SUPPORT.md).

[↑ Back to contents](#contents)

---

## License

The repository code is licensed under the MIT License (see [LICENSE](LICENSE)).

Dataset content (structural data, annotations, and alignments) is released
under the Creative Commons Attribution-ShareAlike 4.0 International License
(CC BY-SA 4.0). See [Source Data Licensing](#source-data-licensing) for how
third-party source texts are licensed independently.

[↑ Back to contents](#contents)

---

## Source Data Licensing

OpenBiblicalDataset redistributes texts and reference data derived from sources believed to be in the public domain or otherwise legally redistributable.

Not all external source texts are licensed under the dataset license.

Licensing of redistributed source texts is independent of the license applied to the structural dataset produced by this project.

Where applicable:

* Original source texts may have their own public-domain status or licensing terms
* This project does not claim copyright over the underlying ancient texts
* The structural dataset (identifiers, segmentation, annotations, alignments, and other newly created content) is released under the Creative Commons Attribution-ShareAlike 4.0 International License (CC BY-SA 4.0)
* The repository code is released under the MIT License (see LICENSE)

Users are responsible for ensuring compliance with any applicable terms when combining this dataset with other resources.

Specific source attributions and provenance information will be documented alongside each dataset release.

Redistribution rights vary by source and jurisdiction.

[↑ Back to contents](#contents)

---

## Planned Initial Data Stack

The initial dataset release is intended to be constructed from the following textual sources and reference works:

* **Hebrew Bible** — Open Scriptures Hebrew Bible (WLC-based)
* **Greek New Testament** — SBL Greek New Testament via MorphGNT (text CC BY 4.0; morphology and lemmatization CC BY-SA 3.0)
* **English** — King James Version (1769, CrossWire module)
* **Lexical Reference** — Strong’s Hebrew Dictionary (1890, CrossWire module) and Strong’s Greek Dictionary (1890, strongs-dictionary-xml, CC0)

This stack represents a foundational multilingual corpus suitable for alignment, linguistic analysis, and cross-language study.

Full provenance, licensing details, and required source acknowledgments are provided in [ATTRIBUTION.md](ATTRIBUTION.md).

Users of redistributed datasets should review that document to ensure compliance with applicable terms.

This stack may evolve as production pipelines mature.

[↑ Back to contents](#contents)

---
