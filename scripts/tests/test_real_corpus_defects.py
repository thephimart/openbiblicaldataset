"""Real-corpus integration defect regressions (2026-12-25/26).

Pins the four production corrections recorded in
``knowledge/lessons/real-corpus-integration-defects.md``:

- D-K1: module display names differ from registry names for 19
  books; the display name is file-derived (gate-3 finding), the
  canonical identity stays ``books.json``; wrong-book and ambiguous
  identities fail closed.
- D-K2: the admitted module serves Joel only under the SWORD key
  "JOL"; the alias lives only inside the diatheke call, identity of
  alias-fetched content is verified by display name, and label-only
  output (exit 0, non-empty) is rejected at the acquisition
  boundary.
- D-K5: Psalms 3+ verse lines carry a repeated ``<title>`` prefix;
  title apparatus is stripped before header matching so valid
  content can never be silently truncated, while genuine foreign-
  book boundaries and malformed/empty output still fail closed.
- D-W1: WLC surfaces are NFC-normalized once at record construction
  (parent AND morpheme segments, one normalization domain); real
  OSHB combining-mark ordering differences are canonical
  equivalences, genuine rejoin defects and zero-length segments
  still abort.

The measured display-name table is evidence from the admitted
kjv1769 module (first verse header of each cached book body,
2026-12-25); the non-NFC Hebrew surfaces are measured 1Chr v2.2
records. Everything else is invented fixture content.
"""

import json
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from scripts.obd import ingest_kjv, ingest_lexicon, ingest_oshb, \
    normalize, stages
from scripts.tests import fixtures
from scripts.tests.test_stages import KJV_TSA, KJV_TSB, StagesFixture, _sha

REPO = Path(__file__).resolve().parents[2]

# -- measured module evidence (2026-12-25, admitted kjv1769 module) ----

# First verse-header display name per book, measured from the cached
# raw bodies of the admitted module.
MEASURED_DISPLAY_NAMES = {
    "GEN": "Genesis", "EXO": "Exodus", "LEV": "Leviticus",
    "NUM": "Numbers", "DEU": "Deuteronomy", "JOS": "Joshua",
    "JDG": "Judges", "RUT": "Ruth",
    "1SA": "I Samuel", "2SA": "II Samuel", "1KI": "I Kings",
    "2KI": "II Kings", "1CH": "I Chronicles", "2CH": "II Chronicles",
    "EZR": "Ezra", "NEH": "Nehemiah", "EST": "Esther", "JOB": "Job",
    "PSA": "Psalms", "PRO": "Proverbs", "ECC": "Ecclesiastes",
    "SNG": "Song of Solomon", "ISA": "Isaiah", "JER": "Jeremiah",
    "LAM": "Lamentations", "EZK": "Ezekiel", "DAN": "Daniel",
    "HOS": "Hosea", "JIL": "Joel", "AMO": "Amos", "OBA": "Obadiah",
    "JON": "Jonah", "MIC": "Micah", "NAM": "Nahum", "HAB": "Habakkuk",
    "ZEP": "Zephaniah", "HAG": "Haggai", "ZEC": "Zechariah",
    "MAL": "Malachi", "MAT": "Matthew", "MRK": "Mark", "LUK": "Luke",
    "JHN": "John", "ACT": "Acts", "ROM": "Romans",
    "1CO": "I Corinthians", "2CO": "II Corinthians", "GAL": "Galatians",
    "EPH": "Ephesians", "PHP": "Philippians", "COL": "Colossians",
    "1TH": "I Thessalonians", "2TH": "II Thessalonians",
    "1TI": "I Timothy", "2TI": "II Timothy", "TIT": "Titus",
    "PHM": "Philemon", "HEB": "Hebrews", "JAS": "James",
    "1PE": "I Peter", "2PE": "II Peter", "1JN": "I John",
    "2JN": "II John", "3JN": "III John", "JUD": "Jude",
    "REV": "Revelation of John",
}

# The 19 books whose module display name differs from the registry
# name (the D-K1 affected population).
MISMATCHED_DISPLAY_NAMES = {
    "1SA": "I Samuel", "2SA": "II Samuel", "1KI": "I Kings",
    "2KI": "II Kings", "1CH": "I Chronicles", "2CH": "II Chronicles",
    "SNG": "Song of Solomon", "1CO": "I Corinthians",
    "2CO": "II Corinthians", "1TH": "I Thessalonians",
    "2TH": "II Thessalonians", "1TI": "I Timothy", "2TI": "II Timothy",
    "1PE": "I Peter", "2PE": "II Peter", "1JN": "I John",
    "2JN": "II John", "3JN": "III John", "REV": "Revelation of John",
}

