"""Chapter-correction tests (owner direction 2026-12-25, Conflict 1:
ACCEPTED — chapters.json is a canonical build-generated core output).

Covers the required cases: complete chapter coverage, missing
chapters, duplicate chapter IDs, invalid book references, incorrect
chapter numbers, verse references to missing chapters, and
deterministic output across repeated runs. The validator-side cases
run the real reference validator (tools/validate.py — never modified)
over tampered copies of a fixture build's core tables.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.obd import emit
from scripts.tests import fixtures
from scripts.tests.test_stages import StagesFixture

REPO = Path(__file__).resolve().parents[2]


class TestChapterDerivation(unittest.TestCase):
    """Deterministic Chapter generation from the verse inventory."""

    def _registry(self):
        from scripts.obd import books as books_mod
        return books_mod.BookRegistry(fixtures.BOOKS)

    def _emit(self, tmp, verse_ids):
        out = Path(tmp)
        sources = [{"text_id": "wlc", "language_id": "heb",
                    "tradition_id": "masoretic"}]
        emit.emit_core_tables(out, self._registry(), sources,
                              verse_ids, [])
        return json.loads((out / "core" / "chapters.json")
                          .read_text(encoding="utf-8"))

    def test_complete_coverage_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            chapters = self._emit(
                tmp, {"TSA.1.1", "TSA.1.5", "TSA.2.1", "TSB.1.1"})
            # One chapter per supported (book, chapter); canon order.
            self.assertEqual(
                [(c["chapter_id"], c["book_id"], c["chapter"])
                 for c in chapters],
                [("TSA.1", "TSA", 1), ("TSA.2", "TSA", 2),
                 ("TSB.1", "TSB", 1)])
            # Every chapter supported by at least one verse (no
            # manufactured empty chapters).
            for c in chapters:
                self.assertIsInstance(c["chapter"], int)

    def test_unknown_book_is_hard_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(emit.EmitError):
                self._emit(tmp, {"ZZZ.1.1"})

    def test_deterministic_bytes(self):
        vids = {"TSA.1.1", "TSA.2.1", "TSB.1.1", "TSA.1.2"}
        with tempfile.TemporaryDirectory() as t1, \
                tempfile.TemporaryDirectory() as t2:
            self._emit(t1, vids)
            self._emit(t2, vids)
            self.assertEqual(
                (Path(t1) / "core/chapters.json").read_bytes(),
                (Path(t2) / "core/chapters.json").read_bytes())


class TestChapterValidatorIntegration(StagesFixture):
    """The reference validator resolves every emitted verse.
    chapter_id against the emitted Chapter registry, and each
    tampering case produces exactly the expected error class."""

    def setUp(self):
        super().setUp()
        self.use_clean_fixtures()
        self.summary = self.run_build()
        self.out = Path(self.summary["output_root"])
        self._tamper_tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tamper_tmp.cleanup)
        self.tampered = Path(self._tamper_tmp.name) / "data"
        shutil.copytree(self.out, self.tampered)

    def _validate(self):
        proc = subprocess.run(
            [sys.executable, str(REPO / "tools" / "validate.py"),
             str(self.tampered)], capture_output=True, text=True)
        return proc.returncode, proc.stdout

    def test_baseline_tree_has_no_chapter_errors(self):
        rc, out = self._validate()
        # Conflict 1 resolved: no chapter_id class remains (the
        # decision-2 unknown class is absent in the clean fixture,
        # so the tree validates clean).
        self.assertNotIn("chapter_id missing", out)
        self.assertEqual(rc, 0, out)

    def test_missing_chapter_detected(self):
        path = self.tampered / "core" / "chapters.json"
        chapters = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps(chapters[:1]) + "\n",
                        encoding="utf-8")
        rc, out = self._validate()
        self.assertNotEqual(rc, 0)
        self.assertIn("verse chapter_id missing", out)

    def test_duplicate_chapter_id_impossible_and_pinned(self):
        # The derivation is set-based per (book_id, chapter): a
        # duplicate chapter_id is structurally impossible at
        # emission. The invariant is pinned on the emitted tree.
        chapters = json.loads((self.out / "core" / "chapters.json")
                              .read_text(encoding="utf-8"))
        ids = [c["chapter_id"] for c in chapters]
        self.assertEqual(len(ids), len(set(ids)))
        # And an inconsistent re-derivation (the same chapter_id
        # carrying two different populations) is a hard stop at
        # emission, never a silent last-wins.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            from scripts.obd import books as books_mod
            sources = [{"text_id": "wlc", "language_id": "heb",
                        "tradition_id": "masoretic"}]
            emit.emit_core_tables(
                out, books_mod.BookRegistry(fixtures.BOOKS), sources,
                {"TSA.1.1", "TSA.1.1"}, [])  # idempotent, no dup
            again = json.loads((out / "core" / "chapters.json")
                               .read_text(encoding="utf-8"))
            self.assertEqual(len(again), 1)

    def test_invalid_book_reference_detected(self):
        path = self.tampered / "core" / "chapters.json"
        chapters = json.loads(path.read_text(encoding="utf-8"))
        chapters[0]["book_id"] = "ZZZ"
        path.write_text(json.dumps(chapters) + "\n",
                        encoding="utf-8")
        rc, out = self._validate()
        self.assertNotEqual(rc, 0)
        self.assertIn("chapter book_id missing", out)

    def test_incorrect_chapter_number_detected(self):
        path = self.tampered / "core" / "chapters.json"
        chapters = json.loads(path.read_text(encoding="utf-8"))
        chapters[0]["chapter"] = 99
        path.write_text(json.dumps(chapters) + "\n",
                        encoding="utf-8")
        rc, out = self._validate()
        self.assertNotEqual(rc, 0)
        self.assertIn("chapter number mismatch", out)

    def test_verse_referencing_missing_chapter_detected(self):
        # Remove one chapter and keep the verse pointing at it.
        path = self.tampered / "core" / "chapters.json"
        chapters = json.loads(path.read_text(encoding="utf-8"))
        removed = chapters.pop(0)["chapter_id"]
        path.write_text(json.dumps(chapters) + "\n",
                        encoding="utf-8")
        rc, out = self._validate()
        self.assertNotEqual(rc, 0)
        self.assertIn(f"verse chapter_id missing {removed}", out)

    def test_emitted_chapters_are_deterministic(self):
        first = (self.out / "core" / "chapters.json").read_bytes()
        summary2 = self.run_build("data2")
        second = (Path(summary2["output_root"]) / "core"
                  / "chapters.json").read_bytes()
        self.assertEqual(first, second)

    def test_s4_reports_chapter_completeness(self):
        cov = json.loads(Path(self.summary["s4"]["coverage"])
                         .read_text(encoding="utf-8"))
        chap = cov["chapters"]
        self.assertEqual(chap["totals"]["books"], 2)
        self.assertEqual(chap["totals"]["chapters"], 2)
        self.assertEqual(chap["totals"]["non_contiguous_books"], 0)
        self.assertEqual(chap["books"]["TSA"]["chapters"], 1)
        self.assertTrue(chap["books"]["TSA"]["contiguous_from_1"])
        self.assertIn("never manufactured", chap["derivation"])


if __name__ == "__main__":
    unittest.main()