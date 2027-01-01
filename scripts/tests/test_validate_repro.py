"""Validator check inventory (§10.2) and reproducibility harness (S5)."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.obd import repro, validate
from scripts.tests import fixtures

REG = fixtures.registry()


class TestValidatorChecks(unittest.TestCase):
    def test_manifest_verification_pass_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "asset.bin"
            p.write_bytes(b"content")
            import hashlib
            good = hashlib.sha256(p.read_bytes()).hexdigest()
            manifest = {"_verification_pins": {"asset.bin": good}}
            doc = validate.check_manifest_verification(
                manifest, tmp,
                lambda path, exp, label: _verify(path, exp))
            self.assertEqual(doc["status"], "PASS")
            manifest["_verification_pins"]["asset.bin"] = "0" * 64
            doc = validate.check_manifest_verification(
                manifest, tmp,
                lambda path, exp, label: _verify(path, exp))
            self.assertEqual(doc["status"], "FAIL")

    def test_manifest_verification_repo_pin_namespace(self):
        # Final-audit F-3: ``repo:``-prefixed pins (repo-local build
        # inputs, e.g. the M3 external lexicon) resolve against the
        # project repo; bare keys resolve against the asset store. A
        # pin whose declared root is unavailable fails closed — never
        # a silent skip.
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assets = root / "assets"
            repo = root / "repo"
            assets.mkdir()
            (assets / "corpus.bin").write_bytes(b"corpus")
            (repo / "scripts" / "obd" / "assets").mkdir(parents=True)
            (repo / "scripts" / "obd" / "assets"
             / "lex.json").write_bytes(b"lex")
            manifest = {"_verification_pins": {
                "corpus.bin": hashlib.sha256(b"corpus").hexdigest(),
                "repo:scripts/obd/assets/lex.json":
                    hashlib.sha256(b"lex").hexdigest(),
            }}
            doc = validate.check_manifest_verification(
                manifest, assets,
                lambda path, exp, label: _verify(path, exp),
                repo_root=repo)
            self.assertEqual(doc["status"], "PASS")
            # Repo root undeclared: FAIL (fail-closed).
            doc = validate.check_manifest_verification(
                manifest, assets,
                lambda path, exp, label: _verify(path, exp))
            self.assertEqual(doc["status"], "FAIL")
            # Tampered repo-local input: FAIL.
            (repo / "scripts" / "obd" / "assets"
             / "lex.json").write_bytes(b"tampered")
            doc = validate.check_manifest_verification(
                manifest, assets,
                lambda path, exp, label: _verify(path, exp),
                repo_root=repo)
            self.assertEqual(doc["status"], "FAIL")

    def test_record_counts_runtime_tolerance(self):
        manifest = {"record_counts": {"wlc": {"books": "<RUNTIME>",
                                              "words": 4}}}
        doc = validate.check_record_counts(
            {"wlc": {"books": 39, "words": 4}}, manifest)
        self.assertEqual(doc["status"], "PASS")
        doc = validate.check_record_counts(
            {"wlc": {"books": 1, "words": 5}}, manifest)
        self.assertEqual(doc["status"], "FAIL")

    def test_alignment_contract_q9_and_group(self):
        good = {
            "alignment_id": "align.TSA.1.1.wlc-kjv1769.0001",
            "verse_id": "TSA.1.1", "family": "wlc-kjv1769",
            "tier": "T1", "alignment_group_id": None,
            "source_refs": [{"source_id": "wlc", "position": 1}],
            "target_refs": [{"source_id": "kjv1769", "position": 1}],
            "chunk_anchor": {"source_id": "kjv1769", "position": 1},
            "confidence": 1.0, "alignment_type": "translation",
            "classification": None,
            "evidence": {"strongs_tags": ["G1"], "src_values": [],
                         "joins": [{}]},
        }
        doc = validate.check_alignment_contract([good])
        self.assertEqual(doc["status"], "PASS")

        # Q9 violation: T2 with null confidence.
        bad = dict(good, tier="T2", alignment_group_id="g1",
                   confidence=None)
        doc = validate.check_alignment_contract([bad])
        self.assertEqual(doc["status"], "FAIL")

        # Group ⟺ T2 violation.
        bad2 = dict(good, alignment_group_id="g1")
        doc = validate.check_alignment_contract([bad2])
        self.assertEqual(doc["status"], "FAIL")

        # T3 without classification.
        bad3 = dict(good, tier="T3", confidence=None)
        doc = validate.check_alignment_contract([bad3])
        self.assertEqual(doc["status"], "FAIL")

    def test_strongs_kind2(self):
        ok = [{"verse_id": "TSA.1.1", "position": 1,
               "strongs": ["G1"], "surface": "In", "empty": False}]
        doc = validate.check_strongs_and_kind2(ok)
        self.assertEqual(doc["status"], "PASS")
        bad = [dict(ok[0], empty=True)]  # empty ⟺ surface "" violated
        doc = validate.check_strongs_and_kind2(bad)
        self.assertEqual(doc["status"], "FAIL")

    def test_wlc_invariants(self):
        words = [{"verse_id": "TSA.1.1", "position": 1,
                  "surface": "a/b"}]
        morphemes = [
            {"verse_id": "TSA.1.1", "word_position": 1,
             "morpheme_index": 1, "surface": "a"},
            {"verse_id": "TSA.1.1", "word_position": 1,
             "morpheme_index": 2, "surface": "b"},
        ]
        doc = validate.check_wlc_invariants(words, morphemes)
        self.assertEqual(doc["status"], "PASS")
        # Round-trip violation.
        bad = [dict(morphemes[1], surface="c")]
        doc = validate.check_wlc_invariants(words, bad)
        self.assertEqual(doc["status"], "FAIL")
        # Orphan morphemes.
        doc = validate.check_wlc_invariants([], morphemes)
        self.assertEqual(doc["status"], "FAIL")

    def test_absence_rules(self):
        doc = validate.check_absence_rules({"kind3": 0},
                                           {"entries": []})
        self.assertEqual(doc["status"], "PASS")
        doc = validate.check_absence_rules({"kind3": 2}, {"entries": []})
        self.assertEqual(doc["status"], "FAIL")

    def test_kjv_derivation_traceability(self):
        kjv_ir = [{"verse_id": "TSA.1.1", "position": 1,
                   "surface": "In"}]
        derived = [{"morpheme_id": "TSA.1.1.kjv1769.m1",
                    "word_id": "TSA.1.1.kjv1769.w1",
                    "verse_id": "TSA.1.1", "text_id": "kjv1769",
                    "position": 1, "position_in_word": 1,
                    "surface": "In", "lemma_id": None, "type": None,
                    "pos": None}]
        alignments = [{"alignment_id": "a1", "verse_id": "TSA.1.1",
                       "target_text_id": "kjv1769",
                       "target_refs": [{"source_id": "kjv1769",
                                        "position": 1}]}]
        doc = validate.check_kjv_derivation(kjv_ir, derived, alignments)
        self.assertEqual(doc["status"], "PASS")
        # Dangling traceability pointer.
        bad = [dict(derived[0], word_id="TSA.1.1.kjv1769.w9")]
        doc = validate.check_kjv_derivation(kjv_ir, bad, alignments)
        self.assertEqual(doc["status"], "FAIL")

    def test_runner_aborts_on_fail_and_writes_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            def failing():
                return validate.result("x", "d", validate.FAIL, "s", "e")

            def passing():
                return validate.result("y", "d", validate.PASS, "s", "e")
            with self.assertRaises(validate.ValidationFailure):
                validate.run([passing, failing], run_directory=tmp)
            docs = json.loads(
                (Path(tmp) / "validation-results.json").read_text())
            self.assertEqual(len(docs), 2)  # results written pre-abort
            self.assertEqual(docs[0]["status"], "PASS")


def _verify(path, expected):
    import hashlib
    actual = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f"mismatch: {actual} != {expected}")
    return actual


# -- F1 regression: referential integrity ------------------------------------

def _out_alignment(**overrides):
    rec = {
        "alignment_id": "align.TSA.1.1.wlc-kjv1769.01",
        "verse_id": "TSA.1.1",
        "source_refs": [{"source_id": "wlc", "position": 1}],
        "target_refs": [{"source_id": "kjv1769", "position": 1}],
        "alignment_group_id": None,
        "alignment_type": "translation",
        "confidence": 1.0,
    }
    rec.update(overrides)
    return rec


class TestReferentialIntegrity(unittest.TestCase):
    INDEX = {("wlc", "TSA.1.1"): {1, 2}, ("kjv1769", "TSA.1.1"): {1, 2}}

    def test_valid_references_pass(self):
        doc = validate.check_referential_integrity(
            self.INDEX, {"alignments": {"wlc-kjv1769": [_out_alignment()]}})
        self.assertEqual(doc["status"], "PASS", doc["evidence"])

    def test_shared_group_within_scope_passes(self):
        # T2 expansion: two entities legitimately share one group ID
        # within their (verse, family) scope (delegated spec §4.3).
        recs = [
            _out_alignment(alignment_group_id="agrp.TSA.1.1.01"),
            _out_alignment(alignment_id="align.TSA.1.1.wlc-kjv1769.02",
                           target_refs=[{"source_id": "kjv1769",
                                         "position": 2}],
                           alignment_group_id="agrp.TSA.1.1.01"),
        ]
        doc = validate.check_referential_integrity(
            self.INDEX, {"alignments": {"wlc-kjv1769": recs}})
        self.assertEqual(doc["status"], "PASS", doc["evidence"])

    def test_unresolved_ref_fails(self):
        bad = _out_alignment(
            source_refs=[{"source_id": "wlc", "position": 9}])
        doc = validate.check_referential_integrity(
            self.INDEX, {"alignments": {"wlc-kjv1769": [bad]}})
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("unresolved" in e for e in doc["evidence"]))

    def test_wrong_verse_ref_fails(self):
        # A position that exists in the index but under a different
        # verse must not resolve ("joins are verse-local").
        index = {("wlc", "TSA.1.1"): {1}, ("wlc", "TSA.1.2"): {1}}
        # TSA.2.1 is absent from the index: position 1 existing under
        # other verses must not resolve across verses.
        bad = _out_alignment(
            verse_id="TSA.2.1",
            source_refs=[{"source_id": "wlc", "position": 1}])
        doc = validate.check_referential_integrity(
            index, {"alignments": {"wlc-kjv1769": [bad]}})
        self.assertEqual(doc["status"], "FAIL")

    def test_cross_scope_group_collision_fails(self):
        # The same group-ID string in two family scopes is a
        # cross-scope collision (agrp carries no family component).
        recs_a = [_out_alignment(alignment_group_id="agrp.TSA.1.1.01")]
        recs_b = [_out_alignment(alignment_group_id="agrp.TSA.1.1.01")]
        doc = validate.check_referential_integrity(
            self.INDEX,
            {"alignments": {"wlc-kjv1769": recs_a,
                            "sblgnt-kjv1769": recs_b}})
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("cross-scope" in e for e in doc["evidence"]))

    def test_group_integrity_mismatch_fails(self):
        recs = [
            _out_alignment(alignment_group_id="agrp.TSA.1.1.01"),
            _out_alignment(alignment_id="align.TSA.1.1.wlc-kjv1769.02",
                           target_refs=[{"source_id": "kjv1769",
                                         "position": 2}],
                           alignment_group_id="agrp.TSA.1.1.01",
                           confidence=0.5),
        ]
        doc = validate.check_referential_integrity(
            self.INDEX, {"alignments": {"wlc-kjv1769": recs}})
        self.assertEqual(doc["status"], "FAIL")

    def test_duplicate_alignment_id_fails(self):
        recs = [_out_alignment(),
                _out_alignment(target_refs=[{"source_id": "kjv1769",
                                             "position": 2}])]
        doc = validate.check_referential_integrity(
            self.INDEX, {"alignments": {"wlc-kjv1769": recs}})
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("duplicate alignment_id" in e
                            for e in doc["evidence"]))

    def test_non_contiguous_positions_fail(self):
        index = {("wlc", "TSA.1.1"): {1, 3}, ("kjv1769", "TSA.1.1"): {1}}
        doc = validate.check_referential_integrity(
            index, {"alignments": {"wlc-kjv1769": [_out_alignment()]}})
        self.assertEqual(doc["status"], "FAIL")


# -- F2: P1 extension validation tier (delegated spec §1.5) ------------------

def _p1_morpheme(**ext_overrides):
    ext = {
        "derivation": "word-level-alignment-anchor",
        "summary": None,  # filled from the production template
        "word": {"text_id": "wlc", "verse_id": "TSA.1.1",
                 "word_position": 3, "surface": "\u05d1/\u05b0\u05bc"},
        "native_segment_count": 2,
        "native_segments": [
            {"morpheme_index": 1, "surface": "\u05d1"},
            {"morpheme_index": 2, "surface": "\u05b0\u05bc"},
        ],
        "build_reference": {"ir_family": "wlc-morphemes",
                            "verse_id": "TSA.1.1", "word_position": 3},
    }
    from scripts.obd import morphemes as morphemes_mod
    ext["summary"] = morphemes_mod.ANCHOR_SUMMARY
    ext.update(ext_overrides)
    return {"morpheme_id": "TSA.1.1.wlc.m3",
            "word_id": "TSA.1.1.wlc.w3", "verse_id": "TSA.1.1",
            "text_id": "wlc", "position": 3, "position_in_word": 1,
            "surface": "\u05d1/\u05b0\u05bc",
            "lemma_id": "lemma.heb.b.1", "type": None, "pos": None,
            "x_obd_provenance": ext}


class TestP1Provenance(unittest.TestCase):
    def test_valid_anchor_passes(self):
        doc = validate.check_p1_provenance([_p1_morpheme()])
        self.assertEqual(doc["status"], "PASS", doc["evidence"])

    def test_pipeline_generated_anchors_pass(self):
        # Integration: the production generator's own output for the
        # fixture book passes the validation tier.
        from scripts.obd import ingest_oshb, morphemes
        words, morphs, _s = ingest_oshb.parse_book(
            fixtures.OSHB_TSA_VALID, REG, "TSA")
        _w, m, _l, _o = morphemes.build_family("wlc", words, morphs, {})
        doc = validate.check_p1_provenance(m)
        self.assertEqual(doc["status"], "PASS", doc["evidence"])

    def test_count_mismatch_fails(self):
        bad = _p1_morpheme(native_segment_count=3)
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("native_segment_count" in e
                            for e in doc["evidence"]))

    def test_single_segment_extension_fails(self):
        # Non-repetition, validator side: an extension whose anchor is
        # not multi-segment is a violation.
        bad = _p1_morpheme(
            native_segment_count=1,
            native_segments=[{"morpheme_index": 1,
                              "surface": "\u05d1/\u05b0\u05bc"}],
            word={"text_id": "wlc", "verse_id": "TSA.1.1",
                  "word_position": 3, "surface": "\u05d1/\u05b0\u05bc"})
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")

    def test_concatenation_mismatch_fails(self):
        bad = _p1_morpheme()
        bad["x_obd_provenance"]["native_segments"][1]["surface"] = "x"
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("concatenation" in e for e in doc["evidence"]))

    def test_template_mismatch_fails(self):
        bad = _p1_morpheme()
        bad["x_obd_provenance"]["summary"] += " extra words"
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("template" in e for e in doc["evidence"]))

    def test_extension_on_non_wlc_fails(self):
        bad = _p1_morpheme()
        bad["text_id"] = "kjv1769"
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")
        self.assertTrue(any("non-WLC" in e for e in doc["evidence"]))

    def test_wrong_derivation_fails(self):
        bad = _p1_morpheme(derivation="native-segment")
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")

    def test_word_identity_mismatch_fails(self):
        bad = _p1_morpheme()
        bad["x_obd_provenance"]["word"]["verse_id"] = "TSA.1.2"
        doc = validate.check_p1_provenance([bad])
        self.assertEqual(doc["status"], "FAIL")

    def test_no_extensions_passes(self):
        plain = {"morpheme_id": "TSA.1.1.wlc.m1", "text_id": "wlc",
                 "verse_id": "TSA.1.1"}
        doc = validate.check_p1_provenance([plain])
        self.assertEqual(doc["status"], "PASS")


# -- F3: tools/validate.py compatibility with the extension ------------------

def _minimal_dataset(root):
    """A minimal synthetic dataset (temporary fixture data only) with
    the P1 extension present, in the shape tools/validate.py accepts.
    Synthetic content only — no corpus data."""
    root = Path(root)

    def w(rel, data):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2)
                     + "\n", encoding="utf-8")

    w("core/languages.json", [
        {"language_id": "heb", "name": "Biblical Hebrew",
         "iso639_3": "heb", "text_direction": "rtl"},
        {"language_id": "eng", "name": "English",
         "iso639_3": "eng", "text_direction": "ltr"},
    ])
    w("core/books.json", [
        {"book_id": "TSA", "canon_order": 1},
        {"book_id": "TSB", "canon_order": 2},
    ])
    w("core/verses.json", [
        {"verse_id": "TSA.1.1", "book_id": "TSA", "chapter": 1,
         "verse": 1},
        {"verse_id": "TSB.1.1", "book_id": "TSB", "chapter": 1,
         "verse": 1},
    ])
    w("core/traditions.json", [
        {"tradition_id": "masoretic", "name": "Masoretic Text",
         "language_id": "heb", "description": "fixture"},
        {"tradition_id": "king_james", "name": "King James tradition",
         "language_id": "eng", "description": "fixture"},
    ])
    w("core/sources.json", [
        {"text_id": "wlc", "language_id": "heb",
         "tradition_id": "masoretic"},
        {"text_id": "kjv1769", "language_id": "eng",
         "tradition_id": "king_james"},
    ])
    w("core/dataset.json", {
        "dataset_id": "fixture-dataset",
        "dataset_version": "1.0.0",
        "build_timestamp": "2026-12-17T00:00:00.000000+00:00",
        "schema_version": "0.2.0",
        "dataset_license": "FIXTURE",
    })
    w("lemmas/lemmas_heb.json", [
        {"lemma_id": "lemma.heb.b.1", "language_id": "heb",
         "surface": "b/1", "transliteration": "b.1", "gloss": [],
         "gloss_detail": None},
    ])
    w("lemmas/lemmas_eng.json", [
        {"lemma_id": "lemma.eng.be", "language_id": "eng",
         "surface": "be", "transliteration": "be", "gloss": [],
         "gloss_detail": None},
    ])
    w("texts/heb/wlc/words.json", [
        {"word_id": "TSA.1.1.wlc.w1", "verse_id": "TSA.1.1",
         "text_id": "wlc", "position": 1,
         "surface": "\u05d1/\u05b0\u05bc", "normalized": "\u05d1"},
    ])
    # The extension-bearing anchor morpheme (P1 present).
    w("texts/heb/wlc/morphemes.json", [
        {"morpheme_id": "TSA.1.1.wlc.m1", "word_id": "TSA.1.1.wlc.w1",
         "verse_id": "TSA.1.1", "text_id": "wlc", "position": 1,
         "position_in_word": 1, "surface": "\u05d1/\u05b0\u05bc",
         "lemma_id": "lemma.heb.b.1", "type": None, "pos": None,
         "x_obd_provenance": {
             "derivation": "word-level-alignment-anchor",
             "summary": "fixture summary",
             "word": {"text_id": "wlc", "verse_id": "TSA.1.1",
                      "word_position": 1,
                      "surface": "\u05d1/\u05b0\u05bc"},
             "native_segment_count": 2,
             "native_segments": [
                 {"morpheme_index": 1, "surface": "\u05d1"},
                 {"morpheme_index": 2, "surface": "\u05b0\u05bc"}],
             "build_reference": {"ir_family": "wlc-morphemes",
                                 "verse_id": "TSA.1.1",
                                 "word_position": 1},
         }},
    ])
    w("texts/eng/kjv1769/words.json", [
        {"word_id": "TSA.1.1.kjv1769.w1", "verse_id": "TSA.1.1",
         "text_id": "kjv1769", "position": 1, "surface": "In",
         "normalized": "in"},
    ])
    w("texts/eng/kjv1769/morphemes.json", [
        {"morpheme_id": "TSA.1.1.kjv1769.m1",
         "word_id": "TSA.1.1.kjv1769.w1", "verse_id": "TSA.1.1",
         "text_id": "kjv1769", "position": 1, "position_in_word": 1,
         "surface": "In", "lemma_id": "lemma.eng.be", "type": None,
         "pos": None},
    ])
    w("alignments/wlc-kjv1769.json", [
        {"alignment_id": "align.TSA.1.1.wlc-kjv1769.01",
         "alignment_group_id": None, "verse_id": "TSA.1.1",
         "source_text_id": "wlc", "target_text_id": "kjv1769",
         "source_morpheme_id": "TSA.1.1.wlc.m1",
         "target_morpheme_id": "TSA.1.1.kjv1769.m1",
         "confidence": 1.0, "alignment_type": "translation"},
    ])
    return root


class TestToolsValidatorCompatibility(unittest.TestCase):
    """Delegated specification §1.5 item 5: tools/validate.py runs
    with the Extension-Policy field present (Act B tests this
    explicitly on fixtures). The tool is never modified."""

    REPO_ROOT = Path(__file__).resolve().parents[2]

    def test_extension_not_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _minimal_dataset(Path(tmp) / "data")
            doc = validate.check_spec_validation(
                str(self.REPO_ROOT), str(root),
                "fixture baseline: no pre-existing errors expected")
            self.assertEqual(doc["status"], "PASS", doc["evidence"])
            self.assertNotIn("x_obd_provenance",
                             json.dumps(doc["evidence"]))


# -- F4: Q9 fixing-record existence (design §8.1) ----------------------------

class TestQ9RecordCheck(unittest.TestCase):
    MANIFEST = {
        "configuration": {
            "alignment": {
                "tier_confidence_mapping":
                    "state/q9-tier-confidence-fixing-record.md "
                    "(owner-approved fixing record per design §8.1; "
                    "required before S2 execution)",
            },
        },
    }

    def test_present_record_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state"
            p.mkdir()
            (p / "q9-tier-confidence-fixing-record.md").write_text(
                "# fixture\n")
            doc = validate.check_q9_record(self.MANIFEST, tmp)
            self.assertEqual(doc["status"], "PASS", doc["evidence"])

    def test_missing_record_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = validate.check_q9_record(self.MANIFEST, tmp)
            self.assertEqual(doc["status"], "FAIL")
            self.assertTrue(any("not found" in e
                                for e in doc["evidence"]["errors"]))

    def test_missing_reference_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = validate.check_q9_record({}, tmp)
            self.assertEqual(doc["status"], "FAIL")


# -- F5: structural-tier aggregation ------------------------------------------

def _member(check_id, status):
    return validate.result(check_id, "d", status, "s", "e")


class TestStructuralTier(unittest.TestCase):
    def _all(self, **overrides):
        results = [_member(cid, "PASS")
                   for cid in validate.STRUCTURAL_TIER_MEMBERS]
        for rec in results:
            if rec["check_id"] in overrides:
                rec["status"] = overrides[rec["check_id"]]
        return results

    def test_all_pass_yields_pass(self):
        doc = validate.check_structural_tier("/tmp/x", self._all())
        self.assertEqual(doc["status"], "PASS")

    def test_member_fail_yields_fail(self):
        doc = validate.check_structural_tier(
            "/tmp/x", self._all(**{"alignment-contract": "FAIL"}))
        self.assertEqual(doc["status"], "FAIL")

    def test_member_disclosed_yields_disclosed(self):
        doc = validate.check_structural_tier(
            "/tmp/x", self._all(**{"spec-validation": "DISCLOSED"}))
        self.assertEqual(doc["status"], "DISCLOSED")

    def test_fail_beats_disclosed(self):
        doc = validate.check_structural_tier(
            "/tmp/x",
            self._all(**{"spec-validation": "DISCLOSED",
                         "provenance": "FAIL"}))
        self.assertEqual(doc["status"], "FAIL")

    def test_missing_member_is_failure(self):
        results = [r for r in self._all()
                   if r["check_id"] != "p1-provenance"]
        doc = validate.check_structural_tier("/tmp/x", results)
        self.assertEqual(doc["status"], "FAIL")
        self.assertEqual(doc["evidence"]["missing_members"],
                         ["p1-provenance"])


# -- F6: NFC enforcement in the serialization check ---------------------------

class TestSerializationNFC(unittest.TestCase):
    def test_non_nfc_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "core").mkdir()
            # Valid otherwise; language name uses a decomposed string
            # (a + combining acute U+0301): non-NFC.
            (root / "core" / "languages.json").write_text(
                json.dumps([{"language_id": "eng", "name": "e\u0301ng",
                             "iso639_3": "eng",
                             "text_direction": "ltr"}]) + "\n",
                encoding="utf-8")
            doc = validate.check_serialization(root)
            self.assertEqual(doc["status"], "FAIL")
            self.assertTrue(any("non-NFC" in e for e in doc["evidence"]))

    def test_nfc_file_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "core").mkdir()
            (root / "core" / "languages.json").write_text(
                json.dumps([{"language_id": "eng",
                             "name": "\u00e1ng", "iso639_3": "eng",
                             "text_direction": "ltr"}],
                           ensure_ascii=False) + "\n",
                encoding="utf-8")
            doc = validate.check_serialization(root)
            self.assertEqual(doc["status"], "PASS", doc["evidence"])


# -- F7: identifier widening ---------------------------------------------------

class TestIrIdWidening(unittest.TestCase):
    def test_five_digit_ir_id_accepted(self):
        # ids.py {rank:04d} widens beyond four digits; the validator
        # must accept what the approved generator can emit.
        rec = {
            "alignment_id": "align.TSA.1.1.wlc-kjv1769.10000",
            "verse_id": "TSA.1.1", "family": "wlc-kjv1769",
            "tier": "T1", "alignment_group_id": None,
            "source_refs": [{"source_id": "wlc", "position": 1}],
            "target_refs": [{"source_id": "kjv1769", "position": 1}],
            "chunk_anchor": {"source_id": "kjv1769", "position": 1},
            "confidence": 1.0, "alignment_type": "translation",
            "classification": None,
            "evidence": {"strongs_tags": ["G1"], "src_values": [],
                         "joins": [{}]},
        }
        doc = validate.check_alignment_contract([rec])
        self.assertEqual(doc["status"], "PASS", doc["evidence"])

    def test_three_digit_ir_id_rejected(self):
        rec = {
            "alignment_id": "align.TSA.1.1.wlc-kjv1769.001",
            "verse_id": "TSA.1.1", "family": "wlc-kjv1769",
            "tier": "T1", "alignment_group_id": None,
            "source_refs": [{"source_id": "wlc", "position": 1}],
            "target_refs": [{"source_id": "kjv1769", "position": 1}],
            "chunk_anchor": {"source_id": "kjv1769", "position": 1},
            "confidence": 1.0, "alignment_type": "translation",
            "classification": None,
            "evidence": {"strongs_tags": ["G1"], "src_values": [],
                         "joins": [{}]},
        }
        doc = validate.check_alignment_contract([rec])
        self.assertEqual(doc["status"], "FAIL")


class TestRepro(unittest.TestCase):
    def _build(self, root, dataset_id, timestamp, content=b"[]\n"):
        root = Path(root)
        (root / "texts").mkdir(parents=True, exist_ok=True)
        (root / "texts/w.json").write_bytes(content)
        (root / "core").mkdir(exist_ok=True)
        (root / "core/dataset.json").write_text(json.dumps({
            "dataset_id": dataset_id,
            "build_timestamp": timestamp,
            "content_digest": "d" * 64,
        }) + "\n")

    def test_identical_builds_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            self._build(a, "id-1", "t1")
            self._build(b, "id-2", "t2")
            ok, findings = repro.compare_builds(
                a, b, ["t1", "t2"])
            self.assertTrue(ok, findings)
            self.assertEqual(findings, [])

    def test_content_mismatch_detected_and_localized(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            self._build(a, "id-1", "t1", content=b"[]\n")
            self._build(b, "id-2", "t2", content=b"[1]\n")
            ok, findings = repro.compare_builds(a, b, ["t1", "t2"])
            self.assertFalse(ok)
            layers = {f["layer"] for f in findings}
            self.assertIn("content", layers)

    def test_same_resolution_is_test_execution_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            self._build(a, "id-1", "t1")
            self._build(b, "id-2", "t2")
            with self.assertRaises(repro.ReproError):
                repro.compare_builds(a, b, ["same", "same"])

    def test_volatile_fields_must_differ(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            self._build(a, "same-id", "t1")
            self._build(b, "same-id", "t2")
            ok, findings = repro.compare_builds(a, b, ["t1", "t2"])
            self.assertFalse(ok)
            self.assertIn("dataset_id",
                          {f["layer"] for f in findings})

    def test_manifest_pin_diff_localizes_layer(self):
        ma = {"sources": {"x": 1}, "configuration": {"y": 2}}
        mb = {"sources": {"x": 1}, "configuration": {"y": 3}}
        diffs = repro._manifest_pin_diff(ma, mb)
        self.assertEqual(diffs, ["configuration"])


if __name__ == "__main__":
    unittest.main()