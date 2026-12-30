# Derivation Record — v1.0 Full Build

Status: **canonical v1.0 derivation record — finalized 2026-12-21
(under owner authorization of 2026-12-20).** This
file (finalized from the Act B draft `docs/DERIVATION-draft-v1.0.md`,
renamed on finalization) is the authoritative derivation contract for
the v1.0 full build. The root `DERIVATION.md` remains unchanged as the
shipped record for prior builds and is not modified until the first
full-build dataset is published (Act C+).

**Governance note (owner-approved 2026-12-20).** The decision-2 policy
record commits that "the final rule set, guard lists, and table are
frozen in DERIVATION.md before implementation proceeds." The owner has
approved the interpretation that this commitment is satisfied by this
record plus the frozen assets under `scripts/obd/assets/`, and that the
root `DERIVATION.md` retains its historical-build role. This is a
documented interpretation recorded for audit, not a silent substitution.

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
   guard lists are frozen assets under `scripts/obd/assets/` (see the
   Decision-2 section below); a missing asset is a fail-closed error,
   never a fabricated default.
8. **Serialization**: single field-order table, `ensure_ascii=False`,
   `indent=2`, trailing newline, deterministic key order; unknown
   fields fail closed. Alignment expansion (T2 → one entity per
   target-side morpheme) shares one output group ID per group,
   numbered sequentially per verse scope.

## Decision-2 frozen English lemma contract

Finalized 2026-12-21. The frozen assets are placed at
`scripts/obd/assets/`, co-located with the consuming code
(`scripts/obd/morphemes.py`), byte-identical copies of the verified
proposal baseline. They are project-owned production inputs, distinct
from the generated dataset output under `data/`.

### Asset identity

| Asset | Path | SHA-256 |
| --- | --- | --- |
| Irregular table (235 entries) | `scripts/obd/assets/proposed-table.json` | `50e86e2476e2f4a06bb9853aa585a6d6280874b202a6c0a943a08640ae168974` |
| Suffix rules + guard lists | `scripts/obd/assets/proposed-rules.json` | `a23b21d85edfc065c98568d185eb419f5f8710d0ab6859da89c38cc24441bd31` |
| Table annotations (evidence) | `scripts/obd/assets/proposed-table-annotations.json` | `4f8598b6ba74ca296f84e774b4ddfd6bf2a61ffc764f0e84ff47c552d1be40aa` |
| Rules annotations (evidence) | `scripts/obd/assets/proposed-rules-annotations.json` | `e684483de4f79d75d587437fe5d2771cd7b838dd98bd10da4503189f4516d270` |
| Owner decisions (8 unresolved cases) | `scripts/obd/assets/proposed-table-owner-decisions.json` | `5c78ab42e8ee37fe62a5fbd3f803ad9de4378de36442b816b21edb654666ea81` |

Provenance: preserved baseline
`/home/phil/obd-files/decision2-asset-proposal/` (20 files), verified
against `decision2-reproduction/verification/post-durability-checksums.txt`
and independently verified (80 pass / 0 fail / 0 warn,
`decision2-reproduction/verification/independent_verify.py`). Placed
copies were checksum-verified byte-identical after placement. Loader
inputs are the table and rules assets; the annotation and
owner-decision files are evidence artifacts accompanying the contract
and are not loader inputs. The assets are frozen: corrections proceed
only through a documented, owner-approved revision.

**Revision 1 (2026-12-29, owner-approved):** the `always` guard
amendment — one guard added to the `-s` rule (rules asset
`39fed9e9…2957959` → `a23b21d8…441bd31`; rules annotations
`5c811df5…c3ee5` → `e684483d…16d270`). Every other asset is
byte-identical to the frozen baseline. Decision record:
Archivum-data `knowledge/decisions/always-lexical-form-decision.md`;
addendum below. The preserved baseline directory and the
owner-decisions asset (`5c78ab42…`, historical record of the
proposal-phase cases) are unchanged.

### Frozen contract content

- **Table**: 235 entries (lowercased surface → base form): 25 seed +
  118 reconciliation additions + 92 pre-reconciliation entries;
  `beest` removed per the owner disposition recorded in the annotations.
- **Rules**: five guarded suffix rules, uniform `min_remainder: 2`,
  64 guards total (63 at freeze; +1 per revision 1, 2026-12-29):
  - `s` — 36 guards (e.g. `amos`, `righteous`, `themselves`, `yes`,
    `always`)
  - `ed` — 12 guards (e.g. `beloved`, `hundred`, `need`, `wicked`)
  - `ing` — 13 guards (e.g. `according`, `evening`, `bring`, `nothing`)
  - `eth` — 0 guards
  - `est` — 3 guards (`forest`, `harvest`, `priest`)

  A guard prevents the suffix rule from applying to its token; a guard
  hit routes to default, it never marks the token unknown.
- **Derivation order** (contract steps 1–8): unit validity →
  internal-apostrophe unknown → lowercasing → irregular table →
  guarded suffix rules → attestation gate → default rule → unknown.
  The attestation gate confirms a rule-generated candidate only if the
  remainder is attested as a corpus surface or a table base entry;
  otherwise the token is unknown.

### Classification semantics

The four mechanisms are distinct and must not be collapsed:

- `table` — deterministic table-based derivation.
- `rule+attestation` — deterministic suffix derivation passing the
  attestation gate.
- `default` — the surface is retained as the lemma by the existing
  contract. This does **not** establish that the surface has only one
  lexical identity or interpretation.
- `unknown` — derivation could not establish a lemma under the
  contract. This is an honest unresolved result, not necessarily a
  malformed input.

The `default` and `unknown` populations remain available for downstream
analysis; neither is an automatic correction target. Coverage baseline
(full KJV, 808,223 tokens / 12,491 distinct surfaces): table 56,205;
rule+attestation 48,512; default 685,345; unknown 18,161.

### Unresolved owner decisions (carried forward)

Eight cases remain **unresolved** (`status: owner-judgment` in
`proposed-table-owner-decisions.json`), with evidence, alternatives,
recommendations, and limitations preserved in that file:

`bare`, `always`, `beginning`, `living`, `more`, `most`, `worse`,
`worst`.

