"""S3 integration simulation — review-stage addition (2026-12-24).

NOT part of the overnight-sprint deliverable. This file demonstrates
the exact production wiring the Act C S3 stage will use, against the
candidate transliterator (byte-identical copy from the sprint
worktree; SHA-256 recorded in the review TEST-REPORT):

    records, _stats = ingest_morphgnt.parse_file(path, registry)
    words, morphemes, lemmas, obs = morphemes.build_family(
        "sblgnt", records, transliterator=translit.greek_transliterate)

The repository contains no S0–S5 orchestrator (stage execution is an
Act C operation; ``obd_build.py stages`` only documents the sequence),
so this simulation — not a speculative orchestrator module — is the
contract proof for that wiring. Hermetic: synthetic fixtures only, no
corpus content, no production-module modification.

Expected values derive from the Act B fixture contract (the same
fixture values the existing suite pins: ``eimi``, ``arche``, ``ho``,
``lyo``) and the existing production contracts in ``morphemes.py`` /
``emit.py`` — never from running the candidate.
"""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.obd import emit, ingest_morphgnt, ingest_oshb, morphemes, \
    translit
from scripts.tests import fixtures

REG = fixtures.registry()


def _sblgnt_records():
    records, _stats = ingest_morphgnt.parse_file(fixtures.MORPHGNT_TSB,
                                                 REG)
    return records


class TestS3WiringSimulation(unittest.TestCase):
    def test_build_family_with_candidate_transliterator(self):
        records = _sblgnt_records()
        words, morphs, lemmas, obs = morphemes.build_family(
            "sblgnt", records,
            transliterator=translit.greek_transliterate)
        self.assertEqual(len(words), len(records))
        self.assertEqual(len(morphs), len(records))
        # The candidate reproduces every Act B fixture value exactly:
        # it is a drop-in replacement for the synthetic fixture
        # transliterator used by test_morphemes / test_end_to_end.
        self.assertEqual({l["lemma_id"] for l in lemmas},
                         {"lemma.grc.eimi", "lemma.grc.arche",
                          "lemma.grc.ho", "lemma.grc.lyo"})
        by_id = {l["lemma_id"]: l for l in lemmas}
        self.assertEqual(by_id["lemma.grc.eimi"]["transliteration"],
                         "eimi")
        self.assertEqual(by_id["lemma.grc.arche"]["transliteration"],
                         "arche")
        self.assertEqual(by_id["lemma.grc.ho"]["transliteration"], "ho")
        self.assertEqual(by_id["lemma.grc.lyo"]["transliteration"],
                         "lyo")
        # Lemma entity shape unchanged (schema fields; gloss empty;
        # no strongs_id — never fabricated).
        ent = by_id["lemma.grc.eimi"]
        self.assertEqual(ent["language_id"], "grc")
        self.assertEqual(ent["surface"], "\u03b5\u1f36\u03bc\u03af")
        self.assertEqual(ent["gloss"], [])
        self.assertIsNone(ent["gloss_detail"])
        self.assertNotIn("strongs_id", ent)
        # Morpheme entities: 1:1 family, no provenance extension.
        self.assertNotIn("x_obd_provenance", morphs[0])
        self.assertEqual(
            {m["lemma_id"] for m in morphs},
            {"lemma.grc.eimi", "lemma.grc.arche", "lemma.grc.ho",
             "lemma.grc.lyo"})

    def test_double_build_identical(self):
        records = _sblgnt_records()
        a = morphemes.build_family(
            "sblgnt", records,
            transliterator=translit.greek_transliterate)
        b = morphemes.build_family(
            "sblgnt", records,
            transliterator=translit.greek_transliterate)
        self.assertEqual(json.dumps(a, sort_keys=True,
                                     ensure_ascii=False),
                         json.dumps(b, sort_keys=True,
                                    ensure_ascii=False))

    def test_emit_lemmas_bytes_identical_double_run(self):
        records = _sblgnt_records()
        _w, _m, lemmas, _o = morphemes.build_family(
            "sblgnt", records,
            transliterator=translit.greek_transliterate)
        blobs = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                path = emit.emit_lemmas(Path(tmp), "grc", lemmas)
                blobs.append(path.read_bytes())
        self.assertEqual(blobs[0], blobs[1])
        # Serialized content parses and carries the out.lemma fields.
        parsed = json.loads(blobs[0].decode("utf-8"))
        self.assertEqual([e["lemma_id"] for e in parsed],
                         sorted(e["lemma_id"] for e in lemmas))
        for entry in parsed:
            for field in ("lemma_id", "language_id", "surface",
                          "transliteration", "gloss", "gloss_detail"):
                self.assertIn(field, entry)


class TestS3ErrorPolicy(unittest.TestCase):
    def test_unsupported_lemma_propagates_as_hard_stop(self):
        # Documented integration error policy (S3-INTEGRATION-PLAN):
        # a TransliterationError propagates out of build_family — the
        # build aborts. There is no per-record rejection mechanism in
        # the S3 contract, and inventing one is out of scope. The
        # corpus measurement (review CONFORMANCE-REPORT) shows zero
        # transliteration errors over all 5,461 admitted lemmas, so
        # the abort policy is safe for the admitted input domain.
        records = _sblgnt_records()
        records[0]["lemma"] = "abc"  # latin: outside the Greek domain
        with self.assertRaises(translit.TransliterationError):
            morphemes.build_family("sblgnt", records,
                                   transliterator=translit.greek_transliterate)

    def test_fail_closed_unchanged_without_transliterator(self):
        # Production behavior is untouched until the owner freeze:
        # the named-dependency MorphemeError still fires.
        records = _sblgnt_records()
        with self.assertRaises(morphemes.MorphemeError):
            morphemes.build_family("sblgnt", records)


class TestHebrewBoundaryUnchanged(unittest.TestCase):
    def test_wlc_path_never_consumes_a_transliterator(self):
        # Design §8.2: Hebrew lemma identity is the sanitized OSHB
        # lemma attribute. The WLC family builds with no transliterator
        # argument at all — the Hebrew production path is independent
        # of this candidate (the Hebrew-scope freeze decision governs
        # only whether the Hebrew half of the module is frozen as an
        # asset, not any production wiring).
        words, morphs, _stats = ingest_oshb.parse_book(
            fixtures.OSHB_TSA_VALID, REG, "TSA")
        w, m, l, _obs = morphemes.build_family("wlc", words, morphs, {})
        self.assertEqual({x["lemma_id"] for x in l},
                         {"lemma.heb.b.1", "lemma.heb.2",
                          "lemma.heb.c.4", "lemma.heb.3"})
        # Sanity: the same surfaces transliterate under the candidate's
        # Hebrew half (informational only — not a production input).
        self.assertEqual(translit.hebrew_transliterate(
            "\u05d1\u05b0\u05bc"), "b")


if __name__ == "__main__":
    unittest.main()
