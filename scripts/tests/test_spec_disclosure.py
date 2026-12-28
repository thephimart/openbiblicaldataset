"""Conflict-2 validation-disclosure policy tests (Gate A Option 1,
owner-approved 2026-12-28).

Pins the three-status spec-validation policy over the ACTUAL,
unmodified reference validator (tools/validate.py) and the ACTUAL
schema v0.2.0:

- PASS: the validator passed;
- DISCLOSED: the only failures are the pinned Conflict-2 signature
  (legitimate null lemma references on kjv1769 morphemes), the count
  reconciles exactly with the emitted null population, and the
  validator is at its frozen pin;
- FAIL: anything else — unexpected errors, changed signatures,
  count mismatches, or a validator that is not at its frozen pin.

A disclosed result is never represented as a pass. Conflict 1
(chapter-registry) was resolved 2026-12-25 and has no disclosure
signature: chapter-class errors are ordinary hard FAILs.

The minimal dataset fixture is the same synthetic tree
test_validate_repro._minimal_dataset builds (temp fixture data
only; no corpus content).
"""

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.obd import validate
from scripts.tests.test_validate_repro import _minimal_dataset

REPO = Path(__file__).resolve().parents[2]
KJV_MORPHES = "texts/eng/kjv1769/morphemes.json"


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class TestDisclosurePolicy(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.dataset = _minimal_dataset(self.root / "data")

    def tearDown(self):
        self._tmp.cleanup()

    def _check(self, run_directory=None):
        return validate.check_spec_validation(
            str(REPO), str(self.dataset),
            "fixture baseline: no pre-existing errors expected",
            run_directory=run_directory)

    def _kjv_morphemes(self):
        return json.loads((self.dataset / KJV_MORPHES)
                          .read_text(encoding="utf-8"))

    def _write_kjv_morphemes(self, records):
        (self.dataset / KJV_MORPHES).write_text(
            json.dumps(records, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    # -- frozen inputs are frozen ------------------------------------

    def test_reference_validator_at_frozen_pin(self):
        self.assertEqual(
            _sha(REPO / "tools" / "validate.py"),
            validate.REFERENCE_VALIDATOR_SHA256)

    def test_schema_v0_2_0_at_frozen_pin(self):
        # The same pin the suite has carried since Act B.
        from scripts.tests.test_unresolved import FROZEN_HASHES
        self.assertEqual(_sha(REPO / "spec" / "schema.md"),
                         FROZEN_HASHES["spec/schema.md"])

    # -- PASS ----------------------------------------------------------

    def test_clean_tree_passes(self):
        doc = self._check()
        self.assertEqual(doc["status"], validate.PASS, doc["evidence"])

    # -- DISCLOSED ------------------------------------------------------

    def test_null_lemma_disclosed_with_exact_reconciliation(self):
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = None
        self._write_kjv_morphemes(recs)
        run_dir = self.root / "run"
        doc = self._check(run_directory=run_dir)
        self.assertEqual(doc["status"], validate.DISCLOSED,
                         doc["evidence"])
        disclosed = doc["evidence"]["disclosed"]
        self.assertEqual(disclosed["conflict"],
                         "conflict-2-null-lemma-reference")
        self.assertEqual(disclosed["error_count"], 1)
        self.assertEqual(disclosed["null_lemma_population"], 1)
        self.assertEqual(disclosed["files"], {KJV_MORPHES: 1})
        self.assertIn("never manufactured", disclosed["rationale"]
                      + disclosed["contract_basis"])
        # The human-readable companion exists and never claims pass.
        md = (run_dir / "spec-validation-disclosure.md") \
            .read_text(encoding="utf-8")
        self.assertIn("DISCLOSED", md)
        self.assertIn("not a reference-validator pass", md)
        # Deterministic: same inputs -> identical document.
        doc2 = self._check(run_directory=run_dir)
        self.assertEqual(json.dumps(doc["evidence"], sort_keys=True),
                         json.dumps(doc2["evidence"], sort_keys=True))

    def test_nulls_never_replaced(self):
        # The disclosed record keeps the legitimate null: the emitted
        # file is untouched by the check.
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = None
        self._write_kjv_morphemes(recs)
        before = (self.dataset / KJV_MORPHES).read_bytes()
        self._check()
        self.assertEqual(before,
                         (self.dataset / KJV_MORPHES).read_bytes())

    # -- FAIL: unexpected / changed / mixed ----------------------------

    def test_unrelated_error_with_nulls_is_fail(self):
        # One disclosed-class null PLUS one unrelated error: the
        # disclosure cannot hide the second failure.
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = None
        self._write_kjv_morphemes(recs)
        words = json.loads((self.dataset
                            / "texts/eng/kjv1769/words.json")
                           .read_text(encoding="utf-8"))
        words[0]["position"] = 0  # unrelated: position < 1
        (self.dataset / "texts/eng/kjv1769/words.json").write_text(
            json.dumps(words), encoding="utf-8")
        doc = self._check()
        self.assertEqual(doc["status"], validate.FAIL)
        self.assertGreaterEqual(
            doc["evidence"]["unexpected_error_count"], 1)
        self.assertTrue(any("position" in e
                            for e in doc["evidence"]
                            ["unexpected_errors"]))

    def test_changed_signature_is_fail(self):
        # A dangling NON-null lemma reference prints the id — it must
        # not match the null signature.
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = "lemma.eng.dangling"
        self._write_kjv_morphemes(recs)
        doc = self._check()
        self.assertEqual(doc["status"], validate.FAIL)
        self.assertEqual(doc["evidence"]["signature_matches"], 0)
        self.assertEqual(doc["evidence"]["unexpected_error_count"], 1)

    def test_under_reporting_is_fail(self):
        # Two legitimate nulls emitted but the validator output is
        # truncated to one matching line: count mismatch -> FAIL.
        # Simulated by discarding a matching ERROR line through a
        # wrapper: instead, emit two nulls and remove one from the
        # tree the validator sees is not possible; so pin the
        # reconciliation logic directly via a doctored morphemes file
        # (one null) while the validator reports one — equal, PASS-
        # path — and the mismatch case via two nulls where one is on
        # a NON-kjv file (never matches the signature).
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = None
        self._write_kjv_morphemes(recs)
        wlc = json.loads((self.dataset
                          / "texts/heb/wlc/morphemes.json")
                         .read_text(encoding="utf-8"))
        wlc[0]["lemma_id"] = None  # wlc null: no signature, no PASS
        (self.dataset / "texts/heb/wlc/morphemes.json").write_text(
            json.dumps(wlc), encoding="utf-8")
        doc = self._check()
        self.assertEqual(doc["status"], validate.FAIL)
        self.assertEqual(doc["evidence"]["signature_matches"], 1)
        self.assertEqual(doc["evidence"]["null_lemma_population"], 1)
        self.assertEqual(doc["evidence"]["unexpected_error_count"], 1)

    def test_conflict_1_class_error_is_never_disclosed(self):
        # A chapter-registry error (Conflict 1's class) stays a hard
        # FAIL even alongside legitimate nulls: Conflict 1 was
        # resolved 2026-12-25 and carries no disclosure signature.
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = None
        self._write_kjv_morphemes(recs)
        verses = json.loads((self.dataset / "core/verses.json")
                            .read_text(encoding="utf-8"))
        verses.append({"verse_id": "TSA.2.9", "book_id": "TSA",
                       "chapter": 99, "verse": 9})
        (self.dataset / "core/verses.json").write_text(
            json.dumps(verses), encoding="utf-8")
        chapters = json.loads((self.dataset / "core/chapters.json")
                              .read_text(encoding="utf-8")) \
            if (self.dataset / "core/chapters.json").exists() else []
        chapters.append({"chapter_id": "TSA.99", "book_id": "TSA",
                         "chapter": 99})
        core = self.dataset / "core"
        core.mkdir(parents=True, exist_ok=True)
        (core / "chapters.json").write_text(json.dumps(chapters),
                                            encoding="utf-8")
        doc = self._check()
        # Whatever the validator's exact chapter diagnostics, the
        # result must not be DISCLOSED: the injected chapter fault is
        # outside the pinned signature.
        self.assertNotEqual(doc["status"], validate.DISCLOSED)

    def test_tampered_validator_disables_disclosure(self):
        recs = self._kjv_morphemes()
        recs[0]["lemma_id"] = None
        self._write_kjv_morphemes(recs)
        fake_repo = self.root / "repo"
        (fake_repo / "tools").mkdir(parents=True)
        shutil.copy(REPO / "tools" / "validate.py",
                    fake_repo / "tools" / "validate.py")
        # A byte-level tamper (semantics-preserving comment).
        p = fake_repo / "tools" / "validate.py"
        p.write_text("# tampered\n" + p.read_text(encoding="utf-8"),
                     encoding="utf-8")
        doc = validate.check_spec_validation(
            str(fake_repo), str(self.dataset), "fixture")
        self.assertEqual(doc["status"], validate.FAIL)
        self.assertIn("frozen pin", doc["evidence"]["fail_reason"])


if __name__ == "__main__":
    unittest.main()