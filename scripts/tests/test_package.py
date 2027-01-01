"""Distribution packaging tests (``scripts/obd/package.py``,
final-audit F-1/F-3, 2027-01-01).

Hermetic: a synthetic built dataset root and a synthetic mini-repo
carrying the licensing documents. These tests verify the
self-contained-distribution contract — the data copies byte-identical,
the licence/attribution/source notices travel with the data, the
MIT/CC BY-SA distinction is stated, the published-file checksum
manifest is complete, self-excluding, deterministic, and its
verification detects tampering — plus the never-overwrite and
fail-closed packaging rules.
"""

import hashlib
import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from scripts.obd import package


def _fixture(tmp):
    """Synthetic built dataset root + mini-repo with licensing docs."""
    data = tmp / "build" / "data"
    (data / "core").mkdir(parents=True)
    (data / "core" / "dataset.json").write_text(json.dumps({
        "dataset_id": "fixture-dataset-id",
        "dataset_version": "0.1.0",
        "schema_version": "0.2.0",
        "content_digest": "ab" * 32,
        "build_timestamp": "2027-01-01T00:00:00+00:00",
        "dataset_license": "CC BY-SA 4.0",
    }), encoding="utf-8")
    (data / "core" / "books.json").write_text("[]", encoding="utf-8")
    (data / "texts" / "eng").mkdir(parents=True)
    (data / "texts" / "eng" / "kjv1769.json").write_text(
        "[1, 2, 3]", encoding="utf-8")

    repo = tmp / "repo"
    (repo / "licenses").mkdir(parents=True)
    (repo / "ATTRIBUTION.md").write_text(
        "# Attributions\n\nfixture\n", encoding="utf-8")
    (repo / "licenses" / "CC-BY-SA-4.0.txt").write_text(
        "CC BY-SA 4.0 legal code fixture\n", encoding="utf-8")
    src = repo / "source_texts" / "kjv1769"
    src.mkdir(parents=True)
    (src / "SOURCE.md").write_text(
        "# KJV source record\n\nfixture\n", encoding="utf-8")
    return data, repo


