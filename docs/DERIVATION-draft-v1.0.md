# Derivation Record — v1.0 Full Build (DRAFT)

Status: **draft prepared during Act B (build-code implementation)**. This
file is additive; the root `DERIVATION.md` remains the shipped record for
prior builds. The root file is not modified until the first full-build
dataset is published (Act C+).

This record documents dataset-specific derivations and transformations
used to produce the v1.0 full-build dataset. It is informational and
does not define schema requirements.

## Sources

The v1.0 build consumes exactly the sources registered in
`data/core/sources.json` and pinned in the build manifest
(`manifest.py` structural validation plus per-asset SHA-256 pins):

| Source | Content | Version pin |
| --- | --- | --- |
| OSHB (Oxford Hebrew Bible) | Morphology-segmented Hebrew text, per-book OSIS XML | Pinned in manifest |
| MorphGNT (SBLGNT Edition) | Greek NT text/morphology/lemmata (7-field TSV) | Commit `aaed91e` |
| KJV Raw (diatheke output) | English text with Strong's tags | Frozen via manifest pins |
| strongs-dictionary-xml | Greek lexicon (headword forms) | Commit `dd6758b`, v1.9 |

Acquisition is performed only by the harness (`obd_build.py`), which
verifies checksums before any parsing and never proceeds on mismatch.

## Transformations

All transformations are deterministic given the same inputs; the
pipeline is exercised end-to-end by fixture-based tests
(`scripts/tests/`, no corpus content).

1. **Normalization (DR-2)** — surface normalization per language:
   deaccenting is used only as a join key, never as stored output;
   NFC is asserted at construction and never re-normalized at
   serialization.
2. **Q10 tokenization** — English word splitting on whitespace,
   edge punctuation (`,:;?!.()`) stripped, U+2019 preserved verbatim,
   hyphens and en-dash retained. `x-split` elements yield their
   orthographic words without creating additional markers.
3. **Alignment tiers** (design §4.2): T1 — one word, one Strong's tag,
   unique join to one source morpheme; T2 — multi-word spans with
   source-native coverage and distinct per-morpheme joins; T3 —
   everything else. Joins are verse-local. Q9 fixing-record existence
   is asserted before any T2 emission.
4. **Evidence joins** (decision 3): four-step per-tag matching —
   paren alternation, deaccent join key, exact fallback — with full
   per-tag evidence detail; exactly one entry per tag, no early exit
   on zero-match.
5. **WLC morphemes**: primary output is one morpheme entity per word.
   Multi-segment words carry a word-level alignment anchor
   (`x_obd_provenance`, C3) listing native segments; native segments
   are never published in the primary population.
6. **KJV derived morphemes**: derived from IR elements by deterministic
   (element position, word ordinal) recomputation; no extension
   objects — traceability is by `word_id` plus recomputation.
7. **English lemma derivation** (decision 2): the mechanism implements
   the frozen contract steps 1–8 (unit validity → internal-apostrophe
   unknown → lowercasing → irregular table → guarded suffix rules →
   attestation gate → default rule → unknown). The irregular table and
   guard lists are pilot-frozen assets loaded from declared paths; a
   missing asset is a fail-closed error, never a fabricated default.
8. **Serialization**: single field-order table, `ensure_ascii=False`,
   `indent=2`, trailing newline, deterministic key order; unknown
   fields fail closed. Alignment expansion (T2 → one entity per
   target-side morpheme) shares one output group ID per group,
   numbered sequentially per verse scope.

## Known limitations (v1.0 draft)

- Greek lemma identifiers require SBL transliteration
  (`spec/transliteration.md`). No frozen SBL transliterator asset
  exists yet; `greek_lemma_id` fails closed without one. This is a
  named dependency for Act C, not a code defect.
- English lemma table/rule contents are pilot-frozen; the pilot
  repository was unavailable during Act B, so the production code
  ships the mechanism and loads the assets from declared paths.
- `Lemma.gloss` remains empty for lexicon entries without a lawful
  gloss source (per the gloss policy).
- P2 (secondary alignment evidence) is deferred entirely for v1.

## Reproducibility

- `obd_build.py checksums` emits per-script SHA-256 checksums.
- `obd_build.py verify` re-verifies manifest pins.
- S5 comparison (`repro.py`) rebuilds and compares two build trees:
  content must match byte-for-byte; volatile identity fields
  (`dataset_id`, `build_timestamp`) must differ; manifest pin diffs
  localize the diverging layer.

All transformations described here are deterministic given the same
input sources, manifest pins, and tool versions.