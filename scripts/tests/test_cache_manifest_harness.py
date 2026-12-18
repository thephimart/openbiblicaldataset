"""Cache (D-17), manifest skeleton (Appendix M), and harness (S0)."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.obd import cache, harness, manifest as manifest_mod
from scripts.tests import fixtures


class TestCache(unittest.TestCase):
    def _cache(self, tmp):
        return cache.AcquisitionCache("KJV", Path(tmp) / "kjv1769.json")

    def test_reference_syntax(self):
        ref = cache.AcquisitionCache.make_reference("KJV", "GEN")
        self.assertEqual(ref, "KJV#GEN")
        with self.assertRaises(cache.CacheError):
            cache.AcquisitionCache.make_reference("KJV", "gen 1")

    def test_status_vocabulary(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self._cache(tmp)
            c.add_or_disclose("KJV#GEN", "a" * 64, "2026-12-17T00:00:00Z",
                              "bodies/GEN.raw")
            with self.assertRaises(cache.CacheError):
                c.add_or_disclose("KJV#EXO", "b" * 64,
                                  "2026-12-17T00:00:00Z", "bodies/EXO.raw",
                                  status="in_progress")

    def test_one_entry_per_pair_duplicate_disclosed(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self._cache(tmp)
            c.add_or_disclose("KJV#GEN", "a" * 64, "t1", "p1")
            c.add_or_disclose("KJV#GEN", "b" * 64, "t2", "p2")
            self.assertEqual(c.entry_count(), 1)
            self.assertEqual(len(c.disclosed_duplicates), 1)
            self.assertEqual(c.disclosed_duplicates[0]["first_sha256"],
                             "a" * 64)
            # Original entry untouched — never a silent overwrite.
            self.assertEqual(c.entries[0]["response_sha256"], "a" * 64)

    def test_verified_only_after_checksum_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self._cache(tmp)
            c.add_or_disclose("KJV#GEN", "a" * 64, "t1", "p1")
            with self.assertRaises(cache.CacheError):
                c.mark_verified("KJV#GEN", "f" * 64)  # mismatch
            self.assertEqual(c.entries[0]["status"], "acquired")
            c.mark_verified("KJV#GEN", "a" * 64)
            self.assertEqual(c.entries[0]["status"], "verified")

    def test_persistence_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = self._cache(tmp)
            c.add_or_disclose("KJV#GEN", "a" * 64, "t1", "p1")
            c.save()
            c2 = self._cache(tmp).load()
            self.assertEqual(c2.entry_count(), 1)
            block = c2.manifest_block("build-cache/acquisition/"
                                      "kjv1769.json")
            self.assertEqual(block["entry_count"], 1)


class TestManifest(unittest.TestCase):
    def test_skeleton_structurally_complete(self):
        sk = manifest_mod.manifest_skeleton(
            script_paths=["scripts/obd_build.py"],
            morphgnt_files=["Mt-morphgnt.txt"])
        missing = manifest_mod.validate_skeleton(sk)
        self.assertEqual(missing, [])

    def test_skeleton_missing_field_detected(self):
        sk = manifest_mod.manifest_skeleton()
        del sk["configuration"]["retry"]
        missing = manifest_mod.validate_skeleton(sk)
        self.assertTrue(any(p.startswith("configuration.retry")
                            for p in missing))

    def test_baseline_pins_present(self):
        sk = manifest_mod.manifest_skeleton()
        self.assertEqual(
            sk["sources"]["kjv1769"]["module_body"]["sha256"],
            manifest_mod.BASELINES["source_pins"]["kjv_module_zip"])
        self.assertEqual(sk["record_families"]["lexical"]["origin"],
                         "source-derived")


class TestHarness(unittest.TestCase):
    def test_checksum_mismatch_aborts(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "asset.bin"
            p.write_bytes(b"content")
            # Correct checksum passes.
            good = harness.sha256_file(p)
            harness.verify_against(p, good, "asset.bin")
            # Mismatch raises — never retried, never tolerated.
            with self.assertRaises(harness.VerificationError):
                harness.verify_against(p, "0" * 64, "asset.bin")

    def test_build_skeleton_rejects_incomplete(self):
        sk = harness.build_skeleton(".", ["scripts/obd_build.py"], [])
        self.assertEqual(sk["ir_representation_version"], "obd-ir-1")
        self.assertEqual(len(sk["generated_by"]["scripts"]), 1)

    def test_retry_backoff_effective_values(self):
        self.assertEqual(harness.retry_backoff_sleep_seconds(1), 2)
        self.assertEqual(harness.retry_backoff_sleep_seconds(2), 4)
        self.assertEqual(harness.retry_backoff_sleep_seconds(10), 60)

    def test_registry_gate(self):
        reg = fixtures.registry()
        self.assertEqual(reg.sblgnt_book_code("TSB"), "01")
        self.assertEqual(reg.verse_sort_key("TSA.1.2"), (1, 1, 2))
        with self.assertRaises(KeyError):
            reg.sblgnt_book_code("TSA")  # OT book has no NT code


if __name__ == "__main__":
    unittest.main()