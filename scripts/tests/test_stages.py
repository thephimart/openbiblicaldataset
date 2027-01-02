"""Act C stage-orchestration tests (``scripts/obd/stages.py``).

Hermetic: a synthetic mini asset store and fake repo root built from
the Act B fixtures in a temp directory; the KJV acquisition is
injected (no diatheke, no network, no corpus content). These tests
verify the ORCHESTRATION contracts — verification-before-parsing,
hard stops naming the unit, IR persistence, manifest population,
the frozen-transliterator wiring at S3, the structural-tier gate,
determinism, and cache reuse — not the stage libraries themselves
(each has its own suite).

Expected corpus figures for the fixture store are computed in
setUp from the fixtures via the ingesters (the reconciliation
mechanism is what is under test here; ingester correctness is
pinned by the ingestion suite).
"""

import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from scripts import obd_build
from scripts.obd import emit, harness, ingest_kjv, ingest_lexicon, \
    ingest_morphgnt, ingest_oshb, stages, translit, validate
from scripts.tests import fixtures

REPO = Path(__file__).resolve().parents[2]


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Fixture KJV raw texts: the same element shapes as the Act B KJV
# fixture, under the fixture registry's book names (the ingester
# terminates at the first foreign-book header; headers must carry
# the registry ``name``).
KJV_TSA = """\
(Test Alpha)
Test Alpha 1:1: <w savlm="strong:G1 lemma.TR:1" src="1">In</w> <w savlm="strong:G2 lemma.TR:2 3n" src="2 3n">the beginning</w> <w savlm="strong:G3"/> <w type="x-split-0001" savlm="strong:G4">God</w> <w>said</w>
Test Alpha 1:2: <w savlm="strong:G5 lemma.TR:5">don\u2019t</w>
This Is Not Test Alpha 2:1: <w savlm="strong:G9">foreign</w>
"""

KJV_TSB = """\
(Test Beta)
Test Beta 1:1: <w savlm="strong:G1">In</w> <w savlm="strong:G2">the beginning</w>
"""

# Clean variant: every surface derives a base form under the
# decision-2 contract (no internal apostrophe; no guarded-suffix
# remainder outside the attestation set). Used only by the
# tier-passage tests — production v1 output DOES carry unknown-class
# morphemes (lemma_id null), which the reference validator rejects;
# that conflict is pinned under the disclosure policy by
# TestRunBuild.test_conflict_2_disclosed_not_passed.
KJV_TSA_CLEAN = (KJV_TSA.replace("don\u2019t", "holy")
                 .replace("the beginning", "the word"))
KJV_TSB_CLEAN = KJV_TSB.replace("the beginning", "the word")