# Measured non-NFC canonical ordering from OSHB v2.2 (1Chr): the
# source carries shin-dot (U+05C1) BEFORE tsere (U+05B5); NFC
# reorders them. Canonically equivalent, byte-different.
NON_NFC_SURFACE = "\u05e9\u05c1\u05b5\u05ea"          # raw order
NFC_SURFACE = "\u05e9\u05b5\u05c1\u05ea"             # canonical order
assert normalize.nfc(NON_NFC_SURFACE) == NFC_SURFACE
assert NON_NFC_SURFACE != NFC_SURFACE

# -- fixture bodies ---------------------------------------------------------


def _body(display_name, verses):
    """A synthetic book body under the given module display name."""
    lines = [f"({display_name})"]
    for ref, words in verses:
        lines.append(f"{display_name} {ref}: " + " ".join(
            f'<w savlm="strong:H{n:04d}">{w}</w>'
            for n, w in enumerate(words, start=259)))
    return "\n".join(lines) + "\n"


KJV_REGISTRY = json.loads(
    (REPO / "data" / "core" / "books.json").read_text(encoding="utf-8"))
REGISTRY_NAME = {b["book_id"]: b["name"] for b in KJV_REGISTRY}


# ===========================================================================
# D-K1 — display-name derivation and identity verification
# ===========================================================================

class TestDk1DeriveDisplayName(unittest.TestCase):
    def test_derives_from_first_header(self):
        body = _body("I Samuel", [("1:1", ["In the beginning"])])
        self.assertEqual(
            ingest_kjv.derive_display_name(body), "I Samuel")

    def test_derives_through_title_prefix(self):
        body = ('<title canonical="true" type="psalm">A Psalm</title>'
                'Psalms 3:1: <w savlm="strong:H03427">sitteth</w>\n')
        self.assertEqual(ingest_kjv.derive_display_name(body), "Psalms")

    def test_no_headers_fails_closed(self):
        for bad in ("", "(KJV)\n", "   \n", "\n\n"):
            with self.assertRaises(ingest_kjv.KjvParseError):
                ingest_kjv.derive_display_name(bad)

    def test_all_66_measured_display_names_parse(self):
        """Regression for the full measured inventory — not only the
        original example: every book's module display name is
        accepted by derivation and parsing, and the 19 measured
        mismatches are pinned as such."""
        for book_id, display in MEASURED_DISPLAY_NAMES.items():
            body = _body(display, [("1:1", ["word"])])
            self.assertEqual(
                ingest_kjv.derive_display_name(body), display,
                f"derivation failed for {book_id}")
            records = ingest_kjv.parse_raw_book(body, display, book_id)
            self.assertEqual(len(records), 1, f"parse failed for {book_id}")
            self.assertEqual(records[0]["verse_id"], f"{book_id}.1.1")
            if book_id in MISMATCHED_DISPLAY_NAMES:
                self.assertNotEqual(display, REGISTRY_NAME[book_id],
                                    f"{book_id}: mismatch no longer "
                                    f"measured — update the evidence")
        self.assertEqual(len(MISMATCHED_DISPLAY_NAMES), 19)