None is resolved by this finalization, and no option is selected on
the owner's behalf. They are carried forward for the downstream
ambiguity detection and resolution analysis (Archivum-data planning
artifact "Decision-2 Downstream Handoff — Ambiguity Detection and
Resolution"), followed by owner adjudication where necessary.

### Architectural boundary

Decision-2 is the deterministic morphological derivation stage. It
does not claim to provide complete grammatical, lexical, or semantic
disambiguation at the word-occurrence level; its output is the stable
input to subsequent processing. No contextual resolver, POS tagger,
LLM, semantic classifier, or other ambiguity-resolution mechanism is
part of the Decision-2 implementation or contract, and none may be
introduced into it silently. Decision-2 does not depend on any
unimplemented ambiguity-resolution system.

## Known limitations (v1.0)

- Greek lemma identifiers require SBL transliteration
  (`spec/transliteration.md`). No frozen SBL transliterator asset
  exists yet; `greek_lemma_id` fails closed without one. This is a
  named dependency for Act C, not a code defect.
- The English lemma table and rule contents are now frozen and placed
  (2026-12-21, above); the eight owner decisions recorded in the
  owner-decisions asset remain unresolved (owner-judgment).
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
- The Decision-2 assets are checksum-identified above; a placement
  mismatch is a fail-closed condition, never a silent re-freeze.

All transformations described here are deterministic given the same
input sources, manifest pins, frozen assets, and tool versions.
## Addendum — unresolved-lemma mechanism stage and the approved M3/M4 extensions

Recorded 2026-12-28 under the owner work authorization "Execute
approved M3 and M4 owner decisions." Additive post-Decision-2 record;
no frozen asset, no Decision-2 output, schema v0.2.0, Act A, Act B,
or canonical emission is modified by anything recorded here.

### Owner decisions (2026-12-28) and their scope

- **M3 — external lexicon source:** Wiktionary/Kaikki is approved as
  the primary external English lexicon source for the M3 population
  (regular inflections whose bases are valid English but unsurfaced
  in the KJV corpus). Scope: attestation of unsurfaced bases only;
  the lexicon is never consulted where corpus attestation or the
  Decision-2 tables already decide, and never fires on judgment-routed
  (M7), protected (false-friend), or M4 proper-name tokens.
- **M4 — proper-noun policy:** Option A (identity lemmas) approved
  for the exact adjudicated plain `PROPER_NAME` inventory (401 tokens
  / 1,309 occurrences): the lemma is the token's own lowercased
  surface under the existing English lemma-ID convention, gated on
  the approved corpus-surface evidence gate. Proper-name status is
  never inferred from capitalization or heuristics — only the census
  adjudication gates it.
- **En-dash proper names (254 tokens / 761 occurrences):** deferred
  pending a separate normalization policy. They remain
  `pending-proper-noun-policy`; their en dashes are never stripped,
  replaced, split, or normalized.

### M3 source pin, license election, and derived asset

- Source: Kaikki.org raw Wiktextract data (English Wiktionary
  edition), `https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz`,
  extracted 2026-10-30 from the enwiktionary dump dated 2026-10-01
  with wiktextract `19f9a3006a405fb7bfb40193dca41c7117a009a5` and
  wikitextprocessor `6f96ddf5f3466707f1869fe6618390fd77dfd109`.
  Retrieved 2026-12-28T00:50:21Z; 3,082,476,978 compressed bytes;
  SHA-256 `5ff2c072f8099f2d2ce484bd6957bf179f046d2ad37bc36555edf8bb84cb5291`.
  Upstream dump anchor: `enwiktionary-20261001-pages-articles.xml.bz2`
  SHA-1 `f9ed426c69c6b21d026613bd0f200c2aaa1145e9` (Wikimedia
  publishes md5/sha1 only). The Kaikki URL is mutable; the derivation
  is pinned by retrieval timestamp, byte size, and SHA-256 of the
  exact bytes retrieved, verified fail-closed at derivation time.
- License: Wiktionary content is CC BY-SA 4.0 (legacy GFDL history);
  the OBD reuse election is **CC BY-SA 4.0**, recorded in the asset.
  Attribution: Wiktionary contributors; wiktextract by Tatu Ylonen
  (LREC 2022); Kaikki.org. Glosses, definitions, examples, and all
  non-headword/non-inflection content are excluded from the
  derivation.
- Derivation: `scripts/derive_external_lexicon.py` (deterministic;
  SHA-256 recorded inside the asset), scoped to the 609
  census-adjudicated M3-class tokens; English entries whose headword
  or single-word inflected form is a candidate are kept with headword,
  part of speech, and (form, tags) only.
- Derived asset: `scripts/obd/assets/external-lexicon-en-v1.json`,
  SHA-256 `5619154fc00d982a870356d9285b0afa0d6d99fb66733bd20a8cc2464aef4ae1`
  (1,536 records, 1,130 headwords, 2,817 form links; 586/609
  candidates with a lexicon footprint). Non-frozen companion asset
  (see `scripts/obd/assets/README.md`); the loader
  (`scripts/obd/external_lexicon.py`) verifies the pin and fails
  closed. The resolver is local-first: it consumes only this pinned
  asset and never queries the network or an unpinned source.

### Mechanism identifiers and evidence semantics

- **M4** (resolved): mechanism `M4`, rule `identity-proper-name`,
  attestation tier = the approved corpus-surface gate (exact then
  case-fold); lemma = lowercased adjudicated surface.
- **M3** (resolved): mechanism `M3` (chained after the M1 stage when
  applicable, e.g. `M1a+M3`), rule `external-lexicon(<headword>)`,
  attestation tier `external-lexicon:<asset-sha-256 prefix>` — a new
  evidence tier distinct from frozen Decision-2 and the extension.
  The token must be attested by the lexicon as an inflected form of
  **exactly one** headword; competing headword analyses abstain
  (`abstained-ambiguous`), missing evidence stays
  `pending-external-lexicon`. No hunspell, no spelling plausibility,
  no lexical authority outside the pinned asset.
- M6 possessives inherit these dispositions through the established
  delegation (no independent possessive rule): the nine proper-name
  possessives and any lexicon-resolved base resolve/abstain with the
  base.

### Real-corpus results (production S1 kjv1769 IR, 66 books)

> [2026-12-28 correction: these figures predate the M2-B adjudication
> correction (three tokens moved from M2 identity to M7 judgment).
> Current authoritative figures: resolved 14,545 occ / 1,631 tokens;
> `requires-scholarly-judgment` 115 / 24 tokens; M2 2,658 occ. See
> the M2 governance-closure and emission-integration addendum below.]

Reconciled at exactly 15,847 occurrences / 1,998 tokens, every
occurrence in exactly one disposition, zero `unclassified`,
deterministic byte-identical reruns, frozen assets byte-identical
after the run:

- resolved 14,548 occ / 1,634 tokens;
- `abstained-ambiguous` 203 (20 tokens — competing Wiktionary
  headword analyses, e.g. cherubims → cherub/cherubim,
  determined → determin/determine);
- `abstained-base-ambiguous` 1, `abstained-base-unresolved` 15;
- `pending-external-lexicon` 80 (46 tokens — closed compounds and
  archaic -eth forms without unambiguous lexicon evidence);
- `pending-proper-noun-policy` 761 (en-dash deferral, unchanged);
- `pending-normalization-policy` 13; `requires-scholarly-judgment`
  112 (unchanged, audit preserved); `excluded-false-friend` 114
  (protected).

### Limitations and boundary confirmation

- The lexicon asset is scoped to the current M3 candidate set; a
  future population requires an additive re-derivation (new asset
  version), never an in-place edit.
- Wiktionary's archaic-variant headwords (belie/bely, fix/fixe)
  produce honest ambiguity abstentions rather than silent picks.
- Canonical emission remains unchanged and owner-gated; the
  mechanism stage is disposition-only. No schema change; the M2 /
  frozen-s-rule governance question remains open and untouched.

## Addendum — M2 governance closure and canonical English lemma emission integration

Recorded 2026-12-28 under the owner work authorization covering M2
governance closure (decisions M2-A/B/C) and the bounded integration of
the approved resolution stack into canonical English lemma emission.
Additive: no frozen asset, no Decision-2 output, schema v0.2.0, Act A,
Act B, or en-dash deferral is modified by anything recorded here.

### M2 owner decisions (2026-12-28)

- **M2-A — acceptance:** M2 is formally accepted as an additive,
  disposition-only tier — contract-default restoration under a
  verified uniqueness guard, not a new lemma tier. Frozen Decision-2
  is not reopened. The six distinct resolution/evidence classes in
  canonical emission are recorded in the taxonomy section below.
- **M2-B — corrections:** the three defective census adjudications
  (`partakest`, `scarest`, `trimmest` — archaic 2sg verbs misfiled
  as `BASE_FORM_EST` with empty notes) are reclassified to
  `ARCHAIC_FORMS` with full historical-morphological analysis,
  proposed bases (`partake`, `scare`, `trim`), locus/Strong's
  evidence, and provenance notes, routing them to M7 scholarly
  judgment per the dureth precedent. Asset
  `unresolved-adjudications.json` version 1.0.0 → 1.1.0 with a
  `corrected` + `corrections` provenance block; the census inventory
  was updated consistently. No lexicon attestations were
  manufactured (the pinned M3 lexicon is scoped to its candidate
  classes; a full correction path would require an additive lexicon
  re-derivation v2 from the preserved M3 source). Source-token
  spelling is untouched.
- **M2-C — note-required safeguard:** `load_adjudications` now
  fail-closed validates that every adjudicated identity record
  (classes in `ADJUDICATED_IDENTITY_CLASSES`) carries a meaningful
  note: present, a string, ≥ 10 characters after stripping,
  alphabetic, non-placeholder, and not a mere repetition of the token
  or class name. All violations are collected and raised together.
  The gate is deliberately narrow (mechanical families and pending /
  judgment classes are gated by their own mechanisms); the corrected
  three records carry complete notes.

### Six-class resolution and evidence taxonomy (M2-A)

1. **Frozen Decision-2 contract** — irregular table, guarded regular
   rules, and default under the attestation gate. Canonical, strongest,
   never overridden by anything below.
2. **Deterministic extension** (`resolution.py`, M6 extension tier) —
   a unique attested candidate under the frozen rule mirror (e.g.
   -ed e-restoration). Corpus-attested; additive.
3. **Mechanical identity mechanisms** (M1/M2/M5/M6 class-gated) —
   contract-default restoration under a verified uniqueness guard and
   self-attestation; disposition-only per M2-A; additive.
4. **External lexicon attestation** (M3) — the pinned
   `external-lexicon-en-v1.json` (SHA-256 `5619154f…`, fail-closed)
   attests unsurfaced bases; never consulted where corpus attestation
   or Decision-2 already decides.
5. **Owner-adjudicated policy classes** — M4 proper-noun identity
   (Option A, exact adjudicated inventory); deferred en-dash and
   normalization policies remain pending by owner decision.
6. **Scholarly judgment and protected abstentions** (M7,
   false-friend exclusions, ambiguous abstentions) — honest nulls; a
   lemma is never manufactured.

### Emission integration (bounded, owner-authorized)

`unresolved.build_resolution_stack(kjv_books, contract,
corpus_surfaces, adjudications, lexicon=None)` runs once,
corpus-wide, in `stage_s3` before family construction. Precedence
per token is explicit and deterministic: frozen Decision-2 (applied
per token in `_build_kjv`; never overridden) > extension >
class-gated mechanism dispositions over the adjudicated population
(`no-evidence`, `abstained-apostrophe`, `abstained-invalid-unit`,
`excluded-false-friend`; extension-level `ambiguous` /
`abstained-no-rule` never reach the mechanism tier). Protected,
pending, judgment, and abstained tokens receive no stack entry —
emission preserves the honest null. `morphemes.build_family` gains
an optional `additive_stack` parameter (absent = byte-identical
frozen-only behavior); additive counts land in a separate
`observations["additive_mechanisms"]` key, leaving the existing
`lemma_mechanisms` untouched. Additive bases get Lemma entities, so
morpheme → lemma references stay valid. No schema change:
`x_obd_provenance` remains forbidden on kjv1769 morphemes (P1 rule);
tier provenance lives in (1) the informational
`dataset-metadata.json` eng `lemma_origins.additive_stack` entry,
(2) the deterministic `resolution-stack-report.json` validation
artifact written by `stage_s3`, and (3) this addendum. The lexicon
pin is now a production constant (`stages.EXTERNAL_LEXICON` /
`EXTERNAL_LEXICON_SHA256`), loaded fail-closed.

### Real-corpus verification (production S1 kjv1769 IR, 66 books)

Per-book `build_family`, frozen-only vs integrated:

- 744,689 kjv1769 morphemes; frozen-only resolved 715,630;
  integrated resolved 743,387 = 715,630 frozen + 13,212 extension +
  14,545 mechanism; honest nulls 1,302.
- Frozen-resolved morphemes are byte-identical between the two runs
  (per-morpheme assertion); additive entries only fill previously
  null slots.
- Deterministic: repeated runs are byte-identical (morphemes and
  stack summary).
- Full-population validation (15,847 occ / 1,998 tokens) after the
  M2-B correction: all checks pass; resolved 14,545 / 1,631;
  `requires-scholarly-judgment` 115 / 24; exactly three dispositions
  moved versus the pre-correction run; all others unchanged.

### Boundary confirmation

Canonical emission integration does not authorize publication or
release, full S0–S5 execution, schema change, frozen-asset change,
SBL integration, en-dash resolution, or automatic M7 resolution.
Conflict 2 (reference validator vs contract-mandated null
`lemma_id`) remains pinned and open.

## Addendum — Conflict-2 disclosure policy and the M8 adjudicated archaic-recovery mechanism (2026-12-28)

This addendum records two owner-directed workstreams completed on
`full-build-v1.0`: (A) the Conflict-2 resolution at the
validation-policy level, and (B) the autonomous resolution of the
`requires-scholarly-judgment` residual (24 tokens / 115 occurrences)
via a new bounded mechanism, M8.

### Conflict 2 — disclosed baseline (Gate A Option 1)

Conflict 2 (reference validator `tools/validate.py` rejects the
contract-mandated null `lemma_id` in `kjv1769/morphemes.json`) is
resolved at the validation-policy level, not by any artifact change:

- The reference validator runs unmodified (pin verified:
  `85a3cc06c2c316310da780dba819b0ee15a7f229033bc7e2be7d3315212abb9e`).
- `scripts/obd/validate.py` classifies its output three ways:
  **PASS** (exit 0, no errors); **DISCLOSED** (every error line
  matches the exact Conflict-2 signature —
  `ERROR: texts/eng/kjv1769/morphemes.json: morpheme lemma_id
  missing None` — the count equals the emitted null-lemma population
  read back from the emitted file, and the validator hash equals the
  pin); **FAIL** (anything else: unrelated errors, count
  mismatch, changed signature, tampered validator). DISCLOSED is
  never reported as PASS; FAIL aborts the build.
- When DISCLOSED, a human-readable
  `spec-validation-disclosure.md` is written into the run directory
  and the machine-readable report carries the classification.
- Conflict 1 (chapters.json canonical core) was resolved 2026-12-25
  (`6e982b3`): no disclosure signature; chapter-class errors remain
  hard FAILs. Pinned by `test_conflict_2_disclosed_not_passed` and
  `scripts/tests/test_spec_disclosure.py` (10 tests).

The disclosure policy changes no schema, no validator, no frozen
asset, and no resolution output. The Dec-25 lesson's "disclosed
baseline" option (schema revision and unauthorized downstream
extension were the alternatives) is the owner-approved path; this
assignment is the owner approval.

