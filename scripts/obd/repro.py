"""S5 — reproducibility harness (design §10.4).

Two full builds at distinct representable clock instants; **no
artificial timestamp injection or substitution** (same-resolution
builds are a test-execution error, not a passing result).

Comparison table (design §10.4):

- generated content excluding dataset.json: byte-identical;
- ``content_digest``: identical;
- source pins and checksums: identical;
- ``dataset_id``: different;
- ``build_timestamp``: different;
- dataset.json as a whole: NOT byte-identical.

No normalization step in the content comparison. On mismatch, the
manifest diff localizes the changed layer; the test fails, it is not
tuned to pass.

Act B delivers the harness logic only; S5 itself is execution
(Act C).
"""

import hashlib
import json
from pathlib import Path


class ReproError(Exception):
    """Reproducibility harness contract violation."""


def _tree_bytes(root, exclude=("core/dataset.json",)):
    """Sorted (relpath, bytes) over the output tree, excluding the
    declared volatile file. No normalization."""
    root = Path(root)
    out = []
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel in exclude:
            continue
        out.append((rel, p.read_bytes()))
    return out


def compare_builds(build_a_root, build_b_root, clock_instants,
                   manifest_a=None, manifest_b=None):
    """Run the S5 comparison. ``clock_instants`` are the two builds'
    actual clock instants (distinct representable instants required —
    same-resolution builds raise ReproError: test-execution error).

    ``manifest_a``/``manifest_b`` are loaded build-manifest dicts (or
    None); when both are present the pin diff compares their
    ``sources`` / ``generated_by`` / ``configuration`` /
    ``book_registry`` sections and localizes any changed layer.

    Returns ``(passed, findings)`` — findings localize any mismatch by
    layer via the manifest diff (source / parser / configuration).
    """
    if clock_instants[0] == clock_instants[1]:
        raise ReproError(
            "S5 requires two full builds at distinct representable "
            "clock instants; same-resolution builds are a "
            "test-execution error, not a passing result")

    findings = []
    ok = True

    # 1. Generated content excluding dataset.json: byte-identical.
    tree_a = dict(_tree_bytes(build_a_root))
    tree_b = dict(_tree_bytes(build_b_root))
    if set(tree_a) != set(tree_b):
        ok = False
        findings.append({
            "layer": "file-set",
            "detail": sorted(set(tree_a) ^ set(tree_b))[:50],
        })
    differing = [rel for rel in sorted(set(tree_a) & set(tree_b))
                 if tree_a[rel] != tree_b[rel]]
    if differing:
        ok = False
        findings.append({"layer": "content", "files": differing[:50]})

    # 2. content_digest identical; 3. source pins identical.
    digest_a = _content_digest_field(build_a_root)
    digest_b = _content_digest_field(build_b_root)
    if digest_a != digest_b:
        ok = False
        findings.append({"layer": "content_digest",
                         "a": digest_a, "b": digest_b})
    if manifest_a is not None and manifest_b is not None:
        pin_diff = _manifest_pin_diff(manifest_a, manifest_b)
        if pin_diff:
            ok = False
            findings.append({"layer": "manifest-pins",
                             "detail": pin_diff})

    # 4./5. dataset.json volatile fields differ; whole file differs.
    ds_a = _read_dataset(build_a_root)
    ds_b = _read_dataset(build_b_root)
    if ds_a.get("dataset_id") == ds_b.get("dataset_id"):
        ok = False
        findings.append({"layer": "dataset_id",
                         "detail": "dataset_id must differ (never "
                                   "reused, even on matching content)"})
    if ds_a.get("build_timestamp") == ds_b.get("build_timestamp"):
        ok = False
        findings.append({"layer": "build_timestamp",
                         "detail": "build_timestamp must differ"})
    raw_a = (Path(build_a_root) / "core" / "dataset.json").read_bytes()
    raw_b = (Path(build_b_root) / "core" / "dataset.json").read_bytes()
    if raw_a == raw_b:
        ok = False
        findings.append({"layer": "dataset.json",
                         "detail": "dataset.json as a whole must NOT "
                                   "be byte-identical"})

    return ok, findings


def _content_digest_field(build_root):
    path = Path(build_root) / "core" / "dataset.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("content_digest")


def _read_dataset(build_root):
    path = Path(build_root) / "core" / "dataset.json"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _manifest_pin_diff(manifest_a, manifest_b):
    """Manifest diff localizing the changed layer (source / parser /
    configuration). A manifest difference alone does not justify a
    record difference; every discrepancy is recorded and
    dispositioned, never silently reconciled."""
    diffs = []
    for section in ("sources", "generated_by", "configuration",
                    "book_registry"):
        a = json.dumps(manifest_a.get(section), sort_keys=True)
        b = json.dumps(manifest_b.get(section), sort_keys=True)
        if a != b:
            diffs.append(section)
    return diffs


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()