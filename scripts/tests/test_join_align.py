"""Decision-3 join machinery and the S2 alignment builder."""

import os
import tempfile
import unittest

from scripts.obd import align, join, morphemes
from scripts.tests import fixtures

REG = fixtures.registry()


def make_index():
    return join.DictionaryIndex(fixtures.JOIN_LEXICON)


class TestJoin(unittest.TestCase):
    def test_unique_deaccent_join(self):
        index = make_index()
        result, numbers, detail = join.lemma_join_result(
            "\u03b5\u1f30\u03bc\u03af", index)  # εἰμί
        self.assertEqual(result, "unique")
        self.assertEqual(numbers, {1})
        self.assertEqual(detail["step"], "deaccent")

    def test_multiple_headword_forms_indexed(self):
        # Step 1: indexing every form is what makes variant entries
        # joinable (ἀρχή / ἠρχη forms of entry 2).
        index = make_index()
        result, numbers, _ = join.lemma_join_result(
            "\u03b1\u03c1\u03c7\u03b7", index)  # plain form, entry 2
        # Both forms of entry 2 deaccent to the same key.
        self.assertEqual(result, "unique")
        self.assertEqual(numbers, {2})

    def test_ambiguous_when_two_entries_collide(self):
        index = join.DictionaryIndex([
            {"source_id": "x", "strongs": 7,
             "headword": "a", "headword_forms": ["\u03bb\u03ad\u03b3\u03c9"]},
            {"source_id": "x", "strongs": 8,
             "headword": "b", "headword_forms": ["\u03bb\u03ad\u03b3\u03c9"]},
        ])
        result, numbers, detail = join.lemma_join_result(
            "\u03bb\u03cd\u03c9", index)
        # λύω -> λυω; λέγω -> λεγω. No collision: zero.
        self.assertEqual(result, "zero")

        index2 = join.DictionaryIndex([
            {"source_id": "x", "strongs": 7,
             "headword": "a", "headword_forms": ["\u03bb\u03ad\u03b3\u03c9"]},
            {"source_id": "x", "strongs": 8,
             "headword": "b", "headword_forms": ["\u03bb\u03ad\u03b3\u03c9"]},
        ])
        result, numbers, detail = join.lemma_join_result(
            "\u03bb\u03ad\u03b3\u03c9", index2)
        self.assertEqual(result, "ambiguous")
        self.assertEqual(numbers, {7, 8})

    def test_exact_fallback_resolves_ambiguity(self):
        # Two entries share a deaccent key but differ exactly; the
        # exact form picks the unique exact match (step 3).
        index = join.DictionaryIndex([
            {"source_id": "x", "strongs": 7, "headword": "a",
             "headword_forms": ["\u03bb\u03ad\u03b3\u03c9"]},
            {"source_id": "x", "strongs": 8, "headword": "b",
             "headword_forms": ["\u03bb\u03b5\u03b3\u03c9"]},  # plain
        ])
        result, numbers, detail = join.lemma_join_result(
            "\u03bb\u03ad\u03b3\u03c9", index)
        self.assertEqual(result, "unique")
        self.assertEqual(numbers, {7})
        self.assertEqual(detail["step"], "exact")

    def test_paren_alternation(self):
        index = join.DictionaryIndex([
            {"source_id": "x", "strongs": 9, "headword": "outws",
             "headword_forms": ["\u03bf\u03c5\u03c4\u03c9"]},
        ])
        self.assertEqual(join.paren_alternation(
            "\u03bf\u03c5\u03c4\u03c9(\u03c2)"), "\u03bf\u03c5\u03c4\u03c9")
        result, numbers, detail = join.lemma_join_result(
            "\u03bf\u03c5\u03c4\u03c9(\u03c2)", index)
        self.assertEqual(result, "unique")
        self.assertEqual(numbers, {9})
        self.assertEqual(detail["step"], "paren_alternation")

    def test_zero(self):
        index = make_index()
        result, numbers, _ = join.lemma_join_result("\u03ac\u03b4\u03b5\u03bb\u03bf\u03c2",
                                                    index)
        self.assertEqual(result, "zero")
        self.assertEqual(numbers, set())


