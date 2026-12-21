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
| Suffix rules + guard lists | `scripts/obd/assets/proposed-rules.json` | `39fed9e939af288cc102902411c591663953ce932479b1049bf98b5ad2957959` |
| Table annotations (evidence) | `scripts/obd/assets/proposed-table-annotations.json` | `4f8598b6ba74ca296f84e774b4ddfd6bf2a61ffc764f0e84ff47c552d1be40aa` |
| Rules annotations (evidence) | `scripts/obd/assets/proposed-rules-annotations.json` | `5c811df5c8b4b84348897de0fe5aee62684db7294909b319dfa875bff52c3ee5` |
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

### Frozen contract content

- **Table**: 235 entries (lowercased surface → base form): 25 seed +
  118 reconciliation additions + 92 pre-reconciliation entries;
  `beest` removed per the owner disposition recorded in the annotations.
- **Rules**: five guarded suffix rules, uniform `min_remainder: 2`,
  63 guards total:
  - `s` — 35 guards (e.g. `amos`, `righteous`, `themselves`, `yes`)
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