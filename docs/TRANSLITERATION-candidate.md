# SBL Transliteration — Candidate Implementation Record

Status: **CANDIDATE**. Overnight engineering sprint, 2026-12-24,
branch `work/sbl-transliteration-overnight` (base `4a0daa1`,
`full-build-v1.0`). This document records a proposed implementation;
it is **not** a frozen asset, **not** production approval, and wires
nothing into the build. Freezing it, pinning it in the build manifest,
and wiring the S3 caller are separate owner decisions (preservation
integration package unit U2; the named dependency in
`docs/DERIVATION-v1.0.md`, "Known limitations").

## 1. Deliverables

- `scripts/obd/translit.py` — the candidate module (stdlib-only;
  imports `unicodedata` and nothing else).
- `scripts/tests/test_translit.py` — 66 tests, all expected values
  derived independently of the implementation (see §7).
- This record.

No frozen file was modified. The production fail-closed guard in
`morphemes.greek_lemma_id` is untouched: without a supplied
transliterator, `build_family("sblgnt", ...)` still raises
`MorphemeError`.

## 2. Interfaces

```python
translit.greek_transliterate(surface: str) -> str   # [a-z]+
translit.hebrew_transliterate(surface: str) -> str  # [a-z-]+
translit.TransliterationError                       # hard stop
```

Both functions satisfy the production contract already consumed by
`morphemes.greek_lemma_id(surface, transliterator)`: a callable
mapping a surface form to an ASCII ID component. The component is
then passed through `ids.sanitize_id_component` and shaped as
`lemma.grc.<component>` by existing production code — unchanged.

Inspectable tables (module-level constants, pinned entry-by-entry in
the tests so any silent edit fails a test):

- `GREEK_LETTER_MAP` (60 entries: 24 uppercase + 36 lowercase/tonos/
  dialytika codepoints), `GREEK_STRIPPED_MARKS`, `GREEK_IPOGEGAMMENI`,
  `GREEK_DASIA`, `GREEK_PSILI`, `GREEK_VOWEL_CODEPOINTS`,
  `GREEK_RHO_CODEPOINT`, `GREEK_RHO_UPPER_CODEPOINT`.
- `HEBREW_LETTER_MAP` (27), `HEBREW_MARK_MAP` (26),
  `HEBREW_ACCENT_RANGE` (U+0591–U+05AF), vav-carrier constants
  (`HEBREW_VAV`, `HEBREW_HOLAM`, `HEBREW_HOLAM_VAV_VARIANT`,
  `HEBREW_DAGESH`).

## 3. Transformation order (both languages)

1. Reject non-`str` or empty input (`TransliterationError`).
2. NFD-normalize: composed and decomposed Unicode inputs converge;
   Greek polytonic precomposed characters decompose to base letter +
   combining marks, so one table covers every corpus spelling.
3. Single left-to-right pass over codepoints:
   - Greek: letter map with a one-codepoint breathing peek (dasia →
     `h` prefix on vowels, `rh` on rho, malformed placement raises;
     psili → dropped), iota subscript → `i`, stripped marks → ∅,
     parentheses → transparent (dropped, contents kept); anything
     else raises.
   - Hebrew: letter map with a one-codepoint vav-carrier lookahead
     (vav+holam U+05B9/U+05BA → `o`; vav+dagesh U+05BC → `u`;
     otherwise consonantal `v`), explicit mark map, cantillation
     range → ∅; anything else raises.
4. Empty result raises (parallel to `greek_lemma_id`'s empty-component
   guard; e.g. a sof-pasuq-only surface).

Output is pure ASCII, deterministic, locale-independent, and stable
under repeated runs and fresh interpreters (verified by subprocess
double-run tests).

## 4. Greek mapping and provenance

Every rule traces to an admitted source; nothing is invented from
general convention.

| Rule | Value | Authority |
| --- | --- | --- |
| Letter values (th/ph/ch/ps digraphs, xi → x, sigma/final sigma → s) | SBL letter values | `spec/transliteration.md` standard |
| ASCII-lowercase instantiation (η/ω → e/o; accents dropped) | forced | `spec/canonical-id-rules.md` ID charset; schema examples `lemma.grc.logos`, `lemma.grc.agape`, `"transliteration": "logos"` |
| Rough breathing (U+0314) → `h` (vowels), `rh` (rho) | `ὁ`→`ho`, `ῥω`→`rhéō` | admitted Strong's XML (DTD: "SBL-style transliteration"); Act B fixture `ᾁ`→`ho` |
| Smooth breathing / acute / grave / perispomene / dialytika → ∅ | `ἀρχή`→`arche`, `λύω`→`lyo` | ASCII-forced; fixture-confirmed |
| υ → `y` | `λύω`→`lyo` | fixture + real SBL. **Deviation disclosed**: Strong's XML renders υ as `u` (`οὕτω`→`hoútō`); the Strong's source is a hybrid whose own prologue admits it needs proofreading, and its diphthong style (`autós`) contradicts the fixture instantiation. Strict letter values win; discrepancy documented (§8). |
| Iota subscript (U+0345) → `i` | `τῇ`→`tai`-class forms | SBL letter value — **candidate**, flagged for freeze review (454 corpus rows, 40 lemmas) |
| Parentheses transparent (delimiters dropped, contents kept) | `οὕτω(ς)`→`ohytos` | Decision-3 character audit (parens are the only non-Greek characters in the lemma column, 269 rows, five lemmas); no de-parenthesized full form exists in the corpus, so keeping contents is collision-free. Decision-3's "text before the parenthesis" rule is a Strong's join-key fallback, not an identity rule; not reused. |
| Uppercase → lowercase | `Αἰγύπτιος`→`aigyptios` | schema/fixture instantiation is lowercase; the 596 uppercase corpus lemmas are proper nouns |