class TestDk1IdentityVerification(unittest.TestCase):
    BOOK = {"book_id": "TSA", "name": "Test Alpha",
            "canonical_name": None}
    OTHER = {"book_id": "TSB", "name": "Test Beta",
             "canonical_name": None}

    def test_matching_display_name_passes(self):
        stages._verify_kjv_display_name(
            "I Test Alpha", self.BOOK, [self.BOOK, self.OTHER],
            aliased=False)  # no raise

    def test_another_books_name_fails_closed(self):
        with self.assertRaises(stages.StageError) as cm:
            stages._verify_kjv_display_name(
                "Test Beta", self.BOOK, [self.BOOK, self.OTHER],
                aliased=False)
        self.assertIn("ambiguous identity", str(cm.exception))

    def test_alias_requires_registry_name_identity(self):
        jil = {"book_id": "JIL", "name": "Joel",
               "canonical_name": None}
        # Correct: display name == registry name (measured "Joel").
        stages._verify_kjv_display_name(
            "Joel", jil, [jil, self.OTHER], aliased=True)
        # Wrong but non-colliding: the module key cannot vouch for
        # identity, so any other display name fails closed.
        with self.assertRaises(stages.StageError) as cm:
            stages._verify_kjv_display_name(
                "The Twelve", jil, [jil, self.OTHER], aliased=True)
        self.assertIn("alias", str(cm.exception))

    def test_non_alias_books_keep_display_name_variants(self):
        # The 19 real mismatches must NOT be rejected: identity is
        # canonical book_id; the display name is source-specific.
        stages._verify_kjv_display_name(
            "Revelation of John",
            {"book_id": "REV", "name": "Revelation",
             "canonical_name": None},
            [{"book_id": "REV", "name": "Revelation",
              "canonical_name": None}], aliased=False)


# ===========================================================================
# D-K2 — Joel module-key alias
# ===========================================================================

class TestDk2Alias(unittest.TestCase):
    def test_alias_table_is_exactly_the_measured_exception(self):
        self.assertEqual(stages.KJV_MODULE_KEY_ALIASES, {"JIL": "JOL"})

    def test_canonical_identifiers_preserved(self):
        book_ids = {b["book_id"] for b in KJV_REGISTRY}
        self.assertIn("JIL", book_ids)     # canonical registry id
        self.assertNotIn("JOL", book_ids)  # module key is not canonical
        self.assertEqual(REGISTRY_NAME["JIL"], "Joel")

    def test_module_key_identity_for_all_other_books(self):
        for book_id in REGISTRY_NAME:
            expected = "JOL" if book_id == "JIL" else book_id
            self.assertEqual(stages.kjv_module_key(book_id), expected)

    def test_default_fetch_calls_module_key_and_guards_label_only(self):
        # A valid body passes through and the command carries the
        # module-facing key.
        valid = _body("Joel", [("1:1", ["Thus", "saith"])])
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout=valid,
                                         stderr="")
            self.assertEqual(stages._default_fetch("KJV", "JOL", None),
                             valid)
            args = run.call_args[0][0]
            self.assertEqual(args, ["diatheke", "-b", "KJV", "-k",
                                    "JOL"])
        # The measured D-K2 defect: `-k JIL` exits 0 with the module
        # label only. Exit code and non-empty stdout are not
        # retrieval evidence — the header guard rejects it.
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0,
                                         stdout="(KJV)\n", stderr="")
            with self.assertRaises(stages.StageError) as cm:
                stages._default_fetch("KJV", "JIL", None)
        self.assertIn("no verse headers", str(cm.exception))
        # Non-zero exit and empty stdout keep failing as before.
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=1, stdout="",
                                         stderr="boom")
            with self.assertRaises(stages.StageError):
                stages._default_fetch("KJV", "JOL", None)

    def test_other_book_mappings_unaffected(self):
        body = _body("Amos", [("1:1", ["Thus", "saith", "the", "LORD"])])
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout=body,
                                         stderr="")
            self.assertEqual(
                stages._default_fetch("KJV", stages.kjv_module_key("AMO"),
                                      None), body)
            self.assertEqual(run.call_args[0][0][-1], "AMO")


# ===========================================================================
# D-K5 — Psalms title-prefix truncation
# ===========================================================================

# Shape measured in the admitted module (Psalms 3+): a repeated
# <title> element — including nested superscription <w> elements —
# concatenated directly before the verse header with no delimiter.
_TITLE = ('<title canonical="true" type="psalm">'
          '<w savlm="strong:H04210">A Psalm</w> of David</title>')
KJV_TITLED = (
    "(KJV)\n"
    'Psalms 1:1: <w savlm="strong:H0835">Blessed</w>\n'
    'Psalms 1:2: <w savlm="strong:H08451">the law</w>\n'
    + _TITLE + 'Psalms 3:1: <w savlm="strong:H03427">sitteth</w>\n'
    + _TITLE + 'Psalms 3:2: <w savlm="strong:H05975">standeth</w>\n'
)