### M8 — adjudicated archaic/variant base recovery

The M7 residual (115 occurrences across 24 tokens
adjudicated `ARCHAIC_FORMS` / `AMBIGUOUS_JUDGMENT`, plus the
`dureth` carve-out inside the `-eth` ladder) was investigated
autonomously (owner assignment 2026-12-28) and 22 of the 24 tokens
(104 occurrences) are resolved by a new mechanism, M8
(`scripts/obd/unresolved.py`, `ARCH_RECOVERY_MAP`).

Design constraints (all enforced by tests):

- **Explicit bounded per-token inventory** — the ORDINAL_MAP /
  VES_MAP pattern; never a general suffix-stripping rule. A token
  outside the inventory keeps its M7 honest null.
- **Class gating** — entries fire only where the token's adjudicated
  class routes to judgment (the `JUDGMENT_CLASSES` fall-through, or
  the `-eth` ladder ahead of the `M1_JUDGMENT` carve-out). Protected
  false friends, identity classes, and proper names never reach M8.
- **Shape guards, fail-closed** — every entry carries a mechanical
  guard (2sg `-est` stem match with gemination handling and a
  superlative-exclusion re-check; 3sg `-eth` stem match;
  `-ied → -ish` variant equation; `f→ves` irregular equation;
  identity self-equation). A malformed or tampered entry falls
  through to M7; it never resolves.
- **Honest attestation tiers, recorded never manufactured** — each
  entry records its tier (`corpus-surface`,
  `lexicon-pinned-direct`, `lexicon-pinned-headword`,
  `wiktextract-headword`, `wiktextract-preserved-source`,
  `derivation-only`, `self-attested`), the full linguistic analysis,
  the alternatives considered, and whether the base is corpus-
  attested (most are not — that is why the tokens were in the
  residual population). The adjudication, not the corpus gate, is
  the authority for resolution.