class TestWlcLemmaRoot(unittest.TestCase):
    def test_root_extraction(self):
        self.assertEqual(align.wlc_lemma_root("b/7225"), 7225)
        self.assertEqual(align.wlc_lemma_root("1254 a"), 1254)
        self.assertEqual(align.wlc_lemma_root("430"), 430)
        self.assertIsNone(align.wlc_lemma_root(None))
        self.assertIsNone(align.wlc_lemma_root("abc"))


class TestAlignBuild(unittest.TestCase):
    """Fixture alignment build over the synthetic TSA/TSB data.

    KJV fixture verse TSA.1.1 elements vs OSHB fixture words:
    - element 1 "In" G1 ← wlc root 1 (w1 lemma b/1) → unique, 1 word
      → T1;
    - element 2 "the beginning" G2 ← wlc root 2 (w2 lemma 2) →
      multi-word surface, unique join → T2;
    - element 3 empty slot → no candidate;
    - element 4 "God" x-split G4 ← no root 4 → zero → no candidate;
    - element 5 "said" no tag → no candidate.
    """

    def _kjv_records(self):
        from scripts.obd import ingest_kjv
        return ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA, "Tsa",
                                         "TSA")

    def _wlc_words(self):
        from scripts.obd import ingest_oshb
        words, _morphemes, _stats = ingest_oshb.parse_book(
            fixtures.OSHB_TSA_VALID, REG, "TSA")
        return words

    def test_t1_and_t2_and_no_candidates(self):
        records, stats, report = align.build_book(
            "wlc-kjv1769", "TSA", self._kjv_records(),
            self._wlc_words(), join.DictionaryIndex([]), REG)
        self.assertEqual(stats["t1"], 2)  # elements 1 and 4
        self.assertEqual(stats["t2"], 1)  # element 2 (multi-word)
        self.assertEqual(stats["no_candidate"]["empty_slot"], 1)
        self.assertEqual(stats["no_candidate"]["no_tag"], 1)
        # The verse-1.2 element ("don't", G5) has no root-5 word:
        # zero_join. Verse 1.1's elements all join.
        self.assertEqual(stats["no_candidate"]["zero_join"], 1)

        by_pos = {r["chunk_anchor"]["position"]: r for r in records}
        t1 = by_pos[1]
        self.assertEqual(t1["tier"], "T1")
        self.assertEqual(t1["confidence"], 1.0)
        self.assertIsNone(t1["alignment_group_id"])
        self.assertEqual(t1["source_refs"],
                         [{"source_id": "wlc", "position": 1}])
        self.assertIsNone(t1["classification"])

        t2 = by_pos[2]
        self.assertEqual(t2["tier"], "T2")
        self.assertEqual(t2["confidence"], 1.0)
        self.assertIsNotNone(t2["alignment_group_id"])
        # O-1 Reading 1: full-span refs; one record = one relationship.
        self.assertEqual(t2["target_refs"],
                         [{"source_id": "kjv1769", "position": 2}])
        # Evidence: one join entry per tag, module order.
        self.assertEqual(len(t2["evidence"]["joins"]),
                         len(t2["evidence"]["strongs_tags"]))

    def test_ir_ids_and_group_numbering(self):
        records, _stats, _report = align.build_book(
            "wlc-kjv1769", "TSA", self._kjv_records(),
            self._wlc_words(), join.DictionaryIndex([]), REG)
        ids = sorted(r["alignment_id"] for r in records)
        self.assertEqual(ids, ["align.TSA.1.1.wlc-kjv1769.0001",
                               "align.TSA.1.1.wlc-kjv1769.0002",
                               "align.TSA.1.1.wlc-kjv1769.0003"])
        t2 = [r for r in records if r["tier"] == "T2"][0]
        self.assertEqual(t2["alignment_group_id"],
                         "grp.TSA.1.1.wlc-kjv1769.0001")

    def test_split_element_treatment(self):
        # Strict Q10 x-split reading (design §4.2): fragments fail
        # the source-native T2 test 1 — a split multi-word element
        # with otherwise-eligible joins is T3, never T2 ("no
        # reconstruction, no T2 promotion").
        from scripts.obd import ingest_kjv, ingest_oshb
        kjv_split = fixtures.KJV_RAW_TSA.replace(
            '<w savlm="strong:G2 lemma.TR:2 3n" src="2 3n">the beginning</w>',
            '<w type="x-split-0002" savlm="strong:G2 lemma.TR:2 3n" '
            'src="2 3n">the beginning</w>')
        words, _m, _s = ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                               REG, "TSA")
        records = ingest_kjv.parse_raw_book(kjv_split, "Tsa", "TSA")
        recs, _stats, _rep = align.build_book(
            "wlc-kjv1769", "TSA", records, words,
            join.DictionaryIndex([]), REG)
        r2 = [r for r in recs if r["chunk_anchor"]["position"] == 2][0]
        self.assertEqual(r2["tier"], "T3")
        self.assertIsNone(r2["alignment_group_id"])

    def test_split_element_can_be_independently_confirmed_t1(self):
        # Q10: fragments "remain T3 unless independently confirmed" —
        # a single-word split element with one unique join satisfies
        # the T1 rule (T1 carries no source-native test).
        from scripts.obd import ingest_kjv, ingest_oshb
        kjv = fixtures.KJV_RAW_TSA.replace(
            '<w type="x-split-0001" savlm="strong:G4">God</w>',
            '<w type="x-split-0001" savlm="strong:G1">God</w>')
        words, _m, _s = ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                               REG, "TSA")
        records = ingest_kjv.parse_raw_book(kjv, "Tsa", "TSA")
        recs, _stats, _rep = align.build_book(
            "wlc-kjv1769", "TSA", records, words,
            join.DictionaryIndex([]), REG)
        r4 = [r for r in recs if r["chunk_anchor"]["position"] == 4][0]
        self.assertEqual(r4["tier"], "T1")
        # Verse-local joins: element 4 (verse 1.1) joins only within
        # verse 1.1 — root 3 (verse 1.2) is not reachable.
        r4_again = fixtures.KJV_RAW_TSA.replace(
            '<w type="x-split-0001" savlm="strong:G4">God</w>',
            '<w type="x-split-0001" savlm="strong:G3">God</w>')
        records = ingest_kjv.parse_raw_book(r4_again, "Tsa", "TSA")
        recs2, stats2, _rep2 = align.build_book(
            "wlc-kjv1769", "TSA", records, words,
            join.DictionaryIndex([]), REG)
        # G3 root lives in verse 1.2 — verse-local joins cannot
        # reach it from verse 1.1: two zero-join elements.
        self.assertEqual(stats2["no_candidate"]["zero_join"], 2)

    def test_contradiction_is_t3_technical(self):
        # Two tags on one element joining the same position ->
        # contradiction -> T3 technical_join_failure.
        from scripts.obd import ingest_kjv, ingest_oshb
        kjv = fixtures.KJV_RAW_TSA.replace(
            'savlm="strong:G1 lemma.TR:1"',
            'savlm="strong:G1 lemma.TR:1 strong:G1"')
        words, _m, _s = ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                               REG, "TSA")
        records = ingest_kjv.parse_raw_book(kjv, "Tsa", "TSA")
        recs, _stats, _rep = align.build_book(
            "wlc-kjv1769", "TSA", records, words,
            join.DictionaryIndex([]), REG)
        r1 = [r for r in recs if r["chunk_anchor"]["position"] == 1][0]
        self.assertEqual(r1["tier"], "T3")
        self.assertEqual(r1["classification"], "technical_join_failure")
        results = [j["result"] for j in r1["evidence"]["joins"]]
        self.assertEqual(results, ["unique", "contradiction"])

    def test_q9_record_existence_asserted(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "state",
                                   "q9-tier-confidence-fixing-record.md")
            with self.assertRaises(align.AlignError):
                align.build_book("wlc-kjv1769", "TSA",
                                 self._kjv_records(), self._wlc_words(),
                                 join.DictionaryIndex([]), REG,
                                 q9_record_path=missing)
            # Present -> proceeds.
            os.makedirs(os.path.dirname(missing))
            with open(missing, "w") as fh:
                fh.write("# fixture\n")
            align.build_book("wlc-kjv1769", "TSA", self._kjv_records(),
                             self._wlc_words(),
                             join.DictionaryIndex([]), REG,
                             q9_record_path=missing)


if __name__ == "__main__":
    unittest.main()