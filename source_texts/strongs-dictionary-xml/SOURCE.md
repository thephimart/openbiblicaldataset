# Source: Strong's Greek Dictionary (strongs-dictionary-xml)

## Upstream

Name: Strong's Greek Dictionary (strongs-dictionary-xml)
Author: James Strong
Original Publication: 1890
Language: English (definitions), Koine Greek headwords

Format: XML
Repository: https://github.com/morphgnt/strongs-dictionary-xml
Commit: dd6758b82f46b620804a8ea677d715844679eea1 (v1.9)

Retrieved: 2026-03-14

---

## File Integrity

Algorithm: SHA-256

Scope: per-file checksums of the retrieved files

File: SHA256SUMS (in this directory)

---

## License

This project is placed in the public domain via the Creative Commons
CC0 1.0 Universal dedication.

The underlying lexical content is derived from James Strong's 1890
concordance, which is in the public domain due to age.

---

## Content Description

An XML representation of Strong's Greek dictionary. Each entry has:

* strongs: Strong's number (zero-padded, e.g., 00001)
* greek: Greek headword (unicode and transliteration)
* kjv_def: English glosses and definitions in the ":"-" list format
* Strong's Dictionary XML entry structure per the upstream schema

---

## Intended Use in OpenBiblicalDataset

Authoritative source for:

* Strong's Greek identifiers (G1-G5624)
* Greek headword unicode + transliteration
* Lemma gloss information
* Dictionary definitions

Combined with the morphgnt source to join lemmas to Strong's Greek
identifiers and glosses.

---

## Notes

Original file (strongsgreek.xml) preserved without modification.

Used as authoritative extraction input for lexical metadata.
Extraction procedures documented in DERIVATION.md.