class StagesFixture(unittest.TestCase):
    """Builds the fake repo + mini asset store; exposes helpers."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.repo = tmp / "repo"
        self.store = tmp / "store"
        self.build = tmp / "build"
        (self.repo / "data" / "core").mkdir(parents=True)
        (self.repo / "scripts" / "obd" / "assets").mkdir(parents=True)
        (self.repo / "tools").mkdir(parents=True)
        (self.repo / "VERSION").write_text("9.9.9-test\n",
                                           encoding="utf-8")
        (self.repo / "scripts" / "obd_build.py").write_text("# stub\n",
                                                            encoding="utf-8")
        (self.repo / "scripts" / "obd" / "align.py").write_text(
            "# stub\n", encoding="utf-8")
        # The decision-2 contract assets, the reference validator,
        # and the approved additive-stack assets are real production
        # artifacts the stages consume.
        shutil.copy(REPO / "scripts/obd/assets/proposed-table.json",
                    self.repo / "scripts/obd/assets/proposed-table.json")
        shutil.copy(REPO / "scripts/obd/assets/proposed-rules.json",
                    self.repo / "scripts/obd/assets/proposed-rules.json")
        shutil.copy(REPO / "scripts/obd/assets/external-lexicon-en-v1.json",
                    self.repo / "scripts/obd/assets/external-lexicon-en-v1.json")
        shutil.copy(REPO / "scripts/obd/assets/unresolved-adjudications.json",
                    self.repo / "scripts/obd/assets/unresolved-adjudications.json")
        shutil.copy(REPO / "tools" / "validate.py",
                    self.repo / "tools" / "validate.py")
        (self.repo / "data" / "core" / "books.json").write_text(
            json.dumps(fixtures.BOOKS, ensure_ascii=False) + "\n",
            encoding="utf-8")
        # Maintained sources.json (production dataset roots carry the
        # maintained core files; the build reads, never writes, them).
        # Trailing newline: the serialization tier requires it (the
        # production maintained files carry it).
        (self.repo / "data" / "core" / "sources.json").write_text(
            json.dumps([
                {"text_id": "wlc", "name": "Fixture Alpha",
                 "abbreviation": "TSA", "language_id": "heb",
                 "tradition_id": "masoretic"},
                {"text_id": "sblgnt", "name": "Fixture Beta",
                 "abbreviation": "TSB", "language_id": "grc",
                 "tradition_id": "sblgnt"},
                {"text_id": "kjv1769", "name": "Fixture KJV",
                 "abbreviation": "KJV", "language_id": "eng",
                 "tradition_id": "king_james"},
            ], ensure_ascii=False) + "\n", encoding="utf-8")

        # -- mini asset store ------------------------------------------
        mg = self.store / "morphgnt"
        mg.mkdir(parents=True)
        (mg / "Tsb-morphgnt.txt").write_text(fixtures.MORPHGNT_TSB,
                                             encoding="utf-8")
        (mg / "SHA256SUMS").write_text(
            f"{_sha(mg / 'Tsb-morphgnt.txt')}  Tsb-morphgnt.txt\n",
            encoding="utf-8")
        oshb = self.store / "oshb"
        oshb.mkdir(parents=True)
        with zipfile.ZipFile(oshb / "OSHB-v.2.2.zip", "w") as zf:
            zf.writestr("OSHB-v.2.2/Tsa.xml", fixtures.OSHB_TSA_VALID)
            zf.writestr("OSHB-v.2.2/VerseMap.xml", "<verseMap/>")
            zf.writestr("__MACOSX/._junk", "junk")
        (self.store / "kjv1769").mkdir(parents=True)
        (self.store / "kjv1769" / "KJV.zip").write_bytes(b"module-stub")
        lex = self.store / "strongs-dictionary-xml"
        lex.mkdir(parents=True)
        (lex / "strongsgreek.xml").write_text(fixtures.LEXICON_XML,
                                              encoding="utf-8")

        self.pins = {
            "morphgnt/SHA256SUMS": _sha(mg / "SHA256SUMS"),
            "oshb/OSHB-v.2.2.zip": _sha(oshb / "OSHB-v.2.2.zip"),
            "kjv1769/KJV.zip": _sha(self.store / "kjv1769" / "KJV.zip"),
            "strongs-dictionary-xml/strongsgreek.xml":
                _sha(lex / "strongsgreek.xml"),
        }
        self.registry_sha = _sha(self.repo / "data" / "core" / "books.json")

        # -- fixture baselines (computed from the fixtures, see above) --
        self.registry = fixtures.registry()
        _w, _m, wstats = ingest_oshb.parse_book(fixtures.OSHB_TSA_VALID,
                                                self.registry, "TSA")
        _r, mstats = ingest_morphgnt.parse_file(fixtures.MORPHGNT_TSB,
                                                self.registry)
        _lx, lstats = ingest_lexicon.parse(fixtures.LEXICON_XML)
        kstats = [ingest_kjv.book_statistics(
            ingest_kjv.parse_raw_book(KJV_TSA, "Test Alpha", "TSA")),
            ingest_kjv.book_statistics(
            ingest_kjv.parse_raw_book(KJV_TSB, "Test Beta", "TSB"))]
        kjv = {key: sum(s[key] for s in kstats) for key in
               ("verses", "words", "empty_words", "split_words",
                "u2019_surfaces")}
        self.baselines = {
            "morphgnt": {"books": 1, "verses": mstats["verses"],
                         "words": mstats["words"]},
            "wlc": {"books": 1, "verses": wstats["verses"],
                    "words": wstats["words"],
                    "morphemes": wstats["morphemes"],
                    "note_elements_excluded":
                        wstats["note_elements_excluded"],
                    "note_words_excluded": wstats["note_words_excluded"],
                    "w_with_children": wstats["w_with_children"]},
            "kjv1769": {"books": 2, **kjv},
            "lexical": {"entries": lstats["entries"]},
        }
        self.q9 = tmp / "q9-tier-confidence-fixing-record.md"
        self.q9.write_text("# fixture fixing record\n", encoding="utf-8")

        self.kjv_tsa = KJV_TSA
        self.kjv_tsb = KJV_TSB
        self.fetch_calls = []

        def fake_fetch(module_identity, book_id, sword_path):
            self.fetch_calls.append(book_id)
            if book_id == "TSA":
                return self.kjv_tsa
            if book_id == "TSB":
                return self.kjv_tsb
            raise stages.StageError(f"no fixture for {book_id}")

        self.fetch = fake_fetch
        self.tool_probe = lambda sword_path: ("4.8-test", "1.9.0-test")

    def recompute_kjv_baseline(self):
        """Refresh the kjv1769 reconciliation baseline after swapping
        the KJV fixture text (the baseline mechanism, not the figures,
        is under test)."""
        stats = ingest_kjv.book_statistics(
            ingest_kjv.parse_raw_book(self.kjv_tsa, "Test Alpha",
                                      "TSA"))
        kjv = {key: stats[key] for key in
               ("verses", "words", "empty_words", "split_words",
                "u2019_surfaces")}
        tsb = ingest_kjv.book_statistics(
            ingest_kjv.parse_raw_book(self.kjv_tsb, "Test Beta",
                                      "TSB"))
        self.baselines["kjv1769"] = {
            "books": 2,
            **{k: kjv[k] + tsb[k] for k in kjv}}

    def use_clean_fixtures(self):
        """Tier-passage setup: every KJV surface derives a base form
        under the decision-2 contract (no internal apostrophe; no
        guarded-suffix remainder outside the attestation set), so the
        decision-2 unknown class — the sole remaining reference-
        validator conflict — is absent and the full structural tier
        passes. Production carries the conflict under the disclosure
        policy; see
        TestRunBuild.test_conflict_2_disclosed_not_passed."""
        self.kjv_tsa = KJV_TSA_CLEAN
        self.kjv_tsb = KJV_TSB_CLEAN
        self.recompute_kjv_baseline()

    def run_build(self, out_name="data", **kwargs):
        out = self.build / out_name
        # Production layout: the dataset root carries the maintained
        # core files (books.json, sources.json); the build regenerates
        # the build-generated core tables around them (chapters.json
        # is build-generated since the 2026-12-25 chapter correction).
        # Seeding is a byte-identical copy of the maintained files —
        # run_build's entry gate checksum-gates the registry copy.
        (out / "core").mkdir(parents=True, exist_ok=True)
        for name in ("books.json", "sources.json"):
            shutil.copy2(self.repo / "data" / "core" / name,
                         out / "core" / name)
        kwargs.setdefault("ir_root", self.build / "ir")
        kwargs.setdefault("manifest_path",
                          self.build / "build-manifest.json")
        kwargs.setdefault("fetch", self.fetch)
        kwargs.setdefault("tool_probe", self.tool_probe)
        kwargs.setdefault("pins", dict(self.pins))
        kwargs.setdefault("baselines", dict(self.baselines))
        kwargs.setdefault("registry_sha256", self.registry_sha)
        kwargs.setdefault("require_clean", False)
        kwargs.setdefault("q9_record_path", str(self.q9))
        with mock.patch.object(stages, "_git",
                               side_effect=self._fake_git):
            return stages.run_build(self.repo, self.store, out, **kwargs)

    @staticmethod
    def _fake_git(repo, *args):
        if args[0] == "rev-parse":
            return "a" * 40
        if args[0] == "branch":
            return "test-branch"
        if args[0] == "log":
            return "b" * 40
        return ""


class TestOshbBridge(unittest.TestCase):
    def test_table_shape_and_registry_conformance(self):
        table = stages.OSHB_OSIS_TOKEN_TO_BOOK_ID
        self.assertEqual(len(table), 39)
        self.assertEqual(len(set(table.values())), 39)  # injective
        books = json.loads((REPO / "data" / "core" / "books.json")
                           .read_text(encoding="utf-8"))
        ot_ids = {b["book_id"] for b in books
                  if b["testament"] == "OT"}
        self.assertTrue(set(table.values()) <= ot_ids,
                        "table maps to non-OT or unknown codes")
        # Spot checks of the measured token spellings in the asset.
        self.assertEqual(table["Exod"], "EXO")
        self.assertEqual(table["Ezek"], "EZK")
        self.assertEqual(table["Ps"], "PSA")
        self.assertEqual(table["1Sam"], "1SA")
        self.assertEqual(table["Song"], "SNG")


class TestStageS0(StagesFixture):
    def test_skeleton_valid_and_context(self):
        manifest, context = stages.stage_s0(
            self.repo, self.store, pins=dict(self.pins),
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)
        self.assertEqual(manifest_mod_missing(manifest), [])
        self.assertEqual(context["diatheke_version"], "4.8-test")
        self.assertEqual(context["morphgnt_files"], ["Tsb-morphgnt.txt"])
        self.assertIn("scripts/obd_build.py", context["script_paths"])

    def test_checksum_mismatch_aborts_before_parsing(self):
        bad = dict(self.pins)
        bad["oshb/OSHB-v.2.2.zip"] = "0" * 64
        with self.assertRaises(harness.VerificationError):
            stages.stage_s0(self.repo, self.store, pins=bad,
                            registry_sha256=self.registry_sha,
                            tool_probe=self.tool_probe,
                            require_clean=False)

    def test_tool_probe_failure_aborts(self):
        def failing_probe(sword_path):
            raise stages.StageError("diatheke not available")
        with self.assertRaises(stages.StageError):
            stages.stage_s0(self.repo, self.store, pins=dict(self.pins),
                            registry_sha256=self.registry_sha,
                            tool_probe=failing_probe,
                            require_clean=False)

    def test_default_pins_include_repo_lexicon(self):
        # Final-audit F-3: the M3 external lexicon is a pinned build
        # input under the ``repo:`` namespace, alongside the
        # asset-store corpus pins.
        pins = stages._default_pins()
        repo_pin_key = f"repo:{stages.EXTERNAL_LEXICON.as_posix()}"
        self.assertEqual(set(pins),
                         set(stages._asset_pins()) | {repo_pin_key})
        self.assertEqual(pins[repo_pin_key],
                         stages.EXTERNAL_LEXICON_SHA256)

    def test_repo_pin_verified_against_repo_root(self):
        # The ``repo:`` pin resolves against the project repo (the
        # fixture repo carries the real lexicon asset); a tampered
        # repo-local input aborts S0 fail-closed.
        repo_pin_key = f"repo:{stages.EXTERNAL_LEXICON.as_posix()}"
        pins = {**self.pins, repo_pin_key: stages.EXTERNAL_LEXICON_SHA256}
        manifest, _ctx = stages.stage_s0(
            self.repo, self.store, pins=pins,
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)
        self.assertIn(repo_pin_key, manifest["_verification_pins"])
        lex = self.repo / stages.EXTERNAL_LEXICON
        backup = lex.read_bytes()
        lex.write_bytes(backup + b" ")
        try:
            with self.assertRaises(harness.VerificationError):
                stages.stage_s0(
                    self.repo, self.store, pins=pins,
                    registry_sha256=self.registry_sha,
                    tool_probe=self.tool_probe, require_clean=False)
        finally:
            lex.write_bytes(backup)


def manifest_mod_missing(manifest):
    from scripts.obd import manifest as manifest_mod
    return manifest_mod.validate_skeleton(manifest)


class TestStageS1(StagesFixture):
    def _s0(self):
        manifest, context = stages.stage_s0(
            self.repo, self.store, pins=dict(self.pins),
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)
        return manifest, context

    def test_full_ingestion_persists_ir_and_populates_manifest(self):
        manifest, _ctx = self._s0()
        ir_root = self.build / "ir"
        ir = stages.stage_s1(self.repo, self.store, self.registry,
                             ir_root, self.build, manifest,
                             baselines=dict(self.baselines),
                             fetch=self.fetch)
        # IR files follow the family path patterns.
        self.assertTrue((ir_root / "kjv1769" / "TSA.json").is_file())
        self.assertTrue((ir_root / "kjv1769" / "TSB.json").is_file())
        self.assertTrue((ir_root / "wlc" / "TSA.words.json").is_file())
        self.assertTrue(
            (ir_root / "wlc" / "TSA.morphemes.json").is_file())
        self.assertTrue((ir_root / "sblgnt" / "TSB.json").is_file())
        self.assertTrue(
            (ir_root / "lexical" / "strongs-greek.json").is_file())
        # Manifest counts populated (no RUNTIME left in the counts).
        rc = manifest["record_counts"]
        self.assertEqual(rc["kjv1769"]["books"], 2)
        self.assertEqual(rc["wlc"]["books"], 1)
        self.assertEqual(rc["morphgnt"]["books"], 1)
        self.assertEqual(rc["lexical"]["entries"],
                         self.baselines["lexical"]["entries"])
        self.assertEqual(manifest["absence_statistics"]["kind3"], 0)
        # Corpus attestation surfaces include the fixture vocabulary.
        self.assertIn("beginning", ir["kjv1769"]["corpus_surfaces"])
        # Cache: verified entries, D-17 container.
        cache = ir["kjv1769"]["cache"]
        self.assertEqual(cache.entry_count(), 2)
        self.assertTrue(all(e["status"] == "verified"
                            for e in cache.entries))

    def test_reconciliation_mismatch_names_source(self):
        manifest, _ctx = self._s0()
        bad = dict(self.baselines)
        bad["wlc"] = dict(bad["wlc"], words=bad["wlc"]["words"] + 1)
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=bad, fetch=self.fetch)
        self.assertIn("wlc", str(cm.exception))

    def test_cache_reuse_skips_acquisition(self):
        manifest, _ctx = self._s0()
        stages.stage_s1(self.repo, self.store, self.registry,
                        self.build / "ir", self.build, manifest,
                        baselines=dict(self.baselines), fetch=self.fetch)
        first = len(self.fetch_calls)
        manifest2, _ctx2 = self._s0()
        ir2 = stages.stage_s1(self.repo, self.store, self.registry,
                              self.build / "ir2", self.build, manifest2,
                              baselines=dict(self.baselines),
                              fetch=self.fetch)
        self.assertEqual(len(self.fetch_calls), first,
                         "second run must reuse the cache")
        self.assertEqual(len(ir2["kjv1769"]["books"]), 2)

    def test_unmapped_osis_token_is_hard_stop(self):
        # A book file whose osisID token is neither in the bridge
        # table nor in the registry: hard stop, never a silent skip.
        # (The manifest comes from a clean S0; S1 does not re-verify
        # asset pins — verification-before-parsing is S0's gate.)
        manifest, _ctx = self._s0()
        with zipfile.ZipFile(self.store / "oshb" / "OSHB-v.2.2.zip",
                             "a") as zf:
            zf.writestr("OSHB-v.2.2/Unknown.xml",
                        '<?xml version="1.0"?>\n<osis '
                        'xmlns:osis="http://www.bibletechnologies.net/'
                        '2003/OSIS/namespace"><osis:chapter '
                        'osisID="Zzz.1"><osis:verse osisID="Zzz.1.1">'
                        "</osis:verse></osis:chapter></osis>")
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s1(self.repo, self.store, self.registry,
                            self.build / "ir", self.build, manifest,
                            baselines=dict(self.baselines),
                            fetch=self.fetch)
        self.assertIn("Zzz", str(cm.exception))


class TestStageS2(StagesFixture):
    def _ir(self):
        manifest, _ctx = stages.stage_s0(
            self.repo, self.store, pins=dict(self.pins),
            registry_sha256=self.registry_sha,
            tool_probe=self.tool_probe, require_clean=False)
        ir = stages.stage_s1(self.repo, self.store, self.registry,
                             self.build / "ir", self.build, manifest,
                             baselines=dict(self.baselines),
                             fetch=self.fetch)
        return manifest, ir

    def test_missing_q9_record_aborts(self):
        manifest, ir = self._ir()
        with self.assertRaises(stages.StageError) as cm:
            stages.stage_s2(ir, self.registry, self.build / "ir",
                            manifest,
                            q9_record_path=str(self.build / "nope.md"))
        self.assertIn("Q9", str(cm.exception))

    def test_both_families_build_and_persist(self):
        manifest, ir = self._ir()
        bundles = stages.stage_s2(ir, self.registry, self.build / "ir",
                                  manifest,
                                  q9_record_path=str(self.q9))
        self.assertEqual(set(bundles),
                         {"wlc-kjv1769", "sblgnt-kjv1769"})
        for family, bundle in bundles.items():
            self.assertGreater(bundle["stats"]["records"], 0)
            self.assertTrue(
                (self.build / "ir" / "alignments" / family /
                 "TSA.json" if family == "wlc-kjv1769" else
                 self.build / "ir" / "alignments" / family /
                 "TSB.json").is_file())
            counts = manifest["record_counts"]["alignments"][family]
            self.assertEqual(counts["records"], bundle["stats"]["records"])
            self.assertEqual(counts["t1"] + counts["t2"] + counts["t3"],
                             counts["records"])


class TestRunBuild(StagesFixture):
    def test_full_run_produces_dataset_and_manifest(self):
        self.use_clean_fixtures()
        summary = self.run_build()
        out = Path(summary["output_root"])
        # Dataset tree.
        self.assertTrue((out / "core" / "dataset.json").is_file())
        self.assertTrue((out / "lemmas" / "lemmas_grc.json").is_file())
        self.assertTrue((out / "alignments"
                         / "wlc-kjv1769.json").is_file())
        # The frozen transliterator is wired: fixture Greek lemmas
        # carry the frozen components.
        lemmas = json.loads((out / "lemmas" / "lemmas_grc.json")
                            .read_text(encoding="utf-8"))
        by_id = {l["lemma_id"]: l for l in lemmas}
        self.assertIn("lemma.grc.eimi", by_id)
        self.assertEqual(by_id["lemma.grc.eimi"]["transliteration"],
                         "eimi")
        self.assertEqual(by_id["lemma.grc.lyo"]["transliteration"],
                         "lyo")
        # Manifest: written, structurally complete, runtime fields
        # filled.
        manifest = json.loads(Path(summary["manifest"]).read_text(
            encoding="utf-8"))
        self.assertEqual(manifest_mod_missing(manifest), [])
        self.assertEqual(manifest["generated_by"]["project_repo_commit"],
                         "a" * 40)
        self.assertEqual(manifest["generated_by"]["version_file"],
                         "9.9.9-test")
        self.assertNotIn("<RUNTIME",
                         json.dumps(manifest["record_counts"]))
        # Structural tier ran and passed (docs include the tier).
        tiers = [d for d in summary["validation_docs"]
                 if d["check_id"] == "structural-tier"]
        self.assertEqual(len(tiers), 1)
        self.assertEqual(tiers[0]["status"], validate.PASS,
                         tiers[0]["evidence"])

    def test_dataset_license_declared_in_band(self):
        """F-1 (license-model decision 2026-08-07): the emitted
        dataset self-declares its license in BOTH required locations —
        the dataset descriptor (core/dataset.json) and the builder
        descriptor (build-manifest.json). dataset.json is excluded from
        content_digest, so the in-band declaration is content-neutral:
        it adds no linguistic content and does not move the digest."""
        from scripts.obd import manifest as manifest_mod
        self.use_clean_fixtures()
        summary = self.run_build()
        out = Path(summary["output_root"])
        ds = json.loads((out / "core" / "dataset.json")
                        .read_text(encoding="utf-8"))
        self.assertEqual(ds["dataset_license"], "CC BY-SA 4.0")
        self.assertEqual(ds["dataset_license"],
                         manifest_mod.DATASET_LICENSE)
        manifest = json.loads(Path(summary["manifest"]).read_text(
            encoding="utf-8"))
        self.assertEqual(manifest["dataset_license"], "CC BY-SA 4.0")
        self.assertEqual(manifest["dataset_license"],
                         manifest_mod.DATASET_LICENSE)
        # Content-neutral: the digest is computed over the tree
        # EXCLUDING dataset.json, so the license field cannot move it.
        self.assertEqual(ds["content_digest"], emit.content_digest(out))

    def test_unseeded_dataset_root_aborts_at_entry(self):
        """Seeded-root contract (enforced at entry, 2027-01-01): an
        unseeded dataset root aborts before any acquisition work —
        never after the full pipeline, at the final spec tier."""
        out = self.build / "unseeded"
        out.mkdir(parents=True)
        with self.assertRaises(stages.StageError) as cm:
            stages.run_build(self.repo, self.store, out,
                             q9_record_path=str(self.q9),
                             fetch=self.fetch,
                             tool_probe=self.tool_probe,
                             pins=dict(self.pins),
                             baselines=dict(self.baselines),
                             registry_sha256=self.registry_sha,
                             require_clean=False)
        self.assertIn("maintained file", str(cm.exception))
        self.assertIn("core/books.json", str(cm.exception))

    def test_drifted_seeded_books_json_aborts_at_entry(self):
        """The dataset root's registry copy is checksum-gated: a
        drifted copy is a hard stop, never silently absorbed."""
        out = self.build / "drifted"
        (out / "core").mkdir(parents=True)
        (out / "core" / "books.json").write_text("[]",
                                                 encoding="utf-8")
        (out / "core" / "sources.json").write_text("[]",
                                                   encoding="utf-8")
        with self.assertRaises(harness.VerificationError):
            stages.run_build(self.repo, self.store, out,
                             q9_record_path=str(self.q9),
                             fetch=self.fetch,
                             tool_probe=self.tool_probe,
                             pins=dict(self.pins),
                             baselines=dict(self.baselines),
                             registry_sha256=self.registry_sha,
                             require_clean=False)

    def test_conflict_1_resolved_chapters_emitted(self):
        """Conflict 1 (owner direction 2026-12-25: ACCEPTED) — the
        chapter-reference conflict is RESOLVED by generating
        chapters.json as a canonical core output. Every non-null
        verse.chapter_id resolves against the emitted Chapter
        registry; the reference validator no longer reports any
        ``verse chapter_id missing`` class."""
        self.use_clean_fixtures()
        summary = self.run_build()
        out = Path(summary["output_root"])
        chapters = json.loads((out / "core" / "chapters.json")
                              .read_text(encoding="utf-8"))
        self.assertEqual(
            [(c["chapter_id"], c["book_id"], c["chapter"])
             for c in chapters],
            [("TSA.1", "TSA", 1), ("TSB.1", "TSB", 1)])
        tiers = [d for d in summary["validation_docs"]
                 if d["check_id"] == "structural-tier"]
        self.assertEqual(tiers[0]["status"], validate.PASS,
                         tiers[0]["evidence"])

    def test_conflict_2_disclosed_not_passed(self):
        """Conflict 2 under the disclosure policy (Gate A Option 1,
        owner-approved 2026-12-28; supersedes the 2026-12-25 pin that
        aborted the build).

        The reference validator (tools/validate.py — never modified
        per the Act B compatibility test) rejects the decision-2
        unknown class: ``morpheme lemma_id missing None`` — the
        unknown class (permitted by the frozen contract; never
        manufactured) carries ``lemma_id: null``, which the reference
        check rejects. The chapter class no longer appears (conflict
        1 resolved 2026-12-25). This test pins: every other
        structural member passes, spec-validation is DISCLOSED (never
        represented as a PASS), the disclosure reconciles exactly
        with the emitted null-lemma population, the human-readable
        disclosure document is written, the structural tier is
        DISCLOSED, and the build completes.
        """
        summary = self.run_build()
        results = json.loads((self.build / "validation"
                              / "validation-results.json")
                             .read_text(encoding="utf-8"))
        by_check = {d["check_id"]: d for d in results}
        spec = by_check["spec-validation"]
        self.assertEqual(spec["status"], validate.DISCLOSED)
        disclosed = spec["evidence"]["disclosed"]
        self.assertEqual(disclosed["conflict"],
                         "conflict-2-null-lemma-reference")
        # The disclosure reconciles with the emitted null population
        # exactly — no under- or over-reporting.
        emitted = json.loads((self.build / "data" / "texts" / "eng"
                               / "kjv1769" / "morphemes.json")
                              .read_text(encoding="utf-8"))
        nulls = sum(1 for m in emitted if m["lemma_id"] is None)
        self.assertGreater(nulls, 0)
        self.assertEqual(disclosed["error_count"], nulls)
        self.assertEqual(disclosed["null_lemma_population"], nulls)
        self.assertEqual(disclosed["files"],
                         {"texts/eng/kjv1769/morphemes.json": nulls})
        self.assertNotIn("chapter_id missing",
                         json.dumps(disclosed))
        # Every other member passed; the tier is DISCLOSED.
        for doc in results:
            if doc["check_id"] == "spec-validation":
                continue
            self.assertEqual(doc["status"], validate.PASS,
                             f"{doc['check_id']}: {doc['evidence']}")
        tiers = [d for d in summary["validation_docs"]
                 if d["check_id"] == "structural-tier"]
        self.assertEqual(tiers[0]["status"], validate.DISCLOSED,
                         tiers[0]["evidence"])
        # The human-readable companion document exists and never
        # claims a pass.
        md = (self.build / "validation"
              / "spec-validation-disclosure.md").read_text(
                  encoding="utf-8")
        self.assertIn("DISCLOSED", md)
        self.assertIn("not a reference-validator pass", md)
        # Chapters are emitted and structurally sound.
        chapters = json.loads((self.build / "data" / "core"
                               / "chapters.json")
                              .read_text(encoding="utf-8"))
        self.assertTrue(chapters)
        # Generation completed; the manifest was written (the build
        # is no longer aborted by the disclosed conflict).
        self.assertTrue(Path(summary["manifest"]).is_file())

    def test_double_run_content_identical(self):
        self.use_clean_fixtures()
        s1 = self.run_build("data1")
        s2 = self.run_build("data2")
        a = _tree(Path(s1["output_root"]))
        b = _tree(Path(s2["output_root"]))
        self.assertEqual(a, b, "content trees must be byte-identical")
        # dataset.json volatile fields differ between runs.
        d1 = json.loads((Path(s1["output_root"]) / "core"
                         / "dataset.json").read_text(encoding="utf-8"))
        d2 = json.loads((Path(s2["output_root"]) / "core"
                         / "dataset.json").read_text(encoding="utf-8"))
        self.assertNotEqual(d1["dataset_id"], d2["dataset_id"])

    def test_s5_comparison_passes_on_identical_builds(self):
        self.use_clean_fixtures()
        s1 = self.run_build("data1")
        s2 = self.run_build("data2")
        passed, findings = stages.compare_two_builds(
            s1["output_root"], s2["output_root"],
            ("2026-12-24T00:00:00Z", "2026-12-24T00:00:01Z"))
        self.assertTrue(passed, findings)

    def test_resolution_stack_report_written(self):
        # The approved additive stack runs corpus-wide in S3 and
        # leaves a deterministic audit artifact in the validation
        # dir (never into the IR).
        self.use_clean_fixtures()
        summary = self.run_build()
        report = json.loads((self.build / "validation"
                             / "resolution-stack-report.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(report["stage"], "s3-resolution-stack")
        self.assertEqual(report["precedence"],
                         ["frozen-decision-2", "extension",
                          "mechanism-dispositions"])
        self.assertEqual(report["summary"], summary["resolution_stack"])
        # Every audit occurrence reconciles exactly once.
        self.assertTrue(
            report["summary"]["mechanism_summary"]["reconciles"])
        # The audit covers the population: decisions + dispositions
        # reconcile with the population occurrence count.
        self.assertEqual(
            len(report["population_decisions"]),
            report["summary"]["population_occurrences"])
        self.assertEqual(
            len(report["mechanism_dispositions"]),
            report["summary"]["population_occurrences"])

    def test_dataset_metadata_records_additive_stack(self):
        # Provenance without schema change: the informational
        # dataset-metadata.json carries the additive-stack origin
        # entry for the eng lemma tier.
        self.use_clean_fixtures()
        summary = self.run_build()
        meta = json.loads((Path(summary["output_root"])
                           / "dataset-metadata.json")
                          .read_text(encoding="utf-8"))
        eng = meta["lemma_origins"]["eng"]
        self.assertIn("additive_stack", eng)
        self.assertIn("unresolved-adjudications.json v1.1.0",
                      eng["additive_stack"])


def _tree(root, exclude=("core/dataset.json",)):
    root = Path(root)
    out = {}
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel in exclude:
            continue
        out[rel] = p.read_bytes()
    return out


class TestCliWiring(unittest.TestCase):
    def test_build_command_registered(self):
        from scripts import obd_build
        parser_args = ["build", "--asset-root", "x", "--out", "y",
                       "--q9-record", "z"]
        # Parsing must succeed (validation of paths happens at run).
        with mock.patch.object(obd_build, "cmd_build") as m:
            obd_build.main(parser_args)
        m.assert_called_once()

    def test_repro_command_registered(self):
        from scripts import obd_build
        args = ["repro", "--a", "a", "--b", "b",
                "--instant-a", "t1", "--instant-b", "t2"]
        with mock.patch.object(obd_build, "cmd_repro") as m:
            obd_build.main(args)
        m.assert_called_once()


class TestLemmaMergeOd1(unittest.TestCase):
    """OD-1 v1 at the S3 merge layer (owner decision 2026-12-24, U2
    freeze record docs/TRANSLITERATION-freeze.md — accept the frozen
    transliterator's documented collision merges with disclosure; the
    hard-stop alternative was presented and not chosen. Production
    application owner-approved 2026-12-29, Act C final-build
    assignment).

    These tests pin the contract: the exception is precisely scoped
    (only divergences demonstrably caused by the frozen transliterator's
    documented collision behavior), surface selection is deterministic
    (first occurrence in canonical book-registry order — the list order
    stage_s3 fills — never filesystem, dictionary, or JSON key
    ordering), the complete merge inventory is recorded, and the
    general hard stop stands for everything else (including the
    Hebrew and English paths, which pass no transliterator)."""

    @staticmethod
    def _lemma(surface, lid=None):
        """A Greek lemma entity in the production shape, with the
        transliteration field exactly as ``_build_sblgnt`` fills it."""
        return {
            "lemma_id": lid or f"lemma.grc.{translit.greek_transliterate(surface)}",
            "language_id": "grc",
            "surface": surface,
            "transliteration": translit.greek_transliterate(surface),
        }

    # -- the approved class -------------------------------------------------

    def test_od1_class_accepted_first_wins_and_inventoried(self):
        # The Act C final-build-A hard-stop case: ὅμοιος (adjective)
        # and ὁμοίως (adverb) both transliterate to lemma.grc.homoios.
        # The merge accepts it, retains the first-seen surface
        # (canonical book-registry order), and records the merge.
        inv = []
        merged = stages._merge_lemmas(
            "grc", [[self._lemma("ὅμοιος")], [self._lemma("ὁμοίως")]],
            transliterator=translit.greek_transliterate,
            book_ids=["MAT", "MRK"], od1_inventory=inv)
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["surface"], "ὅμοιος")
        self.assertEqual(len(inv), 1)
        entry = inv[0]
        self.assertEqual(entry["lemma_id"], "lemma.grc.homoios")
        self.assertEqual(entry["component"], "homoios")
        self.assertEqual(entry["surface_count"], 2)
        self.assertEqual(entry["surfaces"],
                         sorted(["ὅμοιος", "ὁμοίως"]))
        self.assertEqual(entry["retained_surface"], "ὅμοιος")
        self.assertEqual(entry["retained_transliteration"], "homoios")
        self.assertEqual(entry["retained_book"], "MAT")

    def test_selection_follows_canonical_list_order(self):
        # The same pair supplied in the opposite canonical order
        # retains the opposite surface: selection follows the list
        # order (canonical book-registry order), never any incidental
        # ordering. The retained book is named in the inventory.
        inv = []
        merged = stages._merge_lemmas(
            "grc", [[self._lemma("ὁμοίως")], [self._lemma("ὅμοιος")]],
            transliterator=translit.greek_transliterate,
            book_ids=["MRK", "MAT"], od1_inventory=inv)
        self.assertEqual(merged[0]["surface"], "ὁμοίως")
        self.assertEqual(inv[0]["retained_book"], "MRK")
        # The inventory's surface list is sorted — identical in both
        # orders (deterministic content).
        self.assertEqual(inv[0]["surfaces"], sorted(["ὅμοιος",
                                                     "ὁμοίως"]))

    def test_repeated_surface_is_not_a_divergence(self):
        # Ordinary repetition (same surface under one id across and
        # within books) merges silently, exactly as before.
        a = self._lemma("λόγος")
        merged = stages._merge_lemmas(
            "grc", [[a, dict(a)], [dict(a)]],
            transliterator=translit.greek_transliterate,
            od1_inventory=[])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["surface"], "λόγος")

    def test_clean_multi_language_merge_unchanged(self):
        # Collision-free populations merge exactly as before: sorted
        # output, no inventory entries.
        inv = []
        merged = stages._merge_lemmas(
            "grc", [[self._lemma("λόγος")], [self._lemma("ὁμοίως")]],
            transliterator=translit.greek_transliterate,
            od1_inventory=inv)
        self.assertEqual([m["lemma_id"] for m in merged],
                         ["lemma.grc.homoios", "lemma.grc.logos"])
        self.assertEqual(inv, [])

    # -- the general hard stop stands (precise scoping) --------------------

    def test_surface_outside_transliterator_fold_hard_stops(self):
        # A Greek id whose variant surface does not transliterate to
        # the encoded component is outside the approved class — even
        # though both surfaces are Greek.
        bogus = self._lemma("ὁμοίως", lid="lemma.grc.logos")
        with self.assertRaises(stages.StageError) as ctx:
            stages._merge_lemmas(
                "grc", [[self._lemma("λόγος")], [bogus]],
                transliterator=translit.greek_transliterate)
        # The hard-stop message format is unchanged.
        self.assertEqual(
            str(ctx.exception),
            "S3 lemma lemma.grc.logos diverges across books "
            "('λόγος' vs 'ὁμοίως')")

    def test_one_variant_outside_class_never_partially_accepts(self):
        # Three variants under one id, the third outside the
        # transliterator's fold: the whole divergence hard-stops; no
        # partial acceptance is inventoried.
        inv = []
        outside = self._lemma("λόγος", lid="lemma.grc.homoios")
        with self.assertRaises(stages.StageError):
            stages._merge_lemmas(
                "grc", [[self._lemma("ὅμοιος")], [self._lemma("ὁμοίως")],
                        [outside]],
                transliterator=translit.greek_transliterate,
                od1_inventory=inv)
        self.assertEqual(inv, [])

    def test_exception_is_greek_only(self):
        # The Hebrew and English paths pass no transliterator and
        # keep the unchanged hard stop — even when a transliterator
        # is supplied, a non-Greek id is outside the approved class.
        heb_a = {"lemma_id": "lemma.heb.430", "language_id": "heb",
                 "surface": "א", "transliteration": "a"}
        heb_b = {"lemma_id": "lemma.heb.430", "language_id": "heb",
                 "surface": "ב", "transliteration": "b"}
        with self.assertRaises(stages.StageError):
            stages._merge_lemmas("heb", [[heb_a], [heb_b]],
                                 transliterator=translit.greek_transliterate)
        with self.assertRaises(stages.StageError):
            stages._merge_lemmas("heb", [[heb_a], [heb_b]])

    def test_transliteration_field_divergence_hard_stops(self):
        # Same surface, divergent transliteration field under one id:
        # outside the approved class (the recorded fields do not both
        # equal the encoded component) — hard stop, as before.
        a = self._lemma("λόγος")
        b = dict(a, transliteration="LOGOS")
        with self.assertRaises(stages.StageError):
            stages._merge_lemmas(
                "grc", [[a], [b]],
                transliterator=translit.greek_transliterate)


class TestLemmaMergeReporting(StagesFixture):
    """The OD-1 v1 recording chain end to end: the merge summary in
    the manifest, the merge inventory as a validation artifact (zero
    merges recorded as zero — the fixture Greek population has no
    collisions), the emitted-entity reconciliation, and the S4
    coverage-report disclosure."""

    def test_manifest_block_and_inventory_artifact(self):
        self.use_clean_fixtures()
        summary = self.run_build()
        manifest = json.loads(Path(summary["manifest"]).read_text(
            encoding="utf-8"))
        lm = manifest["lemma_merges"]
        self.assertEqual(lm["policy"], stages.OD1_POLICY)
        self.assertEqual(lm["surface_selection"],
                         stages.OD1_SURFACE_SELECTION)
        self.assertEqual(lm["inventory_artifact"],
                         stages.OD1_INVENTORY_ARTIFACT)
        # The fixture Greek population is collision-free: the merge
        # counts are zero, and the emitted entity count reconciles
        # with the emitted lemma file exactly.
        grc = lm["by_language"]["grc"]
        self.assertEqual(grc["merged_components"], 0)
        self.assertEqual(grc["surfaces_merged_away"], 0)
        lemmas = json.loads((Path(summary["output_root"]) / "lemmas"
                             / "lemmas_grc.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(grc["emitted_entities"], len(lemmas))
        for lang in ("heb", "eng"):
            self.assertEqual(lm["by_language"][lang]["merged_components"],
                             0)
        # The corpus-wide reconciliation (CF-1 measurement basis) is
        # present and exact: emitted + absorbed == distinct source
        # surfaces; the fixture population has no collisions.
        recon = lm["greek_corpus_wide_reconciliation"]
        self.assertEqual(
            recon["emitted_entities"] + recon["surfaces_absorbed"],
            recon["distinct_source_surfaces"])
        self.assertEqual(recon["emitted_entities"],
                         grc["emitted_entities"])
        self.assertEqual(recon["colliding_components"], 0)
        self.assertEqual(recon["surfaces_absorbed"], 0)
        self.assertEqual(recon["absorbed_within_book_surfaces"], 0)
        # The inventory artifact exists, records zero merges honestly,
        # and carries the policy record.
        inv = json.loads((self.build / "validation"
                          / "od1-lemma-merge-inventory.json")
                         .read_text(encoding="utf-8"))
        self.assertEqual(inv["stage"], "s3-lemma-merge")
        self.assertEqual(inv["policy"], stages.OD1_POLICY)
        self.assertEqual(inv["summary"],
                         {"merged_components": 0,
                          "surfaces_merged_away": 0})
        self.assertEqual(inv["corpus_wide_reconciliation"], recon)
        self.assertEqual(inv["merges"], [])

    def test_coverage_report_discloses_lemma_merges(self):
        self.use_clean_fixtures()
        summary = self.run_build()
        cov = json.loads((self.build / "reports" / "coverage-report.json")
                         .read_text(encoding="utf-8"))
        disclosure = cov["lemma_merge_disclosure"]
        self.assertIsNotNone(disclosure)
        self.assertEqual(disclosure["policy"], stages.OD1_POLICY)
        self.assertEqual(disclosure["inventory_artifact"],
                         stages.OD1_INVENTORY_ARTIFACT)
        recon = disclosure["greek_corpus_wide_reconciliation"]
        # The honest statement carries the corpus-wide figures.
        self.assertIn(str(recon["distinct_source_surfaces"]),
                      disclosure["statement"])
        self.assertIn(str(recon["emitted_entities"]),
                      disclosure["statement"])
        # The disclosure list carries the honest statement.
        self.assertTrue(any(d.startswith("lemma merge disclosure:")
                            for d in cov["disclosures"]))


def _kjv_population(verse, elements):
    """Synthetic kjv1769 derived morpheme records in the exact
    production shape ``_build_kjv`` emits: the per-verse contiguous
    morpheme-ID counter (design §9.2 item 5 — an identifier scheme),
    ``word_id`` traceability pointers to the ingestion elements
    (design §9.2 item 3), and ``position_in_word`` ordinals.
    ``elements``: ordered ``(element_position, [token, ...])`` pairs;
    an element with an empty token list supplies no morphemes (the
    empty/kind-2 shape)."""
    recs = []
    n = 0
    for epos, tokens in elements:
        for ordinal, token in enumerate(tokens, start=1):
            n += 1
            recs.append({
                "morpheme_id": f"{verse}.kjv1769.m{n}",
                "word_id": f"{verse}.kjv1769.w{epos}",
                "verse_id": verse,
                "text_id": "kjv1769",
                "position": n,
                "position_in_word": ordinal,
                "surface": token,
                "lemma_id": None,
                "type": None,
                "pos": None,
            })
    return recs


class TestTargetEntityMapCorrection(unittest.TestCase):
    """The owner-approved 2026-12-29 correction of the kjv1769
    alignment target mapping (Act C target-space defect): the map
    keys ingestion ELEMENT positions recovered through each derived
    morpheme's ``word_id`` traceability pointer (design §9.2 item 3),
    with the element's COMPLETE span ordered by word ordinal
    (§9.3 / O-1 full-span cardinality; the established E2E-harness
    mapping semantics) — never the contiguous morpheme-ID counter
    (§9.2 item 5), which empty elements and multi-token Q10 splits
    shift away from element positions."""

    def test_leading_empty_elements_do_not_shift(self):
        # The MAT.1.13 shape: three leading empty elements, then
        # single-token elements. Element 5's span is contiguous m2;
        # the old counter-keyed map had no key 5 at all (the abort
        # class) and mis-bound every shifted reference.
        recs = _kjv_population("TSA.1.1", [
            (1, []), (2, []), (3, []),
            (4, ["And"]), (5, ["Zorobabel"]), (6, ["begat"])])
        target = stages._target_entity_map(recs)
        self.assertEqual(target[("TSA.1.1", 4)],
                         ["TSA.1.1.kjv1769.m1"])
        self.assertEqual(target[("TSA.1.1", 5)],
                         ["TSA.1.1.kjv1769.m2"])
        self.assertEqual(target[("TSA.1.1", 6)],
                         ["TSA.1.1.kjv1769.m3"])
        for empty in (1, 2, 3):
            self.assertNotIn(("TSA.1.1", empty), target)

    def test_combined_empty_and_multitoken_shifts(self):
        # Empty elements before AND between a multi-token element:
        # element 5 resolves to m4 — not the counter-5 morpheme m5,
        # which belongs to element 6.
        recs = _kjv_population("TSA.1.2", [
            (1, ["In"]), (2, []), (3, ["the", "beginning"]),
            (4, []), (5, ["God"]), (6, ["said"])])
        target = stages._target_entity_map(recs)
        self.assertEqual(target[("TSA.1.2", 1)],
                         ["TSA.1.2.kjv1769.m1"])
        self.assertEqual(target[("TSA.1.2", 3)],
                         ["TSA.1.2.kjv1769.m2",
                          "TSA.1.2.kjv1769.m3"])
        self.assertEqual(target[("TSA.1.2", 5)],
                         ["TSA.1.2.kjv1769.m4"])
        self.assertEqual(target[("TSA.1.2", 6)],
                         ["TSA.1.2.kjv1769.m5"])
        self.assertNotIn(("TSA.1.2", 2), target)
        self.assertNotIn(("TSA.1.2", 4), target)

    def test_multitoken_span_full_and_word_ordinal_ordered(self):
        # A three-token element: the full span, ordered by word
        # ordinal regardless of the input record order.
        recs = _kjv_population("TSA.1.3", [(1, ["a", "b", "c"]),
                                           (2, ["d"])])
        shuffled = [recs[3], recs[1], recs[0], recs[2]]
        target = stages._target_entity_map(shuffled)
        self.assertEqual(target[("TSA.1.3", 1)],
                         ["TSA.1.3.kjv1769.m1",
                          "TSA.1.3.kjv1769.m2",
                          "TSA.1.3.kjv1769.m3"])
        self.assertEqual(target[("TSA.1.3", 2)],
                         ["TSA.1.3.kjv1769.m4"])

    def test_e2e_harness_parity(self):
        # The production map and the established E2E harness mapping
        # (element position parsed from the word_id pointer) agree
        # exactly on production-shaped output — same keys, same full
        # spans, same order.
        recs = _kjv_population("TSA.1.4", [
            (1, ["In"]), (2, []), (3, ["the", "beginning"]),
            (4, ["God", "said", "unto"])])
        harness_map = {}
        for m in recs:
            parts = m["word_id"].split(".")
            wnum = int(parts[-1][1:])
            vid = ".".join(parts[:-2])
            harness_map.setdefault((vid, wnum), []).append(
                m["morpheme_id"])
        self.assertEqual(stages._target_entity_map(recs), harness_map)

    def test_malformed_pointer_fails_closed(self):
        recs = _kjv_population("TSA.1.5", [(1, ["In"])])
        recs[0]["word_id"] = "TSA.1.5.kjv1769.x1"
        with self.assertRaises(stages.StageError):
            stages._target_entity_map(recs)


class TestAlignmentBindingReconciliation(unittest.TestCase):
    """The build-time binding reconciliation (owner-approved
    2026-12-29): every confirmed record's target refs must resolve,
    via the element-position map, to the referenced ingestion
    element's COMPLETE span in word-ordinal order. Empty or
    incomplete mappings and cross-element bindings are hard stops
    naming the exact record, the element, and expected versus actual
    — fail-closed before any corrupt alignment output can be
    accepted as complete. (A cross-element binding can never equal
    the independently computed expected span, so the span-mismatch
    rejection IS the cross-element rejection.) T3 records are never
    emitted and never reconciled."""

    VERSE = "TSA.1.1"

    def setUp(self):
        # The MAT.1.13 shape (leading empties) + a multi-token
        # element: e1, e2 empty; e3 = two tokens (m1, m2); e4 = m3;
        # e5 = m4.
        self.recs = _kjv_population(self.VERSE, [
            (1, []), (2, []), (3, ["the", "beginning"]),
            (4, ["God"]), (5, ["said"])])
        self.target = stages._target_entity_map(self.recs)

    def _record(self, alignment_id, tier, element, sources,
                group=None):
        return {
            "alignment_id": alignment_id,
            "verse_id": self.VERSE,
            "family": "wlc-kjv1769",
            "source_text_id": "wlc",
            "target_text_id": "kjv1769",
            "tier": tier,
            "alignment_group_id": group,
            "source_refs": [{"source_id": "wlc", "position": p}
                            for p in sources],
            "target_refs": [{"source_id": "kjv1769",
                             "position": element}],
            "chunk_anchor": {"source_id": "kjv1769",
                             "position": element},
            "confidence": 1.0,
            "alignment_type": "translation",
        }

    def test_confirmed_records_reconcile(self):
        ir = [self._record("align.x.01", "T1", 4, [1]),
              self._record("align.x.02", "T2", 3, [2, 5], group="g1"),
              self._record("align.x.03", "T3", 99, [1])]
        # No raise; the T3 record (element 99 would fail closed) is
        # skipped — never emitted, never reconciled.
        stages._reconcile_target_bindings("wlc-kjv1769", ir,
                                          self.target, self.recs)

    def test_empty_mapping_rejected(self):
        rec = self._record("align.TSA.1.1.x.01", "T1", 1, [1])
        with self.assertRaises(stages.StageError) as ctx:
            stages._reconcile_target_bindings("wlc-kjv1769", [rec],
                                              self.target, self.recs)
        msg = str(ctx.exception)
        self.assertIn("resolves to no derived morpheme", msg)
        self.assertIn("align.TSA.1.1.x.01", msg)

    def test_incomplete_span_rejected(self):
        # The truncation class: element 3's span is [m1, m2]; a map
        # carrying only the first morpheme is rejected, naming the
        # record, the element, expected, and actual.
        broken = dict(self.target)
        broken[(self.VERSE, 3)] = ["TSA.1.1.kjv1769.m1"]
        rec = self._record("align.x.02", "T2", 3, [1], group="g")
        with self.assertRaises(stages.StageError) as ctx:
            stages._reconcile_target_bindings("wlc-kjv1769", [rec],
                                              broken, self.recs)
        msg = str(ctx.exception)
        self.assertIn("align.x.02", msg)
        self.assertIn("complete derived morpheme span", msg)
        self.assertIn("expected "
                      "['TSA.1.1.kjv1769.m1', 'TSA.1.1.kjv1769.m2']",
                      msg)
        self.assertIn("actual ['TSA.1.1.kjv1769.m1']", msg)

    def test_cross_element_binding_rejected(self):
        # The mis-binding class: element 4's reference bound to
        # element 5's morpheme (m4) — rejected as an incomplete/
        # wrong span, naming expected versus actual.
        broken = dict(self.target)
        broken[(self.VERSE, 4)] = ["TSA.1.1.kjv1769.m4"]
        rec = self._record("align.x.03", "T1", 4, [1])
        with self.assertRaises(stages.StageError) as ctx:
            stages._reconcile_target_bindings("wlc-kjv1769", [rec],
                                              broken, self.recs)
        msg = str(ctx.exception)
        self.assertIn("complete derived morpheme span", msg)
        self.assertIn("expected ['TSA.1.1.kjv1769.m3']", msg)
        self.assertIn("actual ['TSA.1.1.kjv1769.m4']", msg)

    def test_emitted_entities_carry_full_spans_and_membership(self):
        # End-to-end expansion through emit_alignments with the
        # corrected map: the T2 record (element 3, "the beginning",
        # span m1+m2, two source refs) emits one entity per
        # target-span × source-ref pair sharing one group (4); the
        # T1 record (element 4) emits one. Assert the ACTUAL target
        # entity identities and their source-element membership
        # through the word_id pointers — not counts.
        with tempfile.TemporaryDirectory() as tmp:
            maps = {
                "source_entity": lambda v, p: f"{v}.wlc.m{p}",
                "target_entities":
                    lambda v, p: self.target.get((v, p), []),
            }
            ir = [self._record("align.x.02", "T2", 3, [2, 5],
                               group="g1"),
                  self._record("align.x.01", "T1", 4, [1])]
            path, count = emit.emit_alignments(
                Path(tmp), "wlc-kjv1769", ir, maps, fixtures.registry())
            aligns = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertEqual(count, 5)   # T2: 2 span x 2 sources; T1: 1
            morphemes_by_id = {m["morpheme_id"]: m for m in self.recs}
            grouped = [a for a in aligns if a["alignment_group_id"]]
            self.assertEqual(len(grouped), 4)
            self.assertEqual(
                {g["alignment_group_id"] for g in grouped},
                {grouped[0]["alignment_group_id"]})
            self.assertEqual(
                {g["target_morpheme_id"] for g in grouped},
                {"TSA.1.1.kjv1769.m1", "TSA.1.1.kjv1769.m2"})
            for g in grouped:
                m = morphemes_by_id[g["target_morpheme_id"]]
                self.assertEqual(m["word_id"],
                                 "TSA.1.1.kjv1769.w3")
            singles = [a for a in aligns if not a["alignment_group_id"]]
            self.assertEqual(len(singles), 1)
            self.assertEqual(singles[0]["target_morpheme_id"],
                             "TSA.1.1.kjv1769.m3")
            self.assertEqual(
                morphemes_by_id[singles[0]["target_morpheme_id"]]
                ["word_id"], "TSA.1.1.kjv1769.w4")

    def test_reconciliation_deterministic_and_emit_stable(self):
        # Same input -> same outcome; a failing input raises the
        # identical message every run; two emissions of the same
        # input are byte-identical.
        ok = [self._record("align.x.01", "T1", 4, [1])]
        for _ in range(2):
            stages._reconcile_target_bindings("wlc-kjv1769", ok,
                                              self.target, self.recs)
        broken = dict(self.target)
        broken[(self.VERSE, 4)] = ["TSA.1.1.kjv1769.m4"]
        msgs = []
        for _ in range(2):
            with self.assertRaises(stages.StageError) as ctx:
                stages._reconcile_target_bindings("wlc-kjv1769", ok,
                                                  broken, self.recs)
            msgs.append(str(ctx.exception))
        self.assertEqual(msgs[0], msgs[1])
        blobs = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                path, _count = emit.emit_alignments(
                    Path(tmp), "wlc-kjv1769", ok,
                    {"source_entity": lambda v, p: f"{v}.wlc.m{p}",
                     "target_entities":
                         lambda v, p: self.target.get((v, p), [])},
                    fixtures.registry())
                blobs.append(Path(path).read_bytes())
        self.assertEqual(blobs[0], blobs[1])


class TestTargetSpaceGateInProductionPath(StagesFixture):
    """The reconciliation gate is active in the production
    orchestration: with the defect's counter-keyed map restored
    (mock), the fixture build fails closed at reconciliation —
    naming the record and the element — instead of emitting corrupt
    bindings. The fixture's T2 record (the two-token "the
    beginning" element) is exactly the span-truncation class."""

    def test_counter_keyed_map_fails_closed_in_a_real_build(self):
        def old_counter_keyed_map(morphemes_out):
            table = {}
            for m in morphemes_out:
                table.setdefault((m["verse_id"], m["position"]),
                                 []).append(m)
            return {key: [m["morpheme_id"] for m in
                          sorted(val, key=lambda m: m["position_in_word"])]
                    for key, val in table.items()}

        with mock.patch.object(stages, "_target_entity_map",
                               old_counter_keyed_map):
            with self.assertRaises(stages.StageError) as ctx:
                self.run_build()
        msg = str(ctx.exception)
        self.assertIn("S3 alignment", msg)
        self.assertIn("target element", msg)


