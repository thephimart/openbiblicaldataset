"""Act C S4 coverage-reporting tests (``scripts/obd/coverage.py``,
``stages.stage_s4``).

Hermetic: the S4 stage consumes only the persisted S0–S3 artifacts
the fixture build writes (manifest, IR tree, S2 classification
reports); the corpus content is the synthetic fixture store from
``test_stages``. These tests verify the S4 contracts — the
designed-absence registry shape and classes (design §3.4), the
§10.2 item-10 gate, denominator declarations and layer semantics
(design §10.3, §8.2 cost iii), designed-absence/gap separation,
corpus completeness against the pinned baselines, determinism, and
the standalone-from-persisted-artifacts entry.
"""

import json
import unittest
import unittest.mock
from pathlib import Path

from scripts.obd import coverage, stages, validate
from scripts.tests.test_stages import StagesFixture


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class TestRegistry(unittest.TestCase):
    REPORTS = {
        "wlc-kjv1769": [
            {"verse_id": "GEN.1", "position": 2,
             "kind": "no_candidate", "reason": "empty_slot"},
            {"verse_id": "GEN.1", "position": 5,
             "kind": "no_candidate", "reason": "no_tag"},
            {"verse_id": "EXO.2", "position": 1,
             "kind": "no_candidate", "reason": "zero_join",
             "tags": ["G999"]},
        ],
        "sblgnt-kjv1769": [
            {"verse_id": "MAT.1", "position": 3,
             "kind": "no_candidate", "reason": "empty_slot"},
        ],
    }

    def test_entry_shape_and_classes(self):
        doc = coverage.build_registry(self.REPORTS)
        entries = doc["entries"]
        self.assertEqual(len(entries), 4)
        # Sorted by (family, verse, position).
        self.assertEqual(
            [(e["slot"]["family"], e["slot"]["verse_id"],
              e["slot"]["element_position"]) for e in entries],
            [("sblgnt-kjv1769", "MAT.1", 3),
             ("wlc-kjv1769", "EXO.2", 1),
             ("wlc-kjv1769", "GEN.1", 2),
             ("wlc-kjv1769", "GEN.1", 5)])
        by_reason = {e["reason"]: e for e in entries}
        # Class semantics (design §3.4): empty_slot and no_tag are
        # class (a) source facts; zero_join is the class (c) pipeline
        # resolution per decision 1. Class (b) is never inferred.
        self.assertEqual(by_reason["empty_slot"]["plan_absence_class"],
                         "a")
        self.assertEqual(by_reason["no_tag"]["plan_absence_class"], "a")
        self.assertEqual(by_reason["zero_join"]["plan_absence_class"],
                         "c")
        for e in entries:
            # The design field set; ``class`` mirrors
            # ``plan_absence_class`` for the item-10 validator.
            self.assertEqual(e["class"], e["plan_absence_class"])
            self.assertTrue(e["governing_record"])
            self.assertIn("decision-1-english-alignment.md",
                          e["governing_record"])
            self.assertEqual(e["slot"]["book_id"],
                             e["slot"]["verse_id"].split(".")[0])

    def test_no_none_records_and_not_in_ir(self):
        doc = coverage.build_registry(self.REPORTS)
        # D-2 as retained: no "none"-type alignment records; the
        # registry is a report artifact, never IR content.
        self.assertEqual(doc["artifact"], "designed-absence-registry")
        for e in doc["entries"]:
            self.assertNotIn("alignment_type", e)

    def test_unknown_reason_rejected(self):
        with self.assertRaises(ValueError):
            coverage.build_registry(
                {"wlc-kjv1769": [{"verse_id": "GEN.1", "position": 1,
                                  "kind": "no_candidate",
                                  "reason": "something_new"}]})

    def test_gate_passes_and_fails_closed(self):
        manifest = {"absence_statistics": {"kind3": 0}}
        doc = coverage.build_registry(self.REPORTS)
        gate = coverage.check_absence_rules(manifest, doc)
        self.assertEqual(gate["status"], validate.PASS)
        # kind-3 nonzero: hard stop.
        with self.assertRaises(validate.ValidationFailure):
            coverage.check_absence_rules(
                {"absence_statistics": {"kind3": 2}}, doc)
        # Entry missing its class/governing record: hard stop.
        bad = {"entries": [{"slot": {}, "reason": "no_tag"}]}
        with self.assertRaises(validate.ValidationFailure):
            coverage.check_absence_rules(manifest, bad)


