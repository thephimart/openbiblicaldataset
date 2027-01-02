"""Act C stage orchestration — the S0–S5 execution layer (design §2.1).

This module is the documented entry point the stage plan requires:
"a fresh checkout plus the asset store builds the full dataset"
(plan S0; design exit criterion). It composes the Act B stage
libraries (``ingest_*``, ``align``, ``morphemes``, ``emit``,
``validate``, ``repro``, ``cache``, ``harness``, ``manifest``) into
the recorded entry sequence:

    S0 harness + manifest skeleton (input verification before parsing)
    S1 ingestion (kjv1769, wlc, sblgnt, lexical) + IR persistence
    S2 alignment generation (both families) + IR alignment persistence
    S3 output generation (dataset.json last) + structural-tier gate
    S4 designed-absence registry + coverage reporting (coverage.py)
    S5 comparison entry (``compare_two_builds``)

Failure handling follows the plan verbatim: any checksum or version
mismatch aborts before parsing; a persistent acquisition failure
aborts naming the book; a failed book never contributes partial data;
a validation FAIL aborts at the failing stage (hard stop 3). Nothing
here retries a deterministic parse failure, never silently skips, and
never hand-edits outputs.

Authority notes:

- The frozen Greek transliterator (``translit.greek_transliterate``,
  U2 freeze record ``docs/TRANSLITERATION-freeze.md``) is wired at
  the S3 ``build_family("sblgnt", ...)`` call — the only production
  consumption point. The Hebrew transliterator is never imported or
  consumed here (OD-3: unapproved candidate; Hebrew lemma identity
  stays on the §8.2 OSHB-attribute path inside ``morphemes``).
- The OSHB book-file bridge below is the one new production constant
  in this module. Provenance: the osisID book tokens are the OSIS-
  format codes carried by the admitted OSHB v2.2 asset itself
  (measured 2026-12-24: 39 distinct tokens, one per OT book file);
  the canonical codes are the approved DR-1 66-book mapping as
  materialized in ``data/core/books.json``. The join is by book
  identity and is runtime-constrained: the mapping must be injective,
  every OT book must be covered by exactly one file, and
  ``ingest_oshb.parse_book``'s foreign-book check guarantees each
  file carries exactly one book. A token outside the table falls
  back to registry identity (synthetic registries only); an unmapped
  token is a hard stop.
- Execution is an operator act. Importing this module performs
  nothing; ``run_build``/``compare_two_builds`` run only when invoked.

S4 (corpus validation and coverage reporting) consumes the persisted
S0–S3 artifacts via ``stage_s4``/``coverage.py``: the designed-absence
registry (design §3.4) and the coverage report (design §10.3), written
to the build's reports directory — run artifacts, never IR content.
"""

import json
import os
import re
import subprocess
import sys
import time
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

from . import align, cache, coverage, emit, external_lexicon, harness, \
    join, manifest as manifest_mod, morphemes, q10, serialize, \
    translit, unresolved, validate
from . import ingest_kjv, ingest_lexicon, ingest_morphgnt, ingest_oshb

# ---------------------------------------------------------------------------
# OSHB book-file bridge (see module docstring for provenance).
# ---------------------------------------------------------------------------

OSHB_OSIS_TOKEN_TO_BOOK_ID = {
    "Gen": "GEN", "Exod": "EXO", "Lev": "LEV", "Num": "NUM",
    "Deut": "DEU", "Josh": "JOS", "Judg": "JDG", "Ruth": "RUT",
    "1Sam": "1SA", "2Sam": "2SA", "1Kgs": "1KI", "2Kgs": "2KI",
    "1Chr": "1CH", "2Chr": "2CH", "Ezra": "EZR", "Neh": "NEH",
    "Esth": "EST", "Job": "JOB", "Ps": "PSA", "Prov": "PRO",
    "Eccl": "ECC", "Song": "SNG", "Isa": "ISA", "Jer": "JER",
    "Lam": "LAM", "Ezek": "EZK", "Dan": "DAN", "Hos": "HOS",
    "Joel": "JIL", "Amos": "AMO", "Obad": "OBA", "Jonah": "JON",
    "Mic": "MIC", "Nah": "NAM", "Hab": "HAB", "Zeph": "ZEP",
    "Hag": "HAG", "Zech": "ZEC", "Mal": "MAL",
}

_VERSE_OSIS_RE = re.compile(r'osisID="([A-Za-z0-9]+)\.\d+\.\d+"')

# Sources record shape for emit_core_tables (language/tradition ids
# per the declared tables in emit.py).
SOURCES_RECORDS = [
    {"text_id": "wlc", "language_id": "heb",
     "tradition_id": "masoretic"},
    {"text_id": "sblgnt", "language_id": "grc",
     "tradition_id": "sblgnt"},
    {"text_id": "kjv1769", "language_id": "eng",
     "tradition_id": "king_james"},
]

DECISION_2_TABLE = Path("scripts/obd/assets/proposed-table.json")
DECISION_2_RULES = Path("scripts/obd/assets/proposed-rules.json")

# M3 external lexicon (owner-approved 2026-12-27; pinned in
# docs/DERIVATION-v1.0.md and recorded in the asset's derivation
# block). Fail-closed, local-first: the emission stack loads the
# asset only against this exact SHA-256; a mismatch is a hard stop,
# never a silent fallback (the derivation source itself is preserved
# at Archivum-assets openbiblicaldataset/external-lexicon-m3/).
EXTERNAL_LEXICON = Path("scripts/obd/assets/external-lexicon-en-v1.json")
EXTERNAL_LEXICON_SHA256 = ("5619154fc00d982a870356d9285b0afa0d6d99"
                           "fb66733bd20a8cc2464aef4ae1")


class StageError(Exception):
    """A stage-level hard stop: aborts the build naming the unit."""


# D-K2 correction (2026-12-25; lessons/real-corpus-integration-defects):
# the admitted kjv1769 module serves Joel only under the SWORD key
# "JOL"; the canonical registry identifier remains "JIL" (DR-1 row
# 29; the design's cache reference "KJV#JIL"). Measured: ``diatheke
# -b KJV -k JIL`` exits 0 carrying only the module label — a
# non-empty stdout passes a naive acquisition guard, so the failure
# would surface at parse time. The alias exists ONLY inside the
# diatheke call: the cache reference, body file, IR records, and
# verse ids all stay keyed by the canonical book_id. Identity of
# alias-fetched content is verified by display name
# (_verify_kjv_display_name): a successful process exit code alone
# is not evidence of successful book retrieval.
KJV_MODULE_KEY_ALIASES = {"JIL": "JOL"}


def kjv_module_key(book_id):
    """The module-facing SWORD key for a canonical book_id (D-K2).

    Identity for every book except the documented alias; the
    canonical registry identifier is never rewritten."""
    return KJV_MODULE_KEY_ALIASES.get(book_id, book_id)


def _verify_kjv_display_name(display_name, book, all_books, *, aliased):
    """KJV book-identity verification (D-K1/D-K2, 2026-12-25).

    The file-derived display name separates the source-specific
    representation from the canonical identity (books.json). Two
    fail-closed checks:

    1. Collision (all books): the display name must not equal any
       other registry book's ``name`` or ``canonical_name`` — a
       body whose headers carry another canonical book's name is a
       wrong-book retrieval or an ambiguous identity, never a
       display-name variant.
    2. Alias identity (D-K2 books): a book fetched under a
       module-key alias has no module key vouching for identity,
       so the display name must equal the registry name exactly
       (Joel: measured display name "Joel" == registry name).
    """
    for other in all_books:
        if other["book_id"] == book["book_id"]:
            continue
        for field in ("name", "canonical_name"):
            value = other.get(field)
            if value and value == display_name:
                raise StageError(
                    f"S1 kjv1769 book {book['book_id']}: retrieved "
                    f"content carries display name {display_name!r}, "
                    f"another registry book's {field} — wrong-book "
                    f"retrieval or ambiguous identity")
    if aliased and display_name != book["name"]:
        raise StageError(
            f"S1 kjv1769 book {book['book_id']}: fetched under "
            f"module-key alias {KJV_MODULE_KEY_ALIASES[book['book_id']]!r}"
            f" — identity must be verified by display name, got "
            f"{display_name!r}, expected {book['name']!r}")


# ---------------------------------------------------------------------------
# S0 — harness and provenance foundation
# ---------------------------------------------------------------------------

