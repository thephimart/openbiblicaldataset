"""Self-contained dataset distribution packaging (final-audit F-1,
F-3, 2027-01-01).

The dataset must be usable when distributed independently of the
repository: the licence, the source attributions, the third-party
notices, and a published-file integrity manifest travel *with* the
data. This module assembles that distribution from a completed
build's dataset root (``data/``) and the repository's licensing
documents.

Two integrity mechanisms, deliberately distinct (final-audit F-3):

- **Build-input provenance** — the build manifest's
  ``_verification_pins`` (asset-store corpus pins plus the
  ``repo:``-namespaced repo-local input pins) records and re-verifies
  the *inputs* a build consumed. It lives in the build manifest and
  is never part of the published distribution.
- **Published-file integrity** — ``SHA256SUMS.txt`` in the
  distribution root checksums every file of the *published* tree
  (excluding itself). It is the consumer-facing verification
  artifact; it says nothing about build inputs.

Licence model (license-model decision 2026-08-07, kept explicit
here): the repository **software** is MIT; the derived **dataset**
is CC BY-SA 4.0 (``manifest.DATASET_LICENSE``). This distribution
carries dataset content only — no software — so its licence is the
dataset licence (full legal code in ``licenses/``), third-party
sources remain under their own licences per ``ATTRIBUTION.md`` and
the per-source records under ``sources/``, and the MIT licence is
documented as applying to the repository software only.

Determinism: the checksum manifest is sorted by relative path and
carries no timestamps; the README is rendered from the dataset
descriptor's own fields (never from the clock). Packaging never
overwrites an existing non-empty distribution root — run directories
are fresh, never reused.
"""

import hashlib
import json
import shutil
from pathlib import Path

CHECKSUMS_FILENAME = "SHA256SUMS.txt"
DATASET_DESCRIPTOR = Path("core") / "dataset.json"
ATTRIBUTION_FILENAME = "ATTRIBUTION.md"
LICENSE_RELPATH = Path("licenses") / "CC-BY-SA-4.0.txt"
SOURCES_RELPATH = Path("sources")


class PackageError(Exception):
    """Distribution packaging contract violation (hard stop)."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Published-file checksum manifest (final-audit F-3)
# ---------------------------------------------------------------------------

def collect_checksums(dist_root):
    """``{relpath: sha256}`` for every file under ``dist_root``,
    excluding the checksum manifest itself. Sorted iteration; no
    timestamps; deterministic."""
    root = Path(dist_root)
    out = {}
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel == CHECKSUMS_FILENAME:
            continue
        out[rel] = sha256_file(p)
    return out


def write_checksum_manifest(dist_root):
    """Write ``SHA256SUMS.txt`` (coreutils ``sha256sum`` compatible:
    ``<sha256>  <relpath>``, two spaces, sorted by relpath, LF line
    endings, trailing newline). Excludes itself — a manifest that
    checksummed itself could never verify. Returns the path."""
    root = Path(dist_root)
    lines = [f"{sha}  {rel}"
             for rel, sha in sorted(collect_checksums(root).items())]
    path = root / CHECKSUMS_FILENAME
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("".join(line + "\n" for line in lines))
    return path


def verify_distribution(dist_root):
    """Re-verify a distribution against its filed checksum manifest.
    Returns a list of findings (empty list = PASS): missing files,
    checksum mismatches, and unfiled extra files are all findings —
    never silently ignored."""
    root = Path(dist_root)
    findings = []
    sums_path = root / CHECKSUMS_FILENAME
    if not sums_path.is_file():
        return [f"checksum manifest missing: {CHECKSUMS_FILENAME}"]
    filed = {}
    for lineno, line in enumerate(
            sums_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            sha, rel = line.split("  ", 1)
        except ValueError:
            findings.append(f"{CHECKSUMS_FILENAME}:{lineno}: malformed "
                            f"line (expected '<sha256>  <relpath>')")
            continue
        if rel in filed:
            findings.append(f"{CHECKSUMS_FILENAME}:{lineno}: duplicate "
                            f"entry for {rel}")
        filed[rel] = sha
    if not filed:
        findings.append("checksum manifest lists no files")
    for rel, expected in sorted(filed.items()):
        path = root / rel
        if not path.is_file():
            findings.append(f"missing file: {rel}")
            continue
        actual = sha256_file(path)
        if actual != expected:
            findings.append(f"checksum mismatch: {rel} "
                            f"(filed {expected[:12]}…, actual "
                            f"{actual[:12]}…)")
    on_disk = {p.relative_to(root).as_posix()
               for p in root.rglob("*") if p.is_file()}
    on_disk.discard(CHECKSUMS_FILENAME)
    for rel in sorted(on_disk - set(filed)):
        findings.append(f"unfiled file in distribution: {rel}")
    return findings


# ---------------------------------------------------------------------------
# Distribution assembly (final-audit F-1)
# ---------------------------------------------------------------------------

def _require_file(path, what):
    path = Path(path)
    if not path.is_file():
        raise PackageError(f"{what} not found: {path}")
    return path


def _render_readme(dataset_doc):
    """The distribution README — rendered from the dataset descriptor's
    own fields plus fixed contract text; never from the clock
    (deterministic)."""
    def field(name):
        value = dataset_doc.get(name)
        return value if value is not None else "(absent)"

    return f"""# OpenBiblicalDataset {field('dataset_version')}