- **Evidence sources** — production S1 IR verse contexts with
  Strong's numbers; the preserved Wiktionary/Kaikki dump (Archivum-
  assets pin `3f7fb3a`, `kaikki-m3/raw-wiktextract-data.jsonl.gz`,
  two full headword scans preserved in the OBD working-data area
  (`~/.local/share/openbiblicaldataset/archives/obd-judgment-investigation/`,
  migration map in `MIGRATION.md` there; `/tmp` is not an OBD
  working location as of 2026-12-29); the pinned M3
  lexicon; corpus surface counts.

Governance note: the M3 restriction "the lexicon never fires on
judgment-routed tokens" governs the M3 *mechanism* (the automatic
tier). Citing the pinned lexicon as *evidence inside an explicitly
adjudicated per-token M8 entry* is a different, documented governance
act: the map entry — not an automatic lookup — is the authority, and
the citation is recorded verbatim in the disposition evidence.

### Dispositions (all 24 tokens; before → after)

Resolved via M8 (22 tokens / 104 occurrences; tier in parentheses):

- `partakest → partake` (wiktextract-headword), `scarest → scare`
  (wiktextract-headword), `trimmest → trim`
  (lexicon-pinned-headword) — the M2-B trio; archaic 2sg present
  `-est` (stem + e-restoration; `trimmest` gemination reduction);
  Job 7:14 coordinate `terrifiest` is decisive internal evidence for
  `scarest`; Rom 11:17 and Jer 2:33 supply the thou contexts.
- `dureth → dure` (wiktextract-preserved-source) — supersedes the
  M1_JUDGMENT carve-out: the preserved source attests archaic `dure`
  ("to last, continue, endure"), exactly the period-lexicon evidence
  the carve-out recorded as missing.
- `astonied → astonish` (lexicon-pinned-headword; corpus-parallel
  `astonished` 34x), `dyed → dye` (lexicon-pinned-direct; textile
  contexts), `hungred → hungry` (corpus-surface, 30x; obsolete
  equation; the `an-/on-` prefix construction), `prised → prize`
  (corpus-surface, 2x; appraisal context).
- `bolled → boll` (wiktextract-preserved-source; flax "went to
  seed"), `grisled → grizzled` (direct variant equation),
  `broided → braid` (form-of chain; hair context),
  `cieled → ceil` (form-of chain via `ciel`; corroborates the
  census metathesis analysis), `hoised → hoise` (period base
  retained; modern `hoist` disclosed), `pilled → pill` (obsolete
  peel sense; corpus-parallel `peeled` 3x),
  `strowed → strew` (form-of chain), `pransing → prance`
  (derivation-only), `sodering → solder` (smith context excludes
  the `soda` relation), `tabering → tabor` (verb senses; the corpus
  `tabor` place-name homograph disclosed, not treated as
  attestation).
- Identity lemmas (citation forms, self-attested): `downsitting`,
  `leasing` (both independent archaic headwords in the preserved
  source; the frozen `-ing` rule had correctly abstained),
  `ourselves` (reflexive pronoun; the frozen guard-list precedent
  for `themselves`/`yourselves` plus standard pronoun
  lexicography; `ourself` is corpus-unattested and proscribed).
- `beeves → beef` (wiktextract-preserved-source; irregular
  f↔ves alternation, M1c family; the naive `bee` reading is wrong).

Honest nulls preserved (2 tokens / 11 occurrences; autonomous
evidence dispositions recorded in `JUDGMENT_DISPOSITIONS` and in the
disposition evidence — no owner/annotator escalation):

- `liers` (10 occ; PROVISIONAL, candidate `lier`) — all occurrences
  are the set phrase "liers in wait"; the morphological singular
  exists but no permitted source attests the ambush sense; `liar`
  is contextually excluded. The null is preserved rather than
  forced.
- `Chemarims` (1 occ; INSUFFICIENT-EVIDENCE, candidate `chemarim`)
  — no permitted source attests any base (two full preserved-source
  scans carry no chemar- headword; the corpus is unattested),
  unlike the Lubims→lubim precedent whose base was corpus-attested.
  The mechanical strip would lack the attestation gate the project's
  own precedent had.

### Regression and verification

- Full suite: 491 tests OK (10 new M8 tests; six pins updated: the
  three M2-B corrected tokens and `dureth` now resolve via M8;
  the M7 class-gating tests use tokens outside the bounded map).
- Full-population validation (15,847 occ / 1,998 tokens): all eight
  checks pass; resolved 14,649 (was 14,545, +104);
  `requires-scholarly-judgment` 11 (was 115); classes agree with the
  census; deterministic reruns byte-identical.
- Emission comparison: integrated resolved 743,491 (was 743,387,
  +104); frozen-resolved morphemes byte-identical; additive entries
  only fill previously null slots; honest nulls 1,198 (was 1,302).
- M1b positive control `terrifiest` unchanged (M1b, exact tier);
  superlative false friends (`holiest`, `goodliest`, `mightiest`)
  unreachable by M8 (exclusion list re-checked in the guard, and
  absent from the map); en-dash names untouched; protected
  false friends still excluded; M2/M3/M4/M6 populations unchanged.

### Boundary confirmation

No schema, validator, frozen-asset, lexicon-pin, M4-policy, or
SBL-worktree change. No release, no S0–S5 full build, no
fabricated attestation. M8 is an adjudicated inventory under the
same governance as the census and M2 corrections: its evidence,
tiers, and alternatives are recorded per token in the code and in
the disposition output.

## Addendum — residual closure: `liers`, `Chemarims`, and the M8 audit (2026-12-28)

The 2026-12-28 residual-closure assignment resolved the last two
honest-null judgment tokens and audited the full M8 inventory. The
English lemma judgment residual is now **zero**: 24 tokens / 115
occurrences, all resolved through M8.

### `liers → lier` (10 occurrences)

- Analysis: regular plural of the historical English agent noun
  `lier` (ME `lier`, `lie + -er`; the preserved source records the
  etymology with the `ligger`/`lidger`/`ledger` cognate formation).
  All 10 occurrences are "liers in wait" (JDG/JOS ambush contexts) —
  agent noun plus adverbial.
- Structural precedent: the frozen s-rule derives exactly this base
  (`liers` − s = `lier`); only the step-6 attestation gate abstains,
  because `lier` is not a KJV surface. M8 reproduces the frozen
  mechanism's intended output on adjudicated evidence.
- Convention: the Decision-2 lemma convention retains the
  orthographic inflectional base (regular-plural → singular base,
  as in the INFLECT_PLURAL family); it does not normalize a
  substantivized use to the verb `lie`, and `lay` is a past-tense
  form, not the token's grammatical form.
- Corroboration: public-domain historical Hebrew lexicography
  (Gesenius; Hark's Students' Hebrew and Chaldee dictionary) renders
  the underlying substantivized Hebrew participial form as
  "lier-in-wait" / "liers in wait, lurkers" — headword-equation
  citation, not incorporated text.
- Attestation (tier `wiktextract-headword`): independent headword in
  the preserved source with recorded ME etymology; corpus-unattested
  (the frozen gate's exact blocker); absent from the scoped M3 asset.
  False alternatives excluded and recorded: `liar` (distinct lexeme),
  `lie` (part-of-speech normalization), `lay` (wrong form).

### `Chemarims → chemarim` (1 occurrence)

- Hebrew evidence: ZEP 1:4 הַכְּמָרִים (ha-kemariM) — definite
  article + masculine plural. The preserved in-repo public-domain
  Strong's Hebrew lexicon (`source_texts/strongshebrew`, SHA-256
  `51bd1f67…`, Strong 1890/CrossWire encoding) records H3649
  `kamar`: "an ascetic … i.e. an idolatrous priest (only in plural):
  --Chemarims (idolatrous) priests", from root H3648. The word is a
  common-noun title, not a proper name; the KJV capitalization is
  conventional and is not evidence of proper-name status (pinned by
  test: a PROPER_NAME adjudication takes the M4 path, never M8).
- Lemma decision: `chemarim` — the transliterated Semitic plural
  headword with the English -s overlay stripped, following the
  corpus's own Lubims→lubim precedent base-shape logic (that
  precedent resolves through the extension tier's case-fold
  attestation; `chemarim` is unattested, so M8 supplies the
  adjudicated base). `komer`/`kamar` (the Hebrew lexical singular)
  was considered and rejected: eng-layer lemmas are English
  orthographic surface forms; source-language lemmas belong to the
  Hebrew layer. `chemarims` identity (plurale-tantum style) was
  rejected: the -s is an English pluralization overlay on a
  transliterated borrowing.
