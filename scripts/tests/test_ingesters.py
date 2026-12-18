"""S1 ingesters — KJV Raw parse layer, MorphGNT, OSHB, lexical."""

import unittest

from scripts.obd import ingest_kjv, ingest_morphgnt, ingest_oshb, \
    ingest_lexicon
from scripts.tests import fixtures


class TestKjvParse(unittest.TestCase):
    def setUp(self):
        self.records = ingest_kjv.parse_raw_book(
            fixtures.KJV_RAW_TSA, "Tsa", "TSA")

    def test_verse_headers_and_positions(self):
        verses = {}
        for r in self.records:
            verses.setdefault(r["verse_id"], []).append(r["position"])
        self.assertEqual(verses, {"TSA.1.1": [1, 2, 3, 4, 5],
                                  "TSA.1.2": [1]})

    def test_terminates_at_foreign_book(self):
        # "This Is Not Tsa 2:1:" must not enter the corpus.
        for r in self.records:
            self.assertEqual(r["verse_id"].split(".")[0], "TSA")
        self.assertNotIn("TSA.2.1", {r["verse_id"] for r in self.records})

    def test_tagged_word(self):
        r = self.records[0]
        self.assertEqual(r["surface"], "In")
        self.assertEqual(r["normalized"], "in")
        self.assertEqual(r["strongs"], ["G1"])
        self.assertEqual(r["src"], [1])
        self.assertEqual(r["src_suffixed"], 0)
        self.assertFalse(r["split"])
        self.assertFalse(r["empty"])
        # lemma.TR is never consumed or stored as IR.
        self.assertNotIn("lemma", r)
        self.assertNotIn("_lemma_tr_audit", r)

    def test_multi_tag_and_suffixed_src(self):
        r = self.records[1]
        self.assertEqual(r["surface"], "the beginning")
        self.assertEqual(r["strongs"], ["G2"])
        self.assertEqual(r["src"], [2, 3])
        self.assertEqual(r["src_suffixed"], 1)

    def test_empty_self_closing_slot(self):
        r = self.records[2]
        self.assertTrue(r["empty"])
        self.assertEqual(r["surface"], "")
        self.assertEqual(r["normalized"], "")
        self.assertEqual(r["strongs"], ["G3"])  # kind-2: tag without text

    def test_split_marker_preserved(self):
        r = self.records[3]
        self.assertTrue(r["split"])
        self.assertEqual(r["surface"], "God")
        self.assertEqual(r["strongs"], ["G4"])

    def test_untagged_element(self):
        r = self.records[4]
        self.assertEqual(r["strongs"], [])  # empty array = no tag
        self.assertEqual(r["surface"], "said")

    def test_u2019_preserved(self):
        r = [x for x in self.records if x["verse_id"] == "TSA.1.2"][0]
        self.assertEqual(r["surface"], "don\u2019t")
        self.assertEqual(r["normalized"], "don\u2019t")

    def test_statistics(self):
        stats = ingest_kjv.book_statistics(self.records)
        self.assertEqual(stats["verses"], 2)
        self.assertEqual(stats["words"], 6)
        self.assertEqual(stats["empty_words"], 1)
        self.assertEqual(stats["split_words"], 1)
        self.assertEqual(stats["u2019_surfaces"], 1)
        self.assertEqual(stats["untagged_elements"], 1)

    def test_boundary_integrity_failure(self):
        bad = ("(Tsa)\nTsa 2:1: <w>x</w>\nTsa 1:1: <w>y</w>\n")
        with self.assertRaises(ingest_kjv.KjvParseError):
            ingest_kjv.parse_raw_book(bad, "Tsa", "TSA")

    def test_no_book_headers(self):
        with self.assertRaises(ingest_kjv.KjvParseError):
            ingest_kjv.parse_raw_book("(Other)\nOther 1:1: <w>x</w>\n",
                                      "Tsa", "TSA")

    def test_crosscheck_identical_verses(self):
        a = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA, "Tsa", "TSA")
        b = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA, "Tsa", "TSA")
        mismatches = ingest_kjv.crosscheck({"f1": a, "f2": b})
        self.assertEqual(mismatches, [])


class TestMorphGntParse(unittest.TestCase):
    def setUp(self):
        self.records, self.stats = ingest_morphgnt.parse_file(
            fixtures.MORPHGNT_TSB, fixtures.registry())

    def test_edition_code_mapping(self):
        # TSB is NT index 1 → edition book code 01.
        self.assertEqual({r["verse_id"] for r in self.records},
                         {"TSB.1.1", "TSB.1.2"})

    def test_seven_field_roles(self):
        r = self.records[0]
        self.assertEqual(r["surface"], "\u1f10\u1fd6\u03bd")
        self.assertEqual(r["lemma"], "\u03b5\u1f36\u03bc\u03af")
        self.assertEqual(r["morph_tag"], "P-")
        self.assertEqual(r["normalized"], "\u03b5\u03b9\u03bd")
        self.assertEqual(r["native"]["ref"], "010101")
        self.assertEqual(len(r["native"]["fields"]), 7)

    def test_contiguous_positions_per_verse(self):
        pos = [r["position"] for r in self.records
               if r["verse_id"] == "TSB.1.1"]
        self.assertEqual(pos, [1, 2])

    def test_malformed_line_count(self):
        bad = fixtures.MORPHGNT_TSB + "\n010102 X- too few\n"
        with self.assertRaises(ingest_morphgnt.MorphGntParseError):
            ingest_morphgnt.parse_file(bad, fixtures.registry())

    def test_missing_lemma_hard_error(self):
        bad = "010101 P- -------- \u1f10\u1fd6\u03bd \u1f10\u1fd6\u03bd \u1f10\u1fd6\u03bd "
        with self.assertRaises(ingest_morphgnt.MorphGntParseError):
            ingest_morphgnt.parse_file(bad, fixtures.registry())

    def test_unknown_edition_book(self):
        bad = "990101 P- -------- a a a b\n"
        with self.assertRaises(ingest_morphgnt.MorphGntParseError):
            ingest_morphgnt.parse_file(bad, fixtures.registry())


