#!/usr/bin/env python3
"""OpenBiblicalDataset full-build v1.0 — thin documented entry point.

Production code location per the finalized component names (delegated
specifications §3): a single package ``scripts/obd/`` with this thin
entry, so module names and documentation share one vocabulary.

Commands (Act B — code and fixture tests only; pipeline execution is
an Act C operation under separate authorization):

  manifest    assemble the S0 manifest skeleton (Appendix M field
              contract) and assert structural completeness
  verify      re-verify filed source checksums against the asset
              store (S0 build-start verification; D3 frozen-artifact
              integrity is verification-only)
  checksums   write the per-script SHA-256 checksum record for the
              manifest ``generated_by.scripts`` block
  stages      show the documented entry-point sequence; execution
              requires Act C authorization and the declared
              prerequisites (Q9 fixing record filed; decision-2
              frozen assets; SBL transliteration asset)

Nothing here ingests, acquires, or generates corpus content.
"""

import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR.parent))

from scripts.obd import harness, manifest as manifest_mod  # noqa: E402


def _repo_root():
    return SCRIPTS_DIR.parent


def cmd_manifest(args):
    repo = _repo_root()
    script_paths = sorted(
        str(p.relative_to(repo))
        for p in (SCRIPTS_DIR / "obd").glob("*.py"))
    script_paths = ["scripts/obd_build.py"] + \
        ["scripts/obd/" + Path(p).name for p in script_paths]
    morphgnt_files = sorted(
        f.name for f in (repo / "source_texts" / "morphgnt").glob("*")
        if f.suffix == ".txt") if (repo / "source_texts" /
                                   "morphgnt").exists() else []
    sk = harness.build_skeleton(repo, script_paths, morphgnt_files)
    out = Path(args.out) if args.out else None
    payload = json.dumps(sk, ensure_ascii=False, indent=2,
                         separators=(",", ": ")) + "\n"
    if out:
        harness_path = out
        harness_path.parent.mkdir(parents=True, exist_ok=True)
        with open(harness_path, "w", encoding="utf-8",
                  newline="\n") as fh:
            fh.write(payload)
        print(f"manifest skeleton written: {out}")
    else:
        sys.stdout.write(payload)
    print("structural completeness: OK", file=sys.stderr)


def cmd_verify(args):
    """Verify filed pins against the asset store. Act B runs this in
    verification-only mode (D3): no modification, report only."""
    repo = _repo_root()
    pins = manifest_mod.BASELINES["source_pins"]
    registry = manifest_mod.BASELINES["book_registry"]
    targets = {
        "data/core/books.json": registry["sha256"],
    }
    # Asset-store locations (read-only; the asset store root is
    # declared, never assumed).
    asset_root = Path(args.asset_root) if args.asset_root else None
    failures = 0
    for rel, expected in sorted(pins.items()):
        if asset_root is None:
            print(f"SKIP (no --asset-root): {rel} {expected[:12]}…")
            continue
        path = _locate_asset(asset_root, rel)
        if path is None:
            print(f"MISSING: {rel}")
            failures += 1
            continue
        try:
            harness.verify_against(path, expected, rel)
            print(f"OK: {rel}")
        except harness.VerificationError as exc:
            print(f"MISMATCH: {exc}")
            failures += 1
    for rel, expected in sorted(targets.items()):
        path = repo / rel
        if not path.exists():
            print(f"MISSING: {rel}")
            failures += 1
            continue
        try:
            harness.verify_against(path, expected, rel)
            print(f"OK: {rel}")
        except harness.VerificationError as exc:
            print(f"MISMATCH: {exc}")
            failures += 1
    return 1 if failures else 0


def _locate_asset(asset_root, pin_key):
    """Map a manifest pin key to its asset-store path (declared
    locations; verification-only)."""
    candidates = {
        "morphgnt_sha256sums_file":
            ["source_texts/morphgnt/SHA256SUMS"],
        "kjv_module_zip": ["source_texts/kjv1769/KJV.zip"],
        "oshb_zip": ["source_texts/oshb/OSHB-v.2.2.zip"],
        "strongs_greek_xml":
            ["source_texts/strongs-dictionary-xml/strongsgreek.xml"],
    }
    for rel in candidates.get(pin_key, []):
        path = asset_root / rel
        if path.exists():
            return path
    return None


def cmd_checksums(args):
    repo = _repo_root()
    paths = [Path("scripts/obd_build.py")]
    paths += [Path("scripts/obd") / p.name
              for p in sorted((SCRIPTS_DIR / "obd").glob("*.py"))]
    record = [{"path": str(p), "sha256": harness.sha256_file(repo / p)}
              for p in paths]
    payload = json.dumps(record, ensure_ascii=False, indent=2,
                         separators=(",", ": ")) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        print(f"checksum record written: {args.out}")
    else:
        sys.stdout.write(payload)


def cmd_stages(args):
    print("Documented entry-point sequence (design §2.1):")
    for i, step in enumerate(harness.ENTRY_SEQUENCE, start=1):
        print(f"  {i}. {step}")
    print()
    print("Execution requires Act C authorization and the declared "
          "prerequisites:")
    print("  - Q9 tier-confidence fixing record filed at "
          "state/q9-tier-confidence-fixing-record.md")
    print("  - decision-2 frozen assets (irregular table; guarded-rule "
          "set) fixed in DERIVATION.md")
    print("  - frozen SBL transliteration asset (spec/"
          "transliteration.md standard) for Greek lemma identifiers")
    return 2


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("manifest", help="assemble the S0 manifest "
                                        "skeleton")
    p.add_argument("--out", help="write the skeleton to this path")
    p.set_defaults(fn=cmd_manifest)

    p = sub.add_parser("verify", help="verify filed checksums "
                                      "(verification-only)")
    p.add_argument("--asset-root", help="asset store root directory")
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("checksums", help="per-script SHA-256 record")
    p.add_argument("--out", help="write the record to this path")
    p.set_defaults(fn=cmd_checksums)

    p = sub.add_parser("stages", help="show the entry-point sequence")
    p.set_defaults(fn=cmd_stages)

    args = parser.parse_args(argv)
    rc = args.fn(args)
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())