- Attestation (tier `hebrew-lexicon-reference`): base not
  corpus-attested, not in the preserved English Wiktionary source,
  not in the scoped M3 asset; the headword form is established in
  the preserved public-domain Strong's lexicon and biblical
  reference usage. Recorded as reference-lexicographic support, not
  as a corpus or English-lexicon attestation. The prior
  INSUFFICIENT-EVIDENCE null was too conservative: it demanded an
  English-lexicon attestation the project's own precedent does not
  require for transliterated Semitic plurals.

### M8 audit (all 24 entries)

Every entry was re-verified against the evidence artifacts (two full
preserved-source headword scans, corpus surface counts, pinned-lexicon
probes, production IR contexts + Strong's):

- All recorded analyses, equations, and sense matches confirmed
  verbatim against the preserved source (e.g. `pill` obsolete
  "to peel; to remove the outer layer of hair, skin, or bark";
  `strow` "obsolete form of strew"; `grisled` "obsolete form of
  grizzled"; `dure` archaic "to last, continue, endure"; `boll`
  "to form a boll or seed vessel; to go to seed"; `soder` "obsolete
  form of solder"; `taber` "obsolete spelling of tabor" with the
  tabor verb senses; `hungred` obsolete = "hungry"; `prise` "obsolete
  form of prize"; `ourself` tagged proscribed, one sense literally
  "reflexive of we: ourselves").
- One wording correction: the `scarest` entry's same-verse
  `terrifiest` comparison is recorded as internal syntactic
  **corroboration**, not the sole lexical proof (the lexical proof
  is `scare`'s own headword sense "to frighten, terrify, startle").
- `partakest` tier distinguished as required: `partake` is an
  independently attested Wiktionary headword (formal verb senses
  matching Rom 11:17) and is absent from the scoped derived asset —
  the two facts are recorded separately.
- No entry was found resting on a false attestation claim; no
  corpus-attestation flag overstates its evidence.

### Generalization analysis

- **Productive patterns — already deterministic elsewhere; no new
  mechanism justified.** The 2sg `-est` / 3sg `-eth` patterns with
  corpus-attested bases already resolve through the M1 ladder
  (`terrifiest`→terrify, M1b, exact tier — regression-pinned);
  regular plurals and -s forms with attested bases resolve through
  the frozen s-rule / extension (Lubims→lubim). M8's scope is
  precisely the complement: bases the attestation gates refuse.
  A new general suffix rule would either duplicate the ladder or
  become indiscriminate stripping; neither is defensible.
- **Historical spelling transformations (12 entries)** — hungred,
  cieled, grisled, sodering, pransing, broided, strowed, tabering,
  bolled, pilled, hoised, astonied: each is a one-off period
  orthography with a distinct correspondence; no productive rule
  covers them without false positives. Adjudicated inventory is the
  correct form.
- **Irregular lexical relationships (5 entries)** — beeves (f↔ves,
  M1c family semantics), dyed (lexeme dye), prised (z↔s),
  partakest/scarest (e-restoration 2sg): each mirrors an existing
  mechanism's semantics with an adjudicated unattested base.
- **Explicit lexical exceptions (5 entries)** — trimmest (geminate
  reduction), ourselves (pronoun identity; frozen guard-list gap),
  downsitting/leasing (citation-form nouns), liers (agent-noun
  plural), Chemarims (transliterated Semitic plural).
- The inventory is preserved and additive: restructuring was not
  warranted; the map entries name the mechanism family each mirrors,
  which is the auditable generalization record.

### Verification

- Full suite: 493 tests OK (2 new residual-closure tests; the M8
  sweep now covers 24 tokens; the stack no-entry test pins the M7
  contract with a synthetic out-of-map judgment token).
- Full-population validation: population reconciles 15,847 / 1,998;
  all eight checks true; resolved **14,660 / 1,655** (was 14,649 /
  1,631 pre-M8); `requires-scholarly-judgment` **0** (was 115 / 24;
  11 / 2 after the first M8 pass); M8 carries all 115 occurrences.
- Emission comparison: integrated resolved **743,502 / 744,689**
  (was 743,387 pre-M8); honest nulls **1,187** (was 1,302);
  frozen-resolved morphemes byte-identical; deterministic.
- Frozen invariants byte-identical: table `50e86e24…`, rules
  `39fed9e9…`, lexicon `5619154f…`, tools/validate.py `85a3cc06…`,
  adjudication asset `b6a00d82…` (unchanged — no asset edit was
  needed), schema v0.2.0 untouched. Conflict-2 disclosure policy
  untouched (still DISCLOSED, never PASS). En-dash deferral
  untouched. Protected false friends, M2/M3/M4/M6 populations
  unchanged.

### Remaining English lemma residual

The judgment residual is irreducibly **zero** under the current
evidence and conventions. The remaining null lemmas in the dataset
are by-design populations, not open questions: protected false
friends (114 occ), en-dash proper names pending the deferred
normalization policy (761 occ), abstained-ambiguous (203 occ),
base abstentions (16 occ), and pending-external-lexicon (80 occ,
archaic source variants — a permanent residual property of the
scoped lexicon per the M3 decision). Closing any of those requires
a new owner decision (en-dash policy, lexicon re-derivation), not
more investigation.

## Addendum — E3 en-dash name policy: preserved-form identity (M4e), 2026-12-29

Implementation sprint for the E3 residual (254 tokens / 761
occurrences, class `PROPER_NAME_ENDASH`). Isolated worktree branch
`work/e3-endash-name-policy` from `fde21ae`; **uncommitted, pending
owner approval** (no commit/push per the sprint boundary).

### Policy (derived from standing authorities; no new convention)

- **Q10** (owner-selected, v9 decision 11): the en dash is retained
  inside tokens; no internal splitting — the token stays whole.
- **M4 deferral boundary** (owner-approved 2026-12-27): the en
  dashes are "never stripped, replaced, split, or normalized."
  Preserved-form identity is the only treatment consistent with
  that boundary.
- **M4 Option A convention**: a proper name's lemma is its own
  lowercased surface under the corpus-surface evidence gate.
- **Existing ID sanitizer** (`ids.sanitize_id_component`):
  non-alphanumeric characters encode to `.` (the established
  encoding for source-provided punctuated values); schema v0.2.0
  identifiers stay ASCII; Lemma.surface is UTF-8 (en dash legal).

The lemma is the token's own lowercased surface **with the en dash
preserved verbatim** (mechanism `M4e`, rule
`identity-proper-name-endash`). Components are never split into
separate lemmas; the source form is preserved in every record; the
gate fails closed (`abstained-no-evidence`).

### Source-form provenance (verified)

The en dashes are the orthography of the authoritative CrossWire
KJV module: they appear inside `<w savlm=...>` elements in the raw
acquisition cache (e.g. 1SA "Ramathaim–zophim", DEU
"Bashan–havoth"); the OBD ingest/normalize path contains no dash
mapping. All 254 tokens carry U+2013 only (plus one U+2019
possessive). Classification: Hebrew compound proper names with
orthographically marked element boundaries (245 two-element, 8
three-element, 1 four-element) — lexical/orthographic name-internal
marking, not syntactic or editorial.

### Possessives

The M6 possessive regexes now admit U+2013 in the base character
class (additive: only en-dash-containing tokens change behavior),
so `I–chabod’s` parses as possessive morphology, delegates to its
adjudicated base, and inherits the resolution (`M6+M4e`, lemma
`i–chabod`) — exactly the M4 decision's possessive pattern.

### Results

- Full suite: 509 tests OK (16 new E3 tests; two pins updated: the
  en-dash possessive now delegates; the M4 deferral pin superseded).
- Full-population validation: reconciles 15,847 / 1,998; all eight
  checks; resolved 15,421 / 1,909 (was 14,660 / 1,655);
  `pending-proper-noun-policy` gone (PROPER_NAME_ENDASH: 761/761
  resolved — M4e 760 + M6+M4e 1); all other populations unchanged
  (protected 114, en-dash-free pending-normalization 13, lexicon
  pending 80, abstentions 219).
- Emission comparison: integrated 744,263 / 744,689 (was 743,502);
  additive 28,633 (was 27,872, +761 exactly); honest nulls 426
  (was 1,187); frozen-only 715,630 unchanged; deterministic.
- Frozen invariants byte-identical: table `50e86e24…`, rules
  `39fed9e9…`, lexicon `5619154f…`, tools/validate.py `85a3cc06…`,
  adjudication asset `b6a00d82…` (unmodified), schema `138d1b97…`.
  Conflict-2 disclosure untouched; M8/M2/M3 populations untouched;
  hyphen `PUNCT_ARTIFACT` tokens (M5b, 13 occ) deliberately NOT
  absorbed — they remain the separate normalization deferral.

### Disclosed limitations

- Source orthographic variants remain distinct lemma identities
  (`beth–el` vs `bethel`): preservation, not a defect — merging
  would be normalization, which the standing boundary forbids.
- Dot-encoded IDs (`lemma.eng.beth.el`) are the existing
  deterministic sanitizer encoding; verified collision-free within
  the emitted set (eng bases cannot carry interior dots: Q10 strips
  edge dots and interior-dot tokens fail unit validity).
- The en-dash policy adoption itself is an owner act (E3 closure);
  this implementation is ready for that approval.

## Addendum — `always` lexical-form guard (Decision-2 asset revision 1), 2026-12-29

Decision: **approved and executed 2026-12-29** by the owner
("Resolve the `always → alway` lexical issue before Act C full
build"; approval of the prepared amendment). Decision record:
Archivum-data `knowledge/decisions/always-lexical-form-decision.md`.
This is the first revision of the frozen Decision-2 contract, made
through the documented owner-approved revision path recorded above.

### The issue and the adopted treatment

The frozen `-s` rule derived `always` → `alway`
(`rule+attestation`): the dominant KJV adverb (61 occurrences in
the production corpus) merged into the archaic variant (23). The
investigation (CASES.md Case 2, verification-passed) establishes
`always`/`alway` as orthographic variants of one adverb lexeme
(*alway* older, OE *ealneġ/ealne weġ*; *always* the adverbial -s
extension); the frozen owner-decisions asset had flagged the case
(`owner-judgment`) recommending the guard. Adopted: `always` is
guarded in the `-s` rule — a guard-class lexicalized token — so it
retains its lexical form via the U1 default (`always` → `always`).
The status-quo unification was also linguistically defensible; the
guard follows the contract's own guard philosophy (the `according`
precedent), the frozen asset's recommendation, and headword
dominance. The other seven Decision-2 owner-judgment cases are
untouched; their dispositions are unchanged.

### The change (asset revision 1)

- `proposed-rules.json`: one guard added (`always`, `-s` rule;
  35 → 36; 63 → 64 total). `39fed9e9…2957959` → `a23b21d8…441bd31`.
- `proposed-rules-annotations.json`: evidence consistency
  (`guard_categories.always`, corruption class; rationale 35 → 36).
  `5c811df5…c3ee5` → `e684483d…16d270`.
- No code change (the guard mechanism pre-exists and is tested).
  Test pins updated in `test_resolution_extension.py` and
  `test_unresolved.py`; regression class `TestAlwaysGuardAmendment`
  added to `test_morphemes.py`. The owner-decisions asset
  (`5c78ab42…`) is a historical proposal-phase record and is
  deliberately not edited; the preserved baseline directory is
  untouched.

### Population and verification (2026-12-29, real outputs)

- Production population: `always` ×61 (59 + 2 `Always`;
  `alwayes` ×0), `alway` ×23. The recorded 62 from the
  proposal-phase baseline includes Job 32:9, whose `always` sits
  inside `<transChange type="added">` — outside the element model
  per the disclosed coverage characteristic; 61 is the
  production-authoritative count.
- Full-corpus derivation diff (all 744,689 Q10 tokens, current vs
  amended assets): exactly 61 tokens change
  (`alway (rule+attestation)` → `always (default)`); every other
  token byte-identical; no unintended lemma mergers; attestation
  gate, extension stack, and all other populations untouched.
  Lemma `alway` 84 → 23; lemma `always` 0 → 61.
- Targeted check (`runs/always-guard-impact/`): all 61 occurrences
  derive `always (default)`; `alway` ×23 `alway (default)`; PASS.
- Full suite: 513 tests OK (4 new).
- Full-population validation (`runs/always-guard-population/`):
  reconciles 15,847 / 1,998; all checks true; the extension
  reproduction gate verifies the approved delta exactly
  (`frozen_mechanisms`: default +61, rule+attestation −61; every
  other field identical to the published summary); resolved
  15,421 / 1,909 unchanged; judgment 0; deterministic.
- Emission comparison (`runs/always-guard-emission/`): integrated
  744,263 / 744,689; frozen-only 715,630; additive 28,633; honest
  nulls 426; deterministic — all counts identical to the E3-era
  baseline (the amendment moves lemma values, not counts; `always`
  was already resolved under the frozen contract).
- Frozen-asset checksum comparison before/after: only the two
  approved assets changed; table `50e86e24…`, table annotations
  `4f8598b6…`, owner-decisions `5c78ab42…`, adjudications
  `b6a00d82…`, lexicon `5619154f…`, schema `138d1b97…`,
  tools/validate.py `85a3cc06…`, translit `4b60148f…` all
  byte-identical.

### Disclosed limitations

- The amendment adjudicates one owner-judgment case only. `sometimes
  → sometime` is the same guard-class question and is deliberately
  not addressed here (separate future owner decision if desired).
- The pre-amendment published extension summary
  (`pilot-output/s1-verify/extension_final.json`) is preserved
  evidence of the freeze-era baseline; the population runner's
  gate now encodes the approved delta against it rather than
  rewriting it.

## Addendum — Hebrew lemma-type encoding (OSHB trailing `+`), 2026-12-29

Decision: **approved and executed 2026-12-29** by the owner
assignment "Execute Act C — Full OBD production build" (investigation
direction + approval of the prepared amendment; decision record:
Archivum-data `knowledge/decisions/heb-lemma-type-encoding-decision.md`).
This is an identity-encoding correction on the Hebrew lemma-id path
only; no frozen asset, schema, source input, or other linguistic
disposition changed.

### The issue (found by the Act C full build, S3 hard stop)

The first full-corpus build (S0–S2 green; all filed reconciliations)
hard-stopped at S3: `lemma.heb.6914 diverges across books ('6914+'
vs '6914')`. The admitted OSHB v2.2 carries 348 distinct Hebrew lemma
attribute values ending in `+` (800 occurrences across the OT). The
implementation's `sanitize_id_component` trimmed leading/trailing
dots after the documented charset mapping, so `6914+` encoded to
component `6914` — identical to the distinct attribute `6914`. 188
lemma_ids collided (all of the `N`/`N+` form, including prefixed
`c/6214`, `l/4648`, `m/6307`); the S3 lemma-merge hard stop fired
exactly as the frozen contract prescribes ("collisions are a
build-time hard stop, never a repair").

### Upstream evidence (what `+` is)

The source project's own documentation (morphhb README +
`morphhbXML-to-JSON.pl`, consulted 2026-12-29 for interpretation
only) classifies `+` together with the letter suffixes (` a`–` f`)
as **lemma types**: type apparatus on the augmented Strong's numbers
that the project's dictionary-targeted conversion optionally strips.
The source XML retains them; OBD ingests the XML directly and already
preserves the attribute verbatim — and already keeps the letter-type
distinctions (`1254 a` → `1254.a`, interior dot). Strong's 1890
(admitted module) confirms the semantics at the corpus example: H6914
is the compound place-name *Qibroth-hattaavah* ("graves of the
longing", from 6913 + 8378); Num 11:34 tags the first element
`6914+` and the second `6914`. The `+` is a source-retained
distinction, not noise. The trim step existed only in the
implementation docstring — no approved document records it; the
documented rule everywhere is "non-alphanumeric runs → a single `.`".

### The adopted encoding

Hebrew lemma-id components apply the documented charset rule
**without** the leading/trailing-dot trim:

- `6914+` → `lemma.heb.6914.` (distinct from `lemma.heb.6914`)
- `c/b/6914+` → `lemma.heb.c.b.6914.`
- `1254 a` → `lemma.heb.1254.a` (unchanged)

Schema compatibility: the frozen schema's ID rules prohibit nothing
relevant (ASCII, deterministic, human readable, unique); the frozen
`tools/validate.py` `ID_RE` (`^[A-Za-z0-9._-]+$`) accepts trailing
dots; no consumer parses lemma_id structure.

### The change

- `scripts/obd/ids.py`: `sanitize_id_component(value, trim=True)` —
  optional keyword; the default preserves the behavior of every
  existing caller byte-for-byte (Greek ids, English ids, the
  transliteration field).
- `scripts/obd/morphemes.py`: `lemma_id` passes `trim=False` only
  when `language == "heb"`. The English path (13 call sites,
  including the E3 preserved-form identity), the Greek path, and the
  transliteration field are unchanged.
- Regression class `TestHebrewLemmaTypeEncoding` (7 tests) in
  `scripts/tests/test_morphemes.py`: the `N`/`N+` distinction (bare
  and prefixed), the unchanged letter-type interior behavior, the
  unchanged English path (incl. `beth–el` → `lemma.eng.beth.el`),
  the unchanged shared-sanitizer default, the unchanged Greek path.
- Suite: 520 tests OK (513 + 7).

### Measured impact (complete population, not just the collisions)

Over the preserved build-A S1 IR — all 305,507 Hebrew word records
(`verify-encoding-impact.py`, workspace
`working/heb-lemma-plus-encoding-proposal/`):

- Exact bijection: 21,026 distinct raw attributes ↔ 21,026 lemma_ids
  (was 20,838 ids with 188 collisions); **zero collisions**.
- Exactly 800 token ids change (the `+`-suffixed occurrences);
  304,707 unchanged; no other identity changes (zero
  leading-punctuation values exist in the population).
- Simulated S3 merge: zero cross-book surface divergences — the hard
  stop is resolved without weakening it.
- Frozen-asset checksum comparison before/after: only `ids.py`,
  `morphemes.py`, and the test file changed; all frozen assets
  byte-identical.

### Disclosed limitations

- The lemma entity's `transliteration` field for `+`-suffixed lemmas
  remains the trimmed encoding (`6914+` → `6914`): a display field;
  the surface carries the honest attribute and the id carries the
  distinction (owner-approved scope).
- The encoding is a population-level bijection (measured); the
  charset rule's run-collapsing is not generally injective (as it
  never was — `6914+`/`6914-`/`6914.` would still meet), and the
  build-time uniqueness hard stop remains the standing guarantee.
- `sometimes → sometime` and the other Decision-2 owner-judgment
  cases remain untouched; Hebrew transliteration scope (OD-3) is
  unchanged.

## Addendum — OD-1 v1 Greek lemma-collision policy applied at the
## production merge layer, 2026-12-29

Decision: **approved and executed 2026-12-29** by the owner
assignment "Execute Act C — Full OBD production build" (owner
approval of option 1 — implement the pre-decided OD-1 v1 policy at
the production layer; decision record: Archivum-data
`knowledge/decisions/od1-lemma-merge-production-application-decision.md`).
No frozen asset, schema, source input, or the frozen transliterator
changed.

### The issue (found by the Act C final build A, S3 hard stop)

The fresh build at the Hebrew-corrected state (`54d7efb`) passed
S0–S2, passed the Hebrew lemma merge (the `heb-lemma-type-encoding`
correction works), and hard-stopped at the Greek lemma merge:
`lemma.grc.homoios diverges across books ('ὅμοιος' vs 'ὁμοίως')`.
The frozen transliterator's ASCII-lowercase instantiation folds
length marks: ὁμοίως → `homoios`, identical to ὅμοιος.

### The governance conflict

This is the **OD-1 class the owner already decided on 2026-12-24**
(U2 freeze record, `docs/TRANSLITERATION-freeze.md`): option (b) —
accept the measured collision merges with explicit disclosure — was
chosen; option (c) — hard stop — was presented and **not** chosen.
The measured inventory matches this build's IR exactly: 5,461
distinct Greek lemma surfaces, 89 colliding components, 91 surfaces
absorbed. The decisive timeline fact: the `_merge_lemmas` cross-book
divergence hard stop was introduced 2026-12-25 in `fff064a` (Act C
stage orchestration) — the day **after** the decision. The review's
OD-1 facts ("no such detection exists for merges … first surface
silently wins") described the code as it stood at decision time; the
orchestration layer's hard stop therefore conflicted with the
owner-approved policy it postdates. The owner was presented the
conflict (failure analysis preserved at workspace
`runs/act-c-final-build/`) and approved implementing the pre-decided
policy at the production layer.

### The change

- `scripts/obd/stages.py` — `_merge_lemmas` is now two-phase: it
  collects the first entity per id and every distinct variant in
  first-seen order, then adjudicates every divergent id. The single
  scoped exception (`_od1_merge_accepted`): a Greek id whose every
  divergent variant surface transliterates, under the frozen
  transliterator, to the component already encoded in the id, with
  every recorded transliteration field equal to that component.
  Accepted merges retain the first-seen entity and are recorded in
  the merge inventory; **every other divergence remains the hard
  stop** (message format unchanged). The Hebrew and English merges
  pass no transliterator: unchanged hard-stop behavior.
- Surface selection is deterministic: first occurrence in canonical
  book-registry order (the order `stage_s3` fills the per-book lists),
  then per-book reading order — independent of filesystem,
  dictionary, and JSON key ordering.
- Recording chain: the manifest carries a `lemma_merges` block
  (policy, selection rule, per-language emitted/merged counts, and
  the corpus-wide reconciliation); the complete merge inventory is a
  validation artifact
  (`validation/od1-lemma-merge-inventory.json` — zero merges recorded
  as zero); S4's coverage report discloses the merges honestly from
  the manifest (`lemma_merge_disclosure` + disclosure-list entry).
- A reconciliation hard stop guards the disclosure integrity:
  emitted entities + absorbed surfaces must equal the distinct source
  lemma surfaces (computed from the persisted IR against the frozen
  transliterator — the CF-1 measurement basis).

### The two-layer reality (measured, not assumed)

The merge layer only ever sees **cross-book** collisions: 64
components / 64 surfaces absorbed there. The remaining 25 components
/ 27 surfaces are **within-book** collapses, absorbed by the family
construction's per-book first-wins before the merge (existing
behavior; the same accepted mapping behavior OD-1 covers — the
review's "first surface silently wins"). The corpus-wide
reconciliation matches the filed record exactly: **5,461 distinct
source surfaces → 5,370 emitted Greek lemma entities; 89 colliding
components absorb 91 surfaces** (64 + 27). Pre-build verification
over the preserved build IR (all 27 books through the production
path): zero hard stops, exact reconciliation, deterministic
byte-identical re-run, retained-book invariant (workspace
`runs/act-c-final-build/od1-merge-preverification.txt`).

### Unchanged by construction (pinned by tests)

The frozen transliterator; all frozen assets (checksum-identical);
token-level surfaces, morpheme identities, and alignments (every
morpheme keeps its own token surface — only the merged lemma entity's
single surface and the disclosure carry the limitation); the Hebrew
and English merge paths; out-of-class Greek divergences (including a
Greek surface outside the transliterator's fold under one id — the
exception never partially accepts); the hard-stop message format.
Suite: 530 tests OK (520 + 10: `TestLemmaMergeOd1`, 8 unit tests;
`TestLemmaMergeReporting`, 2 integration tests).

## Addendum — kjv1769 alignment target-space correction and the
## build-time binding reconciliation gate, 2026-12-29

Decision: **approved and executed 2026-12-29** by the owner
assignment "Execute Act C — Full OBD production build" (owner
approval of the recommended correction after the defect was
presented with complete measurements; decision record: Archivum-data
`knowledge/decisions/kjv-alignment-target-space-correction-decision.md`).
Source ingestion, alignment IR, source surfaces, morpheme IDs, lemma
identities, and the frozen schema are unchanged. The original design
text is preserved verbatim — this addendum and the decision record
distinguish the original contract from its implementation correction.

### The issue (found by the Act C build od1-build-a, S3 hard stop)

The fresh build (post OD-1) passed S0–S2, passed both lemma merges,
and emitted the full `wlc-kjv1769.json` alignment family — then
hard-stopped emitting `sblgnt-kjv1769`:
`alignment align.MAT.1.13.sblgnt-kjv1769.0010 has an empty entity
mapping side`. KJV MAT.1.13 carries three leading empty elements
(kind-2 source facts); element 15 ("Azor", G107) therefore occupies
contiguous morpheme position 12, and the target lookup for element
position 15 found nothing.

### Root cause

`stage_s3._target_entity_map` keyed the kjv1769 derived morphemes by
the **contiguous morpheme-ID counter** (`m["position"]`, design §9.2
item 5 — an identifier scheme) while `emit_alignments` looks up
**ingestion element positions** (design §3.5; §9.2 item 3: "alignment
IR records' `target_refs` point to ingestion element records; S3 maps
(element position + word ordinal) → derived morpheme entity ID
deterministically"). The spaces coincide only in verses with no empty
elements and no multi-token Q10 splits before the referenced element.
The production map was also structurally incapable of the contract:
contiguous positions are unique per verse, so a lookup returned at
most one morpheme — multi-token element spans could never expand
(§9.3 T2 "one entity per target-side morpheme entity";
`expand_alignment`: "the derived morpheme entity IDs for the chunk
element (element position ascending, then word ordinal ascending)",
"full-span refs"; O-1 owner-approved cardinality: "full-span source
and target references").

The correct mapping already existed in the test harness
(`test_end_to_end._pipeline` keys by element position parsed from the
`word_id` pointer and asserts the full-span T2 expansion). The
production map was a divergent re-implementation introduced by the
Act C orchestration (`fff064a`, 2026-12-25) — the same pattern as
OD-1: Act C code contradicting previously validated behavior,
invisible to the fixture suite (the fixture KJV texts contain no
empty elements; the E2E test validates the emitter with its own
correct map; no build had ever reached alignment emission on the real
corpus before).

### Measured impact (complete confirmed population; preserved IR)

| family | tier | records | correct | span-truncated | mis-bound | hard-stop class |
|---|---|---|---|---|---|---|
| sblgnt-kjv1769 | T1 | 50,394 | 10,526 | 0 | 39,817 | 51 |
| sblgnt-kjv1769 | T2 | 24,770 | 183 | 6,601 | 17,984 | 2 |
| wlc-kjv1769 | T1 | 33,706 | 2,429 | 0 | 31,277 | 0 |
| wlc-kjv1769 | T2 | 137,678 | 27 | 18,050 | 119,601 | 0 |
| **total** | | **246,548** | **13,165 (5.3%)** | **24,651** | **208,679** | **53** |

The emitted `wlc-kjv1769.json` of the aborted build was corrupt
(verified example: IR record `align.1CH.1.5.wlc-kjv1769.0003`, T1,
"Gomer" H01586 element 3, emitted with target `m3` = "of" — element
2's token; design-correct target `m5` "Gomer"). The corrupt tree is
preserved as audit evidence — never reused as build input. Source-side
maps were unaffected (WLC/SBLGNT morphemes are 1:1 with words and
inherit word positions; every source lookup resolved).

### The correction

- `_target_entity_map` keys ingestion **element positions**, recovered
  through each derived morpheme's `word_id` traceability pointer
  (`_element_position_from_word_id`; the E2E-harness parse — never
  inferred from the contiguous counter), with each element's
  **complete span** ordered by `position_in_word` (§9.3 / O-1
  full-span cardinality). Malformed pointers fail closed.
- `_reconcile_target_bindings` — the **build-time binding
  reconciliation hard stop** (owner spec item 2): for every confirmed
  T1/T2 record of every family, each target ref must resolve, via the
  map, to the referenced element's complete span in word-ordinal
  order — expected spans computed independently from the emitted
  morpheme population's pointers. Empty/incomplete mappings,
  cross-element bindings, and ordering violations are hard stops
  naming the exact record, the element, and expected versus actual.
  The gate runs **before any alignment emission** — corrupt output
  can never be accepted as complete. Existing hard stops are
  unchanged. (The reference validator cannot see this class: a
  mis-bound reference exists and resolves.)
- Tests (12): `TestTargetEntityMapCorrection` (leading empties;
  combined empty + multi-token shifts; full span ordered by word
  ordinal under shuffled input; E2E-harness parity; malformed pointer
  fails closed), `TestAlignmentBindingReconciliation` (confirmed
  records pass; T3 skipped; empty/incomplete/cross-element rejection
  with record-naming messages; end-to-end expansion asserting actual
  target entity identities and element membership; determinism),
  `TestTargetSpaceGateInProductionPath` (the defect's counter-keyed
  map restored under mock fails closed in a real fixture build).
  Suite: 542 tests OK (530 + 12).

### Design tension disclosed (owner spec item 4)

Design §9.2 item 6 says every `target_refs` element "maps to exactly
one derived morpheme"; §9.3 T2 says "one entity per target-side
morpheme entity"; O-1 (owner-approved cardinality) says "full-span
source and target references"; `expand_alignment`'s contract and
error message say the target side is the element's span ("full-span
refs; §9.3"). **Full-span resolution is required** by the combined
design and emitter contracts: it is the only reading consistent with
the approved O-1 cardinality, the §9.3 expansion rule, and the
emitter's own contract; item 6 reads as the dangling-reference
prohibition in its reconciliation framing ("every traceability
pointer resolves"). The original design text is preserved verbatim
(approved documents are immutable history); this addendum and the
decision record carry the reconciliation. If the owner later reads
item 6 as anchor-only resolution, that is a design revision requiring
its own approval — the full-span implementation would change, not
silently.

### Verification (2026-12-29, real outputs; workspace
`runs/act-c-final-build/target-space-correction-verification.txt`)

Running the corrected production functions over the preserved
od1-build-a artifacts: all 246,548 confirmed records of both families
resolve to the referenced element's complete span in word-ordinal
order — **zero mis-bound, zero span-truncated, zero hard-stop**
(entity-level membership and order checked per record, not aggregate
counts); all 53 former hard-stop-class records resolve (zero
unexplained — the abort case resolves to "Azor", matching G107/Ἀζώρ);
the production reconciliation gate passes over both families; all
248,798 source refs resolve through the unchanged source maps; the
map is deterministic under reversed input order. Emitted populations
reconcile the filed baselines exactly (kjv1769 744,689 morphemes =
Q10 tokens; wlc 305,507; sblgnt 137,554; confirmed 171,384 + 75,164).
Frozen-asset and lemma/token/transliteration code checksums
unchanged; suite 542 OK.
