# Changelog

All notable repository-level changes are documented in this file.

The format loosely follows Keep a Changelog principles.

## Unreleased

### Changed

- Final-audit findings F-1..F-4 addressed; dataset version 0.1.0
  development baseline (2027-01-01, branch `full-build-v1.0`;
  additive — no frozen asset, schema v0.2.0, linguistic decision, or
  source-data change):
  **F-4** coverage-accounting fix: designed-absence registry keys are
  now scoped to the current book in the S4 coverage report. The
  family-wide key union previously leaked into every book's verse
  loop, re-counting each book's designed absences against the other
  books' (zero) KJV element totals — negative `unaccounted_elements`
  residuals (wlc -610,052 / sblgnt -337,324), inflated designed
  totals, and foreign verse documents. Dataset content, verse
  identities, and coverage identities are unchanged; the fix is
  verified against the full RC corpus (designed totals match the
  registry: wlc 16,054 / sblgnt 12,974; zero residuals; every
  accounting identity holds). Regression tests in `test_coverage.py`
  fail pre-fix and pass post-fix.
  **F-3** build-input provenance: the M3 external lexicon is pinned
  in the manifest `_verification_pins` under the `repo:` namespace
  (resolved against the project repo; re-verified at S0 and at the
  manifest-verification gate, fail-closed). New published-file
  integrity mechanism: `SHA256SUMS.txt` in the distribution root
  checksums every published file except itself — deliberately
  distinct from build-input provenance.
  **F-1** self-contained distribution: new `package` command
  (`scripts/obd/package.py`) assembles the dataset distribution —
  byte-identical `data/`, the CC BY-SA 4.0 legal code
  (`licenses/CC-BY-SA-4.0.txt`, vendored from creativecommons.org),
  `ATTRIBUTION.md`, per-source `SOURCE.md` records, a generated
  README, and the checksum manifest. The MIT (software) vs
  CC BY-SA 4.0 (dataset) distinction is stated in-band.
  **Version**: `dataset_version` is now `0.1.0` (development
  baseline; owner direction 2027-01-01). The completed release-
  candidate build (version 1.0.0, content digest `4c2aee95…`) is
  preserved unchanged as historical evidence; its version and
  provenance are never rewritten. Schema version remains 0.2.0.

### Added

- Approved M3/M4 owner-decision implementation (2026-12-28, branch
  `full-build-v1.0`; additive — no frozen asset, schema v0.2.0, Act
  A/B, Greek/Hebrew processing, or canonical emission touched):
  **M4** identity lemmas for the exact adjudicated plain `PROPER_NAME`
  inventory (401 tokens / 1,309 occurrences; corpus-surface gate;
  en-dash names explicitly deferred, never normalized); **M3**
  external-lexicon attestation from the owner-approved
  Wiktionary/Kaikki source — new deterministic derivation
  (`scripts/derive_external_lexicon.py`) from the SHA-256-pinned raw
  Wiktextract extract (enwiktionary dump 2026-10-01, extracted
  2026-10-30; CC BY-SA 4.0 election recorded in the asset) producing
  the scoped non-frozen asset
  `scripts/obd/assets/external-lexicon-en-v1.json` (1,536 records),
  loaded fail-closed by `scripts/obd/external_lexicon.py` (pin
  verified; local-first — no network, no unpinned lookup). Strict
  evidence semantics: unique-headword form evidence resolves
  (`external-lexicon:<asset>` tier); competing analyses abstain
  (`abstained-ambiguous`); missing evidence stays pending. M6
  possessives inherit through the established delegation. Real-corpus
  validation (production S1 IR): reconciled at 15,847, zero
  unclassified, resolved 14,548 occ / 1,634 tokens (was 11,683/723);
  residual: 203 ambiguous, 80 pending-lexicon, 761 en-dash deferral,
  112 judgment, 13 normalization-pending, 16 base-abstentions, 114
  protected. Tests: 19 new hermetic (suite 427 → 446). Derivation
  record: `docs/DERIVATION-v1.0.md` addendum.