class TestOshbParse(unittest.TestCase):
    def setUp(self):
        self.words, self.morphemes, self.stats = \
            ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                   fixtures.registry(), "TSA")

    def test_direct_children_only(self):
        # 4 words in the fixture (3 + 1); the note's inner <w> is
        # excluded from both counts.
        self.assertEqual(self.stats["words"], 4)
        self.assertEqual(self.stats["note_elements_excluded"], 1)
        self.assertEqual(self.stats["note_words_excluded"], 1)
        self.assertEqual(self.stats["seg_types"], {"x-maqqef": 1})

    def test_word_records(self):
        w1 = self.words[0]
        self.assertEqual((w1["verse_id"], w1["position"]),
                         ("TSA.1.1", 1))
        self.assertEqual(w1["lemma"], "b/1")
        self.assertEqual(w1["normalized"], "\u05d1")

    def test_morpheme_split_and_roundtrip(self):
        # w3 is multi-segment: בֵּ/ית.
        m3 = [m for m in self.morphemes
              if (m["verse_id"], m["word_position"]) == ("TSA.1.1", 3)]
        self.assertEqual([m["morpheme_index"] for m in m3], [1, 2])
        self.assertEqual("/".join(m["surface"] for m in m3),
                         self.words[2]["surface"])

    def test_invariants_hold(self):
        # 1 + 1 + 2 (בֵּ/ית) + 2 (גֻּ/דֶ) segments.
        self.assertEqual(self.stats["morphemes"], 6)
        self.assertEqual(len(self.morphemes), 6)

    def test_zero_length_segment_hard_error(self):
        with self.assertRaises(ingest_oshb.OshbParseError):
            ingest_oshb.parse_book(fixtures.OSHB_TSA,
                                   fixtures.registry(), "TSA")

    def test_verse_without_words_hard_error(self):
        xml = ('<osis xmlns:osis="http://www.bibletechnologies.net/'
               '2003/OSIS/namespace"><osis:verse osisID="Tsa.1.9"/>'
               "</osis>")
        with self.assertRaises(ingest_oshb.OshbParseError):
            ingest_oshb.parse_book(xml, fixtures.registry(), "TSA")

    def test_foreign_book_hard_error(self):
        with self.assertRaises(ingest_oshb.OshbParseError):
            ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                   fixtures.registry(), "TSB")

    def test_missing_lemma_is_null_never_manufactured(self):
        xml = ('<osis xmlns:osis="http://www.bibletechnologies.net/'
               '2003/OSIS/namespace"><osis:verse osisID="Tsa.1.1">'
               "<osis:w>x</osis:w></osis:verse></osis>")
        words, _morphemes, stats = ingest_oshb.parse_book(
            xml, fixtures.registry(), "TSA")
        self.assertIsNone(words[0]["lemma"])
        self.assertEqual(stats["missing_lemma"], 1)


class TestLexiconParse(unittest.TestCase):
    def test_headword_region_and_forms(self):
        records, stats = ingest_lexicon.parse(fixtures.LEXICON_XML)
        self.assertEqual(stats["entries"], 3)
        self.assertEqual(stats["no_headword"], 1)
        by_num = {r["strongs"]: r for r in records}
        # Entry 1: headword region contains strongs_def only after
        # the greek form; the form is captured.
        self.assertEqual(by_num[1]["headword_forms"],
                         ["\u03b5\u1f36\u03bc\u03af"])
        # Entry 2: multiple headword forms before strongs_derivation.
        self.assertEqual(len(by_num[2]["headword_forms"]), 2)
        # Entry 3: no headword form -> null, never manufactured.
        self.assertIsNone(by_num[3]["headword"])
        self.assertEqual(by_num[3]["headword_forms"], [])

    def test_sorted_by_strongs(self):
        records, _ = ingest_lexicon.parse(fixtures.LEXICON_XML)
        self.assertEqual([r["strongs"] for r in records], [1, 2, 3])

    def test_duplicate_number_hard_error(self):
        xml = ('<dict><entry strongs="1"/><entry strongs="1"/></dict>')
        with self.assertRaises(ingest_lexicon.LexiconParseError):
            ingest_lexicon.parse(xml)


if __name__ == "__main__":
    unittest.main()