Self-contained dataset distribution: the data, its licence, the
source attributions, and the integrity manifest travel together —
this distribution is usable independently of the project repository.

## Identity

| Field | Value |
| ----- | ----- |
| dataset_id | `{field('dataset_id')}` |
| dataset_version | `{field('dataset_version')}` |
| schema_version | `{field('schema_version')}` |
| content_digest | `{field('content_digest')}` |
| build_timestamp | `{field('build_timestamp')}` |

The content digest covers the `data/` tree excluding
`core/dataset.json` (volatile identity fields) and
`dataset-metadata.json` (informational, non-content).

## Licence

- **This dataset** (everything under `data/`, plus this packaging)
  is released under **Creative Commons Attribution-ShareAlike 4.0
  International (CC BY-SA 4.0)** — the full legal code is in
  `licenses/CC-BY-SA-4.0.txt`.
- **Third-party sources** remain under their own licences. See
  `ATTRIBUTION.md` for the consolidated notices (owner, licence,
  version, URL, retrieval date, checksums, required attribution
  text) and `sources/<text_id>/SOURCE.md` for the per-source
  retrieval and processing records.
- The repository's **MIT licence covers the software/tooling only**.
  This distribution carries dataset content, not software; the MIT
  licence does not apply to it, and the MIT/CC BY-SA 4.0 distinction
  is deliberate (license-model decision 2026-08-07).

## Integrity

`SHA256SUMS.txt` carries the SHA-256 checksum of every file in this
distribution except itself. Verify with (from this directory):

```
sha256sum -c SHA256SUMS.txt --quiet && echo OK
```

This is the **published-file integrity** mechanism. It is distinct
from **build-input provenance** (the build manifest's verification
pins, which record the source assets a build consumed); the build
manifest is not part of this distribution.

## Contents

- `data/` — the dataset (built content tree; byte-identical to the
  build's output root).
- `ATTRIBUTION.md` — consolidated third-party source notices.
- `sources/` — per-source retrieval and processing records.
- `licenses/CC-BY-SA-4.0.txt` — dataset licence legal code.
- `README.md` — this file.
- `SHA256SUMS.txt` — published-file checksum manifest.
"""


def build_distribution(data_root, dist_root, repo_root):
    """Assemble the self-contained distribution.

    ``data_root``: a completed build's dataset root (must carry
    ``core/dataset.json``). ``dist_root``: the distribution root to
    create — must not already exist, or must be empty (never
    overwrite). ``repo_root``: the project repository (source of the
    licensing documents: ATTRIBUTION.md, source_texts/*/SOURCE.md,
    licenses/CC-BY-SA-4.0.txt).

    Returns the summary dict ``{dist_root, files, checksum_manifest}``.
    """
    data_root = Path(data_root)
    dist_root = Path(dist_root)
    repo_root = Path(repo_root)

    _require_file(data_root / DATASET_DESCRIPTOR,
                  "dataset descriptor (built dataset root)")
    if dist_root.exists() and any(dist_root.iterdir()):
        raise PackageError(
            f"distribution root exists and is not empty: {dist_root} "
            "— run directories are fresh, never reused")

    # All inputs validated before any write (fail before mutating).
    attribution = _require_file(repo_root / ATTRIBUTION_FILENAME,
                                "attribution document")
    _require_file(repo_root / LICENSE_RELPATH, "dataset licence text")
    source_texts = repo_root / "source_texts"
    source_docs = sorted(source_texts.glob("*/SOURCE.md")) \
        if source_texts.is_dir() else []
    if not source_docs:
        raise PackageError(
            f"no per-source records under {source_texts}/*/SOURCE.md "
            "— source attribution must travel with the data")

    dist_root.mkdir(parents=True, exist_ok=True)

    # 1. The dataset itself: byte-identical copy of the built tree.
    shutil.copytree(data_root, dist_root / "data")

    # 2. Licensing documents travel with the data (F-1).
    shutil.copy2(attribution, dist_root / ATTRIBUTION_FILENAME)

    license_dst = dist_root / LICENSE_RELPATH
    license_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(repo_root / LICENSE_RELPATH, license_dst)

    for doc in source_docs:
        dst = dist_root / SOURCES_RELPATH / doc.parent.name / "SOURCE.md"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(doc, dst)

    # 3. README rendered from the dataset descriptor (deterministic).
    with open(data_root / DATASET_DESCRIPTOR, encoding="utf-8") as fh:
        dataset_doc = json.load(fh)
    readme = dist_root / "README.md"
    with open(readme, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(_render_readme(dataset_doc))

    # 4. Published-file checksum manifest (F-3): last, excludes
    # itself.
    manifest_path = write_checksum_manifest(dist_root)
    file_count = sum(1 for p in dist_root.rglob("*") if p.is_file())
    return {"dist_root": str(dist_root), "files": file_count,
            "checksum_manifest": str(manifest_path)}