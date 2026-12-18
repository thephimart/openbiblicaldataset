"""S0 — build harness and provenance foundation (design §2.2, §3.6,
§5 failure handling, Appendix M).

Responsibilities implemented here:

- build-start verification: every filed source checksum re-verified
  against the asset store before any parsing (checksum/version
  mismatch aborts before parsing — hard-stop class 4);
- manifest skeleton assembly with the executed-script checksums
  (committed-code provenance condition, open item 2);
- retry/backoff configuration recording (effective values);
- the documented entry-point sequence for S0→S5.

Execution of the sequence is an Act C operation. The functions below
are the harness contract; tests exercise verification and assembly
logic against fixtures only.
"""

import hashlib
from pathlib import Path

from . import manifest as manifest_mod

# Effective retry configuration (recorded; the Appendix M values are
# the declared <EXAMPLE> effective configuration — the plan requires
# the effective values be recorded in the manifest).
RETRY_CONFIG = {"count": 3, "backoff": "exponential base 2, capped 60s"}

# The documented entry-point sequence (design §2.1 pipeline shape).
ENTRY_SEQUENCE = (
    "S0 harness + manifest skeleton",
    "S1 ingestion (kjv1769, wlc, sblgnt, lexical)",
    "S2 alignment generation (+ IR freeze on completion)",
    "S3 output generation (dataset.json last)",
    "S4 structural + streamed corpus validation / coverage",
    "S5 reproducibility double-build test",
)


class VerificationError(Exception):
    """A filed checksum or version does not match the asset store."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes):
    return hashlib.sha256(data).hexdigest()


def verify_against(path, expected_sha256, label):
    """Verify one file against its filed checksum. A mismatch aborts
    before parsing (never retried, never tolerated)."""
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise VerificationError(
            f"{label}: checksum mismatch for {path}: filed "
            f"{expected_sha256} != actual {actual}"
        )
    return actual


def script_checksums(script_paths):
    """Per-script sha256 for the manifest `generated_by.scripts`
    block (committed-code provenance condition)."""
    return [{"path": p, "sha256": sha256_file(p)} for p in script_paths]


def build_skeleton(repo_root, script_paths, morphgnt_files):
    """Assemble the manifest skeleton with executed-script checksums
    and the 27 MorphGNT file names."""
    sk = manifest_mod.manifest_skeleton(
        script_paths=[p if isinstance(p, str) else p for p in script_paths],
        morphgnt_files=list(morphgnt_files),
    )
    sk["configuration"]["retry"] = dict(RETRY_CONFIG)
    missing = manifest_mod.validate_skeleton(sk)
    if missing:
        raise VerificationError(
            "manifest skeleton structurally incomplete: " + ", ".join(missing)
        )
    return sk


def retry_backoff_sleep_seconds(attempt):
    """Exponential base 2, capped 60s (the recorded effective values).
    ``attempt`` is 1-based."""
    return min(2 ** attempt, 60)
