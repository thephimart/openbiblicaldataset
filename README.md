# OpenBiblicalDataset

A unified, open, linguistically structured dataset of Biblical texts in Hebrew, Greek, and English, organized under a canonical, machine-readable schema.

The initial focus is on Hebrew, Greek, and English, but the schema is designed to support additional languages and textual traditions.

The project is designed as a neutral foundation that can serve as a common standard for Biblical text computing.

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

Notes:

* Verses exist independently of any specific text edition
* Words and morphemes are edition-specific
* Alignment operates primarily at the morpheme level (or word level where morphemes are not modeled) within a verse.

---

## Repository Layout

```
.
├── CHANGELOG.md
├── LICENSE
├── README.md
├── SUPPORT.md
├── VERSION
├── data
│   ├── alignments
│   ├── lemmas
│   ├── sources
│   └── texts
│       ├── english
│       │   └── kjv1888
│       ├── greek
│       │   └── sblgnt
│       └── hebrew
│           └── wlc
├── docs
├── examples
├── scripts
├── spec
│   └── schema.md
└── tools
```

---

## Project Status

**Phase 1 - Core Dataset Architecture (Complete)**

* Schema v0.1.0 finalized and locked
* Canonical reference system defined
* Word and morpheme segmentation model defined
* Morpheme model defined
* Lemma system defined
* Alignment specification defined
* Conformance rules established

**Phase 2 - Supporting Infrastructure (In Progress)**

Focus has shifted to building the materials required to produce conformant datasets:

* Detailed specification documents
* Reference examples
* Data production scripts
* Validation and tooling
* Repository documentation

Dataset construction will begin after these supporting components are in place.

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

Version 0.1.0 focuses on a clean foundation using established scholarly editions.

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

---

## Contributing

Contributions are welcome. The core schema (v0.1.0) is locked; changes to it will follow a formal versioning process.

Before proposing changes, review the specification documents in `/spec`.

The formal schema specification is located at `/spec/schema.md`.

Key constraints for the core schema:

* Maintain identifier stability
* Preserve canonical verse anchoring
* Do not introduce interpretive layers
* Maintain open-data compatibility

---

## License

See LICENSE file for details.

---

## Source Data Licensing

OpenBiblicalDataset redistributes texts and reference data derived from sources believed to be in the public domain or otherwise legally redistributable.

Not all external source texts are licensed under MIT.

Licensing of redistributed source texts is independent of the license applied to the structural dataset produced by this project.

Where applicable:

* Original source texts may have their own public-domain status or licensing terms
* This project does not claim copyright over the underlying ancient texts
* Newly created structural data (identifiers, segmentation, annotations, alignments, etc.) is released under the MIT License

Users are responsible for ensuring compliance with any applicable terms when combining this dataset with other resources.

Specific source attributions and provenance information will be documented alongside each dataset release.

---

## Initial Data Stack

* **Hebrew Bible** - Masoretic Text (e.g., WLC-derived sources)
* **Greek New Testament** - SBL Greek New Testament
* **English** - King James Version (Cambridge Paragraph Bible, 1888)
* **Strong’s Numbers** - Strong’s Exhaustive Concordance
