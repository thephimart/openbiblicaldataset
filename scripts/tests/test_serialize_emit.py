"""Serializer determinism (§5.3), group-ID function (§4), alignment
expansion (§9.3), core-table population (Q8), dataset.json (§9.5)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.obd import emit, ids, serialize, validate
from scripts.tests import fixtures

REG = fixtures.registry()

WORD = {"word_id": "TSA.1.1.wlc.w1", "verse_id": "TSA.1.1",
        "text_id": "wlc", "position": 1, "surface": "\u05d1\u05b0",
        "normalized": "\u05d1"}
MORPHEME = {"morpheme_id": "TSA.1.1.wlc.m1",
            "word_id": "TSA.1.1.wlc.w1", "verse_id": "TSA.1.1",
            "text_id": "wlc", "position": 1, "position_in_word": 1,
            "surface": "\u05d1", "lemma_id": "lemma.heb.b.1",
            "type": None, "pos": None}

IR_T1 = {
    "alignment_id": "align.TSA.1.1.wlc-kjv1769.0001",
    "verse_id": "TSA.1.1", "family": "wlc-kjv1769",
    "source_text_id": "wlc", "target_text_id": "kjv1769",
    "tier": "T1", "alignment_group_id": None,
    "source_refs": [{"source_id": "wlc", "position": 1}],
    "target_refs": [{"source_id": "kjv1769", "position": 1}],
    "chunk_anchor": {"source_id": "kjv1769", "position": 1},
    "confidence": 1.0, "alignment_type": "translation",
    "evidence": {"strongs_tags": ["G1"], "src_values": [1],
                 "joins": [{"strongs": "G1", "result": "unique",
                            "source_positions": [1], "detail": {}}]},
    "classification": None,
}
IR_T2 = dict(IR_T1, alignment_id="align.TSA.1.1.wlc-kjv1769.0002",
             tier="T2", alignment_group_id="grp.TSA.1.1.wlc-kjv1769.0001",
             source_refs=[{"source_id": "wlc", "position": 1},
                          {"source_id": "wlc", "position": 2}],
             chunk_anchor={"source_id": "kjv1769", "position": 2})


class TestSerializer(unittest.TestCase):
    def test_key_order_equals_field_order(self):
        body = serialize.dumps(WORD, "out.word")
        data = json.loads(body)
        self.assertEqual(list(data.keys()),
                         [k for k in serialize.FIELD_ORDER["out.word"]
                          if k in WORD])

    def test_mechanics(self):
        body = serialize.dumps(MORPHEME, "out.morpheme")
        self.assertTrue(body.endswith("\n"))
        self.assertNotIn("\r", body)
        self.assertIn('": ', body)  # separators (",", ": ")
        self.assertIn(",\n", body)  # indent=2 lists/objects

    def test_unknown_field_fail_closed(self):
        bad = dict(WORD, invented_field=True)
        with self.assertRaises(serialize.SerializeError):
            serialize.dumps(bad, "out.word")

    def test_nfc_asserted_not_renormalized(self):
        # e + combining acute (U+0301) is not NFC; the serializer
        # asserts and never re-normalizes.
        bad = dict(WORD, surface="e\u0301")
        with self.assertRaises(serialize.SerializeError):
            serialize.dumps(bad, "out.word")

    def test_determinism_across_processes_and_hash_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = (
                "import sys, json;"
                "sys.path.insert(0, '.');"
                "from scripts.obd import serialize;"
                "rec = json.loads(sys.argv[1]);"
                "sys.stdout.write(serialize.dumps(rec, 'out.morpheme'))"
            )
            arg = json.dumps(MORPHEME, ensure_ascii=False)
            outs = set()
            for seed in ("0", "1", "12345"):
                env = {"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"}
                proc = subprocess.run(
                    [sys.executable, "-c", script, arg],
                    capture_output=True, text=True, env=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                outs.add(proc.stdout)
            self.assertEqual(len(outs), 1)

    def test_t3_never_expanded(self):
        t3 = dict(IR_T1, tier="T3", confidence=None)
        with self.assertRaises(serialize.SerializeError):
            serialize.expand_alignment(t3, ["a"], ["b"], None, 1)


class TestGroupIds(unittest.TestCase):
    def test_first_appearance_numbering(self):
        # Two T2 records in one verse scope + a T1: group ordinals by
        # first appearance in canonical order.
        recs = [IR_T1, IR_T2,
                dict(IR_T2, alignment_id="align.TSA.1.1.wlc-kjv1769.0003",
                     alignment_group_id="grp.TSA.1.1.wlc-kjv1769.0002",
                     chunk_anchor={"source_id": "kjv1769", "position": 3})]
        gmap, scopes = emit.output_group_ids_scoped(
            recs, REG.verse_sort_key)
        self.assertEqual(
            gmap, {"grp.TSA.1.1.wlc-kjv1769.0001": "agrp.TSA.1.1.01",
                   "grp.TSA.1.1.wlc-kjv1769.0002": "agrp.TSA.1.1.02"})

    def test_t1_carries_null_group(self):
        ents = serialize.expand_alignment(IR_T1, ["s.m1"], ["t.m1"],
                                          None, 1)
        self.assertIsNone(ents[0]["alignment_group_id"])

    def test_no_merge_split_create(self):
        recs = [IR_T2]
        gmap, _ = emit.output_group_ids_scoped(recs, REG.verse_sort_key)
        self.assertEqual(len(gmap), 1)


class TestExpansion(unittest.TestCase):
    def test_t1_one_entity(self):
        ents = serialize.expand_alignment(IR_T1, ["TSA.1.1.wlc.m1"],
                                          ["TSA.1.1.kjv1769.m1"],
                                          None, 1)
        self.assertEqual(len(ents), 1)
        self.assertEqual(ents[0]["alignment_id"],
                         "align.TSA.1.1.wlc-kjv1769.01")
        self.assertEqual(ents[0]["source_morpheme_id"],
                         "TSA.1.1.wlc.m1")
        self.assertEqual(ents[0]["target_morpheme_id"],
                         "TSA.1.1.kjv1769.m1")
        self.assertEqual(ents[0]["confidence"], 1.0)
        self.assertEqual(ents[0]["alignment_type"], "translation")

    def test_t2_expansion_target_major(self):
        # One target morpheme x two source entities -> two entities
        # sharing one group ID, deterministic order.
        ents = serialize.expand_alignment(
            IR_T2, ["TSA.1.1.wlc.m1", "TSA.1.1.wlc.m2"],
            ["TSA.1.1.kjv1769.m2"], "agrp.TSA.1.1.01", 2)
        self.assertEqual(len(ents), 2)
        self.assertEqual({e["alignment_group_id"] for e in ents},
                         {"agrp.TSA.1.1.01"})
        self.assertEqual([e["source_morpheme_id"] for e in ents],
                         ["TSA.1.1.wlc.m1", "TSA.1.1.wlc.m2"])
        # Sequential numbering over the expanded entities.
        self.assertEqual([e["alignment_id"] for e in ents],
                         ["align.TSA.1.1.wlc-kjv1769.02",
                          "align.TSA.1.1.wlc-kjv1769.03"])

    def test_empty_side_fail_closed(self):
        with self.assertRaises(serialize.SerializeError):
            serialize.expand_alignment(IR_T1, [], ["t"], None, 1)


class TestEmit(unittest.TestCase):
    def test_core_tables_and_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = json.loads(
                (Path(__file__).resolve().parents[2] / "data" / "core" /
                 "sources.json").read_text())
            emit.emit_core_tables(
                root, REG, sources,
                {"TSA.1.1", "TSA.1.2", "TSB.1.1"},
                [{"source_id": "strongs-dictionary-xml", "strongs": 1,
                  "headword": "\u03b5\u1f36\u03bc\u03af",
                  "headword_forms": ["\u03b5\u1f36\u03bc\u03af"]}])
            langs = json.loads((root / "core/languages.json").read_text())
            self.assertEqual([l["language_id"] for l in langs],
                             ["eng", "grc", "heb"])
            trads = json.loads((root / "core/traditions.json").read_text())
            self.assertEqual({t["tradition_id"] for t in trads},
                             {"king_james", "masoretic", "sblgnt"})
            verses = json.loads((root / "core/verses.json").read_text())
            self.assertEqual(verses[0]["verse_id"], "TSA.1.1")
            self.assertEqual(verses[0]["chapter_id"], "TSA.1")
            strongs = json.loads((root / "core/strongs.json").read_text())
            self.assertEqual(strongs[0]["strongs_id"], "G1")
            self.assertEqual(strongs[0]["lemma"],
                             "\u03b5\u1f36\u03bc\u03af")
            self.assertEqual(strongs[0]["gloss"], [])

            # Unknown tradition id: fail-closed.
            bad_sources = [dict(sources[0], tradition_id="unknown_x")]
            with self.assertRaises(emit.EmitError):
                emit.emit_core_tables(root, REG, bad_sources, set(), [])

    def test_dataset_json_last_and_volatile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "texts").mkdir()
            (root / "texts/eng/kjv1769").mkdir(parents=True)
            (root / "texts/eng/kjv1769/words.json").write_text("[]\n")
            path, digest = emit.finalize_dataset(root,
                                                 dataset_name="Fixture",
                                                 dataset_license="FIXTURE")
            data = json.loads(path.read_text())
            # Owner-directed requirement change 2027-01-01 (final-
            # audit follow-up): the dataset version line is the 0.1.0
            # development baseline; the prior 1.0.0 pin recorded the
            # release-candidate line whose build is preserved as
            # historical evidence.
            self.assertEqual(data["dataset_version"], "0.1.0")
            self.assertEqual(data["schema_version"], "0.2.0")
            self.assertEqual(data["content_digest"], digest)
            # Fresh UUID per call.
            _p2, d2 = emit.finalize_dataset(root)
            data2 = json.loads((root / "core/dataset.json").read_text())
            self.assertNotEqual(data["dataset_id"], data2["dataset_id"])
            # digest stable for unchanged content (dataset.json and
            # dataset-metadata.json excluded).
            self.assertEqual(digest, d2)

    def test_dataset_metadata_origin_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = emit.emit_dataset_metadata(tmp)
            data = json.loads(path.read_text())
            origins = data["lemma_origins"]
            self.assertEqual(origins["heb"]["origin"], "source-provided")
            self.assertEqual(origins["grc"]["origin"], "source-provided")
            self.assertEqual(origins["eng"]["origin"], "derived")
            self.assertIn("DERIVATION.md",
                          origins["eng"]["pointer"])

    def test_reading_order_assertion(self):
        bad = [dict(WORD, word_id="a.w1", position=2),
               dict(WORD, word_id="a.w2", position=1)]
        with self.assertRaises(emit.EmitError):
            emit._assert_reading_order(bad, "test")


if __name__ == "__main__":
    unittest.main()