## 5. Hebrew mapping and provenance

| Rule | Value | Authority |
| --- | --- | --- |
| Letter values (alef/ayin silent, chet → ch, tav → th, shin/sin → sh, final forms = non-final) | schema examples | `reshiyth` (רֵאשִׁית), `dabar` (דָּבָר), `chesed` (חֶסֶד) in `spec/schema.md` |
| Dagesh → ∅ (never marked) | `dabar` | schema example |
| Shin/sin dots → ∅ (both ש) | `reshiyth` | schema example carries the shin dot |
| vav+holam (U+05B9/U+05BA) → `o` (holam male) | אוֹר→`or`, עֲוֺן→`aon` | OSHB v2.2 asset ground truth (read-only probe 2026-12-24) |
| vav+dagesh (U+05BC) → `u` (shuruk) | רוּחַ→`rucha`, תֹהוּ→`thohu`, וָבֹהוּ→`vabohu` | OSHB ground truth; BHS never dageshes a consonantal vav |
| vav+patah → `v`+`a` (vav-consecutive) | וַיְהִי→`vayhiy` | OSHB ground truth |
| vav+other point → `v` | וְ→`v`-class | BHS encoding |
| Sheva → ∅ | — | **candidate**: SBL `ə` is not representable in the ID charset; no schema evidence either way. Flagged for freeze review. |
| Qamats qatan (U+05C7) → `a` | — | **candidate**: SBL does not mark the qatan distinction. Flagged for freeze review. |
| Maqaf (U+05BE) → `-` | — | **candidate**: preserves the word boundary instead of silently merging compounds; `sanitize_id_component` maps `-` onward for ID use. Flagged for freeze review. |
| Cantillation (U+0591–U+05AF), paseq, sof pasuq, dots, geresh/gershayim, masora circle → ∅ | — | non-lexical scribal/prosodic marks |
| Yiddish ligatures (U+05F0–U+05F2), yod triangle (U+05EF), latin, digits, whitespace, OSHB `/` segment markers, cross-language contamination → raise | — | outside the admitted domain (OSHB census); no silent approximate fallback |

The Hebrew scope question (whether Hebrew transliteration enters the
frozen asset at all) remains an owner decision: design §8.2 keeps
Hebrew lemma *identity* on the OSHB attribute, and this module does
not rewire any production path. `spec/transliteration.md` covers both
languages, which is why the Hebrew side is delivered.

## 6. Coverage evidence (admitted inputs, read-only)

- **Greek**: MorphGNT lemma-column census — 27 files, 137,554 word
  rows, 5,461 distinct lemmas, **127 distinct codepoints**
  (Greek letters + polytonic marks + parentheses only, consistent
  with the Decision-3 audit). The census constant is embedded in the
  test file; every codepoint (via its NFD components) is proven
  inside the declared domain, and a synthetic all-letters surface
  transliterates without error.
- **Hebrew**: OSHB v2.2 asset probed read-only (in-memory zipfile;
  never extracted). Vav-carrier encodings ground-truthed: holam male
  as vav+U+05B9 (1,987× in Genesis) and vav+U+05BA (7×); shuruk as
  vav+U+05BC mid-word and final; vav-consecutive as vav+patah. The
  ASCII `/` inside OSHB `<osis:w>` elements is a segment marker, not
  Hebrew — the transliterator raises on it by design.
- **Strong's XML**: admitted as a convention reference only
  (breathing/rho). Its υ→`u` and retained-diacritic style are
  disclosed deviations, not followed.

## 7. Test independence discipline

No expected value in `scripts/tests/test_translit.py` is generated by
running the implementation. Every expectation is derived from:

- schema examples (`logos`, `agape`, `reshiyth`, `dabar`, `chesed`);
- the Act B fixture transliterator table (`eimi`, `arche`, `ho`,
  `lyo`);
- SBL letter values applied by hand (digraphs, y for υ, e/o for
  η/ω after ASCII stripping);