class TestReproCliManifestWiring(StagesFixture):
    """The owner-approved 2026-12-30 correction of the ``repro`` CLI
    wiring: ``--manifest-a``/``--manifest-b`` are loaded at the CLI
    boundary into the JSON objects the harness contract requires
    (the path pass-through crashed ``_manifest_pin_diff`` before any
    comparison ran — ``AttributeError: 'str' object has no attribute
    'get'``). These tests exercise the CLI entry itself and verify
    the manifest-pins comparison layer actually executes — not merely
    that the CLI exits successfully."""

    INSTANTS = ("2026-12-30T00:00:00Z", "2026-12-30T00:00:01Z")

    def _two_builds(self):
        self.use_clean_fixtures()
        s1 = self.run_build("data1",
                            manifest_path=self.build / "manifest-a.json")
        s2 = self.run_build("data2",
                            manifest_path=self.build / "manifest-b.json")
        return s1, s2

    def _run_cli(self, s1, s2, ma, mb):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            rc = obd_build.main([
                "repro",
                "--a", s1["output_root"], "--b", s2["output_root"],
                "--instant-a", self.INSTANTS[0],
                "--instant-b", self.INSTANTS[1],
                "--manifest-a", str(ma), "--manifest-b", str(mb)])
        return rc, out.getvalue(), err.getvalue()

    def _manifest_b_variant(self, name, mutate):
        mb = json.loads(
            (self.build / "manifest-b.json").read_text(encoding="utf-8"))
        mutate(mb)
        path = self.build / name
        path.write_text(json.dumps(mb, ensure_ascii=False),
                        encoding="utf-8")
        return path

    def test_identical_builds_with_manifests_pass(self):
        s1, s2 = self._two_builds()
        rc, out, _err = self._run_cli(
            s1, s2, self.build / "manifest-a.json",
            self.build / "manifest-b.json")
        self.assertEqual(rc, 0)
        self.assertIn("S5 comparison: PASS", out)

    def test_manifest_pins_layer_actually_executes(self):
        # Corrupt one manifest's pinned `configuration` section: the
        # comparison must FAIL with the manifest-pins layer
        # localizing the section. If the loaded manifests never
        # reached the pin diff (the wiring bug), this would pass.
        s1, s2 = self._two_builds()
        corrupt = self._manifest_b_variant(
            "manifest-b-corrupt.json",
            lambda mb: mb["configuration"].update(probe="cli-wiring"))
        rc, out, _err = self._run_cli(
            s1, s2, self.build / "manifest-a.json", corrupt)
        self.assertEqual(rc, 1)
        self.assertIn("S5 comparison: FAIL", out)
        self.assertIn("[manifest-pins]", out)
        self.assertIn("configuration", out)

    def test_unpinned_manifest_sections_do_not_fail(self):
        # The pin diff compares the four pinned sections only: a
        # manifest differing solely outside them still passes.
        s1, s2 = self._two_builds()
        extra = self._manifest_b_variant(
            "manifest-b-extra.json",
            lambda mb: mb.update(probe_note="outside the pinned ones"))
        rc, out, _err = self._run_cli(
            s1, s2, self.build / "manifest-a.json", extra)
        self.assertEqual(rc, 0)
        self.assertIn("S5 comparison: PASS", out)

    def test_missing_manifest_file_clear_error(self):
        s1, s2 = self._two_builds()
        missing = self.build / "does-not-exist.json"
        rc, _out, err = self._run_cli(s1, s2, missing,
                                      self.build / "manifest-b.json")
        self.assertEqual(rc, 1)
        self.assertIn("--manifest-a", err)
        self.assertIn("not found", err)
        self.assertIn("does-not-exist.json", err)

    def test_unreadable_manifest_file_clear_error(self):
        # The OSError branch: a directory path is unreadable.
        s1, s2 = self._two_builds()
        d = self.build / "manifest-dir"
        d.mkdir()
        rc, _out, err = self._run_cli(
            s1, s2, self.build / "manifest-a.json", d)
        self.assertEqual(rc, 1)
        self.assertIn("--manifest-b", err)
        self.assertIn("cannot read", err)

    def test_malformed_manifest_file_clear_error(self):
        s1, s2 = self._two_builds()
        bad = self.build / "manifest-bad.json"
        bad.write_text("{not valid json", encoding="utf-8")
        rc, _out, err = self._run_cli(
            s1, s2, self.build / "manifest-a.json", bad)
        self.assertEqual(rc, 1)
        self.assertIn("--manifest-b", err)
        self.assertIn("not valid JSON", err)
        self.assertIn("manifest-bad.json", err)

    def test_non_object_manifest_file_clear_error(self):
        s1, s2 = self._two_builds()
        arr = self.build / "manifest-array.json"
        arr.write_text("[1, 2]", encoding="utf-8")
        rc, _out, err = self._run_cli(
            s1, s2, self.build / "manifest-a.json", arr)
        self.assertEqual(rc, 1)
        self.assertIn("--manifest-b", err)
        self.assertIn("JSON object", err)


if __name__ == "__main__":
    unittest.main()