class TestDk5TitlePrefix(unittest.TestCase):
    def test_titled_verses_recovered_no_silent_truncation(self):
        # The pre-fix parser broke at the first title line (the title
        # prefix read as a foreign-book header): Psalms 3+ dropped
        # silently. Both titled verses must be recovered.
        records = ingest_kjv.parse_raw_book(KJV_TITLED, "Psalms", "PSA")
        refs = {r["verse_id"] for r in records}
        self.assertEqual(refs, {"PSA.1.1", "PSA.1.2", "PSA.3.1",
                                "PSA.3.2"})

    def test_repeated_prefixes_across_many_verses(self):
        lines = []
        for v in range(1, 6):
            lines.append(_TITLE
                         + f"Psalms 139:{v}: <w "
                           f'savlm="strong:H03427">word{v}</w>')
        records = ingest_kjv.parse_raw_book(
            "\n".join(lines) + "\n", "Psalms", "PSA")
        self.assertEqual(len({r["verse_id"] for r in records}), 5)

    def test_title_nested_elements_are_apparatus_not_scripture(self):
        # Baseline contract: title apparatus (including its nested
        # superscription <w> elements) is never scripture text. The
        # pre-fix truncation accidentally "excluded" them by dropping
        # the verses; the correction must exclude them explicitly.
        records = ingest_kjv.parse_raw_book(KJV_TITLED, "Psalms", "PSA")
        surfaces = [r["surface"] for r in records]
        self.assertNotIn("A Psalm", surfaces)
        self.assertNotIn("of David", surfaces)
        self.assertEqual(len(records), 4)

    def test_genuine_foreign_book_boundary_preserved(self):
        body = KJV_TITLED + (
            'Proverbs 1:1: <w savlm="strong:H04210">The proverbs</w>\n')
        records = ingest_kjv.parse_raw_book(body, "Psalms", "PSA")
        refs = {r["verse_id"] for r in records}
        self.assertNotIn("PRO.1.1", refs)  # boundary check still fires
        self.assertIn("PSA.3.2", refs)

    def test_unclosed_title_fails_closed(self):
        # An unclosed <title> is not stripped; the line then fails
        # header matching and the book aborts — never a silent skip.
        body = ('<title canonical="true" type="psalm">'
                'Psalms 3:1: <w savlm="strong:H03427">sitteth</w>\n')
        with self.assertRaises(ingest_kjv.KjvParseError):
            ingest_kjv.parse_raw_book(body, "Psalms", "PSA")
        with self.assertRaises(ingest_kjv.KjvParseError):
            ingest_kjv.derive_display_name(body)

    def test_empty_and_label_only_output_fail_closed(self):
        for bad in ("", "(KJV)\n"):
            with self.assertRaises(ingest_kjv.KjvParseError):
                ingest_kjv.parse_raw_book(bad, "Psalms", "PSA")

    def test_malformed_header_fails_closed(self):
        body = "Psalms one:1: <w savlm=\"strong:H03427\">x</w>\n"
        with self.assertRaises(ingest_kjv.KjvParseError):
            ingest_kjv.parse_raw_book(body, "Psalms", "PSA")

    def test_untitled_books_unaffected(self):
        # Fixture bodies without title elements parse exactly as
        # before the correction (the strip is a no-op for them).
        records = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA, "Tsa",
                                            "TSA")
        self.assertEqual(len(records), 6)


# ===========================================================================
# D-W1 — WLC NFC normalization domain
# ===========================================================================

# Measured non-NFC surfaces embedded as a fixture verse (OSHB v2.2
# 1Chr combining-mark ordering). Invented verse ids for the fixture
# registry; the Hebrew surfaces are measured source records.
OSHBB_NON_NFC = """<?xml version="1.0" encoding="UTF-8"?>
<osis text="BHS" version="2.2"
      xmlns:osis="http://www.bibletechnologies.net/2003/OSIS/namespace">
  <osis:chapter osisID="Tsa.1">
    <osis:verse osisID="Tsa.1.1" n="1">
      <osis:w osisID="Tsa.1.1.w1" lemma="h1" morph="HNcmpa">""" \
    + NON_NFC_SURFACE + """</osis:w>
      <osis:w osisID="Tsa.1.1.w2" lemma="h2" morph="HNcmpa">""" \
    + NON_NFC_SURFACE + """/\u05d0\u05b0\u05bc</osis:w>
      <osis:w osisID="Tsa.1.1.w3" lemma="h3">""" + NFC_SURFACE + """</osis:w>
    </osis:verse>
  </osis:chapter>
</osis>
"""


