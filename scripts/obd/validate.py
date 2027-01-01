"""Production validator — the §10.2 check inventory (design §10).

``tools/validate.py`` remains the spec-validation reference (Act B
does not modify it); this module is the production validator: the
structural tier plus the streamed corpus validator's check logic.

Results documents (design §10.1, N-12): every check emits
``{check_id, description, status: PASS|FAIL|DISCLOSED, scope,
evidence}``, written to the **run directory, never into the IR**.
FAIL → build aborts at the failing stage (hard stop 3). DISCLOSED →
recorded finding requiring owner review before continuation (hard
stop 1). PASS → logged.

Check inventory (design §10.2; [REQ] items):

1.  manifest verification (input checksums and pins)
2.  record counts per family vs manifest targets
3.  referential integrity + group integrity + ID uniqueness +
    position contiguity
4.  WLC invariants 1–5 and safeguard-4 anomaly checks
5.  alignment contract (id format, tier enum, Q9 confidence,
    classification, chunk_anchor, group ⟺ T2, refs ≥ 1)
6.  strongs unconditional array-type; kind-2 flags (empty ⟺ surface "")
7.  provenance propagation (output → IR → manifest)
8.  KJV derivation (traceability, ID uniqueness, reconciliation with
    denominator)
9.  serialization conformance (§3.8)
10. absence rules (kind3 = 0; designed-absence registry)
11. spec validation via tools/validate.py with baseline disclosure
12. structural tier over the complete dataset root (binding)

Plus two contract-mandated checks outside the §10.2 numbering:

- ``p1-provenance`` — the P1 extension validation tier (delegated
  specification §1.5, "S3/S4 structural tier"): internal consistency,
  fail-closed segment concatenation, fixed-template byte equality,
  and non-repetition.
- ``q9-fixing-record`` — the validator-side existence assertion for
  the owner-approved Q9 fixing record referenced by the manifest
  (design §8.1: "The validator asserts the referenced record
  exists").

Structural-tier membership (item 12) follows the approved stage plan
S3 validation list: tools/validate.py plus referential integrity of
all foreign keys, duplicate and missing identifiers, position
contiguity and uniqueness, alignment integrity, provenance
propagation, and cross-layer consistency — mapped to checks 3, 5, 7,
8, 11 plus the delegated-spec §1.5 P1 tier (explicitly labeled
"S3/S4 structural tier"). "Cross-layer consistency" is read as the
IR↔output↔manifest traceability checks (7 and 8); the reading is
recorded in the Act B verification remediation report.
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from . import manifest as manifest_mod
from . import morphemes
from . import serialize

PASS, FAIL, DISCLOSED = "PASS", "FAIL", "DISCLOSED"

# IR alignment IDs: align.<VERSE>.<family>.<NNNN> — the ids.py
# generator zero-pads to 4 digits and widens deterministically
# beyond that ({rank:04d} never truncates), so the validator accepts
# four or more digits, never fewer.
_IR_ALIGNMENT_ID_RE = re.compile(
    r"^align\.[A-Z0-9]+\.\d+\.\d+\.(wlc|sblgnt)-kjv1769\.\d{4,}$")


def result(check_id, description, status, scope, evidence):
    return {"check_id": check_id, "description": description,
            "status": status, "scope": scope, "evidence": evidence}


# -- 1. manifest verification ------------------------------------------------

def check_manifest_verification(manifest, asset_root, verify_fn,
                                repo_root=None):
    """Re-verify every filed checksum pin against its declared root.
    Bare keys resolve against the asset store; ``repo:``-prefixed keys
    (repo-local build inputs, final-audit F-3) resolve against the
    project repo. A pin whose declared root is unavailable, or a
    checksum mismatch, aborts before parsing (hard-stop class 4) —
    never a silent skip."""
    evidence = []
    ok = True
    pins = manifest.get("_verification_pins", {})
    for relpath, expected in pins.items():
        if relpath.startswith(manifest_mod.REPO_PIN_PREFIX):
            if repo_root is None:
                ok = False
                evidence.append({"path": relpath, "status": "mismatch",
                                 "detail": "repo root not declared"})
                continue
            base = Path(repo_root)
            rel = relpath[len(manifest_mod.REPO_PIN_PREFIX):]
        else:
            base = Path(asset_root)
            rel = relpath
        try:
            verify_fn(base / rel, expected, relpath)
            evidence.append({"path": relpath, "status": "verified"})
        except Exception as exc:  # VerificationError and IO errors
            ok = False
            evidence.append({"path": relpath, "status": "mismatch",
                             "detail": str(exc)})
    return result("manifest-verification",
                  "input checksums and pins match",
                  PASS if ok else FAIL, "build inputs", evidence)


# -- 2. record counts ----------------------------------------------------------

def check_record_counts(actual_counts, manifest):
    """Family record counts vs the manifest record_counts targets."""
    evidence = []
    ok = True
    targets = manifest.get("record_counts", {})
    for family, target in targets.items():
        if family == "alignments":
            for fam, counts in target.items():
                actual = actual_counts.get("alignments", {}).get(fam, {})
                for key, want in counts.items():
                    got = actual.get(key)
                    good = (want == "<RUNTIME>") or (got == want)
                    ok = ok and good
                    evidence.append({"family": fam, "field": key,
                                     "target": want, "actual": got,
                                     "status": "ok" if good else "mismatch"})
        else:
            actual = actual_counts.get(family, {})
            for key, want in target.items():
                if key == "seg_types":
                    continue
                got = actual.get(key)
                good = (want == "<RUNTIME>") or (got == want)
                ok = ok and good
                evidence.append({"family": family, "field": key,
                                 "target": want, "actual": got,
                                 "status": "ok" if good else "mismatch"})
    return result("record-counts",
                  "record counts per family vs manifest targets",
                  PASS if ok else FAIL, "all families", evidence)


# -- 3. referential integrity ---------------------------------------------------

def check_referential_integrity(ir_books, output_entities):
    """Alignment refs resolve to ingestion records within the verse;
    group integrity; duplicate/missing identifiers; position
    contiguity and uniqueness.

    ``ir_books`` maps ``(source_id, verse_id)`` -> set of ingestion
    positions (supplied by the caller from the ingestion IR).

    Group-ID semantics (delegated specification §4.3; schema
    scoping rule): output alignment entities expanded from one IR
    relationship **legitimately share** one ``alignment_group_id``
    within their (verse, family) scope — repetition inside a scope is
    the contract, not a defect. The same group-ID string appearing in
    two different family scopes is a cross-scope collision (the
    ``agrp.<VERSE>`` prefix carries no family component), which is a
    defect.
    """
    errors = []

    index = ir_books
    for family, recs in output_entities.get("alignments", {}).items():
        for rec in recs:
            vid = rec["verse_id"]
            for side in ("source_refs", "target_refs"):
                for ref in rec.get(side, []):
                    positions = index.get((ref["source_id"], vid))
                    if positions is None or ref["position"] \
                            not in positions:
                        errors.append(f"unresolved {side[:-1]} ref in "
                                      f"{rec.get('alignment_id')}: {ref}")
            # Group integrity: uniform alignment_type/confidence.
            gid = rec.get("alignment_group_id")
            if gid is not None:
                members = [r for r in recs
                           if r.get("alignment_group_id") == gid]
                types = {r["alignment_type"] for r in members}
                confs = {json.dumps(r["confidence"]) for r in members}
                if len(types) > 1 or len(confs) > 1:
                    errors.append(f"group {gid} members disagree")

    # Identifier uniqueness across the run.
    seen_ids = set()
    for rec_list in output_entities.get("alignments", {}).values():
        for rec in rec_list:
            aid = rec.get("alignment_id")
            if aid in seen_ids and aid:
                errors.append(f"duplicate alignment_id: {aid}")
            seen_ids.add(aid)

    # Group-ID scope check: legitimate sharing inside one (verse,
    # family) scope; the same ID in two family scopes is a collision.
    group_scopes = {}
    for family, recs in output_entities.get("alignments", {}).items():
        for rec in recs:
            gid = rec.get("alignment_group_id")
            if gid is not None:
                group_scopes.setdefault(gid, set()).add(family)
    for gid, families in sorted(group_scopes.items()):
        if len(families) > 1:
            errors.append(f"cross-scope group id collision: {gid} in "
                          f"families {sorted(families)}")

    # Position contiguity/uniqueness per (verse, source) — ingestion.
    for (source_id, vid), positions in index.items():
        if not positions:
            errors.append(f"empty verse scope {vid}/{source_id}")
            continue
        expected = set(range(1, max(positions) + 1))
        if set(positions) != expected:
            errors.append(f"non-contiguous positions in {vid}/{source_id}")

    evidence = errors if errors else ["all references resolve"]
    return result("referential-integrity",
                  "refs resolve; group integrity; unique IDs; contiguous "
                  "positions",
                  PASS if not errors else FAIL, "all families", evidence)


# -- 4. WLC invariants -----------------------------------------------------------

def check_wlc_invariants(words, morphemes):
    """Invariants 1–5 + safeguard-4 anomaly checks (§3.3.3).

    1. every word has ≥1 morpheme; 2. morpheme_index contiguous 1..k;
    3. every morpheme's word_position resolves; 4. '/'-rejoin
    byte-equality; 5. orphan morphemes FAIL."""
    errors = []
    by_word = {}
    for m in morphemes:
        by_word.setdefault((m["verse_id"], m["word_position"]), []) \
            .append(m)
    word_index = {(w["verse_id"], w["position"]): w for w in words}
    for key, w in word_index.items():
        mors = by_word.get(key, [])
        if not mors:
            errors.append(f"invariant 1: word {key} has no morphemes")
            continue
        mors.sort(key=lambda r: r["morpheme_index"])
        if [r["morpheme_index"] for r in mors] != \
                list(range(1, len(mors) + 1)):
            errors.append(f"invariant 2: non-contiguous morpheme_index "
                          f"at {key}")
        rejoined = "/".join(r["surface"] for r in mors)
        if rejoined != w["surface"]:
            errors.append(f"invariant 4: round-trip failure at {key}")
    for key in by_word:
        if key not in word_index:
            errors.append(f"invariant 5: orphan morphemes at {key}")
    evidence = errors if errors else ["invariants 1–5 hold"]
    return result("wlc-invariants", "WLC invariants 1–5",
                  PASS if not errors else FAIL, "wlc", evidence)


# -- 5. alignment contract --------------------------------------------------------

def check_alignment_contract(records):
    """ID format; tier enum; confidence per Q9; classification present
    iff T3 (non-joining explanation); alignment_type; chunk_anchor on
    every record; group ⟺ T2; refs arrays ≥1 per side."""
    errors = []
    for rec in records:
        rid = rec.get("alignment_id", "")
        if not _IR_ALIGNMENT_ID_RE.match(rid):
            errors.append(f"{rid or '<missing>'}: bad IR alignment id")
        if rec.get("tier") not in ("T1", "T2", "T3"):
            errors.append(f"{rid}: bad tier {rec.get('tier')!r}")
        want_conf = 1.0 if rec.get("tier") in ("T1", "T2") else None
        if rec.get("confidence") != want_conf:
            errors.append(f"{rid}: confidence {rec.get('confidence')!r} "
                          f"violates Q9 mapping (want {want_conf!r})")
        if rec.get("tier") == "T3" and not rec.get("classification"):
            errors.append(f"{rid}: T3 without classification")
        if rec.get("tier") in ("T1", "T2") and rec.get("classification"):
            errors.append(f"{rid}: classification on confirmed record")
        if rec.get("alignment_type") != "translation":
            errors.append(f"{rid}: alignment_type != translation")
        anchor = rec.get("chunk_anchor")
        if not (isinstance(anchor, dict)
                and anchor.get("source_id") == "kjv1769"
                and isinstance(anchor.get("position"), int)):
            errors.append(f"{rid}: chunk_anchor missing/invalid")
        is_t2 = rec.get("tier") == "T2"
        if is_t2 != (rec.get("alignment_group_id") is not None):
            errors.append(f"{rid}: group ⟺ T2 violated")
        if not rec.get("source_refs") or not rec.get("target_refs"):
            errors.append(f"{rid}: empty refs array")
        for tagset in (rec.get("evidence", {}).get("strongs_tags"),):
            if not tagset:
                errors.append(f"{rid}: evidence.strongs_tags empty")
        joins = rec.get("evidence", {}).get("joins", [])
        if len(joins) != len(rec.get("evidence", {}).get(
                "strongs_tags", [])):
            errors.append(f"{rid}: joins count != tags count")
    evidence = errors if errors else [f"{len(records)} records conform"]
    return result("alignment-contract",
                  "alignment record contract (§3.5)",
                  PASS if not errors else FAIL, "alignments", evidence)


# -- 6. strongs array + kind-2 flags -----------------------------------------------

def check_strongs_and_kind2(kjv_records):
    """`strongs` unconditional array-type; kind-2 flags consistent
    (empty ⟺ surface "")."""
    errors = []
    for rec in kjv_records:
        if not isinstance(rec.get("strongs"), list):
            errors.append(f"{rec['verse_id']}.{rec['position']}: "
                          f"strongs not an array")
        if rec.get("empty") != (rec.get("surface") == ""):
            errors.append(f"{rec['verse_id']}.{rec['position']}: "
                          f"empty ⟺ surface \"\" violated")
        # Note: an empty element may still carry Strong's tags — the
        # tag fact and the text fact are independent kind-2
        # disclosures; no constraint links them.
    evidence = errors if errors else [f"{len(kjv_records)} records conform"]
    return result("strongs-kind2",
                  "strongs array-type; kind-2 flags",
                  PASS if not errors else FAIL, "kjv1769", evidence)


# -- 7. provenance propagation -----------------------------------------------------

def check_provenance(output_words, output_morphemes, ir_index,
                     manifest_text_ids):
    """Every output entity traces to IR records whose source identities
    match the build manifest."""
    errors = []
    for w in output_words:
        key = (w["text_id"], w["verse_id"], w["position"])
        if key not in ir_index:
            errors.append(f"word {w['word_id']} has no IR record")
        if w["text_id"] not in manifest_text_ids:
            errors.append(f"word {w['word_id']}: text_id outside manifest")
    for m in output_morphemes:
        # Traceability via the parent word.
        parts = m["word_id"].split(".")
        try:
            wnum = int(parts[-1][1:])
        except (IndexError, ValueError):
            errors.append(f"morpheme {m['morpheme_id']}: malformed "
                          f"parent word id {m['word_id']!r}")
            continue
        vid = ".".join(parts[:-2])
        text_id = parts[-2]
        if (text_id, vid, wnum) not in ir_index:
            errors.append(f"morpheme {m['morpheme_id']}: parent word "
                          f"{m['word_id']} has no IR record")
    evidence = errors if errors else ["all output entities trace"]
    return result("provenance", "output → IR → manifest traceability",
                  PASS if not errors else FAIL, "outputs", evidence)


# -- 8. KJV derivation ----------------------------------------------------------------

def check_kjv_derivation(kjv_ir, derived_morphemes, alignments):
    """Traceability pointers resolve; derived IDs unique;
    reconciliation observation reported with its denominator."""
    errors = []
    seen = set()
    element_index = {(r["verse_id"], r["position"]): r
                     for r in kjv_ir}
    for m in derived_morphemes:
        if m["morpheme_id"] in seen:
            errors.append(f"duplicate derived id {m['morpheme_id']}")
        seen.add(m["morpheme_id"])
        parts = m["word_id"].split(".")
        wnum = int(parts[-1][1:])
        vid = ".".join(parts[:-2])
        if (vid, wnum) not in element_index:
            errors.append(f"{m['morpheme_id']}: traceability pointer "
                          f"{m['word_id']} does not resolve")
    # Every alignment target_refs element maps to ≥1 derived morpheme.
    derived_by_element = {}
    for m in derived_morphemes:
        parts = m["word_id"].split(".")
        wnum = int(parts[-1][1:])
        vid = ".".join(parts[:-2])
        derived_by_element.setdefault((vid, wnum), []).append(
            m["morpheme_id"])
    for rec in alignments:
        if rec["target_text_id"] != "kjv1769":
            continue
        for ref in rec["target_refs"]:
            if not derived_by_element.get(
                    (rec["verse_id"], ref["position"])):
                errors.append(f"{rec['alignment_id']}: target ref "
                              f"{ref} maps to no derived morpheme")
    denominator = len(derived_morphemes)
    evidence = {
        "errors": errors,
        "reconciliation": {
            "derived_morpheme_count": denominator,
            "denominator": "derived morpheme population (no external "
                           "target exists — observation, §9.2 item 6)",
        },
    }
    return result("kjv-derivation",
                  "KJV derivation traceability + reconciliation",
                  PASS if not errors else FAIL, "kjv1769", evidence)


# -- 9. serialization conformance ------------------------------------------------------

def check_serialization(output_root):
    """Serialization conformance over the output tree (§3.8): LF line
    endings, trailing newline, key order = FIELD_ORDER, NFC-asserted
    strings (checked here over the parsed tree — the serializer
    asserts at construction and never re-normalizes; the validator
    re-asserts on disk), and no volatile identity value outside
    dataset.json."""
    errors = []
    root = Path(output_root)
    for path in sorted(p for p in root.rglob("*.json")):
        rel = path.relative_to(root).as_posix()
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        if raw != raw.encode("utf-8").decode("utf-8"):
            errors.append(f"{rel}: not valid UTF-8 round-trip")
        if "\r" in raw:
            errors.append(f"{rel}: CR found (LF required)")
        if not raw.endswith("\n"):
            errors.append(f"{rel}: missing trailing newline")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"{rel}: invalid JSON ({exc})")
            continue
        _collect_non_nfc(data, rel, errors)
        kind = _kind_for_path(rel)
        records = data if isinstance(data, list) else [data]
        for rec in records:
            if kind:
                ordered_keys = [k for k in serialize.FIELD_ORDER[kind]
                                if k in rec]
                if list(rec.keys()) != ordered_keys:
                    errors.append(f"{rel}: key order violates "
                                  f"FIELD_ORDER[{kind}]")
    # Volatile values outside dataset.json.
    for path in sorted(p for p in root.rglob("*.json")):
        rel = path.relative_to(root).as_posix()
        if rel == "core/dataset.json":
            continue
        text = path.read_text(encoding="utf-8")
        if '"dataset_id"' in text or '"build_timestamp"' in text:
            errors.append(f"{rel}: volatile identity field outside "
                          f"dataset.json")
    evidence = errors if errors else ["serialization conforms"]
    return result("serialization", "serialization conformance (§3.8)",
                  PASS if not errors else FAIL, "output tree", evidence)


def _collect_non_nfc(value, path, errors):
    """NFC assertion over parsed JSON content (recursively, including
    object keys). Non-NFC is an error, never silently re-normalized
    (the serializer's assert-at-construction rule applies on disk
    too)."""
    if isinstance(value, str):
        if unicodedata.normalize("NFC", value) != value:
            errors.append(f"{path}: non-NFC string {value!r}")
    elif isinstance(value, dict):
        for k, v in value.items():
            _collect_non_nfc(k, f"{path} (key)", errors)
            _collect_non_nfc(v, f"{path}.{k}", errors)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _collect_non_nfc(v, f"{path}[{i}]", errors)


def _kind_for_path(rel):
    name = Path(rel).name
    if rel.startswith("texts/") and name == "words.json":
        return "out.word"
    if rel.startswith("texts/") and name == "morphemes.json":
        return "out.morpheme"
    if rel.startswith("lemmas/"):
        return "out.lemma"
    if rel.startswith("alignments/"):
        return "out.alignment"
    if rel == "core/verses.json":
        return "out.verse"
    if rel == "core/chapters.json":
        return "out.chapter"
    if rel == "core/languages.json":
        return "out.language"
    if rel == "core/traditions.json":
        return "out.tradition"
    if rel == "core/strongs.json":
        return "out.strongs"
    if rel == "core/dataset.json":
        return "out.dataset"
    return None


# -- 10. absence rules ------------------------------------------------------------------

def check_absence_rules(absence_statistics, registry_doc):
    """kind3 = 0; designed-absence registry entries name their class
    and governing record."""
    errors = []
    if absence_statistics.get("kind3") != 0:
        errors.append(f"kind3 = {absence_statistics.get('kind3')!r} "
                      f"(must be 0)")
    for entry in registry_doc.get("entries", []):
        if not entry.get("class") or not entry.get("governing_record"):
            errors.append(f"registry entry missing class/governing "
                          f"record: {entry}")
    evidence = errors if errors else ["absence rules hold"]
    return result("absence-rules", "absence rules (§10.2 item 10)",
                  PASS if not errors else FAIL, "corpus", evidence)


# -- 11. spec validation via tools/validate.py ------------------------------------------

# Conflict-2 disclosure policy (Gate A Option 1, owner-approved
# 2026-12-28; recorded in docs/DERIVATION-v1.0.md and the
# conflict-2-null-lemma-census lesson).
#
# The frozen Decision-2 contract mandates ``lemma_id: null`` for
# kjv1769 morphemes the contract cannot resolve; schema v0.2.0 has
# no nullable Morpheme.lemma_id; the reference validator (never
# modified) reports every contract-mandated null as an error. The
# conflict is irreducible at pipeline level without a schema change
# or a fabricated lemma. The approved resolution executes the
# reference validator normally and classifies exactly this known,
# reproducible incompatibility as DISCLOSED — never as a pass.
#
# Status semantics (design §3.7 / §10.1):
# - PASS: the unmodified reference validator passed (returncode 0).
# - DISCLOSED: the validator failed with ONLY the pinned Conflict-2
#   signature, the failed-record count equals the emitted
#   null-lemma population exactly, and the validator itself is
#   byte-identical to its frozen pin. A disclosed result is recorded
#   for owner review; it is never represented as a validator pass.
# - FAIL: anything else — an unexpected error, a changed signature,
#   a count mismatch, or a validator that is not at its frozen pin.
#
# Conflict 1 (verse.chapter_id vs the Chapter registry) was resolved
# 2026-12-25 by a build-pipeline decision (chapters.json as canonical
# core output, commit 6e982b3): no disclosure signature exists for
# it, and any chapter-registry error remains an ordinary hard FAIL.

REFERENCE_VALIDATOR_SHA256 = (
    "85a3cc06c2c316310da780dba819b0ee15a7f229033bc7e2be7d3315212abb9e")

# The single pinned incompatibility signature: an ERROR line whose
# only content is the kjv1769 morpheme file reporting a null
# lemma_id. A missing NON-null reference prints the dangling id and
# therefore never matches; the file scope pins it to kjv1769 (the
# only family whose contract abstentions produce nulls — WLC and
# SBLGNT sources carry lemmas by contract).
CONFLICT_2_ERROR_RE = re.compile(
    r"^ERROR: (.*/texts/eng/kjv1769/morphemes\.json): "
    r"morpheme lemma_id missing None$")

CONFLICT_2_CONTRACT_BASIS = (
    "docs/DERIVATION-v1.0.md (Decision-2 frozen contract): the "
    "unknown class is a contract-mandated abstention — a null "
    "lemma_id is emitted and never manufactured or repointed; "
    "schema v0.2.0 (spec/schema.md, frozen) carries no nullable "
    "Morpheme.lemma_id")
CONFLICT_2_VALIDATOR_BASIS = (
    "tools/validate.py (unmodified, sha256 pin verified in this "
    "check): the referential check 'morpheme lemma_id missing "
    "{lemma_id}' fires for every null lemma_id")
CONFLICT_2_RATIONALE = (
    "Gate A Option 1 (disclosed baseline), owner-approved "
    "2026-12-28: the reference validator is executed normally and "
    "its complete output preserved; the known, reproducible "
    "contract/validator incompatibility over legitimate null lemma "
    "references is classified DISCLOSED, not PASS; every other "
    "validator error — including any changed signature, any count "
    "mismatch against the emitted null population, and any "
    "validator not at its frozen pin — remains a hard FAIL. "
    "Conflict 1 is resolved (2026-12-25, chapters.json canonical "
    "core output); chapter errors are never disclosed.")


def _kjv_null_lemma_population(dataset_root):
    """Count the kjv1769 morphemes carrying the contract-mandated
    null lemma_id (the exact population the disclosure must cover).
    A missing file is an error, never a zero."""
    path = Path(dataset_root) / "texts" / "eng" / "kjv1769" \
        / "morphemes.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    return sum(1 for m in records if m.get("lemma_id") is None)


def _validator_sha256(repo_root):
    import hashlib
    path = Path(repo_root) / "tools" / "validate.py"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_spec_validation(repo_root, dataset_root, baseline_disclosure,
                          run_directory=None):
    """Run the reference validator over the complete dataset root.

    Three-status policy (Conflict-2 disclosure, owner-approved
    2026-12-28; see the policy comment above): PASS on a clean run;
    DISCLOSED when the ONLY failures are the pinned Conflict-2
    signature and its count matches the emitted null-lemma
    population exactly (validator pin verified); FAIL otherwise.
    Baseline disclosure: the recorded pre-existing error baseline is
    history; existing errors are never carried into a passing tier
    and never silently fixed inside stage execution (Q8).
    """
    cmd = [sys.executable, str(Path(repo_root) / "tools" / "validate.py"),
           str(dataset_root)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0:
        return result("spec-validation",
                      "tools/validate.py over the complete dataset root",
                      PASS, str(dataset_root),
                      {"returncode": proc.returncode,
                       "stdout_tail": proc.stdout[-2000:],
                       "baseline_disclosure": baseline_disclosure})

    # The validator failed: apply the disclosure policy (fail-closed).
    errors = [line for line in proc.stdout.splitlines()
              if line.startswith("ERROR: ")]
    warnings = [line for line in proc.stdout.splitlines()
                if line.startswith("WARN:")]
    validator_sha = _validator_sha256(repo_root)
    base = {
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout[-2000:],
        "warning_count": len(warnings),
        "baseline_disclosure": baseline_disclosure,
    }

    def fail(reason, **extra):
        evidence = dict(base, **extra)
        evidence["fail_reason"] = reason
        return result("spec-validation",
                      "tools/validate.py over the complete dataset root",
                      FAIL, str(dataset_root), evidence)

    if validator_sha != REFERENCE_VALIDATOR_SHA256:
        return fail(
            "reference validator is not at its frozen pin; the "
            "disclosure policy is disabled",
            validator_sha256=validator_sha,
            pinned_sha256=REFERENCE_VALIDATOR_SHA256,
            error_count=len(errors))

    try:
        nulls = _kjv_null_lemma_population(dataset_root)
    except (OSError, ValueError, KeyError) as exc:
        return fail(f"null-lemma population unreadable: {exc}",
                    error_count=len(errors))

    matched, unexpected = [], []
    for line in errors:
        m = CONFLICT_2_ERROR_RE.match(line)
        (matched if m else unexpected).append(
            (m, line) if m else line)
    matched_lines = [line for _m, line in matched]
    if unexpected or len(matched_lines) != nulls or nulls == 0:
        return fail(
            "reference-validator failures are not exactly the pinned "
            "Conflict-2 signature over the emitted null population",
            validator_sha256=validator_sha,
            error_count=len(errors),
            unexpected_errors=unexpected[:50],
            unexpected_error_count=len(unexpected),
            signature_matches=len(matched_lines),
            null_lemma_population=nulls)

    # DISCLOSED: every failure is the pinned signature and the count
    # reconciles with the emitted null-lemma population exactly.
    files = {}
    for line in matched_lines:
        m = CONFLICT_2_ERROR_RE.match(line)
        rel = str(Path(m.group(1)).relative_to(
            str(Path(dataset_root).resolve())))
        files[rel] = files.get(rel, 0) + 1
    disclosure = {
        "conflict": "conflict-2-null-lemma-reference",
        "error_count": len(matched_lines),
        "files": dict(sorted(files.items())),
        "null_lemma_population": nulls,
        "contract_basis": CONFLICT_2_CONTRACT_BASIS,
        "validator_basis": CONFLICT_2_VALIDATOR_BASIS,
        "rationale": CONFLICT_2_RATIONALE,
    }
    evidence = dict(base, validator_sha256=validator_sha,
                    disclosed=disclosure)
    doc = result("spec-validation",
                 "tools/validate.py over the complete dataset root",
                 DISCLOSED, str(dataset_root), evidence)
    if run_directory is not None:
        _write_disclosure_doc(run_directory, disclosure)
    return doc


def _write_disclosure_doc(run_directory, disclosure):
    """The human-readable companion to the machine-readable
    validation report (deterministic content; no clock)."""
    lines = [
        "# Spec-validation disclosure — Conflict 2 (null lemma references)",
        "",
        f"Status: **DISCLOSED** — not a reference-validator pass.",
        "",
        f"- Pinned incompatibility: `{disclosure['conflict']}`",
        f"- Disclosed errors: {disclosure['error_count']}",
        f"- Emitted null-lemma population: "
        f"{disclosure['null_lemma_population']}",
        "",
        "## Affected files",
        "",
    ]
    lines += [f"- `{path}` — {count}" for path, count
              in disclosure["files"].items()]
    lines += [
        "",
        "## Contract basis",
        "",
        disclosure["contract_basis"],
        "",
        "## Validator basis",
        "",
        disclosure["validator_basis"],
        "",
        "## Rationale",
        "",
        disclosure["rationale"],
        "",
    ]
    path = Path(run_directory) / "spec-validation-disclosure.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


# -- P1 extension validation (delegated specification §1.5) ------------------

def check_p1_provenance(output_morphemes):
    """The P1 extension validation tier (delegated specification
    §1.5, "S3/S4 structural tier").

    Re-asserts, fail-closed, over the output morpheme population:

    1. internal consistency — ``native_segment_count`` equals
       ``len(native_segments)`` and is an integer ≥ 2 (the validator
       side of presence ⟺ multi-segment anchor; the full biconditional
       is asserted by S3 against its generation inputs at generation
       time, per §1.5 item 1);
    2. concatenation — the ``native_segments`` surfaces joined in
       ``morpheme_index`` order with the WLC round-trip delimiter
       equal ``word.surface`` under NFC-normalized comparison
       (§1.5 item 2; a corpus contradiction is a hard stop, never an
       assumption);
    3. template — ``summary`` equals the fixed template byte-for-byte
       (§1.5 item 3);
    4. non-repetition — no extension appears on any other population
       (§1.5 item 4): the extension is WLC-only, so any occurrence on
       sblgnt or kjv1769 morphemes is a violation;
    5. word identity — the extension's ``word`` block names the same
       verse and text as the entity carrying it.
    """
    errors = []
    for m in output_morphemes:
        ext = m.get("x_obd_provenance")
        if ext is None:
            continue
        mid = m.get("morpheme_id", "<missing>")
        # Non-repetition (§1.5 item 4): WLC derived anchors only.
        if m.get("text_id") != "wlc":
            errors.append(f"{mid}: x_obd_provenance on non-WLC "
                          f"population ({m.get('text_id')!r})")
            continue
        # Representation class enum.
        if ext.get("derivation") != morphemes.ANCHOR_DERIVATION:
            errors.append(f"{mid}: derivation {ext.get('derivation')!r} "
                          f"!= {morphemes.ANCHOR_DERIVATION!r}")
        # Template byte equality (§1.5 item 3).
        if ext.get("summary") != morphemes.ANCHOR_SUMMARY:
            errors.append(f"{mid}: summary is not the fixed template "
                          "byte-for-byte")
        # Internal consistency (§1.5 item 1): count == len(segments),
        # integer ≥ 2.
        segs = ext.get("native_segments") or []
        count = ext.get("native_segment_count")
        if not isinstance(count, int) or isinstance(count, bool) \
                or count != len(segs):
            errors.append(f"{mid}: native_segment_count {count!r} != "
                          f"len(native_segments) {len(segs)}")
        if not isinstance(count, int) or count < 2:
            errors.append(f"{mid}: extension on a non-multi-segment "
                          f"anchor (native_segment_count {count!r})")
        # Concatenation (§1.5 item 2), NFC-normalized comparison,
        # morpheme_index order, WLC round-trip delimiter "/".
        word = ext.get("word") or {}
        try:
            ordered = sorted(segs, key=lambda s: s["morpheme_index"])
            rejoined = "/".join(s["surface"] for s in ordered)
        except (KeyError, TypeError) as exc:
            errors.append(f"{mid}: malformed native_segments ({exc})")
        else:
            want = unicodedata.normalize("NFC", word.get("surface", ""))
            got = unicodedata.normalize("NFC", rejoined)
            if got != want:
                errors.append(f"{mid}: segment concatenation {got!r} != "
                              f"word.surface {want!r}")
        # Word identity vs the carrying entity.
        if word.get("verse_id") != m.get("verse_id") \
                or word.get("text_id") != m.get("text_id"):
            errors.append(f"{mid}: extension word identity does not "
                          "match the carrying entity")
    evidence = errors if errors else [
        f"{len(output_morphemes)} morphemes checked; extensions "
        "conform"]
    return result("p1-provenance",
                  "P1 extension validation (delegated spec §1.5)",
                  PASS if not errors else FAIL, "wlc morphemes", evidence)


# -- Q9 fixing-record existence (design §8.1) ---------------------------------

def check_q9_record(manifest, store_root):
    """The validator-side existence assertion required by design
    §8.1: the manifest's
    ``configuration.alignment.tier_confidence_mapping`` references the
    owner-approved Q9 fixing record; the referenced record must exist
    before S2 runs. The reference value is ``"<store-relative path>
    (description)"``; the path is its leading token. Filing or
    modification of the record itself is never performed here."""
    errors = []
    alignment = (manifest.get("configuration") or {}).get("alignment") \
        or {}
    reference = alignment.get("tier_confidence_mapping") or ""
    tokens = reference.split()
    path_token = tokens[0] if tokens else ""
    if not path_token:
        errors.append("manifest configuration.alignment."
                      "tier_confidence_mapping carries no record path")
        path = None
    else:
        path = Path(store_root) / path_token
        if not path.is_file():
            errors.append(f"Q9 fixing record not found at {path} — "
                          "S2 cannot run before the record is filed")
    return result("q9-fixing-record",
                  "Q9 fixing-record existence (design §8.1)",
                  PASS if not errors else FAIL, "build manifest",
                  {"referenced_path": str(path) if path else None,
                   "errors": errors})


# -- 12. structural tier ----------------------------------------------------------------

# Structural-tier membership per the approved stage plan S3 validation
# list: tools/validate.py plus referential integrity of all foreign
# keys, duplicate and missing identifiers, position contiguity and
# uniqueness, alignment integrity, provenance propagation, and
# cross-layer consistency — mapped to checks 3, 5, 7, 8, 11 plus the
# delegated-specification §1.5 P1 tier (explicitly labeled "S3/S4
# structural tier"). See the module docstring for the recorded reading
# of "cross-layer consistency" (checks 7 and 8).
STRUCTURAL_TIER_MEMBERS = (
    "referential-integrity",
    "alignment-contract",
    "provenance",
    "kjv-derivation",
    "p1-provenance",
    "spec-validation",
)


def check_structural_tier(dataset_root, member_results):
    """The structural tier over the full dataset root at S3 (complete
    scope, binding; zero structural errors required for a passing
    tier — design §9.4/Q8 two-branch consequence).

    Aggregation follows design §10.1: any member FAIL → tier FAIL
    (build aborts at the failing stage, hard stop 3); else any member
    DISCLOSED → tier DISCLOSED (recorded finding requiring owner
    review before continuation); else PASS. A member result missing
    from ``member_results`` is itself a failure — incomplete tier
    wiring is never a passing tier.
    """
    statuses = {r["check_id"]: r["status"] for r in member_results}
    missing = [cid for cid in STRUCTURAL_TIER_MEMBERS
               if cid not in statuses]
    if missing:
        status = FAIL
    elif any(s == FAIL for s in statuses.values()):
        status = FAIL
    elif any(s == DISCLOSED for s in statuses.values()):
        status = DISCLOSED
    else:
        status = PASS
    return result("structural-tier",
                  "structural tier, complete dataset scope (binding)",
                  status, str(dataset_root),
                  {"members": statuses, "missing_members": missing})


# -- runner ------------------------------------------------------------------------

class ValidationFailure(Exception):
    """A FAIL result: the build aborts at the failing stage."""


def run(checks, run_directory=None):
    """Run check functions; each returns a results document. FAIL
    aborts (hard stop 3). Results documents are written to the run
    directory, never into the IR."""
    docs = []
    for fn in checks:
        doc = fn()
        docs.append(doc)
        if doc["status"] == FAIL:
            if run_directory:
                _write_results(run_directory, docs)
            raise ValidationFailure(
                f"check {doc['check_id']} FAILED: {doc['evidence']}")
    if run_directory:
        _write_results(run_directory, docs)
    return docs


def _write_results(run_directory, docs):
    path = Path(run_directory) / "validation-results.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(docs, fh, ensure_ascii=False, indent=2,
                  separators=(",", ": "))
        fh.write("\n")