- the admitted Strong's breathing convention (`ὁ`→`ho`,
  rough rho → `rh`);
- real OSHB v2.2 words with codepoints verified by read-only probe;
- the admitted-corpus character census (embedded constant).

Two expected-value errors caught during development are worth
recording because they mark real contract boundaries:

- Scholarly/English spellings are **not** the contract: רוּחַ is
  `rucha` (not "ruach"), וַיְהִי is `vayhiy` (not "vayehi"), עֲוֺן is
  `aon` (not "avon"). These reflect Tiberian phonological readings
  (shva-na, consonantal vav) that the orthography does not mark;
  letter values are non-interpretive by policy.
- εἷς (corpus U+03B5 U+1F37 U+03C2, iota with dasia) → `ehis` is
  genuinely distinct from εἰς (U+1F30 psili) → `eis`. The dasia is
  load-bearing; accent-stripping identity does not extend across
  breathing.

Test-suite contents (66 tests): table independence (every entry
pinned), bare letters, uppercase folding, final-sigma identity, all
mark classes (tonos, dialytika, perispomene, both breathings,
breathing+accent composites, iota subscript), composed-vs-decomposed
equivalence, fixture/schema/Strong's/OSHB regressions, the five
parenthesized corpus lemmas, error behavior (empty, punctuation-only,
latin, digits, whitespace, unknown marks, malformed breathing,
cross-language contamination, unassigned codepoints), domain-coverage
proofs for both languages, `lemma_id` derivation through the real
`morphemes.greek_lemma_id`/`build_family` contract, fail-closed
unchanged without a transliterator, determinism (repeat calls, NFC/
NFD convergence, subprocess double-run byte-identical), and
no-network/no-undeclared-import checks (AST import audit + fresh
interpreter module scan).

## 8. Spec-backed vs provisional choices

**Spec-backed** (traceable to an admitted instance): ASCII-lowercase
instantiation; digraph letter values; dasia → `h` / `rh`;
accent/dialytika stripping; υ → `y`; uppercase folding; Hebrew letter
values; silent alef/ayin; unmarked dagesh; shin/sin → `sh`; the three
vav-carrier rules; transparent parentheses.

**Provisional candidates** (spec silent; flagged for freeze review):

1. Iota subscript → `i` (SBL letter value; no admitted ASCII
   instance demonstrates it).
2. Sheva → ∅ (SBL `ə` unrepresentable in the ID charset).
3. Qamats qatan → `a` (SBL does not mark the distinction).
4. Maqaf → `-` (boundary-preserving; ID layer maps it onward).

## 9. Known limitations / unresolved gaps

- ** υ convention conflict (disclosed)**: this implementation follows
  the fixture/schema instantiation (υ → `y`). The admitted Strong's
  XML uses υ → `u` (`οὕτω`→`hoútō`). Both cannot hold; the fixture is
  the production-adjacent authority. If the owner freezes the Strong's
  convention instead, `GREEK_LETTER_MAP` υ entries and the
  `οὕτω(ς)` regression change; the change is table-local.
- **Non-interpretive by design**: the transliterator renders marked
  orthography, never phonology or morphology. Tiberian vowel
  reduction (shva-na → `e`-class readings), holam-male vs chatuf
  patah distinctions, and matres lectionis subtleties surface only
  where the consonantal text marks them. This is the derivation
  policy (deterministic, documented, non-interpretive), stated here
  so freeze reviewers see it as a choice, not an oversight.
- **Cross-form identity is not resolved here**: `εἰς`/`εἷς`,
  final-vs-internal sigma, and acute-vs-circumflex forms converge or
  diverge strictly as the rules dictate. Lemma *identity* policy
  (whether two surfaces should share a `lemma_id`) belongs to the
  morpheme layer and Decision-3, not to transliteration.
- **Empty-component backstop**: a maqaf-only or mark-only surface can
  yield a non-empty but punctuation-only component (`-`); the ID
  layer's empty-component guard remains the backstop.
- **Hebrew scope**: whether Hebrew transliteration is frozen into the
  asset is an owner decision (U2); the implementation is delivered
  because `spec/transliteration.md` covers both languages.
- **Not exercised**: S0–S5, corpus generation, cache population, and
  any publication were not run and are not authorized by this sprint.

## 10. Verification record (2026-12-24)

- `python3 -B -m unittest discover -s scripts/tests -t .` —
  **220 tests OK** (154-test baseline unchanged + 66 new).
- Determinism: repeated-call, NFC/NFD-convergence, and subprocess
  double-run byte-identity tests pass; module imports only
  `unicodedata` (AST-audited; fresh-interpreter scan confirms no
  network/subprocess machinery).
- Protected tree (`full-build-v1.0` worktree at `4a0daa1`) untouched;
  no commits, no pushes, no frozen assets modified, no external
  resources acquired.
- Candidate status: passing tests and this record are evidence for
  owner review, not production approval.
