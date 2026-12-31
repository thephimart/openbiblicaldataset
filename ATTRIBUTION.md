# Third-Party Data Sources and Attributions

This dataset incorporates material from the following third-party sources.

---

## Open Scriptures Hebrew Bible (OSHB)

- Owner/Editor: Open Scriptures
- License: Creative Commons Attribution 4.0 International (CC BY 4.0)
- Version: 2.2
- Release Date: 2021-12-13
- Source URL: https://github.com/openscriptures/morphhb
- Retrieval Date: 2026-03-14
- Source Identifier: GitHub release v2.2 (commit 6a5db28)
- Checksum (SHA-256):
  - OSHB-v.2.2.zip: 02f8711a4bd6ee322e7009beae158a51a63ca61ec4e90250ae261149c616c399

- Required attribution text:

  "Original work of the Open Scriptures Hebrew Bible available at https://github.com/openscriptures/morphhb"

- Notes:
  Based on the Westminster Leningrad Codex, which is in the public domain.
  Includes completed morphological data following the WLC.

---

## MorphGNT (SBLGNT Edition)

- Publisher: James Tauber (MorphGNT project)
- Version: pinned to commit aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d (repository has no version tags)
- Source URL: https://github.com/morphgnt/sblgnt
- Retrieval Date: 2026-03-14
- Checksum (SHA-256):
  - Per-file checksums of the retrieved TSV files (see source_texts/morphgnt/SHA256SUMS).

- License:
  The Greek text is the SBL Greek New Testament (SBLGNT), licensed under
  the Creative Commons Attribution 4.0 International License (CC BY 4.0).
  The morphological tagging and lemmatization are licensed under the
  Creative Commons Attribution-ShareAlike 3.0 Unported License (CC BY-SA 3.0).

- Copyright:
  SBLGNT text © 2010 Society of Biblical Literature.

- Required attribution text:

  "SBL Greek New Testament. Copyright © 2010 Society of Biblical Literature."

- Citation:
  James K. Tauber, MorphGNT: SBLGNT Edition, v6.12,
  https://doi.org/10.5281/zenodo.376200

- Notes:
  MorphGNT provides token-level morphology and lemmatization for the
  SBLGNT. The dataset applies the CC BY-SA 4.0 license to derived content,
  which is a compatible upgrade of the upstream CC BY-SA 3.0 morphology and
  lemmatization license.

---

## King James Version (1769) with Strong’s Numbers and Morphology

- Source: CrossWire Bible Society (SWORD Project)
- Module Version: 3.1 (CrossWire module)
- Release Date: 2023-07-19
- Language: English
- Source URL: https://www.crosswire.org
- Retrieval Date: 2026-03-14
- Checksum (SHA-256):
  - KJV.zip: 873815aa4b4123025616d1f41eae75f412111275f4c3884e36f92d4f46dcba1d

- License:
  General public license granted by CrossWire Bible Society for any purpose.
  Base text traditionally attributed to the Crown of England.

- Notes:
  Includes Strong’s numbers and morphology.
  OT Strong’s data from Bible Foundation.
  NT data from KJV2003 Project aligned to the Textus Receptus.

---

## Strong’s Hebrew Dictionary (1890)

- Author: James Strong
- Source: Strong’s Exhaustive Concordance of the Bible (1890)
- Module Source: CrossWire Bible Society (SWORD Project)
- Source URL: https://www.crosswire.org
- Module Version: StrongsHebrew v1.2
- Retrieval Date: 2026-03-14
- Checksum (SHA-256):
  - StrongsHebrew.zip: 51bd1f67e8730ce60ce3ad601faa53e79110f24f695d88f85d914c153204d0e0

- License: Public Domain — Copy Freely
- Notes:
  Dictionary of Hebrew words derived from Strong’s Concordance.

---

## Strong’s Greek Dictionary (strongs-dictionary-xml)

- Author: James Strong
- Source: Strong’s Exhaustive Concordance of the Bible (1890)
- XML Encoding: morphgnt/strongs-dictionary-xml
- Source URL: https://github.com/morphgnt/strongs-dictionary-xml
- Version: pinned to commit dd6758b82f46b620804a8ea677d715844679eea1 (v1.9)
- Retrieval Date: 2026-03-14
- Checksum (SHA-256):
  - Per-file checksums (see source_texts/strongs-dictionary-xml/SHA256SUMS).

- License: CC0 1.0 Universal Public Domain Dedication
- Notes:
  XML representation of Strong’s Greek dictionary. The underlying lexical
  content is derived from Strong’s 1890 concordance, which is in the public
  domain due to age.

---

## External English Lexicon (M3) — derived from English Wiktionary

- Owner/Editor: Wiktionary contributors (English Wiktionary)
- License: Creative Commons Attribution-ShareAlike 4.0 International
  (CC BY-SA 4.0); some legacy content carries GFDL history. The OBD reuse
  election for this derived asset is CC BY-SA 4.0.
- Source URL: https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz
  (Kaikki.org raw Wiktextract data, English Wiktionary edition)
- Upstream dump: `enwiktionary-20261001-pages-articles.xml.bz2`
  (SHA-1 `f9ed426c69c6b21d026613bd0f200c2aaa1145e9`; Wikimedia publishes
  md5/sha1 only)
- Extraction tooling: wiktextract commit
  `19f9a3006a405fb7bfb40193dca41c7117a009a5`; wikitextprocessor commit
  `6f96ddf5f3466707f1869fe6618390fd77dfd109`. The extraction tooling is a
  separately licensed work; only its data output is used here.
- Retrieval date: 2026-12-28 (the mutable Kaikki URL is pinned by
  retrieval timestamp, byte size, and SHA-256 of the exact bytes
  retrieved, verified fail-closed at derivation time)
- Checksum (SHA-256):
  - Retrieved Kaikki bytes (3,082,476,978 compressed):
    `5ff2c072f8099f2d2ce484bd6957bf179f046d2ad37bc36555edf8bb84cb5291`
  - Derived asset `scripts/obd/assets/external-lexicon-en-v1.json`:
    `5619154fc00d982a870356d9285b0afa0d6d99fb66733bd20a8cc2464aef4ae1`
- Required attribution text:

  "Derived from English Wiktionary (en.wiktionary.org), (c) Wiktionary
  contributors, licensed under CC BY-SA 4.0."

- Citation:
  Tatu Ylonen: Wiktextract: Wiktionary as Machine-Readable Structured
  Data. Proceedings of LREC 2022.
- License URL: https://creativecommons.org/licenses/by-sa/4.0/
- Notes:
  Derived asset scoped to the 609 census-adjudicated M3-class tokens;
  English entries are kept with headword, part of speech, and (form,
  tags) only. Glosses, definitions, examples, quotations, translations,
  etymologies, sounds, links, categories, and all other non-headword /
  non-inflection content are excluded from the derivation. Used by the M3
  resolution mechanism for English lemma assignment (1,546 occurrences
  across 501 tokens resolved; 80 remain pending-external-lexicon); the
  resolver is local-first and consumes only this pinned asset. Full
  derivation contract: `docs/DERIVATION-v1.0.md` (M3 addendum); asset
  provenance: asset store `openbiblicaldataset/external-lexicon-m3/`.