class TestDw1NfcDomain(unittest.TestCase):
    def setUp(self):
        self.registry = fixtures.registry()
        self.words, self.morphemes, self.stats = \
            ingest_oshb.parse_book(OSHBB_NON_NFC, self.registry, "TSA")

    def test_real_non_nfc_surface_parses(self):
        # Pre-fix: hard abort at the first non-NFC-ordered surface
        # (invariant 4 compared the NFC parent against raw segments).
        self.assertEqual(self.stats["words"], 3)
        self.assertEqual(self.words[0]["surface"], NFC_SURFACE)
        self.assertEqual(normalize.nfc(self.words[0]["surface"]),
                         self.words[0]["surface"])

    def test_segments_constructed_in_the_same_domain(self):
        # Multi-segment word: both segments NFC; invariant 4 holds
        # within one normalization domain.
        w2 = self.words[1]
        self.assertEqual(w2["surface"], NFC_SURFACE + "/\u05d0\u05b0\u05bc")
        segs = [m for m in self.morphemes if m["word_position"] == 2]
        self.assertEqual([m["surface"] for m in segs],
                         [NFC_SURFACE, "\u05d0\u05b0\u05bc"])
        self.assertEqual("/".join(m["surface"] for m in segs),
                         w2["surface"])

    def test_canonical_equivalence_handled_consistently(self):
        # The raw and NFC orderings are canonically equivalent: the
        # normalized comparison key is identical for both, and the
        # NFC-ordered word (w3) ingests to the same construction.
        self.assertEqual(
            normalize.hebrew_normalized(NON_NFC_SURFACE),
            normalize.hebrew_normalized(NFC_SURFACE))
        self.assertEqual(self.words[2]["surface"], NFC_SURFACE)

    def test_genuine_differences_are_not_equated(self):
        # Canonical equivalence is not a content rewrite: a surface
        # differing by an actual consonant stays different.
        other = NFC_SURFACE + "\u05b7"
        text = OSHBB_NON_NFC.replace(NON_NFC_SURFACE + "</osis:w>",
                                     other + "</osis:w>", 1)
        words, _morphemes, _stats = ingest_oshb.parse_book(
            text, self.registry, "TSA")
        self.assertEqual(words[0]["surface"], other)
        self.assertNotEqual(words[0]["surface"], words[2]["surface"])

    def test_zero_length_segments_still_abort(self):
        # The D-W1 correction must not weaken structural checks.
        with self.assertRaises(ingest_oshb.OshbParseError):
            ingest_oshb.parse_book(fixtures.OSHB_TSA, self.registry,
                                   "TSA")

    def test_determinism(self):
        words2, morphemes2, stats2 = ingest_oshb.parse_book(
            OSHBB_NON_NFC, self.registry, "TSA")
        self.assertEqual(
            json.dumps([self.words, self.morphemes, self.stats],
                       sort_keys=True, ensure_ascii=False),
            json.dumps([words2, morphemes2, stats2], sort_keys=True,
                       ensure_ascii=False))

    def test_serializer_nfc_assertion_holds_by_construction(self):
        for w in self.words:
            self.assertEqual(w["surface"], normalize.nfc(w["surface"]))
        for m in self.morphemes:
            self.assertEqual(m["surface"], normalize.nfc(m["surface"]))


# ===========================================================================
# Stage-level integration (the production S1 path)
# ===========================================================================

