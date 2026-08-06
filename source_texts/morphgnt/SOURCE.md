# Source: MorphGNT SBLGNT Edition

## Upstream

Name: MorphGNT (SBLGNT Edition)
Abbreviation: MorphGNT
Version: commit aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d (no version tags)
License: see below

Publisher: James Tauber (MorphGNT project)

Language: Koine Greek (text + morphology + lemmatization)

Format: TAB-separated text (per book)

Repository: https://github.com/morphgnt/sblgnt
Commit: aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d

Retrieved: 2026-03-14

---

## File Integrity

Algorithm: SHA-256

Scope: per-file checksums of the retrieved files

File: SHA256SUMS (in this directory)

---

## License

The Greek text is the SBL Greek New Testament (SBLGNT) and is licensed
under the Creative Commons Attribution 4.0 International License
(CC BY 4.0).

The morphological tagging and lemmatization are licensed under the
Creative Commons Attribution-ShareAlike 3.0 Unported License
(CC BY-SA 3.0).

MorphGNT is maintained by James Tauber. See
https://github.com/morphgnt/sblgnt for current license terms.

---

## Content Description

MorphGNT provides a token-level morphological analysis of the SBLGNT.
Each line is a TAB-separated record with fields:

* Reference (e.g., 040101 = John 1:1)
* Part of speech
* Morphological parse code
* Text (surface form with punctuation attached)
* Word (surface form without punctuation)
* Normalized form
* Lemma (dictionary form)

---

## Intended Use in OpenBiblicalDataset

Primary authoritative source for the Greek New Testament base text and
its morphology:

* Greek text content
* Verse boundaries
* Word segmentation
* Part-of-speech and parse data
* Lemma (dictionary form)

Combined with the strongs-dictionary-xml source to join lemmas to
Strong's Greek identifiers and glosses.

---

## Notes

Original file (Jn-morphgnt.txt) preserved without modification.

Used as authoritative extraction input for Greek New Testament text,
morphology, and lemmatization. Extraction procedures, normalization
rules, and derived fields are documented in DERIVATION.md.
