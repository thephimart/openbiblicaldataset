#!/usr/bin/env python3
"""OpenBiblicalDataset full build — thin documented entry point.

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
  build       execute the S0→S4 entry sequence (Act C; requires
              explicit authorization — ``scripts/obd/stages.py``)
  repro       S5 double-build comparison of two build roots
  coverage    S4 designed-absence registry + coverage report from
              a build's persisted artifacts
  package     assemble the self-contained dataset distribution
              (dataset licence + attributions + source notices +
              published-file SHA-256 manifest; final-audit F-1/F-3),
              or verify an existing distribution's checksum manifest

The ``build``/``repro``/``coverage`` commands are the Act C execution
entry points (``scripts/obd/stages.py``). Providing them is
implementation, not authorization: execution requires the standing
Act C execution authorization and the declared prerequisites
(``stages`` prints both). Nothing else here ingests, acquires, or
generates corpus content.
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


def cmd_build(args):
    """Act C execution entry: S0→S4 (stages.run_build). Hard stops
    abort with a non-zero exit naming the failing unit."""
    from scripts.obd import harness as _h, stages, validate as _v
    try:
        summary = stages.run_build(
            _repo_root(), args.asset_root, args.out,
            ir_root=args.ir, manifest_path=args.manifest,
            q9_record_path=args.q9_record, sword_path=args.sword_path)
    except (_h.VerificationError, stages.StageError,
            _v.ValidationFailure) as exc:
        print(f"BUILD ABORTED: {exc}", file=sys.stderr)
        return 1
    print(f"build complete: {summary['output_root']}")
    print(f"  dataset:  {summary['dataset']}")
    print(f"  digest:   {summary['content_digest']}")
    print(f"  IR:       {summary['ir_root']}")
    print(f"  manifest: {summary['manifest']}")
    print(f"  registry: {summary['s4']['registry']}")
    print(f"  coverage: {summary['s4']['coverage']}")
    return 0


def _load_manifest_for_repro(path, flag):
    """Load a build manifest at the CLI boundary.

    ``repro.compare_builds`` consumes the manifest's pinned sections
    as loaded JSON objects (the contract pinned by
    ``test_manifest_pin_diff_localizes_layer``); the argparse layer
    hands over paths, so the load happens here, with clear actionable
    errors for every failure mode (missing, unreadable, malformed).
    """
    from scripts.obd.repro import ReproError
    p = Path(path)
    if not p.exists():
        raise ReproError(
            f"{flag}: build manifest file not found: {p} — pass the "
            f"path of the manifest the build wrote "
            f"(build-manifest.json; printed as 'manifest:' when the "
            f"build completes)")
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReproError(
            f"{flag}: cannot read build manifest {p}: {exc} — check "
            f"the path and the file permissions") from exc
    try:
        manifest = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReproError(
            f"{flag}: build manifest {p} is not valid JSON: {exc} — "
            f"the file must contain the manifest object the build "
            f"wrote") from exc
    if not isinstance(manifest, dict):
        raise ReproError(
            f"{flag}: build manifest {p} must contain a JSON object "
            f"(the build manifest), got {type(manifest).__name__}")
    return manifest


def cmd_repro(args):
    """S5 entry: double-build comparison (stages.compare_two_builds).
    A mismatch fails the test; it is never tuned to pass.

    ``--manifest-a``/``--manifest-b`` are paths to the two builds'
    manifest files. They are loaded here, at the CLI boundary, into
    the JSON objects ``stages.compare_two_builds`` and
    ``repro.compare_builds`` consume — the manifest contract is
    loaded dicts (or None); paths are never passed through.
    """
    from scripts.obd import repro as _repro, stages
    try:
        manifest_a = (_load_manifest_for_repro(
            args.manifest_a, "--manifest-a")
            if args.manifest_a else None)
        manifest_b = (_load_manifest_for_repro(
            args.manifest_b, "--manifest-b")
            if args.manifest_b else None)
        passed, findings = stages.compare_two_builds(
            args.a, args.b, (args.instant_a, args.instant_b),
            manifest_a=manifest_a, manifest_b=manifest_b)
    except (_repro.ReproError, stages.StageError) as exc:
        print(f"S5 ERROR: {exc}", file=sys.stderr)
        return 1
    for f in findings:
        print(f"  [{f.get('layer')}] {f.get('detail', f)}")
    print("S5 comparison:", "PASS" if passed else "FAIL")
    return 0 if passed else 1


def cmd_coverage(args):
    """S4 entry: designed-absence registry + coverage report from a
    completed build's persisted artifacts (manifest, IR tree, S2
    classification reports). Reads only; recomputes nothing from
    source assets."""
    import json as _json
    from scripts.obd import stages, validate as _v
    manifest_path = args.manifest
    if manifest_path is None:
        manifest_path = Path(args.build_root) / "build-manifest.json"
    try:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = _json.load(fh)
        summary = stages.stage_s4(
            _repo_root(), args.ir or (Path(args.build_root) / "ir"),
            manifest,
            classification_dir=args.classification_dir
            or (Path(args.build_root) / "reports" / "classification"),
            reports_dir=args.reports_dir
            or (Path(args.build_root) / "reports"))
    except (stages.StageError, _v.ValidationFailure,
            ValueError) as exc:
        print(f"S4 ERROR: {exc}", file=sys.stderr)
        return 1
    print("S4 complete:")
    print(f"  registry: {summary['registry']}")
    print(f"  coverage: {summary['coverage']}")
    print(f"  gate:     {summary['gate_doc']['check_id']} "
          f"{summary['gate_doc']['status']}")
    return 0


def cmd_package(args):
    """Distribution packaging (final-audit F-1/F-3): assemble the
    self-contained dataset distribution, or verify an existing one's
    published-file checksum manifest."""
    from scripts.obd import package as _pkg
    try:
        if args.verify:
            findings = _pkg.verify_distribution(args.verify)
            for f in findings:
                print(f"  {f}")
            print("distribution verification:",
                  "PASS" if not findings else "FAIL")
            return 0 if not findings else 1
        if not args.data or not args.out:
            print("package: --data and --out are required (or use "
                  "--verify <dist root>)", file=sys.stderr)
            return 2
        summary = _pkg.build_distribution(
            args.data, args.out, _repo_root())
    except (_pkg.PackageError, OSError) as exc:
        print(f"PACKAGE ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"distribution: {summary['dist_root']}")
    print(f"  files:    {summary['files']}")
    print(f"  checksums: {summary['checksum_manifest']}")
    return 0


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

    p = sub.add_parser(
        "build", help="execute the S0->S4 entry sequence (Act C; "
                      "requires explicit authorization)")
    p.add_argument("--asset-root", required=True,
                   help="asset store root directory")
    p.add_argument("--out", required=True,
                   help="dataset output root")
    p.add_argument("--ir", help="IR tree root "
                                "(default: <build root>/ir)")
    p.add_argument("--manifest", help="build manifest path "
                                      "(default: <build root>/"
                                      "build-manifest.json)")
    p.add_argument("--q9-record", required=True,
                   help="filed Q9 tier-confidence fixing record path")
    p.add_argument("--sword-path",
                   help="SWORD workspace (default: environment)")
    p.set_defaults(fn=cmd_build)

    p = sub.add_parser(
        "repro", help="S5 double-build comparison of two build roots")
    p.add_argument("--a", required=True, help="first build dataset root")
    p.add_argument("--b", required=True,
                   help="second build dataset root")
    p.add_argument("--instant-a", required=True,
                   help="first build's actual clock instant")
    p.add_argument("--instant-b", required=True,
                   help="second build's actual clock instant")
    p.add_argument("--manifest-a")
    p.add_argument("--manifest-b")
    p.set_defaults(fn=cmd_repro)

    p = sub.add_parser(
        "coverage", help="S4: designed-absence registry + coverage "
                         "report from a build's persisted artifacts")
    p.add_argument("--build-root", required=True,
                   help="build root (holds ir/, reports/, "
                        "build-manifest.json by default)")
    p.add_argument("--ir", help="IR tree root (default: "
                                "<build root>/ir)")
    p.add_argument("--manifest", help="build manifest path "
                                      "(default: <build root>/"
                                      "build-manifest.json)")
    p.add_argument("--classification-dir",
                   help="S2 classification reports directory "
                        "(default: <build root>/reports/"
                        "classification)")
    p.add_argument("--reports-dir",
                   help="S4 run-artifact directory (default: "
                        "<build root>/reports)")
    p.set_defaults(fn=cmd_coverage)

    p = sub.add_parser(
        "package", help="assemble the self-contained dataset "
                        "distribution (licence + attributions + "
                        "checksum manifest), or verify an existing "
                        "one")
    p.add_argument("--data", help="built dataset root (carries "
                                  "core/dataset.json)")
    p.add_argument("--out", help="distribution root to create (must "
                                 "not exist or be empty)")
    p.add_argument("--verify", metavar="DIST_ROOT",
                   help="verify an existing distribution's "
                        "SHA256SUMS.txt instead of assembling")
    p.set_defaults(fn=cmd_package)

    args = parser.parse_args(argv)
    rc = args.fn(args)
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())