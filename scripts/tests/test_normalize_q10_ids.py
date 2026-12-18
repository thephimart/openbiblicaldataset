"""DR-2 normalization, Q10 split rule, and identifier functions."""

import unittest

from scripts.obd import normalize, q10, ids


class TestNormalize(unittest.TestCase):
    def test_greek_deaccent(self):
        self.assertEqual(normalize.greek_normalized("\u1f10\u1fd6\u03bd"),
                         "\u03b5\u03b9\u03bd")
        self.assertEqual(normalize.greek_normalized("\u0391\u03a9"),
                         "\u03b1\u03c9")

    def test_greek_apostrophe_canonicalized_in_key_only(self):
        a = normalize.greek_normalized("circ\u02bcmference")
        b = normalize.greek_normalized("circ'mference")
        c = normalize.greek_normalized("circ\u2019mference")
        self.assertEqual(a, b)
        self.assertEqual(b, c)

    def test_hebrew_strips_enumerated_ranges(self):
        # Bet + sheva(05B0) + dagesh(05BC) -> bet only.
        self.assertEqual(normalize.hebrew_normalized("\u05d1\u05b0\u05bc"),
                         "\u05d1")
        # Maqaf (U+05BE) retained.
        self.assertEqual(normalize.hebrew_normalized("\u05d1\u05be\u05d2"),
                         "\u05d1\u05be\u05d2")
        # A mark outside the enumerated ranges is retained (documented
        # event, not a silent change).
        self.assertEqual(normalize.hebrew_normalized("\u05d1\u05c6\u05d2"),
                         "\u05d1\u05c6\u05d2")

    def test_english_lowercase_only(self):
        self.assertEqual(normalize.english_normalized("God\u2019s"),
                         "god\u2019s")
        self.assertEqual(normalize.english_normalized("\u00c1\u1e30V"),
                         "\u00e1\u1e31v")

    def test_deaccent_is_join_key(self):
        # DR-2: the join key function is the decision-3-validated
        # Greek normalized form (ἀρχή -> αρχη).
        self.assertEqual(normalize.deaccent("\u1f00\u03c1\u03c7\u03ae"),
                         "\u03b1\u03c1\u03c7\u03b7")


class TestQ10Split(unittest.TestCase):
    def test_whitespace_and_edge_strip(self):
        self.assertEqual(
            q10.split_orthographic_words("In the (beginning) God"),
            [(1, "In"), (2, "the"), (3, "beginning"), (4, "God")])

    def test_edge_strip_charset(self):
        toks = q10.split_orthographic_words(",.:;?!()x()")
        self.assertEqual(toks, [(1, "x")])

    def test_u2019_verbatim(self):
        toks = q10.split_orthographic_words("don\u2019t")
        self.assertEqual(toks, [(1, "don\u2019t")])

    def test_hyphens_retained_no_internal_split(self):
        toks = q10.split_orthographic_words("everlasting-LORD God\u2014")
        self.assertEqual([t for _o, t in toks],
                         ["everlasting-LORD", "God\u2014"])

    def test_empty_and_punctuation_only(self):
        self.assertEqual(q10.split_orthographic_words(""), [])
        self.assertEqual(q10.split_orthographic_words("   "), [])
        # A token entirely of strip characters is dropped (recorded
        # by the caller), never invented.
        self.assertEqual(q10.split_orthographic_words("..."), [])

    def test_unit_validity(self):
        self.assertTrue(q10.is_unit_valid_english("don\u2019t"))
        self.assertTrue(q10.is_unit_valid_english("God"))
        self.assertFalse(q10.is_unit_valid_english("abc123"))
        self.assertFalse(q10.is_unit_valid_english("''"))
        self.assertFalse(q10.is_unit_valid_english("a'b'c"))


class TestIds(unittest.TestCase):
    def test_ir_ids(self):
        self.assertEqual(ids.ir_alignment_id("GEN.1.1", "wlc-kjv1769", 3),
                         "align.GEN.1.1.wlc-kjv1769.0003")
        self.assertEqual(ids.ir_group_id("GEN.1.1", "wlc-kjv1769", 1),
                         "grp.GEN.1.1.wlc-kjv1769.0001")

    def test_output_ids(self):
        self.assertEqual(
            ids.output_alignment_id("GEN.1.1", "wlc", "kjv1769", 2),
            "align.GEN.1.1.wlc-kjv1769.02")
        self.assertEqual(ids.output_group_id("GEN.1.1", 12),
                         "agrp.GEN.1.1.12")

    def test_entity_ids(self):
        self.assertEqual(ids.word_id("JHN.1.1", "kjv1769", 3),
                         "JHN.1.1.kjv1769.w3")
        self.assertEqual(ids.morpheme_id("JHN.1.1", "wlc", 7),
                         "JHN.1.1.wlc.m7")

    def test_identifier_charset(self):
        ids.assert_identifier("align.GEN.1.1.wlc-kjv1769.01")
        with self.assertRaises(ValueError):
            ids.assert_identifier("bad id with spaces")

    def test_sanitize_deterministic(self):
        # OSHB lemma attribute class (ASCII): b/7225 -> b.7225
        self.assertEqual(ids.sanitize_id_component("b/7225"), "b.7225")
        self.assertEqual(ids.sanitize_id_component("1254 a"), "1254.a")
        self.assertEqual(ids.sanitize_id_component("430"), "430")
        # Runs collapse; trimming at edges.
        self.assertEqual(ids.sanitize_id_component("a//  b"), "a.b")


if __name__ == "__main__":
    unittest.main()