def _git(repo_root, *args):
    proc = subprocess.run(["git", "-C", str(repo_root), *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise StageError(f"git {' '.join(args)} failed: "
                         f"{proc.stderr.strip()}")
    return proc.stdout.strip()


def _default_tool_probe(sword_path):
    """Confirm the pinned tool versions (diatheke/SWORD). Returns
    ``(diatheke_version, sword_version)``. A missing or unparseable
    tool is a hard stop: the build never proceeds on unverified
    tooling (plan S0 failure handling).

    Measured tool behavior (D-T1, 2026-12-26): the pinned diatheke
    4.8 frontend exits 1 on ``--version``, printing the version
    banner on stderr and usage text on stdout — the exit code alone
    is not the verification signal for this tool. The probe verifies
    the presence of a parseable version banner on either stream; a
    missing tool or an unparseable banner is still a hard stop."""
    env = dict(os.environ)
    if sword_path:
        env["SWORD_PATH"] = str(sword_path)
    try:
        proc = subprocess.run(["diatheke", "--version"],
                              capture_output=True, text=True, env=env)
    except FileNotFoundError as exc:
        raise StageError(f"diatheke not available: {exc}") from exc
    m = (re.search(r"Version (\S+) \(SWORD: (\S+)\)", proc.stdout)
         or re.search(r"Version (\S+) \(SWORD: (\S+)\)", proc.stderr))
    if not m:
        raise StageError(
            f"cannot parse diatheke version from output (exit "
            f"{proc.returncode}): "
            f"{(proc.stdout + proc.stderr).strip()[:200]!r}")
    return m.group(1), m.group(2)


def _default_fetch(module_identity, book_id, sword_path):
    """One plain bare-book diatheke call per book (Gate 3-validated
    shape; measured 2026-12-24: ``-k <BOOK_ID>`` returns the book in
    Raw format, exit 0). Never per chapter (decision-3 measurement).

    ``book_id`` arrives as the module-facing key (the caller applies
    :func:`kjv_module_key`). Exit code and non-empty stdout are not
    retrieval evidence (D-K2): an unknown module key can exit 0
    carrying only the module label, so the output must carry at
    least one verse header — fail-closed at the acquisition
    boundary."""
    env = dict(os.environ)
    if sword_path:
        env["SWORD_PATH"] = str(sword_path)
    try:
        proc = subprocess.run(
            ["diatheke", "-b", module_identity, "-k", book_id],
            capture_output=True, text=True, env=env, timeout=600)
    except subprocess.TimeoutExpired as exc:
        raise StageError(f"acquisition timeout for {book_id}") from exc
    if proc.returncode != 0 or not proc.stdout.strip():
        raise StageError(f"acquisition failed for {book_id}: "
                         f"{proc.stderr.strip() or 'empty output'}")
    try:
        ingest_kjv.derive_display_name(proc.stdout)
    except ingest_kjv.KjvParseError as exc:
        raise StageError(f"acquisition failed for {book_id}: output "
                         f"carries no verse headers ({exc})") from exc
    return proc.stdout


def _asset_pins():
    """The filed asset-store pins (manifest BASELINES), as
    asset-root-relative paths."""
    return {
        "morphgnt/SHA256SUMS":
            manifest_mod.BASELINES["source_pins"]["morphgnt_sha256sums_file"],
        "oshb/OSHB-v.2.2.zip":
            manifest_mod.BASELINES["source_pins"]["oshb_zip"],
        "kjv1769/KJV.zip":
            manifest_mod.BASELINES["source_pins"]["kjv_module_zip"],
        "strongs-dictionary-xml/strongsgreek.xml":
            manifest_mod.BASELINES["source_pins"]["strongs_greek_xml"],
    }


def _repo_pins():
    """Repo-local build inputs pinned in the manifest (final-audit
    F-3), under the ``repo:`` namespace (manifest.REPO_PIN_PREFIX):
    the M3 external lexicon. The load-time enforcement
    (``external_lexicon.ExternalLexicon.load`` fail-closed against
    ``EXTERNAL_LEXICON_SHA256``) already hard-stops on a mismatch;
    this pin makes the build-input provenance explicit in the
    manifest and re-verifies the same checksum at S0 against the
    project repo — distinct from the published-file integrity
    mechanism (the distribution checksum manifest)."""
    return {
        f"{manifest_mod.REPO_PIN_PREFIX}"
        f"{EXTERNAL_LEXICON.as_posix()}": EXTERNAL_LEXICON_SHA256,
    }


def _default_pins():
    """Every build input pinned at S0: asset-store corpus pins plus
    the repo-local input pins."""
    return {**_asset_pins(), **_repo_pins()}


def stage_s0(repo_root, asset_root, *, pins=None, registry_sha256=None,
             tool_probe=None, sword_path=None, require_clean=True):
    """S0: verify every filed input checksum against the asset store
    before any parsing; assemble the manifest skeleton.

    Returns ``(manifest, context)`` where ``context`` carries the
    script paths, MorphGNT file list, tool versions, and repo
    identity for later manifest population. Any mismatch raises
    ``VerificationError``/``StageError`` — the build never proceeds
    on unverified inputs.
    """
    repo_root = Path(repo_root)
    asset_root = Path(asset_root)
    pins = dict(_default_pins() if pins is None else pins)

    if require_clean and _git(repo_root, "status", "--porcelain"):
        raise StageError(
            "S0 requires a clean checkout (plan S0: project_repo_commit "
            "is the 40-hex identity of a clean checkout)")

    # Book registry: checksum-gated, read-only (books.py).
    registry_path = repo_root / "data" / "core" / "books.json"
    expected_registry = registry_sha256 or \
        manifest_mod.BASELINES["book_registry"]["sha256"]
    harness.verify_against(registry_path, expected_registry,
                           "data/core/books.json")

    # Input pins: asset-store files resolve against the asset store;
    # ``repo:``-prefixed pins (repo-local build inputs) resolve
    # against the project repo. Same checksum, declared root — a pin
    # never guesses (manifest.REPO_PIN_PREFIX).
    for relpath, expected in sorted(pins.items()):
        if relpath.startswith(manifest_mod.REPO_PIN_PREFIX):
            rel = relpath[len(manifest_mod.REPO_PIN_PREFIX):]
            harness.verify_against(repo_root / rel, expected, relpath)
        else:
            harness.verify_against(asset_root / relpath, expected,
                                   relpath)

    # MorphGNT per-file checksums, verified against the pinned
    # SHA256SUMS file (S0: asset-store manifest checksums re-checked).
    sums_path = asset_root / "morphgnt" / "SHA256SUMS"
    morphgnt_files = []
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        sha, name = line.split(None, 1)
        harness.verify_against(asset_root / "morphgnt" / name.strip(),
                               sha, f"morphgnt/{name.strip()}")
        morphgnt_files.append(name.strip())
    if not morphgnt_files:
        raise StageError("morphgnt/SHA256SUMS lists no files")

    # Tool versions (fail-closed).
    probe = tool_probe or _default_tool_probe
    diatheke_version, sword_version = probe(sword_path)

    # Script inventory (the manifest's generated_by.scripts set; the
    # same glob the checksums command pins).
    script_paths = ["scripts/obd_build.py"]
    script_paths += [f"scripts/obd/{p.name}" for p in
                     sorted((repo_root / "scripts" / "obd").glob("*.py"))]

    manifest = harness.build_skeleton(repo_root, script_paths,
                                      morphgnt_files)
    manifest["_verification_pins"] = dict(pins)
    context = {
        "diatheke_version": diatheke_version,
        "sword_version": sword_version,
        "morphgnt_files": morphgnt_files,
        "script_paths": script_paths,
    }
    return manifest, context


# ---------------------------------------------------------------------------
# S1 — source ingestion (full-corpus IR)
# ---------------------------------------------------------------------------

def _reconcile(source, observed, baseline):
    """Corpus figures reconciled against the accepted measurements
    (plan S1). A mismatch is a recorded build failure naming the
    source and both figures — never a retuning signal."""
    problems = []
    for key, want in sorted(baseline.items()):
        got = observed.get(key)
        if got != want:
            problems.append(f"{source}.{key}: expected {want}, "
                            f"observed {got}")
    if problems:
        raise StageError("S1 corpus reconciliation failed — "
                         + "; ".join(problems))


def _persist_ir(ir_root, relpath, records, kind):
    path = Path(ir_root) / relpath
    serialize.write_file(path, serialize.dumps_list(records, kind))
    return path


def stage_s1(repo_root, asset_root, registry, ir_root, build_root,
             manifest, *, baselines=None, fetch=None, sword_path=None):
    """S1: ingest all four sources; persist the production IR under
    ``ir_root`` following the family path patterns; reconcile corpus
    figures; populate the manifest count/absence blocks.

    ``fetch``: acquisition callable ``(module_identity, book_id,
    sword_path) -> raw text`` (default: the bare-book diatheke call).
    ``baselines``: corpus reconciliation targets (default: the filed
    accepted measurements). Returns the IR bundle consumed by S2/S3.
    """
    asset_root = Path(asset_root)
    ir_root = Path(ir_root)
    baselines = dict(manifest_mod.BASELINES["corpus_baselines"]
                     if baselines is None else baselines)
    fetch = fetch or _default_fetch
    module_identity = "KJV"
    cache_path = Path(build_root) / "build-cache" / "acquisition" \
        / "kjv1769.json"
    bodies_root = cache_path.parent / "kjv1769-bodies"

    ir = {}

    # -- kjv1769 (book-addressed acquisition + D-17 cache) ------------
    kjv_cache = cache.AcquisitionCache(module_identity,
                                       cache_path).load()
    kjv_books = {}
    kjv_stats = {"verses": 0, "words": 0, "empty_words": 0,
                 "split_words": 0, "u2019_surfaces": 0,
                 "untagged_elements": 0}
    attempts_max = harness.RETRY_CONFIG["count"]
    for book in registry.books:
        book_id = book["book_id"]
        try:
            ref = cache.AcquisitionCache.make_reference(
                module_identity, book_id)
            entry = kjv_cache._index.get(ref)
            if entry is not None and Path(entry["body_path"]).is_file():
                body = Path(entry["body_path"]).read_text(
                    encoding="utf-8")
                got = harness.sha256_bytes(body.encode("utf-8"))
                if got != entry["response_sha256"]:
                    raise cache.CacheError(
                        f"cached body for {ref} does not match the "
                        f"recorded response checksum")
            else:
                body = None
                last_exc = None
                for attempt in range(1, attempts_max + 1):
                    try:
                        # D-K2: the module-facing key may differ from
                        # the canonical book_id (documented alias);
                        # cache identity stays canonical.
                        body = fetch(module_identity,
                                     kjv_module_key(book_id),
                                     sword_path)
                        break
                    except Exception as exc:  # transient class only
                        last_exc = exc
                        if attempt < attempts_max:
                            time.sleep(
                                harness.retry_backoff_sleep_seconds(
                                    attempt))
                if body is None:
                    raise StageError(
                        f"persistent acquisition failure for {book_id} "
                        f"after {attempts_max} attempts: {last_exc}")
                bodies_root.mkdir(parents=True, exist_ok=True)
                body_path = bodies_root / f"{book_id}.raw"
                body_path.write_text(body, encoding="utf-8",
                                     newline="\n")
                sha = harness.sha256_bytes(body.encode("utf-8"))
                entry = kjv_cache.add_or_disclose(
                    ref, sha,
                    datetime.now(timezone.utc).isoformat(
                        timespec="seconds"),
                    str(body_path), status="acquired")
                # verified only after response checksum verification.
                reread = harness.sha256_bytes(
                    body_path.read_bytes())
                if reread != sha:
                    raise cache.CacheError(
                        f"response checksum verification failed for "
                        f"{ref}")
                kjv_cache.mark_verified(ref, sha)
            # D-K1: the display name is the module's own
            # representation, derived from the file (cached or
            # fresh); canonical identity stays the registry
            # book_id. Verified fail-closed before parsing.
            display_name = ingest_kjv.derive_display_name(body)
            _verify_kjv_display_name(
                display_name, book, registry.books,
                aliased=book_id in KJV_MODULE_KEY_ALIASES)
            records = ingest_kjv.parse_raw_book(body, display_name,
                                                book_id)
        except StageError:
            raise
        except Exception as exc:
            raise StageError(f"S1 kjv1769 book {book_id}: {exc}") from exc
        kjv_books[book_id] = records
        stats = ingest_kjv.book_statistics(records)
        for key in ("verses", "words", "empty_words", "split_words",
                    "u2019_surfaces", "untagged_elements"):
            kjv_stats[key] += stats[key]
        _persist_ir(ir_root, f"kjv1769/{book_id}.json", records,
                    "ir.kjv1769")
    kjv_cache.save()
    mismatches = ingest_kjv.crosscheck(
        {bid: recs for bid, recs in kjv_books.items()})
    ir["kjv1769"] = {"books": kjv_books, "stats": kjv_stats,
                     "crosscheck_mismatches": mismatches,
                     "cache": kjv_cache}
    _reconcile("kjv1769",
               {"books": len(kjv_books),
                "verses": kjv_stats["verses"],
                "words": kjv_stats["words"],
                "empty_words": kjv_stats["empty_words"],
                "split_words": kjv_stats["split_words"],
                "u2019_surfaces": kjv_stats["u2019_surfaces"]},
               baselines.get("kjv1769", {}))

    # -- wlc (OSHB; book-file bridge) ----------------------------------
    zip_path = asset_root / "oshb" / "OSHB-v.2.2.zip"
    book_ids = {b["book_id"] for b in registry.books}
    ot_ids = {b["book_id"] for b in registry.ot_books()}
    file_by_book = {}
    with zipfile.ZipFile(zip_path) as zf:
        for name in sorted(zf.namelist()):
            base = name.split("/")[-1]
            if (not base.endswith(".xml") or name.startswith("__MACOSX")
                    or base == "VerseMap.xml"):
                continue
            text = zf.read(name).decode("utf-8")
            m = _VERSE_OSIS_RE.search(text)
            if not m:
                raise StageError(f"S1 wlc {base}: no verse osisID found")
            token = m.group(1)
            canonical = OSHB_OSIS_TOKEN_TO_BOOK_ID.get(token)
            if canonical is None:
                if token.upper() in book_ids:
                    canonical = token.upper()  # synthetic registries
                else:
                    raise StageError(
                        f"S1 wlc {base}: osisID book token {token!r} "
                        f"has no canonical mapping")
            if canonical in file_by_book:
                raise StageError(
                    f"S1 wlc: books {file_by_book[canonical][0]} and "
                    f"{base} both map to {canonical}")
            file_by_book[canonical] = (base, text, token)
    missing = sorted(ot_ids - set(file_by_book))
    if missing:
        raise StageError(f"S1 wlc: no book file for {missing}")

    wlc_words, wlc_morphemes = {}, {}
    wlc_stats = {"verses": 0, "words": 0, "morphemes": 0,
                 "note_elements_excluded": 0, "note_words_excluded": 0,
                 "missing_lemma": 0, "w_with_children": 0,
                 "seg_types": {}}
    for book in registry.ot_books():
        book_id = book["book_id"]
        base, text, token = file_by_book[book_id]
        try:
            words, morphs, stats = ingest_oshb.parse_book(
                text, registry, token.upper())
        except Exception as exc:
            raise StageError(f"S1 wlc book {book_id} ({base}): {exc}"
                             ) from exc
        # Canonical verse IDs (the bridge join; the ingester's own
        # foreign-book check has already guaranteed single-book files).
        prefix = token.upper() + "."
        for rec in words + morphs:
            rec["verse_id"] = book_id + "." + \
                rec["verse_id"][len(prefix):]
        wlc_words[book_id] = words
        wlc_morphemes[book_id] = morphs
        for key in ("verses", "words", "morphemes",
                    "note_elements_excluded", "note_words_excluded",
                    "missing_lemma", "w_with_children"):
            wlc_stats[key] += stats[key]
        for seg, n in stats["seg_types"].items():
            wlc_stats["seg_types"][seg] = \
                wlc_stats["seg_types"].get(seg, 0) + n
        _persist_ir(ir_root, f"wlc/{book_id}.words.json", words,
                    "ir.wlc.word")
        _persist_ir(ir_root, f"wlc/{book_id}.morphemes.json", morphs,
                    "ir.wlc.morpheme")
    ir["wlc"] = {"words": wlc_words, "morphemes": wlc_morphemes,
                 "stats": wlc_stats}
    _reconcile("wlc",
               {"books": len(wlc_words), "verses": wlc_stats["verses"],
                "words": wlc_stats["words"],
                "morphemes": wlc_stats["morphemes"],
                "note_elements_excluded":
                    wlc_stats["note_elements_excluded"],
                "note_words_excluded": wlc_stats["note_words_excluded"],
                "w_with_children": wlc_stats["w_with_children"]},
               baselines.get("wlc", {}))

    # -- sblgnt (MorphGNT) ----------------------------------------------
    mg_dir = asset_root / "morphgnt"
    sblgnt_books = {}
    mg_stats = {"verses": 0, "words": 0, "malformed_lines": 0}
    for fname in sorted(p.name for p in mg_dir.glob("*.txt")):
        text = (mg_dir / fname).read_text(encoding="utf-8")
        try:
            records, stats = ingest_morphgnt.parse_file(text, registry)
        except Exception as exc:
            raise StageError(f"S1 sblgnt file {fname}: {exc}") from exc
        if stats["malformed_lines"]:
            raise StageError(
                f"S1 sblgnt file {fname}: {stats['malformed_lines']} "
                f"malformed lines (hard error, never a silent skip)")
        for rec in records:
            sblgnt_books.setdefault(rec["verse_id"].split(".")[0], []) \
                .append(rec)
        mg_stats["verses"] += stats["verses"]
        mg_stats["words"] += stats["words"]
        mg_stats["malformed_lines"] += stats["malformed_lines"]
    nt_ids = {b["book_id"] for b in registry.nt_books()}
    unexpected = sorted(set(sblgnt_books) - nt_ids)
    if unexpected:
        raise StageError(f"S1 sblgnt: unexpected books {unexpected}")
    for book_id, records in sblgnt_books.items():
        _persist_ir(ir_root, f"sblgnt/{book_id}.json", records,
                    "ir.sblgnt")
    ir["sblgnt"] = {"books": sblgnt_books, "stats": mg_stats}
    _reconcile("morphgnt",
               {"books": len(sblgnt_books), "verses": mg_stats["verses"],
                "words": mg_stats["words"]},
               baselines.get("morphgnt", {}))

    # -- lexical (Greek Strong's; DR-4) ----------------------------------
    lex_path = asset_root / "strongs-dictionary-xml" \
        / "strongsgreek.xml"
    try:
        lexical, lex_stats = ingest_lexicon.parse(
            lex_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise StageError(f"S1 lexical: {exc}") from exc
    _persist_ir(ir_root, "lexical/strongs-greek.json", lexical,
                "ir.lexical")
    ir["lexical"] = {"records": lexical, "stats": lex_stats}
    _reconcile("lexical",
               # D-L2 correction (2026-12-26; discovered during
               # integrated verification): the filed lexical baseline
               # tracks entries AND no_headword; reporting only
               # entries reconciled the first against a None for the
               # second (the fixture baseline carried entries only,
               # masking the gap). Report the full stats block; the
               # reconciliation iterates the baseline's keys.
               {"entries": lex_stats.get("entries"),
                "headword_bearing": lex_stats.get("headword_bearing"),
                "no_headword": lex_stats.get("no_headword")},
               baselines.get("lexical", {}))

    # -- manifest population (counts + absence statistics) --------------
    rc = manifest["record_counts"]
    rc["kjv1769"] = {"books": len(kjv_books),
                     "verses": kjv_stats["verses"],
                     "words": kjv_stats["words"],
                     "empty_words": kjv_stats["empty_words"],
                     "split_words": kjv_stats["split_words"],
                     "u2019_surfaces": kjv_stats["u2019_surfaces"],
                     "crosscheck_verse_mismatches": len(mismatches)}
    rc["wlc"] = {"books": len(wlc_words), "verses": wlc_stats["verses"],
                 "words": wlc_stats["words"],
                 "morphemes": wlc_stats["morphemes"],
                 "note_elements_excluded":
                     wlc_stats["note_elements_excluded"],
                 "note_words_excluded": wlc_stats["note_words_excluded"],
                 "missing_lemma": wlc_stats["missing_lemma"],
                 "w_with_children": wlc_stats["w_with_children"],
                 "seg_types": dict(wlc_stats["seg_types"])}
    rc["morphgnt"] = {"books": len(sblgnt_books),
                      "verses": mg_stats["verses"],
                      "words": mg_stats["words"],
                      "malformed_lines": 0}
    rc["lexical"] = {"entries": lex_stats.get("entries"),
                     "headword_bearing":
                         lex_stats.get("headword_bearing"),
                     "no_headword": lex_stats.get("no_headword")}
    abs_ = manifest["absence_statistics"]
    for src, observed_books, observed_verses, baseline_key in (
            ("sblgnt", len(sblgnt_books), mg_stats["verses"],
             "morphgnt"),
            ("kjv1769", len(kjv_books), kjv_stats["verses"], "kjv1769"),
            ("wlc", len(wlc_words), wlc_stats["verses"], "wlc")):
        blk = abs_["kind1"][src]
        blk["expected_books"] = baselines.get(baseline_key, {}).get(
            "books")
        blk["observed_books"] = observed_books
        blk["expected_verses"] = baselines.get(baseline_key, {}).get(
            "verses")
        blk["observed_verses"] = observed_verses
        blk["missing"] = []
        blk["unexpected"] = []
    abs_["kind1"]["lexical"] = {
        "expected_books": 0, "observed_books": 0,
        "expected_verses": 0, "observed_verses": 0,
        "missing": [], "unexpected": [], "versemap_bounded": False}
    abs_["kind2"]["kjv1769"] = {
        "empty_elements": kjv_stats["empty_words"],
        "untagged_elements": kjv_stats["untagged_elements"]}
    abs_["kind2"]["wlc"] = {
        "null_lemma_elements": wlc_stats["missing_lemma"]}
    abs_["kind2"]["lexical"] = {
        "no_headword_entries": lex_stats.get("no_headword")}
    abs_["kind3"] = 0  # a failed book aborts before this manifest is
    # ever written; kind 3 (pipeline loss of provided material) is
    # therefore structurally zero for any completed build.

    # Corpus attestation surface set (decision-2 step 6).
    surfaces = set()
    for records in kjv_books.values():
        for rec in records:
            surfaces.update(tok for _ordinal, tok in
                            q10.split_orthographic_words(rec["surface"]))
    ir["kjv1769"]["corpus_surfaces"] = surfaces

    manifest["sources"]["kjv1769"]["acquisition_cache"] = \
        kjv_cache.manifest_block(
            "build-cache/acquisition/kjv1769.json")
    manifest["sources"]["kjv1769"]["module_body"]["retrieved"] = \
        date.today().isoformat()
    for src in ("sblgnt", "wlc", "strongs-dictionary-xml"):
        retrieved = manifest["sources"][src]["retrieved"]
        if isinstance(retrieved, dict):
            # sblgnt: the skeleton declares a per-file retrieval map.
            for fname in retrieved:
                retrieved[fname] = date.today().isoformat()
        else:
            manifest["sources"][src]["retrieved"] = \
                date.today().isoformat()
    manifest["sources"]["sblgnt"]["checksum_verification"] = "PASS"
    return ir


# ---------------------------------------------------------------------------
# S2 — alignment generation
# ---------------------------------------------------------------------------

def stage_s2(ir, registry, ir_root, manifest, q9_record_path,
             classification_dir=None):
    """S2: build both alignment families book by book under the
    decision-3 rule; persist the alignment IR; populate the manifest
    alignment counts. The Q9 fixing record must exist before the
    first book (plan S2 prerequisite; design §8.1).

    ``classification_dir``: when given, the S2 classification reports
    (the no-candidate run artifacts, design §3.4) are persisted there
    as ``<family>.json`` — run artifacts, never IR content — for S4
    consumption.

    IR freeze (design §3.1): on return, the IR under ``ir_root`` is
    complete and is never edited in place by later stages; a corrected
    build regenerates under a new run.
    """
    if not q9_record_path or not Path(q9_record_path).is_file():
        raise StageError(
            f"S2 prerequisite: Q9 tier-confidence fixing record not "
            f"found at {q9_record_path!r} — S2 cannot run before the "
            f"record is filed")
    index = join.DictionaryIndex(ir["lexical"]["records"])
    families = {
        "wlc-kjv1769": ("wlc", registry.ot_books()),
        "sblgnt-kjv1769": ("sblgnt", registry.nt_books()),
    }
    bundles = {}
    for family, (source_key, books) in families.items():
        per_book = {}
        stats = {"records": 0, "t1": 0, "t2": 0, "t2_groups": 0,
                 "t3": 0}
        all_records = []
        family_reports = []
        for book in books:
            book_id = book["book_id"]
            try:
                if source_key == "wlc":
                    source_words = ir["wlc"]["words"][book_id]
                else:
                    source_words = ir["sblgnt"]["books"][book_id]
                kjv_records = ir["kjv1769"]["books"][book_id]
                records, bstats, report = align.build_book(
                    family, book_id, kjv_records, source_words, index,
                    registry, q9_record_path=str(q9_record_path))
            except Exception as exc:
                raise StageError(
                    f"S2 {family} book {book_id}: {exc}") from exc
            per_book[book_id] = records
            all_records.extend(records)
            family_reports.extend(report)
            for key in ("t1", "t2", "t2_groups", "t3"):
                stats[key] += bstats[key]
            stats["records"] += len(records)
            _persist_ir(ir_root, f"alignments/{family}/{book_id}.json",
                        records, "ir.alignment")
        if classification_dir is not None:
            coverage.write_report(
                Path(classification_dir) / f"{family}.json",
                family_reports)
        bundles[family] = {"books": per_book, "stats": stats,
                           "records": all_records,
                           "source_key": source_key}
        manifest["record_counts"]["alignments"][family] = dict(stats)
    return bundles


# ---------------------------------------------------------------------------
# S3 — dataset output generation
# ---------------------------------------------------------------------------

# OD-1 v1 — the owner-approved lemma collision policy (U2 freeze
# record docs/TRANSLITERATION-freeze.md, owner decision 2026-12-24:
# accept the frozen transliterator's measured collision merges with
# explicit disclosure; the hard-stop alternative was presented and
# not chosen). Production application owner-approved 2026-12-29
# (Act C final-build assignment; decision record
# od1-lemma-merge-production-application): the scoped exception
# below implements that policy at the merge layer. The exception is
# precisely scoped — only divergences demonstrably caused by the
# frozen transliterator's documented collision behavior are accepted;
# the general lemma-merge integrity check is not weakened.
OD1_POLICY = ("OD-1 v1 — accept transliteration-derived lemma merges "
              "with disclosure (U2 freeze record "
              "docs/TRANSLITERATION-freeze.md, owner decision "
              "2026-12-24; production application owner-approved "
              "2026-12-29)")

OD1_SURFACE_SELECTION = ("first occurrence in canonical book-registry "
                         "order, then per-book reading order; "
                         "independent of filesystem, dictionary, and "
                         "JSON key ordering")

OD1_INVENTORY_ARTIFACT = "validation/od1-lemma-merge-inventory.json"


def _od1_merge_accepted(lid, variants, transliterator):
    """The precisely scoped OD-1 v1 exception test.

    A divergence under one lemma id is accepted only when it is
    demonstrably the frozen Greek transliterator's documented
    collision behavior: a Greek id whose every divergent variant
    surface transliterates, under the frozen transliterator, to the
    component already encoded in the id, with every variant's
    recorded transliteration field equal to that component. Anything
    else — any other language, any surface outside the
    transliterator's fold — is rejected and the general hard stop
    stands."""
    if transliterator is None or not lid.startswith("lemma.grc."):
        return False
    component = lid[len("lemma.grc."):]
    for surface, recorded_tr in variants:
        if recorded_tr != component:
            return False
        try:
            if transliterator(surface) != component:
                return False
        except translit.TransliterationError:
            return False
    return True


def _merge_lemmas(lang, per_book_lists, transliterator=None,
                  book_ids=None, od1_inventory=None):
    """Merge per-book lemma lists for one language. The same lemma_id
    across books is the same entity by contract; a divergent surface
    or transliteration under one id is a hard stop, never a silent
    first-wins.

    The single scoped exception (owner-approved OD-1 v1, 2026-12-24;
    production application 2026-12-29): Greek divergences that are
    demonstrably the frozen transliterator's documented collision
    behavior (``_od1_merge_accepted``) are accepted merges — the
    first-seen entity is retained (``per_book_lists`` arrives in
    canonical book-registry order, then each book's reading order, so
    selection never depends on filesystem, dictionary, or JSON key
    ordering) and the merge is recorded in ``od1_inventory``.
    ``book_ids`` (parallel to ``per_book_lists``) names the retaining
    book in the inventory. Divergences outside the approved class
    remain hard stops; the Hebrew and English paths pass no
    transliterator and keep the unchanged hard-stop behavior."""
    # Phase 1: the first entity per id and every distinct variant in
    # first-seen order (deterministic; no set or dict iteration).
    merged = {}
    variants = {}
    first_book = {}
    for i, lemmas in enumerate(per_book_lists):
        bid = book_ids[i] if book_ids is not None else None
        for lem in lemmas:
            lid = lem["lemma_id"]
            variant = (lem["surface"], lem.get("transliteration"))
            if lid not in merged:
                merged[lid] = lem
                first_book[lid] = bid
                variants[lid] = [variant]
            elif variant not in variants[lid]:
                variants[lid].append(variant)

    # Phase 2: every id carrying more than one variant diverges. The
    # OD-1 v1 class is accepted and inventoried; every other divergence
    # is the hard stop, reported exactly as before (the first variant
    # versus the first divergent variant).
    for lid in sorted(variants):
        if len(variants[lid]) < 2:
            continue
        if _od1_merge_accepted(lid, variants[lid], transliterator):
            if od1_inventory is not None:
                od1_inventory.append({
                    "lemma_id": lid,
                    "component": lid[len("lemma.grc."):],
                    "surface_count": len(variants[lid]),
                    "surfaces": sorted(s for s, _t in variants[lid]),
                    "retained_surface": merged[lid]["surface"],
                    "retained_transliteration":
                        merged[lid].get("transliteration"),
                    "retained_book": first_book[lid],
                })
            continue
        raise StageError(
            f"S3 lemma {lid} diverges across books "
            f"({variants[lid][0][0]!r} vs {variants[lid][1][0]!r})")
    return [merged[lid] for lid in sorted(merged)]


def _source_entity_map(morphemes_out):
    """(verse_id, position) -> source-side morpheme entity id, for
    the 1:1 source families (WLC, SBLGNT)."""
    table = {}
    for m in morphemes_out:
        key = (m["verse_id"], m["position"])
        if key in table:
            raise StageError(f"S3 duplicate source morpheme at {key}")
        table[key] = m["morpheme_id"]
    return table


def _element_position_from_word_id(word_id):
    """The KJV ingestion element position encoded in a derived
    morpheme's traceability pointer (design §9.2 item 3: every
    derived morpheme retains its source ingestion record —
    (source_id, verse_id, element position, word ordinal); the
    pointer's form is ``ids.word_id(verse_id, "kjv1769", element
    position)`` = ``<verse_id>.kjv1769.w<element position>``).

    The same parse the established E2E harness uses: the element
    position is recovered through the pointer, never inferred from
    the contiguous morpheme-ID counter (design §9.2 item 5: the
    counter is an identifier scheme that empty elements and
    multi-token Q10 splits shift away from element positions)."""
    head, sep, tail = word_id.rpartition(".")
    if not sep or not tail.startswith("w") or not tail[1:].isdigit():
        raise StageError(
            "S3 derived morpheme word_id pointer is not of the "
            "ingestion-element form <verse>.kjv1769.w<element "
            f"position>: {word_id!r}")
    return int(tail[1:])


def _target_entity_map(morphemes_out):
    """(verse_id, ingestion element position) -> the element's
    complete derived morpheme entity IDs, ordered by word ordinal.

    Design §9.2 item 3: alignment IR records' ``target_refs`` point
    to ingestion element records; S3 maps (element position + word
    ordinal) -> derived morpheme entity ID. Design §9.3 / O-1
    (owner-approved cardinality): the target side of an expanded
    alignment is the element's FULL span — the E2E harness mapping
    semantics, reused here unchanged.

    Element position is recovered through each morpheme's
    traceability pointer (``word_id``), never from the contiguous
    morpheme-ID counter: keying by the counter was the Act C
    target-space defect (owner-approved correction 2026-12-29) — it
    mis-bound 208,679 of 246,548 confirmed alignment records and
    truncated 24,651 spans on the real corpus. The source-side maps
    are unaffected: WLC and SBLGNT morphemes are 1:1 with words and
    inherit word positions."""
    table = {}
    for m in morphemes_out:
        element = _element_position_from_word_id(m["word_id"])
        table.setdefault((m["verse_id"], element), []).append(m)
    return {key: [m["morpheme_id"] for m in
                  sorted(val, key=lambda m: m["position_in_word"])]
            for key, val in table.items()}


def _reconcile_target_bindings(family, ir_records, target_map,
                               kjv_morphemes):
    """The build-time binding reconciliation (owner-approved
    2026-12-29, Act C target-space defect correction).

    For every confirmed (T1/T2) alignment record: each target ref
    must resolve, via the element-position map, to the referenced
    ingestion element's COMPLETE derived morpheme span, in
    word-ordinal order — the expected spans are computed
    independently, from the emitted morpheme population's
    traceability pointers. Empty or incomplete mappings, cross-
    element bindings, and ordering violations are hard stops naming
    the exact record, the element, and expected versus actual. The
    reconciliation fails closed BEFORE any alignment emission can
    accept corrupt output as complete (the reference validator
    cannot see this class: a mis-bound reference exists and
    resolves). Existing hard stops are unchanged."""
    by_id = {m["morpheme_id"]: m for m in kjv_morphemes}
    expected = {}
    for m in kjv_morphemes:
        element = _element_position_from_word_id(m["word_id"])
        expected.setdefault((m["verse_id"], element), []).append(m)
    for members in expected.values():
        members.sort(key=lambda m: m["position_in_word"])
    expected_ids = {key: [m["morpheme_id"] for m in members]
                    for key, members in expected.items()}

    for rec in ir_records:
        if rec["tier"] not in ("T1", "T2"):
            continue   # T3 is never emitted — no output to reconcile
        verse = rec["verse_id"]
        for ref in rec["target_refs"]:
            element = ref["position"]
            key = (verse, element)
            actual = target_map.get(key)
            want = expected_ids.get(key)
            if not actual:
                raise StageError(
                    f"S3 alignment {rec['alignment_id']} ({family}) "
                    f"target element {key} resolves to no derived "
                    f"morpheme — a confirmed alignment requires the "
                    f"element's full span")
            if want is None or actual != want:
                raise StageError(
                    f"S3 alignment {rec['alignment_id']} ({family}) "
                    f"target element {key} does not resolve to the "
                    f"element's complete derived morpheme span: "
                    f"expected {want!r}, actual {actual!r}")
            ords = []
            for mid in actual:
                m = by_id.get(mid)
                if m is None:
                    raise StageError(
                        f"S3 alignment {rec['alignment_id']} "
                        f"({family}) target morpheme {mid} does not "
                        f"exist in the emitted kjv1769 morpheme "
                        f"population")
                owner_element = _element_position_from_word_id(
                    m["word_id"])
                if owner_element != element:
                    raise StageError(
                        f"S3 alignment {rec['alignment_id']} "
                        f"({family}) cross-element binding: target "
                        f"morpheme {mid} belongs to element "
                        f"{owner_element}, not the referenced "
                        f"element {element}")
                ords.append(m["position_in_word"])
            if ords != sorted(ords):
                raise StageError(
                    f"S3 alignment {rec['alignment_id']} ({family}) "
                    f"target span for element {key} is not in "
                    f"word-ordinal order: {ords!r}")


def stage_s3(repo_root, asset_root, ir, alignment_bundles, registry,
             out_root, manifest, validation_dir=None):
    """S3: generate the dataset output tree (dataset.json last) and
    run the structural-tier gate over the full dataset root.

    The frozen Greek transliterator is wired here — the only
    production consumption points (U2 freeze record): the lemma-id
    derivation in ``morphemes``, and the lemma merge layer, which
    applies the owner-approved OD-1 v1 collision policy (only the
    transliterator's documented collision class is accepted, with
    disclosure and a recorded merge inventory; every other divergence
    remains a hard stop). The Hebrew transliterator is never consumed
    (OD-3); Hebrew lemma identity stays on the §8.2 OSHB-attribute
    path inside ``morphemes``.
    """
    repo_root = Path(repo_root)
    out_root = Path(out_root)
    contract = morphemes.EnglishLemmaContract.load(
        repo_root / DECISION_2_TABLE, repo_root / DECISION_2_RULES)
    surfaces = ir["kjv1769"]["corpus_surfaces"]

    families_out = {}   # text_id -> list of (book_id, words, morphemes)
    lemma_lists = {"heb": [], "grc": [], "eng": []}
    # Parallel book-id lists (canonical registry order): the merge
    # inventory names the book retaining each merged lemma surface.
    lemma_book_ids = {"heb": [], "grc": [], "eng": []}

    # -- wlc family ------------------------------------------------------
    partitions = []
    for book in registry.ot_books():
        book_id = book["book_id"]
        aligns_by_verse = {}
        for rec in alignment_bundles["wlc-kjv1769"]["books"][book_id]:
            aligns_by_verse.setdefault(rec["verse_id"], []).append(rec)
        words, morphs, lemmas, _obs = morphemes.build_family(
            "wlc", ir["wlc"]["words"][book_id],
            ir["wlc"]["morphemes"][book_id], aligns_by_verse)
        partitions.append((book_id, words, morphs))
        lemma_lists["heb"].append(lemmas)
        lemma_book_ids["heb"].append(book_id)
    families_out["wlc"] = partitions
    emit.emit_family(out_root, "wlc", partitions)

    # -- sblgnt family (frozen transliterator wired) ----------------------
    partitions = []
    for book in registry.nt_books():
        book_id = book["book_id"]
        words, morphs, lemmas, _obs = morphemes.build_family(
            "sblgnt", ir["sblgnt"]["books"][book_id],
            transliterator=translit.greek_transliterate)
        partitions.append((book_id, words, morphs))
        lemma_lists["grc"].append(lemmas)
        lemma_book_ids["grc"].append(book_id)
    families_out["sblgnt"] = partitions
    emit.emit_family(out_root, "sblgnt", partitions)

    # -- kjv1769 family (decision-2 contract + approved additive stack) --
    # Owner-authorized 2026-12-28 (bounded canonical English lemma
    # emission integration): the additive resolution stack runs once,
    # corpus-wide, before family construction. Precedence is explicit
    # and deterministic (unresolved.build_resolution_stack): frozen
    # Decision-2 (applied per token inside _build_kjv, never
    # overridden) > deterministic extension > class-gated mechanism
    # dispositions. Protected, pending, judgment, and abstained
    # tokens get no stack entry — emission preserves the honest null.
    lexicon = external_lexicon.ExternalLexicon.load(
        repo_root / EXTERNAL_LEXICON,
        expected_sha256=EXTERNAL_LEXICON_SHA256)
    stack = unresolved.build_resolution_stack(
        ir["kjv1769"]["books"], contract, surfaces,
        unresolved.load_adjudications(
            repo_root / "scripts/obd/assets/unresolved-adjudications.json"),
        lexicon=lexicon)
    partitions = []
    for book in registry.books:
        book_id = book["book_id"]
        words, morphs, lemmas, _obs = morphemes.build_family(
            "kjv1769", ir["kjv1769"]["books"][book_id],
            english_contract=contract, corpus_surfaces=surfaces,
            additive_stack=stack)
        partitions.append((book_id, words, morphs))
        lemma_lists["eng"].append(lemmas)
        lemma_book_ids["eng"].append(book_id)
    families_out["kjv1769"] = partitions
    emit.emit_family(out_root, "kjv1769", partitions)

    # -- lemmas ------------------------------------------------------------
    # OD-1 v1 (owner decision 2026-12-24; production application
    # owner-approved 2026-12-29): the Greek merge accepts only the
    # frozen transliterator's documented collision class, with the
    # complete merge inventory recorded as a validation artifact;
    # every other divergence remains a hard stop. The Hebrew and
    # English merges pass no transliterator: unchanged hard-stop
    # behavior (the Hebrew lemma-type encoding correction — decision
    # heb-lemma-type-encoding, 2026-12-29 — made that path
    # collision-free at the source-attribute layer).
    od1_inventory = []
    merged_lemmas = {
        "heb": _merge_lemmas("heb", lemma_lists["heb"],
                             book_ids=lemma_book_ids["heb"]),
        "grc": _merge_lemmas("grc", lemma_lists["grc"],
                             transliterator=translit.greek_transliterate,
                             book_ids=lemma_book_ids["grc"],
                             od1_inventory=od1_inventory),
        "eng": _merge_lemmas("eng", lemma_lists["eng"],
                             book_ids=lemma_book_ids["eng"]),
    }
    for lang in ("heb", "grc", "eng"):
        emit.emit_lemmas(out_root, lang, merged_lemmas[lang])

    # The merge disclosure block: S4 reports it honestly from the
    # manifest (the persisted S3→S4 carrier, design §10.1 pattern).
    # The reconciliation is corpus-wide and exact — the CF-1/OD-1
    # measurement basis (distinct source lemma surfaces against the
    # frozen transliterator's components), not just the merge-layer
    # view: the merge layer only ever sees cross-book collisions,
    # because within-book collisions are collapsed by the family
    # construction's per-book first-wins (existing behavior; the same
    # accepted mapping behavior OD-1 covers — the review's
    # "first surface silently wins").
    #
    #   distinct source surfaces
    #     = emitted entities + absorbed surfaces
    #   absorbed = absorbed at the merge layer (inventoried below)
    #            + absorbed within book (family construction)
    merged_surfaces_away = sum(entry["surface_count"] - 1
                               for entry in od1_inventory)
    grc_components = {}
    for book in registry.nt_books():
        for w in ir["sblgnt"]["books"][book["book_id"]]:
            lem = w["lemma"]
            comp = translit.greek_transliterate(lem)
            bucket = grc_components.setdefault(comp, [])
            if lem not in bucket:
                bucket.append(lem)
    grc_distinct = sum(len(v) for v in grc_components.values())
    grc_colliding = sum(1 for v in grc_components.values()
                        if len(v) > 1)
    grc_absorbed = sum(len(v) - 1 for v in grc_components.values()
                       if len(v) > 1)
    if len(merged_lemmas["grc"]) + grc_absorbed != grc_distinct:
        raise StageError(
            "S3 Greek lemma merge reconciliation failed: emitted "
            f"{len(merged_lemmas['grc'])} + absorbed {grc_absorbed} "
            f"!= distinct source surfaces {grc_distinct}")
    manifest["lemma_merges"] = {
        "policy": OD1_POLICY,
        "surface_selection": OD1_SURFACE_SELECTION,
        "by_language": {
            lang: {
                "emitted_entities": len(merged_lemmas[lang]),
                "merged_components": (len(od1_inventory)
                                      if lang == "grc" else 0),
                "surfaces_merged_away": (merged_surfaces_away
                                         if lang == "grc" else 0),
            }
            for lang in ("heb", "grc", "eng")
        },
        "greek_corpus_wide_reconciliation": {
            "distinct_source_surfaces": grc_distinct,
            "emitted_entities": len(merged_lemmas["grc"]),
            "colliding_components": grc_colliding,
            "surfaces_absorbed": grc_absorbed,
            "absorbed_at_merge_layer_components": len(od1_inventory),
            "absorbed_at_merge_layer_surfaces": merged_surfaces_away,
            "absorbed_within_book_surfaces":
                grc_absorbed - merged_surfaces_away,
            "measurement_basis": "S1/S2-persisted IR surfaces against "
                                 "the frozen transliterator's "
                                 "components (the CF-1 measurement "
                                 "basis); deterministic, no clock",
        },
    }

    # -- alignments (entity maps from the emitted morpheme population) -----
    out_morphemes = {}
    for text_id, partitions_ in families_out.items():
        out_morphemes[text_id] = [m for _b, _w, ms in partitions_
                                  for m in ms]
    source_maps = {
        "wlc-kjv1769": _source_entity_map(out_morphemes["wlc"]),
        "sblgnt-kjv1769": _source_entity_map(out_morphemes["sblgnt"]),
    }
    target_map = _target_entity_map(out_morphemes["kjv1769"])
    # Build-time binding reconciliation (owner-approved 2026-12-29,
    # Act C target-space defect correction): fail closed BEFORE any
    # alignment emission can accept a corrupt binding — every
    # confirmed record's target refs must resolve, via the
    # element-position map, to the referenced ingestion element's
    # complete derived morpheme span in word-ordinal order.
    for family, bundle in alignment_bundles.items():
        _reconcile_target_bindings(family, bundle["records"],
                                   target_map,
                                   out_morphemes["kjv1769"])
    alignment_counts = {}
    for family, bundle in alignment_bundles.items():
        maps = {"source_entity":
                    lambda verse, pos, _m=source_maps[family]:
                    _m[(verse, pos)],
                "target_entities":
                    lambda verse, pos, _t=target_map:
                    _t.get((verse, pos), [])}
        _path, count = emit.emit_alignments(
            out_root, family, bundle["records"], maps, registry)
        alignment_counts[family] = count

    # -- core tables + dataset last -----------------------------------------
    verse_ids = set()
    for records in ir["sblgnt"]["books"].values():
        verse_ids.update(r["verse_id"] for r in records)
    for words in ir["wlc"]["words"].values():
        verse_ids.update(r["verse_id"] for r in words)
    for records in ir["kjv1769"]["books"].values():
        verse_ids.update(r["verse_id"] for r in records)
    emit.emit_core_tables(out_root, registry, SOURCES_RECORDS,
                          verse_ids, ir["lexical"]["records"])
    emit.emit_dataset_metadata(out_root)
    # In-band license declaration (license-model decision 2026-08-07):
    # the emitted dataset descriptor carries dataset_license so the
    # dataset self-declares CC BY-SA 4.0. dataset.json is excluded from
    # content_digest, so this adds no linguistic content and does not
    # move the digest.
    ds_path, digest = emit.finalize_dataset(
        out_root, dataset_license=manifest_mod.DATASET_LICENSE)

    # -- resolution-stack audit report (validation artifact, never
    # into the IR; deterministic, no clock) --------------------------------
    if validation_dir is not None:
        report = {
            "stage": "s3-resolution-stack",
            "precedence": ["frozen-decision-2", "extension",
                           "mechanism-dispositions"],
            "summary": stack["summary"],
            "by_token": stack["by_token"],
            "population_decisions": stack["decisions"],
            "mechanism_dispositions": stack["dispositions"],
        }
        Path(validation_dir).mkdir(parents=True, exist_ok=True)
        (Path(validation_dir) / "resolution-stack-report.json") \
            .write_text(json.dumps(report, indent=1,
                                   ensure_ascii=False,
                                   sort_keys=True) + "\n",
                        encoding="utf-8")

        # -- OD-1 v1 lemma-merge inventory (validation artifact;
        # deterministic, no clock; zero merges is recorded as zero) --
        inventory_doc = {
            "stage": "s3-lemma-merge",
            "policy": OD1_POLICY,
            "surface_selection": OD1_SURFACE_SELECTION,
            "summary": {
                "merged_components": len(od1_inventory),
                "surfaces_merged_away": merged_surfaces_away,
            },
            # The corpus-wide reconciliation (CF-1/OD-1 measurement
            # basis): the merge-layer view above only covers
            # cross-book collisions; within-book collapses happen at
            # family construction and are disclosed here too.
            "corpus_wide_reconciliation":
                manifest["lemma_merges"]
                ["greek_corpus_wide_reconciliation"],
            # Sorted by lemma_id (phase 2 iterates sorted ids).
            "merges": od1_inventory,
        }
        (Path(validation_dir) / "od1-lemma-merge-inventory.json") \
            .write_text(json.dumps(inventory_doc, indent=1,
                                   ensure_ascii=False,
                                   sort_keys=True) + "\n",
                        encoding="utf-8")
        manifest["lemma_merges"]["inventory_artifact"] = \
            OD1_INVENTORY_ARTIFACT

    # -- structural-tier gate (plan S3 validation) ---------------------------
    docs = stage_s3_structural_tier(repo_root, asset_root, ir,
                                    alignment_bundles, out_root,
                                    manifest,
                                    run_directory=validation_dir)
    return {"output_root": str(out_root), "dataset": str(ds_path),
            "content_digest": digest, "alignment_counts":
            alignment_counts, "validation_docs": docs,
            "resolution_stack": stack["summary"]}


def stage_s3_structural_tier(repo_root, asset_root, ir,
                             alignment_bundles, out_root, manifest,
                             run_directory=None):
    """The §10.2 checks that form the S3 structural tier, plus the
    serialization and WLC-invariant gates. Returns the results docs
    (raises ``ValidationFailure`` on any FAIL — hard stop 3). Results
    are archived to ``run_directory`` when given (never into the IR).
    """
    out_root = Path(out_root)

    def load(rel):
        return json.loads((out_root / rel).read_text(encoding="utf-8"))

    out_words = {t: load(f"texts/{lang}/{t}/words.json")
                 for t, lang in (("wlc", "heb"), ("sblgnt", "grc"),
                                 ("kjv1769", "eng"))}
    out_morphemes = {t: load(f"texts/{lang}/{t}/morphemes.json")
                     for t, lang in (("wlc", "heb"), ("sblgnt", "grc"),
                                     ("kjv1769", "eng"))}
    out_alignments = {fam: load(f"alignments/{fam}.json")
                      for fam in alignment_bundles}

    ir_books = {}
    for text_id, books in (("wlc", ir["wlc"]["words"]),
                           ("sblgnt", ir["sblgnt"]["books"]),
                           ("kjv1769", ir["kjv1769"]["books"])):
        for book_id, records in books.items():
            for rec in records:
                ir_books.setdefault((text_id, rec["verse_id"]), set()) \
                    .add(rec["position"])
    ir_index = {(text_id, rec["verse_id"], rec["position"])
                for text_id, books in (("wlc", ir["wlc"]["words"]),
                                       ("sblgnt", ir["sblgnt"]["books"]),
                                       ("kjv1769",
                                        ir["kjv1769"]["books"]))
                for records in books.values() for rec in records}
    all_ir_alignments = [r for b in alignment_bundles.values()
                         for r in b["records"]]
    all_out_morphemes = [m for ms in out_morphemes.values()
                         for m in ms]
    all_out_words = [w for ws in out_words.values() for w in ws]

    # Independent recount from the IR bundle (not from the manifest
    # the same run populated).
    actual_counts = {
        "morphgnt": {"books": len(ir["sblgnt"]["books"]),
                     "verses": ir["sblgnt"]["stats"]["verses"],
                     "words": ir["sblgnt"]["stats"]["words"],
                     "malformed_lines":
                         ir["sblgnt"]["stats"]["malformed_lines"]},
        "kjv1769": {
            "books": len(ir["kjv1769"]["books"]),
            "verses": ir["kjv1769"]["stats"]["verses"],
            "words": ir["kjv1769"]["stats"]["words"],
            "empty_words": ir["kjv1769"]["stats"]["empty_words"],
            "split_words": ir["kjv1769"]["stats"]["split_words"],
            "u2019_surfaces": ir["kjv1769"]["stats"]["u2019_surfaces"],
            "crosscheck_verse_mismatches":
                len(ir["kjv1769"]["crosscheck_mismatches"])},
        "wlc": {"books": len(ir["wlc"]["words"]),
                "verses": ir["wlc"]["stats"]["verses"],
                "words": ir["wlc"]["stats"]["words"],
                "morphemes": ir["wlc"]["stats"]["morphemes"],
                "note_elements_excluded":
                    ir["wlc"]["stats"]["note_elements_excluded"],
                "note_words_excluded":
                    ir["wlc"]["stats"]["note_words_excluded"],
                "missing_lemma": ir["wlc"]["stats"]["missing_lemma"],
                "w_with_children": ir["wlc"]["stats"]["w_with_children"],
                "seg_types": ir["wlc"]["stats"]["seg_types"]},
        "lexical": {"entries": ir["lexical"]["stats"]["entries"],
                    "headword_bearing":
                        ir["lexical"]["stats"]["headword_bearing"],
                    "no_headword": ir["lexical"]["stats"]["no_headword"]},
        "alignments": {fam: dict(b["stats"])
                       for fam, b in alignment_bundles.items()},
    }
    checks = [
        lambda: validate.check_manifest_verification(
            manifest, asset_root, harness.verify_against,
            repo_root=repo_root),
        lambda: validate.check_record_counts(actual_counts, manifest),
        lambda: validate.check_referential_integrity(
            ir_books, {"alignments": {
                fam: b["records"] for fam, b
                in alignment_bundles.items()}}),
        lambda: validate.check_wlc_invariants(
            [w for ws in ir["wlc"]["words"].values() for w in ws],
            [m for ms in ir["wlc"]["morphemes"].values()
             for m in ms]),
        lambda: validate.check_alignment_contract(all_ir_alignments),
        lambda: validate.check_strongs_and_kind2(
            [r for rs in ir["kjv1769"]["books"].values()
             for r in rs]),
        lambda: validate.check_provenance(
            all_out_words, all_out_morphemes, ir_index,
            {"wlc", "sblgnt", "kjv1769"}),
        lambda: validate.check_kjv_derivation(
            [r for rs in ir["kjv1769"]["books"].values()
             for r in rs],
            out_morphemes["kjv1769"], all_ir_alignments),
        lambda: validate.check_serialization(out_root),
        lambda: validate.check_p1_provenance(all_out_morphemes),
        lambda: validate.check_spec_validation(
            repo_root, out_root,
            "the recorded pre-existing sources.json baseline is "
            "history (Q8); existing errors are never carried into a "
            "passing tier",
            run_directory=run_directory),
    ]
    member_docs = validate.run(checks, run_directory=run_directory)
    tier = validate.check_structural_tier(out_root, member_docs)
    return member_docs + [tier]


# ---------------------------------------------------------------------------
# S4 — corpus validation and coverage reporting
# ---------------------------------------------------------------------------

def stage_s4(repo_root, ir_root, manifest, *, classification_dir,
             reports_dir, baselines=None):
    """S4: the designed-absence registry and the coverage report
    (design §3.4, §10.3; plan S4).

    Consumes the persisted S0–S3 artifacts only — the manifest, the
    IR tree, and the S2 classification reports — and recomputes
    nothing from source assets. Writes both run artifacts to
    ``reports_dir`` (never into the IR, design §10.1) and runs the
    §10.2 item-10 gate (kind-3 = 0; every registry entry names its
    class and governing record — a FAIL is hard stop 3). Gaps
    (unaccounted KJV elements) are reported, never silently dropped.

    Returns the summary with the artifact paths, the gate doc, and
    the coverage document.
    """
    classification_by_family = coverage.load_classification_reports(
        classification_dir)
    registry_doc = coverage.build_registry(classification_by_family)
    gate_doc = coverage.check_absence_rules(manifest, registry_doc)
    coverage_doc = coverage.build_coverage_report(
        repo_root, ir_root, manifest, classification_by_family,
        registry_doc, baselines=baselines)

    reports_dir = Path(reports_dir)
    registry_path = reports_dir / "designed-absence-registry.json"
    coverage_path = reports_dir / "coverage-report.json"
    coverage.write_report(registry_path, registry_doc)
    coverage.write_report(coverage_path, coverage_doc)
    return {
        "registry": str(registry_path),
        "coverage": str(coverage_path),
        "gate_doc": gate_doc,
        "coverage_doc": coverage_doc,
        "registry_doc": registry_doc,
    }


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def run_build(repo_root, asset_root, out_root, *, ir_root=None,
              manifest_path=None, q9_record_path=None, sword_path=None,
              fetch=None, tool_probe=None, pins=None, baselines=None,
              registry_sha256=None, require_clean=True):
    """Run the S0→S4 entry sequence (design §2.1) end to end.

    ``out_root`` is the dataset root; the IR tree, build manifest, and
    acquisition cache live under the build root (``out_root``'s
    parent) per the manifest's declared locations. ``out_root`` must
    carry the maintained core files (``core/books.json``,
    ``core/sources.json``) — in production the dataset root is
    ``data/``, where they are maintained; the build reads, never
    writes, maintained files. The contract is enforced at entry
    (2027-01-01 build-abort lesson: an unseeded root aborted only at
    the final spec-validation tier, after the full acquisition).
    Returns the S3 summary with the manifest attached.
    """
    repo_root = Path(repo_root)
    out_root = Path(out_root)
    build_root = out_root.parent
    ir_root = Path(ir_root) if ir_root else build_root / "ir"
    manifest_path = Path(manifest_path) if manifest_path else \
        build_root / "build-manifest.json"

    # Seeded-root contract, enforced at entry: the maintained core
    # files must be present before any acquisition work, and the
    # dataset root's registry copy must carry the pinned checksum —
    # a drifted copy is a hard stop, never silently absorbed.
    for maintained in ("core/books.json", "core/sources.json"):
        if not (out_root / maintained).is_file():
            raise StageError(
                f"dataset root {out_root} is missing maintained file "
                f"{maintained} — seed the dataset root from the "
                f"repository's data/core/ before building")
    harness.verify_against(
        out_root / "core" / "books.json",
        registry_sha256 or
        manifest_mod.BASELINES["book_registry"]["sha256"],
        "data/core/books.json (dataset root copy)")

    manifest, context = stage_s0(
        repo_root, asset_root, pins=pins, registry_sha256=registry_sha256,
        tool_probe=tool_probe, sword_path=sword_path,
        require_clean=require_clean)

    registry_path = repo_root / "data" / "core" / "books.json"
    from . import books as books_mod
    registry = books_mod.BookRegistry.load(registry_path)

    ir = stage_s1(repo_root, asset_root, registry, ir_root, build_root,
                  manifest, baselines=baselines, fetch=fetch,
                  sword_path=sword_path)
    classification_dir = build_root / "reports" / "classification"
    bundles = stage_s2(ir, registry, ir_root, manifest,
                       q9_record_path,
                       classification_dir=classification_dir)
    summary = stage_s3(repo_root, asset_root, ir, bundles, registry,
                       out_root, manifest,
                       validation_dir=build_root / "validation")
    s4 = stage_s4(repo_root, ir_root, manifest,
                  classification_dir=classification_dir,
                  reports_dir=build_root / "reports",
                  baselines=baselines)
    summary["s4"] = {"registry": s4["registry"],
                     "coverage": s4["coverage"],
                     "gate_doc": s4["gate_doc"]}

    # Final manifest population (repo identity, tools, pins).
    manifest["generated_by"]["project_repo_commit"] = \
        _git(repo_root, "rev-parse", "HEAD")
    manifest["generated_by"]["branch"] = \
        _git(repo_root, "branch", "--show-current")
    version_file = repo_root / "VERSION"
    manifest["generated_by"]["version_file"] = \
        version_file.read_text(encoding="utf-8").strip()
    manifest["generated_by"]["python"] = sys.version.split()[0]
    manifest["generated_by"]["diatheke"] = context["diatheke_version"]
    manifest["generated_by"]["sword"] = context["sword_version"]
    manifest["book_registry"]["commit"] = _git(
        repo_root, "log", "-1", "--format=%H", "--",
        "data/core/books.json")
    for entry in manifest["generated_by"]["scripts"]:
        entry["sha256"] = harness.sha256_file(
            repo_root / entry["path"])
    align_sha = harness.sha256_file(repo_root / "scripts/obd/align.py")
    manifest["configuration"]["alignment"]["candidate_rules"] = \
        f"scripts/obd/align.py@{align_sha}"
    for fname, sha in ((f, harness.sha256_file(
            Path(asset_root) / "morphgnt" / f))
            for f in context["morphgnt_files"]):
        manifest["sources"]["sblgnt"]["file_sha256"][fname] = sha
        manifest["sources"]["sblgnt"]["retrieved"][fname] = \
            date.today().isoformat()

    missing = manifest_mod.validate_skeleton(manifest)
    if missing:
        raise StageError("final manifest structurally incomplete: "
                         + ", ".join(missing))
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    summary["manifest"] = str(manifest_path)
    summary["ir_root"] = str(ir_root)
    return summary


def compare_two_builds(build_a_root, build_b_root, clock_instants,
                       manifest_a=None, manifest_b=None):
    """S5 entry: the double-build comparison (plan S5). Two full
    builds at distinct representable clock instants; the comparison
    table is ``repro.compare_builds`` — a mismatch fails, never
    tunes.

    ``manifest_a``/``manifest_b`` are loaded build-manifest JSON
    objects (or None) — the CLI boundary (``obd_build.cmd_repro``)
    loads the manifest files; paths are never passed through."""
    from . import repro
    return repro.compare_builds(build_a_root, build_b_root,
                                clock_instants,
                                manifest_a=manifest_a,
                                manifest_b=manifest_b)