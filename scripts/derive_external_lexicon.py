#!/usr/bin/env python3
"""Derive the pinned M3 external English lexicon asset (deterministic).

Owner-approved 2026-12-27: Wiktionary/Kaikki is the primary external
lexicon source for the M3 population. This script derives a scoped,
deterministic asset from the pinned raw English Wiktextract JSONL
extract:

- source: Kaikki raw Wiktextract data (English Wiktionary edition),
  extracted 2026-10-30 from the enwiktionary dump dated 2026-10-01
  with wiktextract 19f9a3006a405fb7bfb40193dca41c7117a009a5 and
  wikitextprocessor 6f96ddf5f3466707f1869fe6618390fd77dfd109;
  retrieved 2026-12-28T00:50:21Z; sha256-pinned below (fail-closed).
- scope: English entries whose headword or any inflected-form surface
  is a census-adjudicated M3-population token (classes that can reach
  the M3 lexicon tier). Only the headword, part of speech, and the
  inflected-form surfaces with their grammatical tags are kept — no
  glosses, definitions, examples, translations, etymologies, or other
  dictionary content.
- output: deterministic JSON (sorted keys, stable separators, no
  timestamps beyond the recorded retrieval facts), with the source
  pin, the license election (CC BY-SA 4.0), and this script's own
  SHA-256 recorded for audit.

Usage:
    python3 scripts/derive_external_lexicon.py <source.jsonl.gz> <out.json>

The source file's SHA-256 and byte size are verified against the
pinned constants before any derivation; a mismatch aborts.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.obd import unresolved  # noqa: E402

# ---- pinned source record (verified at runtime; fail closed) -------------
SOURCE = {
    "name": "Kaikki.org raw Wiktextract data — English Wiktionary "
            "edition",
    "url": "https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz",
    "wiktionary_dump_date": "2026-10-01",
    "kaikki_extraction_date": "2026-10-30",
    "extractor": {
        "name": "wiktextract",
        "commit": "19f9a3006a405fb7bfb40193dca41c7117a009a5",
        "url": "https://github.com/tatuylonen/wiktextract",
    },
    "wikitext_processor_commit":
        "6f96ddf5f3466707f1869fe6618390fd77dfd109",
    "retrieved_utc": "2026-12-28T00:50:21Z",
    "retrieved_from_page": "https://kaikki.org/dictionary/rawdata.html",
    "compressed_bytes": 3082476978,
    "sha256": "5ff2c072f8099f2d2ce484bd6957bf179f046d2ad37bc"
              "36555edf8bb84cb5291",
    "upstream_dump": {
        "url": "https://dumps.wikimedia.org/enwiktionary/20261001/",
        "file": "enwiktionary-20261001-pages-articles.xml.bz2",
        "sha1": "f9ed426c69c6b21d026613bd0f200c2aaa1145e9",
        "note": "Wikimedia publishes md5/sha1 checksums for dumps; "
                "no sha256 is available upstream. The sha1 anchors "
                "the immutable dump the Kaikki extract was made from.",
    },
    "pinning_note": "The Kaikki rawdata URL is mutable (refreshed "
                    "weekly); this derivation is pinned by the "
                    "retrieval timestamp, byte size, and SHA-256 of "
                    "the exact bytes retrieved, plus the extractor "
                    "and dump identifiers stated on the page at "
                    "retrieval time.",
}

LICENSE = {
    "election": "CC BY-SA 4.0",
    "url": "https://creativecommons.org/licenses/by-sa/4.0/",
    "statement": "Derived from English Wiktionary (en.wiktionary.org), "
                 "(c) Wiktionary contributors, licensed under CC BY-SA "
                 "4.0; some legacy content carries GFDL history. The "
                 "OBD reuse election is CC BY-SA 4.0 for this derived "
                 "asset. Extraction tooling (wiktextract) is a "
                 "separately licensed work; only its data output is "
                 "used here.",
    "attribution": [
        "Wiktionary contributors (https://en.wiktionary.org)",
        "wiktextract by Tatu Ylonen "
        "(https://github.com/tatuylonen/wiktextract)",
        "Kaikki.org (https://kaikki.org)",
    ],
    "citation": "Tatu Ylonen: Wiktextract: Wiktionary as Machine-"
                "Readable Structured Data. Proceedings of LREC 2022.",
    "exclusions": "Glosses, definitions, examples, quotations, "
                  "translations, etymologies, sounds, links, "
                  "categories, and all other non-headword / non-"
                  "inflection content are excluded from this "
                  "derivation.",
}

# Census classes that can reach the M3 lexicon tier (the resolver
# queries only these; PROPER_NAME is M4, never lexicon-attested).
M3_CLASSES = frozenset({
    "INFLECT_ED", "INFLECT_PLURAL", "INFLECT_ING_UNATTESTED",
    "INFLECT_ETH", "ARCH_3SG_IETH", "ARCH_2SG_IEST",
    "IRREGULAR_VES", "INFLECT_YING",
})


def sha256_file(path, chunk_size=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def candidate_tokens(adjudications):
    """The lowercased census tokens whose disposition can reach the
    M3 lexicon tier. Deterministic: sorted."""
    return sorted({t.lower() for t, e in adjudications.items()
                   if e["class"] in M3_CLASSES})


def verify_source(path):
    size = Path(path).stat().st_size
    if size != SOURCE["compressed_bytes"]:
        sys.exit(f"FATAL: source size mismatch: {size} != "
                 f"{SOURCE['compressed_bytes']}")
    digest = sha256_file(path)
    if digest != SOURCE["sha256"]:
        sys.exit(f"FATAL: source sha256 mismatch: {digest} != "
                 f"{SOURCE['sha256']}")
    print(f"source verified: {size} bytes, sha256 {digest}")


def grep_candidates(source_path, candidates):
    """Stream the decompressed source through grep -F with anchored
    key-value patterns; return the matching raw lines (a superset —
    strict field matching happens in the parse stage)."""
    patterns = []
    for tok in candidates:
        patterns.append(f'"word": "{tok}"')
        patterns.append(f'"form": "{tok}"')
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     encoding="utf-8",
                                     errors="surrogateescape",
                                     delete=False) as pf:
        pf.write("\n".join(patterns) + "\n")
        pattern_path = pf.name
    try:
        gz = subprocess.Popen(["gzip", "-dc", source_path],
                              stdout=subprocess.PIPE)
        proc = subprocess.run(
            ["grep", "-F", "-f", pattern_path], stdin=gz.stdout,
            stdout=subprocess.PIPE)
        gz.stdout.close()
        gz_rc = gz.wait()
    finally:
        Path(pattern_path).unlink(missing_ok=True)
    if gz_rc != 0:
        sys.exit(f"FATAL: gzip decompression failed with code "
                 f"{gz_rc}")
    if proc.returncode not in (0, 1):
        sys.exit(f"FATAL: grep failed with code "
                 f"{proc.returncode}")
    return proc.stdout.decode("utf-8", errors="surrogateescape") \
        .splitlines()


def parse_and_scope(lines, candidate_set, log=None):
    """Strict field matching + scoping. Keep English entries whose
    headword or any single-word inflected form is a candidate token;
    retain only word, pos, and (form, tags) pairs. Merge duplicate
    (word, pos) entries deterministically."""
    merged = {}
    kept = scanned = 0
    for line in lines:
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        scanned += 1
        if rec.get("lang_code") != "en":
            continue
        word = rec.get("word")
        if not isinstance(word, str):
            continue
        forms = []
        for f in rec.get("forms") or []:
            surface = f.get("form")
            if not isinstance(surface, str) or " " in surface:
                continue
            tags = [t for t in (f.get("tags") or [])
                    if isinstance(t, str)]
            forms.append((surface, tuple(sorted(tags))))
        word_hit = word.lower() in candidate_set
        form_hit = any(s.lower() in candidate_set for s, _ in forms)
        if not (word_hit or form_hit):
            continue
        kept += 1
        pos = rec.get("pos") or ""
        key = (word, pos)
        slot = merged.setdefault(key, {"word": word, "pos": pos,
                                       "forms": set()})
        slot["forms"].update(forms)
    entries = []
    for (word, pos) in sorted(merged):
        slot = merged[(word, pos)]
        entries.append({
            "word": word,
            "pos": pos,
            "forms": [{"form": s, "tags": list(t)}
                      for s, t in sorted(slot["forms"])],
        })
    if log is not None:
        log(f"scanned {scanned} candidate lines; kept {kept} entries "
            f"-> {len(entries)} (word, pos) records")
    return entries


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    source_path, out_path = sys.argv[1], sys.argv[2]
    verify_source(source_path)

    adjudications = unresolved.load_adjudications()
    candidates = candidate_tokens(adjudications)
    candidate_set = set(candidates)
    print(f"M3 candidate tokens: {len(candidates)}")

    lines = grep_candidates(source_path, candidates)
    print(f"prefilter matched {len(lines)} lines")
    entries = parse_and_scope(lines, candidate_set, log=print)

    # Coverage stats (evidence-availability audit, not resolution).
    covered = set()
    for e in entries:
        for f in e["forms"]:
            if f["form"].lower() in candidate_set:
                covered.add(f["form"].lower())
        if e["word"].lower() in candidate_set:
            covered.add(e["word"].lower())
    print(f"candidate tokens with any lexicon footprint: "
          f"{len(covered & candidate_set)}/{len(candidates)}")

    script_hash = sha256_file(Path(__file__).resolve())
    asset = {
        "asset": "obd-external-lexicon-en-v1",
        "frozen": False,
        "non_frozen_note": "Census-scoped derived evidence for the "
                           "owner-approved M3 mechanism (2026-12-27); "
                           "not part of the Decision-2 frozen "
                           "contract; revisions are additive and "
                           "history-preserving.",
        "license": LICENSE,
        "source": SOURCE,
        "derivation": {
            "script": "scripts/derive_external_lexicon.py",
            "script_sha256": script_hash,
            "scope": "English entries whose headword or any "
                     "single-word inflected form is a census-"
                     "adjudicated M3-population token; headword, "
                     "part of speech, and (form, tags) only.",
            "candidate_classes": sorted(M3_CLASSES),
            "candidate_tokens": len(candidates),
            "candidate_tokens_with_footprint":
                len(covered & candidate_set),
        },
        "reconciliation": {
            "records": len(entries),
            "headwords": len({e["word"] for e in entries}),
            "form_links": sum(len(e["forms"]) for e in entries),
        },
        "entries": entries,
    }
    blob = json.dumps(asset, sort_keys=True, ensure_ascii=False,
                      separators=(",", ": ")) + "\n"
    Path(out_path).write_text(blob, encoding="utf-8")
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    print(f"wrote {out_path}: {len(blob)} bytes, sha256 {digest}")


if __name__ == "__main__":
    main()