class TestStageS1DisplayName(StagesFixture):
    """D-K1 through the production stage_s1 path."""

    def _s0(self):
        from scripts.obd import stages as _stages
        return _stages.stage_s0(
            self.repo, self.store, pins=dict(self.pins),
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)

    def test_display_name_variant_parsed_under_canonical_id(self):
        # The module's own display name ("I Test Alpha" — the Roman
        # numeral shape measured for 19 real books) is file-derived;
        # the canonical identity stays the registry book_id.
        self.kjv_tsa = (KJV_TSA
                        .replace("(Test Alpha)", "(I Test Alpha)")
                        .replace("Test Alpha 1:1:", "I Test Alpha 1:1:")
                        .replace("Test Alpha 1:2:", "I Test Alpha 1:2:"))
        stats = ingest_kjv.book_statistics(ingest_kjv.parse_raw_book(
            self.kjv_tsa,
            ingest_kjv.derive_display_name(self.kjv_tsa), "TSA"))
        tsb = ingest_kjv.book_statistics(ingest_kjv.parse_raw_book(
            self.kjv_tsb, "Test Beta", "TSB"))
        self.baselines["kjv1769"] = {
            "books": 2,
            **{k: stats[k] + tsb[k] for k in stats
               if k != "untagged_elements"}}
        manifest, _ctx = self._s0()
        ir = stages.stage_s1(self.repo, self.store, self.registry,
                             self.build / "ir", self.build, manifest,
                             baselines=dict(self.baselines),
                             fetch=self.fetch)
        self.assertEqual(sorted(ir["kjv1769"]["books"]), ["TSA", "TSB"])
        self.assertEqual(len({r["verse_id"] for r in
                              ir["kjv1769"]["books"]["TSA"]}), 2)

    def test_wrong_book_retrieval_fails_closed(self):
        # A body carrying another registry book's display name is a
        # wrong-book retrieval, never a display-name variant.
        self.kjv_tsa = KJV_TSB
        manifest, _ctx = self._s0()
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=dict(self.baselines),
                            fetch=self.fetch)
        self.assertIn("ambiguous identity", str(cm.exception))

    def test_label_only_output_fails_closed_at_parse(self):
        self.kjv_tsa = "(KJV)\n"
        manifest, _ctx = self._s0()
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=dict(self.baselines),
                            fetch=self.fetch)
        self.assertIn("no verse headers", str(cm.exception))

    def test_unclosed_title_fails_closed_at_stage(self):
        # Regression for the self-match hole: an unclosed <title>
        # prefix reads into the header book group; without display-
        # name validation the derived group would pair with itself
        # and the malformed header would be silently accepted.
        self.kjv_tsa = ('<title canonical="true" type="psalm">'
                        'Test Alpha 1:1: <w savlm="strong:H1">x</w>\n')
        manifest, _ctx = self._s0()
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=dict(self.baselines),
                            fetch=self.fetch)
        self.assertIn("malformed verse header", str(cm.exception))


# -- D-K2 stage-level: the alias through production stage_s1 -------------

JIL_BOOK = {"book_id": "JIL", "name": "Joel", "abbreviation": "Joel",
            "canonical_name": None, "canon_order": 3, "testament": "OT"}

# Display name "Joel" == registry name (measured): the alias identity
# check passes on real shape. The body uses clean surfaces.
JIL_KJV_BODY = _body("Joel", [
    ("1:1", ["Thus", "saith", "the", "word"]),
    ("1:2", ["Hear", "this", "word"]),
])

# Joel OSHB file: one verse, one word whose surface carries the
# measured non-NFC ordering (D-W1 exercised through the stage path).
JIL_OSHB = """<?xml version="1.0" encoding="UTF-8"?>
<osis text="BHS" version="2.2"
      xmlns:osis="http://www.bibletechnologies.net/2003/OSIS/namespace">
  <osis:chapter osisID="Joel.1">
    <osis:verse osisID="Joel.1.1" n="1">
      <osis:w osisID="Joel.1.1.w1" lemma="h1961" morph="HB" n="1.0">""" \
    + NON_NFC_SURFACE + """</osis:w>
    </osis:verse>
  </osis:chapter>
</osis>
"""