class TestS4Run(StagesFixture):
    def test_run_build_produces_s4_artifacts(self):
        self.use_clean_fixtures()
        summary = self.run_build(with_chapters=True)
        s4 = summary["s4"]
        registry_doc = _read(s4["registry"])
        cov_doc = _read(s4["coverage"])
        self.assertEqual(s4["gate_doc"]["status"], validate.PASS)
        # The registry matches the S2 classification reports: every
        # no-candidate entry is registered with class + governing
        # record.
        for family in ("wlc-kjv1769", "sblgnt-kjv1769"):
            reports = _read(self.build / "reports" / "classification"
                            / f"{family}.json")
            registered = [e for e in registry_doc["entries"]
                          if e["slot"]["family"] == family]
            self.assertEqual(len(registered), len(reports))
        # Coverage: accounting balances — no unaccounted KJV
        # elements (gaps) in the fixture build.
        gaps = cov_doc["absence_accounting"][
            "gaps_unaccounted_kjv_elements"]
        self.assertEqual(gaps, {"sblgnt-kjv1769": 0,
                                "wlc-kjv1769": 0})
        # Designed absences are separated from gaps and counted.
        self.assertEqual(
            cov_doc["absence_accounting"]
            ["designed_absence_entries"],
            len(registry_doc["entries"]))
        # Corpus completeness reconciles against the pinned
        # baselines; the OT scope is declared VerseMap-bounded.
        comp = cov_doc["corpus_completeness"]
        for source in ("sblgnt", "kjv1769", "wlc"):
            self.assertTrue(comp["by_source"][source]["matches_baseline"],
                            source)
        self.assertTrue(comp["by_source"]["wlc"]["versemap_bounded"])
        self.assertIn("VerseMap-bounded",
                      comp["ot_verification_scope"])
        self.assertTrue(
            comp["by_source"]["strongs-dictionary-xml"]
            ["matches_baseline"])

    def test_denominators_and_layer_semantics_declared(self):
        self.use_clean_fixtures()
        summary = self.run_build(with_chapters=True)
        cov_doc = _read(summary["s4"]["coverage"])
        for family, cov in cov_doc["families"].items():
            decls = " ".join(cov["denominator_declarations"])
            self.assertIn("denominator", decls)
            self.assertTrue(cov["excluded_categories"])
            # §8.2 cost iii: the morpheme denominator states its
            # layer.
            if family == "wlc-kjv1769":
                self.assertIn("WLC morpheme layer", decls)
            else:
                self.assertIn("1:1", decls)
        # Per-verse and per-book ratios exist for both granularities.
        wlc = cov_doc["families"]["wlc-kjv1769"]
        self.assertIn("TSA", wlc["books"])
        self.assertIn("TSA.1.1", wlc["verses"])
        v = wlc["verses"]["TSA.1.1"]
        self.assertIn("morphemes_total", v["source"])
        self.assertIn("with_strongs_evidence", v["kjv_elements"])

    def test_s4_standalone_matches_in_run(self):
        # S4 as a standalone entry over the persisted artifacts
        # produces byte-identical reports to the in-run invocation.
        self.use_clean_fixtures()
        summary = self.run_build(with_chapters=True)
        again = stages.stage_s4(
            self.repo, self.build / "ir",
            _read(self.build / "build-manifest.json"),
            classification_dir=self.build / "reports" / "classification",
            reports_dir=self.build / "reports2",
            baselines=dict(self.baselines))
        self.assertEqual(
            Path(again["registry"]).read_bytes(),
            Path(summary["s4"]["registry"]).read_bytes())
        self.assertEqual(
            Path(again["coverage"]).read_bytes(),
            Path(summary["s4"]["coverage"]).read_bytes())

    def test_reports_deterministic_across_builds(self):
        self.use_clean_fixtures()
        s1 = self.run_build("data1", with_chapters=True)
        s2 = self.run_build("data2", with_chapters=True)
        for key in ("registry", "coverage"):
            self.assertEqual(
                Path(s1["s4"][key]).read_bytes(),
                Path(s2["s4"][key]).read_bytes(), key)

    def test_standalone_requires_classification_reports(self):
        with self.assertRaises(ValueError):
            coverage.load_classification_reports(
                self.build / "nowhere")

    def test_disclosures_and_future_decisions_present(self):
        self.use_clean_fixtures()
        summary = self.run_build(with_chapters=True)
        cov_doc = _read(summary["s4"]["coverage"])
        joined = json.dumps(cov_doc)
        # Q8 baseline disclosure; Q1-B preserved as a named future
        # decision, never silently assumed.
        self.assertIn("Q8", joined)
        self.assertIn("Q1-B", joined)


class TestCliWiring(unittest.TestCase):
    def test_coverage_command_registered(self):
        from scripts import obd_build
        with unittest.mock.patch.object(obd_build, "cmd_coverage") as m:
            obd_build.main(["coverage", "--build-root", "x"])
        m.assert_called_once()


if __name__ == "__main__":
    unittest.main()