- Unresolved-lemma mechanism stage (2026-12-27, branch
  `full-build-v1.0`; additive downstream stage — no frozen asset,
  schema, contract, or canonical emission touched):
  `scripts/obd/unresolved.py` dispositions the verified
  unresolved-lemma census population (15,847 occurrences / 1,998
  tokens of KJV 1769) through class-gated mechanisms: M5 source-aware
  markup normalization (strict wrapper shapes only; malformed
  structures rejected explicitly; never joins forms across markup
  boundaries); M6 possessive delegation (internal `X’s`, edge `Xs’`,
  edge `X’` parse into form/base, and the base resolves through the
  FULL existing stack — frozen contract, extension, and the mechanism
  pipeline itself when the base is a census-adjudicated token; the
  possessive inherits the base's fate; no new attestation tier); M1
  class-gated archaic/irregular inflections (ordinal/-eth/-iest/-ves/
  -ying maps with documented exclusions; single-candidate attestation
  policy — multiple attested candidates abstain as ambiguous); M2
  derivational identity (mechanical -ness/-ous/-ss families under a
  uniqueness guard — an attested s-stripped stem means a competing
  inflectional reading exists, so the token goes to scholarly
  judgment, never identity — plus census-adjudicated base-form
  families with documented rationales). Proxy-attested candidates
  (hunspell-only bases) are held `pending-external-lexicon` (M3)
  pending the owner lexicon-source decision; proper names hold
  `pending-proper-noun-policy` (M4); punctuation/ligature artifacts
  hold `pending-normalization-policy` (M5b). Non-frozen companion
  asset `scripts/obd/assets/unresolved-adjudications.json` (census
  evidence; see assets/README.md). Hermetic tests:
  `scripts/tests/test_unresolved.py` (60 tests; suite 367 → 427).
  Full-population validation against the production S1 IR reproduced
  the published extension summary exactly, reconciled at 15,847 with
  zero unclassified, and resolved 11,683 occurrences / 723 tokens;
  canonical emission wiring remains owner-gated.

- Act C S4 coverage reporting (2026-12-25, branch `full-build-v1.0`;
  code and hermetic tests only — no corpus build executed):
  `scripts/obd/coverage.py` implements the designed-absence registry
  (design §3.4, the D-2 mechanism as owner-retained: a build-side run
  artifact listing each designed absence with
  `{slot, plan_absence_class, reason, governing_record}` — no
  `"none"`-type alignment records, no schema change, never IR
  content) and the coverage report (design §10.3: corpus completeness
  against the pinned inventories; alignment coverage ratios per verse
  and per book; designed absences separated from gaps; every ratio
  declares its denominator and its morpheme layer per §8.2 cost iii;
  excluded categories listed; Q8 baseline disclosure; Q1-B preserved
  as a named future decision). Class semantics follow §3.4 exactly:
  empty counterpart slots and untagged elements are class (a) source
  facts; zero-join chunks are the class (c) pipeline resolution per
  decision 1; class (b) is never inferred. `stage_s2` now persists the
  S2 classification reports as run artifacts (the no-candidate
  entries the registry consumes); `stage_s4` consumes only the
  persisted S0–S3 artifacts (manifest, IR tree, classification
  reports), runs the §10.2 item-10 gate (kind-3 = 0; entries name
  class and governing record — FAIL is hard stop 3), and writes both
  run artifacts to the build's reports directory. `run_build` now
  completes S0→S4; new `obd_build.py coverage` subcommand re-runs S4
  standalone over a completed build's persisted artifacts. 11 new
  hermetic tests (275 total). The two recorded `tools/validate.py`
  incompatibilities (chapter_id without chapters.json; decision-2
  unknown-class `lemma_id: null`) remain explicitly recorded and
  unresolved pending owner adjudication; this unit does not weaken,
  bypass, or reinterpret the S3 validation gate.
- Act C stage orchestration (2026-12-25, branch `full-build-v1.0`;
  code and hermetic tests only — no corpus build executed):
  `scripts/obd/stages.py` implements the S0→S3 entry sequence and the
  S5 comparison entry from the approved stage plan. S0 verifies every
  filed asset checksum and tool identity before any parsing and
  assembles the manifest skeleton; S1 ingests all four sources,
  persists the IR per family, reconciles corpus counts against the
  pinned baselines (a mismatch is a hard stop naming the source), and
  acquires KJV via book-addressed bare-book diatheke calls under the
  D-17 cache; S2 builds both alignment families under the filed Q9
  fixing record; S3 emits the dataset tree with the frozen Greek
  transliterator wired at the single `build_family("sblgnt", …)` call
  (the only production consumption point — the Hebrew transliterator
  is never wired, OD-3; Hebrew lemma identity stays on the §8.2
  OSHB-attribute path), then runs the §10.2 structural-tier gate with
  results archived to the build directory. The OSHB osisID↔book_id
  bridge (39 tokens, injective, runtime-constrained) lives at the
  orchestrator layer; Act B ingester code is byte-identical. New
  `obd_build.py` subcommands `build`/`repro` expose the entries;
  providing them is implementation, not authorization — corpus
  execution requires the standing Act C execution authorization.
  16 new hermetic tests (264 total) cover verification-before-parsing,
  hard stops, IR persistence, cache reuse, frozen-transliterator
  wiring, determinism, and the S5 comparison. One integration finding
  is pinned by test, not worked around: the reference validator
  (`tools/validate.py`, never modified) rejects the frozen v1 output
  shape on two classes — `verse chapter_id` with no chapters.json
  (v1 omits it by design) and decision-2 unknown-class morphemes
  (`lemma_id: null`, permitted by the contract, rejected by the
  reference check). Every other structural member passes; the
  conflict fails the tier fail-closed and is escalated to the owner
  as a corpus-S3 prerequisite decision.
- SBL transliteration Greek freeze record (owner decision 2026-12-24,
  U2): `docs/TRANSLITERATION-freeze.md` records the three resolved
  owner decisions — OD-1 accept lemma merges with disclosure (89
  components absorbing 180 lemmas; spec-faithful numeric disambiguation
  tracked as a separately scoped follow-up, not solved inside the
  transliterator), OD-2 freeze the Greek candidate with four explicitly
  provisional mappings (iota subscript→`i`, sheva→∅, qamats qatan→`a`,
  maqaf→`-`) plus the υ→`y` decision and CF-2/CF-3/CF-4 disclosures,
  asset hashes verified against the independent review baselines,
  OD-3 Greek-only production freeze with the Hebrew transliterator
  retained as a documented unapproved candidate. Manifest pinning via
  the existing per-script checksums. No code change; production not
  wired (Act C requires separate authorization).
- SBL transliteration candidate implementation (overnight sprint
  2026-12-24, branch `work/sbl-transliteration-overnight`; candidate
  only — not frozen, not wired into the build): `scripts/obd/
  translit.py` provides deterministic, ASCII-lowercase Greek and
  Hebrew SBL transliteration per `spec/transliteration.md`, with
  explicit reviewable mapping tables, hard-stop `TransliterationError`
  on any unsupported or malformed input (no silent approximate
  fallback), and the callable shape consumed by the existing
  `morphemes.greek_lemma_id` contract. The production fail-closed
  guard is unchanged until an owner freeze decision (preservation
  package U2). 66 tests with independently derived expected values in
  `scripts/tests/test_translit.py` (suite total 220). Technical
  record: `docs/TRANSLITERATION-candidate.md` (provenance per rule,
  coverage evidence from admitted-asset probes, four provisional
  candidates flagged for freeze review, disclosed υ-convention
  deviation from the Strong's XML).
- Full-build pipeline (v1.0, Act B): production package `scripts/obd/`
  and entry point `scripts/obd_build.py` implementing ingestion (S1),
  evidence joins and tiered alignment with the Q9 fixing-record
  assertion (S2), the morpheme/entity layer with C3 word-level
  anchors, the P1 provenance extension, and the decision-2 English
  lemma contract (S3), deterministic serialization and output-tree
  emission (S4), the §10.2 validator inventory, and the S5
  build-comparison harness. Fixture-based test suite in
  `scripts/tests/` (synthetic fixtures only; no corpus content).
  Derivation documentation draft: `docs/DERIVATION-draft-v1.0.md`.
- Decision-2 English lemma contract finalized (2026-12-21): frozen
  assets placed at `scripts/obd/assets/` (table 235 entries, five
  guarded suffix rules with 63 guards, annotations, and the eight
  unresolved owner decisions — byte-identical to the verified
  proposal baseline, SHA-256 recorded in the derivation record);
  `docs/DERIVATION-draft-v1.0.md` finalized and renamed to
  `docs/DERIVATION-v1.0.md` as the canonical derivation record
  (owner-approved interpretation of the decision-2
  "frozen in DERIVATION.md" commitment). No code change; no dataset
  output change; the eight owner decisions remain unresolved.

### Changed

- Act C Conflict 1 resolved — `chapters.json` is now a canonical
  build-generated core output (owner direction 2026-12-25, ACCEPTED;
  build-pipeline decision, **not** a schema revision — schema v0.2.0
  already supports Chapter entities). The reference validator
  requires every non-null `verse.chapter_id` to resolve against the
  Chapter registry; the previous v1 omission (plan S3 item 6) was
  incompatible with it. Generation is deterministic and projected
  from the admitted verse inventory (union of the three sources'
  verse records reconciled at S1): a chapter exists exactly when at
  least one source-supplied verse supports it — unsupported empty
  chapters are never manufactured; an out-of-registry book in the
  verse inventory is a hard stop. New serializer kind `out.chapter`
  and serialization-check mapping; S3 emission order places chapters
  before verses; S4 coverage reports Chapter completeness and
  structural consistency (per-book counts, contiguity from 1,
  support-by-verses, OT scope unchanged — VerseMap-bounded). Act C
  design amended by marked amendment blocks (design §9.1/§9.4,
  stage-plan notes); the verbatim Appendix A plan text is preserved
  unedited. The original pinned conflict test was replaced by two
  tests reflecting the corrected contract: chapter emission + full
  tier passage, and the still-open Conflict 2 pin (reference
  validator vs decision-2 unknown-class `lemma_id: null`). 11 new
  chapter tests plus the conflict-test split (287 total):
  complete coverage, missing-chapter /
  invalid-book / incorrect-number detection via the real reference
  validator over tampered trees, duplicate-ID impossibility pinned
  at emission, verse→chapter resolution, determinism, S4 reporting.
  Legacy tokens.json remains omitted.
- Greek New Testament source replaced: the Faithlife SBLGNT XML and the
  CrossWire StrongsGreek SWORD module are removed. The single Greek NT
  source is now MorphGNT (SBLGNT Edition, commit `aaed91e`): text,
  morphology, and lemmatization in one TSV. Greek lemmas are joined to
  Strong's identifiers via `morphgnt/strongs-dictionary-xml` (CC0, commit
  `dd6758b`, v1.9). See `source_texts/morphgnt/SOURCE.md` and
  `source_texts/strongs-dictionary-xml/SOURCE.md`.
- The John 1 example now has full Greek coverage: tokens, words, morphemes
  (with MorphGNT part of speech), Greek lemmas, Greek Strong's entries, and
  Greek/English morpheme alignments (`alignments/sblgnt-kjv1769.json`)
  bridged via `strong:G` codes in the KJV Raw output. Backlog item C1 is
  complete.
- License-first change: the dataset content is now declared under
  CC BY-SA 4.0 (structural data); the repository code remains MIT.
  `data/core/dataset.json` and the builder descriptor reflect the new
  dataset license.
- `scripts/diatheke_strongs.sh` now supports StrongsHebrew only; Greek
  lexicon access reads `source_texts/strongs-dictionary-xml/strongsgreek.xml`
  directly in the builder.
- Example dataset (`examples/gen1_jhn1/`) rebuilt so the shipped output
  matches the 0.2.0 feature claims: token files for Hebrew, Greek, and
  English; English lemmas; Hebrew/English morpheme alignments with alignment
  groups and NONE alignments; punctuation, marker, number, and
  morpheme-only word tokens; Strong's data.
- `data/core/sources.json` populated with the three text sources; the stale
  SBLGNT provenance (release v1.2, non-reproducible directory hash
  `40a7e88f...`) is replaced by the MorphGNT commit pin. `data/core/dataset.json`
  now holds descriptor fields only.
- Validator now reads the `core/dataset.json` descriptor: `dataset.json` is a
  required core file, `dataset_id` must be present, `schema_version` must match
  the supported schema (0.2.0), and a missing `dataset_license` is warned
  about. Sources that declare `books_included` are cross-checked against the
  books present on disk.
- `data/core/books.json` populated with the canonical 66-book registry
  (39 OT + 27 NT, canonical order), using the six schema-defined Book
  fields; `canonical_name` is null throughout pending a future naming
  decision. Registry population for dataset production only: this is
  not a dataset release, schema change, or version change.
  `data/README.md` updated to reflect that the book registry is no
  longer a placeholder.

### Known Limitations

- English target-side alignment is partial in the example datasets. The Greek
  and Hebrew source sides are fully aligned, but in
  `alignments/sblgnt-kjv1769.json` 773 of 1006 English morphemes (77%) are
  aligned; the unaligned words are translationese (function words with no
  one-to-one Greek word), idiom/particle words from a single Greek word, and
  a small set of content words stranded by the first-match-wins matcher.
  Some `none`-type pairings are structurally closest rather than semantically
  exact (G3588 articles). Documented in the README and `examples/README`;
  completing the English side is tracked in the project backlog.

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