class TestStageS1JoelAlias(StagesFixture):
    """D-K2 (+ D-W1) through production stage_s1 with a JIL-bearing
    fixture registry: the fetch receives the module key "JOL", every
    canonical identifier stays "JIL", and identity is verified."""

    def setUp(self):
        super().setUp()
        # Registry gains JIL (OT).
        books = fixtures.BOOKS + [JIL_BOOK]
        (self.repo / "data" / "core" / "books.json").write_text(
            json.dumps(books, ensure_ascii=False), encoding="utf-8")
        self.registry_sha = _sha(self.repo / "data" / "core" / "books.json")
        self.registry = fixtures.books_mod.BookRegistry(books)
        # OSHB zip gains the Joel book file (bridge token "Joel").
        with zipfile.ZipFile(self.store / "oshb" / "OSHB-v.2.2.zip",
                             "w") as zf:
            zf.writestr("OSHB-v.2.2/Tsa.xml", fixtures.OSHB_TSA_VALID)
            zf.writestr("OSHB-v.2.2/Joel.xml", JIL_OSHB)
            zf.writestr("OSHB-v.2.2/VerseMap.xml", "<verseMap/>")
            zf.writestr("__MACOSX/._junk", "junk")
        self.pins["oshb/OSHB-v.2.2.zip"] = _sha(
            self.store / "oshb" / "OSHB-v.2.2.zip")
        # Baselines gain the JIL figures (computed via the ingesters).
        _w, _m, wstats = ingest_oshb.parse_book(JIL_OSHB, self.registry,
                                                "JOEL")
        for key in ("verses", "words", "morphemes",
                    "note_elements_excluded", "note_words_excluded",
                    "w_with_children"):
            self.baselines["wlc"][key] += wstats[key]
        self.baselines["wlc"]["books"] += 1
        kstats = ingest_kjv.book_statistics(ingest_kjv.parse_raw_book(
            JIL_KJV_BODY, "Joel", "JIL"))
        for key in ("verses", "words", "empty_words", "split_words",
                    "u2019_surfaces"):
            self.baselines["kjv1769"][key] += kstats[key]
        self.baselines["kjv1769"]["books"] += 1
        # Fetch wrapper: records the module-facing key; JIL content is
        # served under "JOL" only (the measured module behavior).
        parent_fetch = self.fetch
        self.joel_fetch_keys = []

        def fetch(module_identity, book_id, sword_path):
            self.joel_fetch_keys.append(book_id)
            if book_id == "JOL":
                return JIL_KJV_BODY
            return parent_fetch(module_identity, book_id, sword_path)

        self.fetch = fetch

    def _s0(self):
        return stages.stage_s0(
            self.repo, self.store, pins=dict(self.pins),
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)

    def test_alias_fetch_canonical_identity_end_to_end(self):
        manifest, _ctx = self._s0()
        ir = stages.stage_s1(self.repo, self.store, self.registry,
                             self.build / "ir", self.build, manifest,
                             baselines=dict(self.baselines),
                             fetch=self.fetch)
        # The module-facing key was "JOL"; the canonical id was never
        # fetched under its registry name.
        self.assertIn("JOL", self.joel_fetch_keys)
        self.assertNotIn("JIL", self.joel_fetch_keys)
        # Canonical identity everywhere: IR books, cache reference,
        # body file name.
        self.assertIn("JIL", ir["kjv1769"]["books"])
        cache = ir["kjv1769"]["cache"]
        refs = {e["reference"] for e in cache.entries}
        self.assertIn("KJV#JIL", refs)
        self.assertNotIn("KJV#JOL", refs)
        bodies = self.build / "build-cache" / "acquisition" / "kjv1769-bodies"
        self.assertTrue((bodies / "JIL.raw").is_file())
        # WLC bridge: verse ids canonical (JIL.1.1), non-NFC surface
        # ingested as NFC (D-W1 through the stage path).
        words = json.loads((self.build / "ir" / "wlc" / "JIL.words.json")
                           .read_text(encoding="utf-8"))
        self.assertEqual(words[0]["verse_id"], "JIL.1.1")
        self.assertEqual(words[0]["surface"], NFC_SURFACE)

    def test_alias_identity_mismatch_fails_closed(self):
        # Content that is not Joel (non-colliding display name) under
        # the alias key fails closed: the module key cannot vouch for
        # identity.
        original = self.fetch

        def fetch(module_identity, book_id, sword_path):
            if book_id == "JOL":
                return _body("The Twelve", [("1:1", ["word"])])
            return original(module_identity, book_id, sword_path)

        self.fetch = fetch
        manifest, _ctx = self._s0()
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=dict(self.baselines),
                            fetch=self.fetch)
        self.assertIn("alias", str(cm.exception))


