"""End-to-end fixture pipeline: S1 ingestion -> S2 alignment ->
S3 morpheme/entity layer -> serialization -> output-tree validation
checks. Synthetic fixtures only; no corpus content, no acquisition.
"""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.obd import align, emit, ingest_kjv, ingest_morphgnt, \
    ingest_oshb, ingest_lexicon, join, morphemes, serialize, validate
from scripts.tests import fixtures

REG = fixtures.registry()

SOURCES = [
    {"text_id": "wlc", "language_id": "heb", "tradition_id": "masoretic"},
    {"text_id": "sblgnt", "language_id": "grc",
     "tradition_id": "sblgnt"},
    {"text_id": "kjv1769", "language_id": "eng",
     "tradition_id": "king_james"},
]


class TestEndToEnd(unittest.TestCase):
    def _pipeline(self, output_root):
        # S1 — ingestion (fixtures).
        kjv_tsa = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA, "Tsa",
                                            "TSA")
        wlc_words, wlc_morphs, _ = ingest_oshb.parse_book(
            fixtures.OSHB_TSA_VALID, REG, "TSA")
        sblgnt_words, _ = ingest_morphgnt.parse_file(fixtures.MORPHGNT_TSB,
                                                     REG)
        lexical, _lex_stats = ingest_lexicon.parse(fixtures.LEXICON_XML)
        index = join.DictionaryIndex(lexical)

        # S2 — alignment (wlc family; Q9 record fixture stands in for
        # the filed fixing record — existence assertion only).
        with tempfile.TemporaryDirectory() as tmp:
            q9 = Path(tmp) / "q9.md"
            q9.write_text("# fixture\n")
            ir_records, stats, _report = align.build_book(
                "wlc-kjv1769", "TSA", kjv_tsa, wlc_words, index, REG,
                q9_record_path=str(q9))

        # S3 — morpheme/entity layer.
        alignments_by_verse = {}
        for rec in ir_records:
            alignments_by_verse.setdefault(rec["verse_id"], []).append(rec)
        contract = morphemes.EnglishLemmaContract(
            table={}, rules=[])
        surfaces = {"In", "the", "beginning", "God", "said",
                    "don\u2019t"}
        wlc_w, wlc_m, wlc_l, wlc_obs = morphemes.build_family(
            "wlc", wlc_words, wlc_morphs, alignments_by_verse)
        grc_w, grc_m, grc_l, _ = morphemes.build_family(
            "sblgnt", sblgnt_words,
            transliterator={"\u03b5\u1f36\u03bc\u03af": "eimi",
                            "\u1f00\u03c1\u03c7\u03ae": "arche",
                            "\u1f41": "ho",
                            "\u03bb\u03cd\u03c9": "lyo"}.get)
        eng_w, eng_m, eng_l, eng_obs = morphemes.build_family(
            "kjv1769", kjv_tsa, english_contract=contract,
            corpus_surfaces=surfaces)

        # S3 — serialize family files.
        emit.emit_family(output_root, "wlc", [("TSA", wlc_w, wlc_m)])
        emit.emit_family(output_root, "sblgnt",
                         [("TSB", grc_w, grc_m)])
        emit.emit_family(output_root, "kjv1769",
                         [("TSA", eng_w[:5], []),
                          ("TSA", eng_w[5:], eng_m)])
        # (Fixture split demonstrates deterministic per-book
        # concatenation within one family file.)

        # Lemmas.
        emit.emit_lemmas(output_root, "heb", wlc_l)
        emit.emit_lemmas(output_root, "grc", grc_l)
        emit.emit_lemmas(output_root, "eng", eng_l)

        # Alignments: entity maps.
        wlc_morph_ids = {(m["verse_id"],
                          int(m["morpheme_id"].rsplit(".m", 1)[1])):
                         m["morpheme_id"] for m in wlc_m}
        eng_by_element = {}
        for m in eng_m:
            parts = m["word_id"].split(".")
            wnum = int(parts[-1][1:])
            vid = ".".join(parts[:-2])
            eng_by_element.setdefault((vid, wnum), []).append(
                m["morpheme_id"])

        def source_entity(verse_id, position):
            return wlc_morph_ids[(verse_id, position)]

        def target_entities(verse_id, element_position):
            return eng_by_element.get((verse_id, element_position), [])

        path, count = emit.emit_alignments(
            output_root, "wlc-kjv1769", ir_records,
            {"source_entity": source_entity,
             "target_entities": target_entities}, REG)

        # Core tables + dataset last.
        emit.emit_core_tables(output_root, REG, SOURCES,
                              {"TSA.1.1", "TSA.1.2", "TSB.1.1"},
                              lexical)
        emit.emit_dataset_metadata(output_root)
        ds_path, digest = emit.finalize_dataset(output_root)
        return {"ir": ir_records, "stats": stats, "align_path": path,
                "align_count": count, "digest": digest,
                "obs": {"wlc": wlc_obs, "eng": eng_obs}}

    def test_full_fixture_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "data"
            result = self._pipeline(out)

            # Alignment file exists, confirmed only, schema shape.
            aligns = json.loads(result["align_path"].read_text())
            self.assertEqual(len(aligns), result["align_count"])
            for a in aligns:
                self.assertIn("alignment_id", a)
                self.assertIn("alignment_group_id", a)
                self.assertNotIn("tier", a)  # output shape carries no
                # IR-only fields
                self.assertRegex(a["alignment_id"],
                                 r"^align\.TSA\.1\.1\.wlc-kjv1769\.\d+$")

            # Serialization conformance over the whole output tree.
            doc = validate.check_serialization(out)
            self.assertEqual(doc["status"], "PASS", doc["evidence"])

            # KJV derivation checks resolve.
            kjv_ir = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA,
                                               "Tsa", "TSA")
            derived = json.loads(
                (out / "texts/eng/kjv1769/morphemes.json").read_text())
            doc = validate.check_kjv_derivation(
                kjv_ir, derived, result["ir"])
            self.assertEqual(doc["status"], "PASS", doc["evidence"])

            # WLC invariants over the ingestion records.
            _w, _m, _s = ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                                REG, "TSA")
            # (Ingested morpheme records, not output entities.)
            wlc_words, wlc_morphs, _ = ingest_oshb.parse_book(
                fixtures.OSHB_TSA_VALID, REG, "TSA")
            doc = validate.check_wlc_invariants(wlc_words, wlc_morphs)
            self.assertEqual(doc["status"], "PASS")

            # dataset.json exists, is last, carries the digest.
            ds = json.loads((out / "core/dataset.json").read_text())
            self.assertEqual(ds["content_digest"], result["digest"])

            # Determinism: rebuild into a second root; content trees
            # identical except dataset.json volatile fields.
            out2 = Path(tmp) / "data2"
            result2 = self._pipeline(out2)
            # Volatile identity fields (dataset_id, build_timestamp,
            # content_digest) live only in dataset.json — excluded on
            # both sides; everything else must be byte-identical.
            self.assertEqual(
                _tree(out, exclude=("core/dataset.json",)),
                _tree(out2, exclude=("core/dataset.json",)),
                "content trees must be byte-identical")

    def test_alignments_reference_only_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "data"
            result = self._pipeline(out)
            aligns = json.loads(result["align_path"].read_text())
            # Fixture: T1 x2 + T2 x1 IR records. The T2 ("the
            # beginning") expands to one entity per target-side
            # morpheme (2), sharing one group ID; total 4 entities.
            self.assertEqual(len(aligns), 4)
            grouped = [a for a in aligns if a["alignment_group_id"]]
            self.assertEqual(len(grouped), 2)
            self.assertEqual({g["alignment_group_id"] for g in grouped},
                             {"agrp.TSA.1.1.01"})
            self.assertEqual({g["target_morpheme_id"] for g in grouped},
                             {"TSA.1.1.kjv1769.m2",
                              "TSA.1.1.kjv1769.m3"})


def _tree(root, exclude=()):
    root = Path(root)
    out = {}
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel in exclude:
            continue
        out[rel] = p.read_bytes()
    return out


if __name__ == "__main__":
    unittest.main()