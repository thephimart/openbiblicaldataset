# SBL transliteration — Greek freeze record (U2)

Finalized 2026-12-24 on owner decision (U2, preservation integration
package). The owner accepted the independent conformance review as the
technical evidence base and resolved the three outstanding decisions
(OD-1, OD-2, OD-3; review package
`/home/phil/obd-files/u2-conformance-review/`, documents
CONFORMANCE-REPORT.md, U2-DECISION-MATRIX.md, S3-INTEGRATION-PLAN.md,
TEST-REPORT.md, OWNER-DECISIONS.md).

## 1. Owner decisions recorded

### OD-1 — Lemma collision policy: accept merges with disclosure (v1)

The 89 collision components absorbing 180 of 5,461 Greek lemmas (63
letter-level, 8,349 token rows; measured 2026-12-24, CONFORMANCE-REPORT
CF-1) are an **acknowledged limitation** of the current
transliteration-to-identifier mapping. Merges are accepted for v1 with
explicit disclosure. The collision handling is **not** to be solved
inside the pure transliteration function.

**Tracked follow-up (separately scoped, not part of this freeze):**
spec-faithful numeric disambiguation per `spec/transliteration.md:21`
and `spec/canonical-id-rules.md:22-23` (ID-assignment/validation layer;
mechanics — ordering rule, suffix format, scope, implementation site —
undefined in every approved source and requiring their own design and
approval pass). The same policy question applies to the 188 pre-existing
Hebrew sanitize collisions (CF-3) should Hebrew ever enter production.

### OD-2 — Greek candidate approved for freeze

The Greek transliteration candidate is approved as the frozen SBL
transliteration asset. Retained decisions:

- υ → `y` (settled by Act B fixture + declared SBL standard; the
  Strong's XML υ→`u` style is **not** followed — disclosure CF-4
  carried below).
- Four mappings retained — and **explicitly provisional**, not
  linguistically settled:
  | Mapping | Value | Status |
  | --- | --- | --- |
  | Iota subscript (U+0345) | `i` | **provisional** |
  | Sheva (U+05B0) | ∅ | **provisional** |
  | Qamats qatan (U+05C7) | `a` | **provisional** |
  | Maqaf (U+05BE) | `-` | **provisional** |
- Disclosures carried: CF-2 (vav+qubuts, single corpus occurrence,
  Dan 2:9 — current `vu` behavior pinned by test; alternative `u`
  reading disclosed; no rule invented), CF-3 (Hebrew attribute sanitize
  collisions — pre-existing production design, disclosed alongside
  OD-1), CF-4 (Strong's υ/diacritic style deviation).

The provisional status must be preserved in any downstream reference:
these four mappings are freeze-approval candidates, not settled
linguistic determinations, and may be revised only through a
documented, owner-approved revision.

### OD-3 — Greek-only production freeze; Hebrew retained as unapproved candidate

Production scope for v1 is **Greek only**. The Hebrew transliterator
(`translit.hebrew_transliterate` and its tables) is retained as a
documented, **unapproved candidate** with its tests. It is not wired
into any production path and must not be represented as production-
approved. Production Hebrew lemma identity remains the sanitized OSHB
lemma attribute (Act A design §8.2; frozen `morphemes.py`; re-proven by
the review integration tests).

## 2. Asset identity (freeze baseline)

Hashes verified against the independent review's recorded baselines
(REVIEW TEST-REPORT §1) before freezing; all match.

| Artifact | Path | SHA-256 | Freeze status |
| --- | --- | --- | --- |
| Greek transliteration module | `scripts/obd/translit.py` | `4b60148f12f081fb9b96b15022ceb4f65dc9a98cff6a2b19f86c94879821fbbf` | **frozen (Greek half approved)** |
| Candidate test suite (66) | `scripts/tests/test_translit.py` | `d3047051869145cd8498047cd5743d4be54a589d7718d2560b21919f7e144080` | frozen |
| Review supplement (22) | `scripts/tests/test_translit_review.py` | `3c718a53932172eaec30c5f43f9b0666ca6b599c1a855ecac340cac0186906bc` | frozen (review evidence) |
| S3 integration simulation (6) | `scripts/tests/test_s3_integration.py` | `0ade79bc16c0c9c456b7964eacda9bbc4341553970bb8b46ddaf6f57932ec2e5` | frozen (integration evidence) |
| Candidate technical record | `docs/TRANSLITERATION-candidate.md` | `82684004acc1b2fc5a09d18812e3e1fa5ed9e9b9c9ac1c34bd1039ade9418392` | frozen (superseded in status by this record: the Greek half is now approved) |
| Hebrew half (same module) | `scripts/obd/translit.py` (Hebrew tables/functions) | — (same blob) | **unapproved candidate** (OD-3) |

Corrections proceed only through a documented, owner-approved revision
(decision-2 freeze pattern, `docs/DERIVATION-v1.0.md` "Asset identity").

## 3. Manifest pinning

Existing per-script checksum mechanism: `scripts/obd_build.py
cmd_checksums` globs `scripts/obd/*.py`, so `translit.py` enters
`generated_by.scripts` (per-script SHA-256) automatically at manifest
assembly — no manifest change, no new mechanism (U2-DECISION-MATRIX
item 8a; S3-INTEGRATION-PLAN §2). The committed blob's hash is the pin
identity; any freeze-time edit changes it.

## 4. Production integration state

**Not wired.** The Act C S3 call site
(`morphemes.build_family("sblgnt", …, transliterator=
translit.greek_transliterate)`) is proven compatible by the frozen
integration simulation but requires the owner's commit to the
production branch plus Act C authorization (U3) before any execution.
The production fail-closed guard (`morphemes.greek_lemma_id`) is
untouched; without a supplied transliterator, `build_family("sblgnt",
…)` still raises `MorphemeError`. Commit, merge, push, and production
integration each require separate authorization.

## 5. Verification record (2026-12-24)

- All six artifact hashes matched the independent review's recorded
  baselines (sprint worktree and integration worktree identical).
- Combined suite in the integration worktree: 248/248 OK (154 baseline
  + 66 candidate + 22 review + 6 integration), run repeatedly
  (REVIEW TEST-REPORT §2).
- No candidate mapping changed; specification untouched; Act A, Act B,
  Decision-2, R5-LV, and unrelated governance untouched.