class TestDt1ToolProbe(unittest.TestCase):
    """D-T1 (discovered during integrated verification, 2026-12-26):
    the pinned diatheke 4.8 frontend exits 1 on --version with the
    version banner on stderr. The probe verifies the parseable
    banner, not the exit code; missing/unparseable stays a hard
    stop."""

    MEASURED_BANNER = ("Diatheke command-line SWORD frontend Version "
                       "4.8 (SWORD: 1.9.0)\nCopyright 1999-2018 by the "
                       "CrossWire Bible Society\n")

    def test_measured_real_tool_shape_accepted(self):
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(
                returncode=1, stdout="usage: diatheke ...\n",
                stderr=self.MEASURED_BANNER)
            self.assertEqual(stages._default_tool_probe(None),
                             ("4.8", "1.9.0"))

    def test_legacy_exit_zero_shape_still_accepted(self):
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(
                returncode=0,
                stdout="Diatheke frontend Version 4.8 (SWORD: 1.9.0)\n",
                stderr="")
            self.assertEqual(stages._default_tool_probe(None),
                             ("4.8", "1.9.0"))

    def test_unparseable_output_is_hard_stop(self):
        with mock.patch.object(stages.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="",
                                         stderr="something else\n")
            with self.assertRaises(stages.StageError):
                stages._default_tool_probe(None)

    def test_missing_tool_is_hard_stop(self):
        with mock.patch.object(stages.subprocess, "run",
                               side_effect=FileNotFoundError("nope")):
            with self.assertRaises(stages.StageError):
                stages._default_tool_probe(None)


class TestDl1LexicalNfc(unittest.TestCase):
    """D-L1 (discovered during integrated verification, 2026-12-26):
    the admitted Strong's Greek asset carries decomposed headword
    forms; the serializer asserts NFC over every persisted IR record.
    The ingester must construct NFC records (the D-W1 defect class in
    the lexical layer)."""

    DECOMPOSED = "\u03b1\u0301\u03b3\u03b5\u03bb\u03bf\u03c2"  # α+acute+gelos
    NFC_FORM = "\u03ac\u03b3\u03b5\u03bb\u03bf\u03c2"           # ά+gelos

    def setUp(self):
        self.xml_text = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<strongsdictionary><entries>'
            f'<entry strongs="1"><greek unicode="{self.DECOMPOSED}"/>'
            '<strongs_def>1. fixture.</strongs_def></entry>'
            '</entries></strongsdictionary>')
        self.records, self.stats = ingest_lexicon.parse(self.xml_text)

    def test_headword_constructed_nfc(self):
        self.assertEqual(self.records[0]["headword"], self.NFC_FORM)
        self.assertEqual(self.records[0]["headword_forms"],
                         [self.NFC_FORM])

    def test_source_text_not_rewritten(self):
        # The admitted asset is never modified: the parse input still
        # carries the decomposed form; the NFC record is derived.
        self.assertIn(self.DECOMPOSED, self.xml_text)

    def test_serializer_nfc_assertion_passes(self):
        from scripts.obd import serialize
        payload = serialize.dumps_list(self.records, "ir.lexical")
        self.assertIn(self.NFC_FORM, payload)

    def test_determinism(self):
        records2, stats2 = ingest_lexicon.parse(self.xml_text)
        self.assertEqual(self.records, records2)
        self.assertEqual(self.stats, stats2)


class TestDl2LexicalReconciliation(StagesFixture):
    """D-L2 (discovered during integrated verification, 2026-12-26):
    the filed lexical baseline tracks entries AND no_headword; the
    S1 reconciliation must report both (the fixture baseline carrying
    entries only masked the gap)."""

    def _s0(self):
        return stages.stage_s0(
            self.repo, self.store, pins=dict(self.pins),
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)

    def _full_lexical_baseline(self):
        _lx, lstats = ingest_lexicon.parse(fixtures.LEXICON_XML)
        return {"entries": lstats["entries"],
                "headword_bearing": lstats["headword_bearing"],
                "no_headword": lstats["no_headword"]}

    def test_full_lexical_baseline_reconciles(self):
        self.baselines["lexical"] = self._full_lexical_baseline()
        manifest, _ctx = self._s0()
        ir = stages.stage_s1(self.repo, self.store, self.registry,
                             self.build / "ir", self.build, manifest,
                             baselines=dict(self.baselines),
                             fetch=self.fetch)
        self.assertEqual(ir["lexical"]["stats"]["no_headword"], 1)

    def test_no_headword_mismatch_names_the_key(self):
        baseline = self._full_lexical_baseline()
        baseline["no_headword"] += 1  # tampered target
        self.baselines["lexical"] = baseline
        manifest, _ctx = self._s0()
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=dict(self.baselines),
                            fetch=self.fetch)
        self.assertIn("lexical.no_headword", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