class TestBuildDistribution(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.data, self.repo = _fixture(self.tmp)

    def _build(self, name="dist"):
        return package.build_distribution(
            self.data, self.tmp / name, self.repo)

    def test_layout_and_byte_identical_data(self):
        summary = self._build()
        dist = Path(summary["dist_root"])
        # Every built file is present and byte-identical.
        for src in sorted(p for p in self.data.rglob("*")
                          if p.is_file()):
            rel = src.relative_to(self.data)
            dst = dist / "data" / rel
            self.assertTrue(dst.is_file(), str(rel))
            self.assertEqual(src.read_bytes(), dst.read_bytes(),
                             str(rel))
        # The licensing surface travels with the data (F-1).
        self.assertEqual(
            (self.repo / "ATTRIBUTION.md").read_bytes(),
            (dist / "ATTRIBUTION.md").read_bytes())
        self.assertEqual(
            (self.repo / "licenses" / "CC-BY-SA-4.0.txt").read_bytes(),
            (dist / "licenses" / "CC-BY-SA-4.0.txt").read_bytes())
        self.assertTrue(
            (dist / "sources" / "kjv1769" / "SOURCE.md").is_file())
        self.assertTrue((dist / "README.md").is_file())
        self.assertTrue((dist / package.CHECKSUMS_FILENAME).is_file())

    def test_readme_states_identity_and_licence_distinction(self):
        dist = Path(self._build()["dist_root"])
        readme = (dist / "README.md").read_text(encoding="utf-8")
        # Identity rendered from the descriptor (deterministic).
        for value in ("fixture-dataset-id", "0.1.0", "0.2.0",
                      "ab" * 32):
            self.assertIn(value, readme)
        # Licence model explicit: dataset CC BY-SA 4.0; MIT covers
        # software only; third-party notices travel with the data.
        self.assertIn("CC BY-SA 4.0", readme)
        self.assertIn("licenses/CC-BY-SA-4.0.txt", readme)
        self.assertIn("ATTRIBUTION.md", readme)
        self.assertIn("sources/", readme)
        self.assertIn("MIT licence covers the software/tooling only",
                      readme)
        # Integrity mechanism + the distinct provenance mechanism.
        self.assertIn("sha256sum -c SHA256SUMS.txt", readme)
        self.assertIn("build-input provenance", readme)

    def test_checksum_manifest_complete_self_excluded_deterministic(self):
        summary = self._build("dist-a")
        summary_b = self._build("dist-b")
        dist = Path(summary["dist_root"])
        sums = (dist / package.CHECKSUMS_FILENAME).read_text(
            encoding="utf-8")
        filed = {}
        for line in sums.splitlines():
            sha, rel = line.split("  ", 1)
            self.assertNotIn(rel, filed, f"duplicate entry: {rel}")
            filed[rel] = sha
        # Complete: every file except the manifest itself, exactly
        # once; each hash matches the file on disk.
        on_disk = {p.relative_to(dist).as_posix()
                   for p in dist.rglob("*") if p.is_file()}
        on_disk.discard(package.CHECKSUMS_FILENAME)
        self.assertEqual(set(filed), on_disk)
        for rel, sha in filed.items():
            self.assertEqual(
                hashlib.sha256((dist / rel).read_bytes()).hexdigest(),
                sha, rel)
        # Sorted, coreutils-compatible format.
        self.assertEqual(list(filed), sorted(filed))
        # Deterministic: a second packaging pass files the same
        # manifest bytes.
        self.assertEqual(
            (dist / package.CHECKSUMS_FILENAME).read_bytes(),
            (Path(summary_b["dist_root"])
             / package.CHECKSUMS_FILENAME).read_bytes())

    def test_never_overwrites_existing_distribution(self):
        self._build()
        with self.assertRaises(package.PackageError):
            self._build()

    def test_requires_built_dataset_root(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        with self.assertRaises(package.PackageError):
            package.build_distribution(
                empty, self.tmp / "dist", self.repo)

    def test_requires_source_notices(self):
        repo = self.tmp / "repo-nosrc"
        (repo / "licenses").mkdir(parents=True)
        (repo / "ATTRIBUTION.md").write_text("x\n", encoding="utf-8")
        (repo / "licenses" / "CC-BY-SA-4.0.txt").write_text(
            "x\n", encoding="utf-8")
        with self.assertRaises(package.PackageError):
            package.build_distribution(
                self.data, self.tmp / "dist", repo)


class TestVerifyDistribution(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        data, repo = _fixture(self.tmp)
        self.dist = Path(package.build_distribution(
            data, self.tmp / "dist", repo)["dist_root"])

    def test_fresh_distribution_passes(self):
        self.assertEqual(package.verify_distribution(self.dist), [])

    def test_tamper_missing_unfiled_detected(self):
        # Tampered content.
        victim = self.dist / "data" / "texts" / "eng" / "kjv1769.json"
        victim.write_text("[9, 9, 9]", encoding="utf-8")
        findings = package.verify_distribution(self.dist)
        self.assertTrue(any("checksum mismatch" in f
                            for f in findings), findings)
        # Deleted file.
        victim.unlink()
        findings = package.verify_distribution(self.dist)
        self.assertTrue(any("missing file" in f
                            for f in findings), findings)
        # Unfiled extra file.
        (self.dist / "data" / "extra.json").write_text("[]",
                                                       encoding="utf-8")
        findings = package.verify_distribution(self.dist)
        self.assertTrue(any("unfiled file" in f
                            for f in findings), findings)

    def test_missing_manifest_detected(self):
        (self.dist / package.CHECKSUMS_FILENAME).unlink()
        findings = package.verify_distribution(self.dist)
        self.assertEqual(len(findings), 1)
        self.assertIn("checksum manifest missing", findings[0])


class TestCliWiring(unittest.TestCase):
    def test_package_command_registered(self):
        from scripts import obd_build
        with unittest.mock.patch.object(obd_build, "cmd_package") as m:
            obd_build.main(["package", "--data", "x", "--out", "y"])
        m.assert_called_once()

    def test_package_verify_mode_routes(self):
        from scripts import obd_build
        with unittest.mock.patch.object(obd_build, "cmd_package") as m:
            obd_build.main(["package", "--verify", "/nowhere"])
        m.assert_called_once()


if __name__ == "__main__":
    unittest.main()