#!/usr/bin/env python3
"""
OpenBiblicalDataset validator (schema-aligned).

Validates datasets that follow the schema's recommended on-disk layout:

  core/
  lemmas/
  texts/<language_id>/<text_id>/
  alignments/

This tool focuses on REQUIRED and MUST-level constraints in spec/schema.md.
SHOULD/RECOMMENDED checks are reported as warnings unless --enforce-should is set.
"""
from __future__ import annotations

__version__ = "0.2.0"
SUPPORTED_SCHEMA = "0.2.0"

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
VERSE_ID_RE = re.compile(r"^[A-Z0-9]+\.[0-9]+\.[0-9]+$")
CHAPTER_ID_RE = re.compile(r"^[A-Z0-9]+\.[0-9]+$")
WORD_ID_RE = re.compile(r"^[A-Z0-9]+\.[0-9]+\.[0-9]+\.[a-z0-9]+\.w[0-9]+$")
MORPH_ID_RE = re.compile(r"^[A-Z0-9]+\.[0-9]+\.[0-9]+\.[a-z0-9]+\.m[0-9]+$")
TOKEN_ID_RE = re.compile(r"^[A-Z0-9]+\.[0-9]+\.[0-9]+\.[a-z0-9]+\.t[0-9]+$")
ALIGNMENT_ID_RE = re.compile(
    r"^align\.[A-Z0-9]+\.[0-9]+\.[0-9]+\.[a-z0-9]+-[a-z0-9]+\.[0-9]{2}$"
)


@dataclass
class Issue:
    path: Path
    message: str
    is_warning: bool = False


def read_json(path: Path) -> List[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def require_file(path: Path, issues: List[Issue]) -> None:
    if not path.exists():
        issues.append(Issue(path, "missing required file"))


def validate_dataset(
    root: Path, enforce_should: bool = False, partial: bool = False
) -> List[Issue]:
    issues: List[Issue] = []

    def warn(path: Path, message: str) -> None:
        if enforce_should:
            issues.append(Issue(path, message))
        else:
            issues.append(Issue(path, message, is_warning=True))

    core = root / "core"
    lemmas_dir = root / "lemmas"
    texts_dir = root / "texts"
    alignments_dir = root / "alignments"

    for fname in [
        "languages.json",
        "books.json",
        "verses.json",
        "traditions.json",
        "sources.json",
        "dataset.json",
    ]:
        require_file(core / fname, issues)

    if issues:
        return issues

    chapters_path = core / "chapters.json"
    strongs_path = core / "strongs.json"

    languages = {e["language_id"]: e for e in read_json(core / "languages.json")}
    books = {e["book_id"]: e for e in read_json(core / "books.json")}
    verses = {e["verse_id"]: e for e in read_json(core / "verses.json")}
    traditions = {e["tradition_id"]: e for e in read_json(core / "traditions.json")}
    sources = {e["text_id"]: e for e in read_json(core / "sources.json")}

    # Dataset descriptor (dataset.json is authoritative per the schema)
    dataset = read_json(core / "dataset.json")
    if not isinstance(dataset, dict):
        issues.append(Issue(core / "dataset.json", "dataset descriptor must be an object"))
    else:
        ds_id = dataset.get("dataset_id")
        if not ds_id or not isinstance(ds_id, str) or not ds_id.strip():
            issues.append(Issue(core / "dataset.json", "dataset_id is REQUIRED"))
        elif not ID_RE.match(ds_id):
            issues.append(Issue(core / "dataset.json", f"dataset_id invalid chars {ds_id}"))
        sv = dataset.get("schema_version")
        if not sv:
            issues.append(Issue(core / "dataset.json", "schema_version missing"))
        elif sv != SUPPORTED_SCHEMA:
            issues.append(
                Issue(
                    core / "dataset.json",
                    f"schema_version {sv} unsupported (expected {SUPPORTED_SCHEMA})",
                )
            )
        if not dataset.get("dataset_license"):
            warn(core / "dataset.json", "dataset_license missing (SHOULD)")

    chapters = (
        {e["chapter_id"]: e for e in read_json(chapters_path)}
        if chapters_path.exists()
        else {}
    )
    strongs = (
        {e["strongs_id"]: e for e in read_json(strongs_path)}
        if strongs_path.exists()
        else {}
    )

    # Languages
    for lang_id, lang in languages.items():
        if not ID_RE.match(lang_id):
            issues.append(Issue(core / "languages.json", f"language_id invalid chars {lang_id}"))
        if lang_id != lang.get("iso639_3"):
            warn(core / "languages.json", f"language_id mismatch {lang_id}")
        if lang.get("text_direction") not in ("ltr", "rtl"):
            issues.append(
                Issue(core / "languages.json", f"invalid text_direction {lang.get('text_direction')}")
            )

    # Books
    canon_orders = set()
    canon_order_values: List[int] = []
    for book_id, book in books.items():
        if not ID_RE.match(book_id):
            issues.append(Issue(core / "books.json", f"book_id invalid chars {book_id}"))
        if book_id in ("", None):
            issues.append(Issue(core / "books.json", "book_id empty"))
        if book.get("canon_order") in canon_orders:
            issues.append(
                Issue(core / "books.json", f"duplicate canon_order {book.get('canon_order')}")
            )
        canon_orders.add(book.get("canon_order"))
        canon_order_values.append(book.get("canon_order"))
    if canon_order_values:
        ordered = sorted(canon_order_values)
        if ordered != list(range(1, max(ordered) + 1)) and not partial:
            warn(core / "books.json", "canon_order not contiguous starting at 1")

    # Chapters
    for chap_id, chap in chapters.items():
        if not ID_RE.match(chap_id):
            issues.append(Issue(chapters_path, f"chapter_id invalid chars {chap_id}"))
        if not CHAPTER_ID_RE.match(chap_id):
            issues.append(Issue(chapters_path, f"chapter_id format {chap_id}"))
        if chap.get("book_id") not in books:
            issues.append(Issue(chapters_path, f"chapter book_id missing {chap.get('book_id')}"))
        parts = chap_id.split(".")
        if parts[0] != chap.get("book_id"):
            issues.append(Issue(chapters_path, f"chapter book_id mismatch {chap_id}"))
        if int(parts[1]) != chap.get("chapter"):
            issues.append(Issue(chapters_path, f"chapter number mismatch {chap_id}"))

    # Verses
    for verse_id, verse in verses.items():
        if not ID_RE.match(verse_id):
            issues.append(Issue(core / "verses.json", f"verse_id invalid chars {verse_id}"))
        if not VERSE_ID_RE.match(verse_id):
            issues.append(Issue(core / "verses.json", f"verse_id format {verse_id}"))
        if verse.get("book_id") not in books:
            issues.append(Issue(core / "verses.json", f"verse book_id missing {verse.get('book_id')}"))
        parts = verse_id.split(".")
        b, c, v = parts
        if b != verse.get("book_id"):
            issues.append(Issue(core / "verses.json", f"verse book_id mismatch {verse_id}"))
        if int(c) != verse.get("chapter") or int(v) != verse.get("verse"):
            issues.append(Issue(core / "verses.json", f"verse numeric mismatch {verse_id}"))
        chapter_id = verse.get("chapter_id")
        if chapter_id:
            if chapter_id not in chapters:
                issues.append(Issue(core / "verses.json", f"verse chapter_id missing {chapter_id}"))
            if chapter_id != f"{b}.{c}":
                issues.append(Issue(core / "verses.json", f"verse chapter_id mismatch {chapter_id}"))

    # Traditions
    for trad_id, trad in traditions.items():
        if not ID_RE.match(trad_id):
            issues.append(Issue(core / "traditions.json", f"tradition_id invalid chars {trad_id}"))
        if trad.get("language_id") not in languages:
            issues.append(Issue(core / "traditions.json", f"tradition language_id missing {trad_id}"))

    # Sources
    for text_id, src in sources.items():
        if not ID_RE.match(text_id):
            issues.append(Issue(core / "sources.json", f"text_id invalid chars {text_id}"))
        if src.get("language_id") not in languages:
            issues.append(Issue(core / "sources.json", f"source language_id missing {text_id}"))
        if src.get("tradition_id") not in traditions:
            issues.append(Issue(core / "sources.json", f"source tradition_id missing {text_id}"))
        if text_id != text_id.lower():
            warn(core / "sources.json", f"text_id not lowercase {text_id}")
        trad = traditions.get(src.get("tradition_id"))
        if trad and src.get("language_id") != trad.get("language_id"):
            warn(core / "sources.json", f"text_id {text_id} language_id differs from tradition")
        if src.get("books_included"):
            for bid in src["books_included"]:
                if bid not in books:
                    issues.append(Issue(core / "sources.json", f"books_included unknown {bid}"))

    # Strongs
    for strongs_id, se in strongs.items():
        if not ID_RE.match(strongs_id):
            issues.append(Issue(strongs_path, f"strongs_id invalid chars {strongs_id}"))
        if se.get("language_id") not in languages:
            issues.append(Issue(strongs_path, f"strongs language_id missing {strongs_id}"))

    # Lemmas
    if not lemmas_dir.exists():
        issues.append(Issue(lemmas_dir, "missing lemmas directory"))
        return issues

    lemmas: Dict[str, dict] = {}
    for lemma_file in lemmas_dir.glob("lemmas_*.json"):
        for lemma in read_json(lemma_file):
            lemma_id = lemma.get("lemma_id")
            if lemma_id in lemmas:
                issues.append(Issue(lemma_file, f"duplicate lemma_id {lemma_id}"))
            lemmas[lemma_id] = lemma
            if lemma.get("language_id") not in languages:
                issues.append(Issue(lemma_file, f"lemma language_id missing {lemma_id}"))
            if not ID_RE.match(lemma_id):
                issues.append(Issue(lemma_file, f"lemma_id invalid chars {lemma_id}"))
            if lemma.get("strongs_id"):
                sid = lemma["strongs_id"]
                if not ID_RE.match(sid):
                    issues.append(Issue(lemma_file, f"lemma strongs_id invalid chars {sid}"))
                if strongs and sid not in strongs:
                    issues.append(Issue(lemma_file, f"lemma strongs_id missing {sid}"))
            
            # Gloss validation
            gloss = lemma.get("gloss")
            if gloss is not None:
                if not isinstance(gloss, list):
                    issues.append(Issue(lemma_file, f"lemma gloss must be array for {lemma_id}"))
                else:
                    seen_gloss = set()
                    for g in gloss:
                        if not isinstance(g, str):
                            issues.append(Issue(lemma_file, f"lemma gloss must be string array for {lemma_id}"))
                        else:
                            if g in seen_gloss:
                                issues.append(Issue(lemma_file, f"lemma gloss duplicate '{g}' for {lemma_id}"))
                            seen_gloss.add(g)
            
            # Gloss_detail validation
            gloss_detail = lemma.get("gloss_detail")
            if gloss_detail is not None:
                if not isinstance(gloss_detail, dict):
                    issues.append(Issue(lemma_file, f"lemma gloss_detail must be object for {lemma_id}"))
                else:
                    source = gloss_detail.get("source")
                    if source and not isinstance(source, str):
                        issues.append(Issue(lemma_file, f"lemma gloss_detail.source must be string for {lemma_id}"))
                    
                    raw = gloss_detail.get("raw")
                    if raw is not None:
                        if not isinstance(raw, list):
                            issues.append(Issue(lemma_file, f"lemma gloss_detail.raw must be array for {lemma_id}"))
                    
                    expanded = gloss_detail.get("expanded")
                    if expanded is not None:
                        if not isinstance(expanded, list):
                            issues.append(Issue(lemma_file, f"lemma gloss_detail.expanded must be array for {lemma_id}"))
                        else:
                            expanded_set = set(expanded)
                            seen_exp = set()
                            for e in expanded:
                                if not isinstance(e, str):
                                    issues.append(Issue(lemma_file, f"lemma gloss_detail.expanded must be string array for {lemma_id}"))
                                else:
                                    if e in seen_exp:
                                        issues.append(Issue(lemma_file, f"lemma gloss_detail.expanded duplicate '{e}' for {lemma_id}"))
                                    seen_exp.add(e)
                            
                            # Cross-field: gloss ⊆ expanded (SHOULD)
                            if gloss is not None and expanded is not None:
                                for g in gloss:
                                    if g not in expanded_set:
                                        warn(lemma_file, f"lemma gloss '{g}' not in gloss_detail.expanded for {lemma_id}")

    # Texts
    if not texts_dir.exists():
        issues.append(Issue(texts_dir, "missing texts directory"))
        return issues

    words: Dict[str, dict] = {}
    morphemes: Dict[str, dict] = {}
    tokens: Dict[str, dict] = {}

    word_positions: Dict[Tuple[str, str], List[int]] = {}
    morph_positions: Dict[Tuple[str, str], List[int]] = {}
    token_positions: Dict[Tuple[str, str], List[int]] = {}

    for lang_dir in texts_dir.iterdir():
        if not lang_dir.is_dir():
            continue
        for text_dir in lang_dir.iterdir():
            if not text_dir.is_dir():
                continue
            word_file = text_dir / "words.json"
            morph_file = text_dir / "morphemes.json"
            token_file = text_dir / "tokens.json"

            if word_file.exists():
                for w in read_json(word_file):
                    wid = w.get("word_id")
                    if wid in words:
                        issues.append(Issue(word_file, f"duplicate word_id {wid}"))
                    words[wid] = w
                    if w.get("text_id") not in sources:
                        issues.append(Issue(word_file, f"word text_id missing {w.get('text_id')}"))
                    if w.get("verse_id") not in verses:
                        issues.append(Issue(word_file, f"word verse_id missing {w.get('verse_id')}"))
                    if not WORD_ID_RE.match(wid):
                        issues.append(Issue(word_file, f"word_id format {wid}"))
                    if not ID_RE.match(wid):
                        issues.append(Issue(word_file, f"word_id invalid chars {wid}"))
                    if w.get("position") < 1:
                        issues.append(Issue(word_file, f"word position <1 {wid}"))
                    key = (w.get("text_id"), w.get("verse_id"))
                    word_positions.setdefault(key, []).append(w.get("position"))

            if morph_file.exists():
                for m in read_json(morph_file):
                    mid = m.get("morpheme_id")
                    if mid in morphemes:
                        issues.append(Issue(morph_file, f"duplicate morpheme_id {mid}"))
                    morphemes[mid] = m
                    if m.get("text_id") not in sources:
                        issues.append(Issue(morph_file, f"morpheme text_id missing {m.get('text_id')}"))
                    if m.get("verse_id") not in verses:
                        issues.append(Issue(morph_file, f"morpheme verse_id missing {m.get('verse_id')}"))
                    if m.get("lemma_id") not in lemmas:
                        issues.append(Issue(morph_file, f"morpheme lemma_id missing {m.get('lemma_id')}"))
                    else:
                        lemma = lemmas.get(m.get("lemma_id"))
                        source = sources.get(m.get("text_id"))
                        if lemma and source and lemma.get("language_id") != source.get("language_id"):
                            issues.append(Issue(morph_file, f"morpheme lemma language mismatch {mid}"))
                    if m.get("word_id") not in words:
                        issues.append(Issue(morph_file, f"morpheme word_id missing {m.get('word_id')}"))
                    if not MORPH_ID_RE.match(mid):
                        issues.append(Issue(morph_file, f"morpheme_id format {mid}"))
                    if not ID_RE.match(mid):
                        issues.append(Issue(morph_file, f"morpheme_id invalid chars {mid}"))
                    if m.get("position") < 1:
                        issues.append(Issue(morph_file, f"morpheme position <1 {mid}"))
                    key = (m.get("text_id"), m.get("verse_id"))
                    morph_positions.setdefault(key, []).append(m.get("position"))
                    w = words.get(m.get("word_id"))
                    if w:
                        if w.get("verse_id") != m.get("verse_id") or w.get("text_id") != m.get("text_id"):
                            issues.append(Issue(morph_file, f"morpheme word linkage mismatch {mid}"))
                    piw = m.get("position_in_word")
                    if piw is not None and piw < 1:
                        issues.append(Issue(morph_file, f"position_in_word <1 {mid}"))

            if token_file.exists():
                for t in read_json(token_file):
                    tid = t.get("token_id")
                    if tid in tokens:
                        issues.append(Issue(token_file, f"duplicate token_id {tid}"))
                    tokens[tid] = t
                    if t.get("text_id") not in sources:
                        issues.append(Issue(token_file, f"token text_id missing {t.get('text_id')}"))
                    if t.get("verse_id") not in verses:
                        issues.append(Issue(token_file, f"token verse_id missing {t.get('verse_id')}"))
                    if not TOKEN_ID_RE.match(tid):
                        issues.append(Issue(token_file, f"token_id format {tid}"))
                    if not ID_RE.match(tid):
                        issues.append(Issue(token_file, f"token_id invalid chars {tid}"))
                    if t.get("position") < 1:
                        issues.append(Issue(token_file, f"token position <1 {tid}"))
                    key = (t.get("text_id"), t.get("verse_id"))
                    token_positions.setdefault(key, []).append(t.get("position"))
                    ttype = t.get("token_type")
                    if ttype == "punctuation":
                        if t.get("word_id") is not None or t.get("morpheme_id") is not None:
                            issues.append(Issue(token_file, f"punctuation token has word/morpheme {tid}"))
                    elif ttype == "word" or ttype is None:
                        if t.get("word_id") is None and t.get("morpheme_id") is None:
                            issues.append(Issue(token_file, f"word token missing word_id/morpheme_id {tid}"))

    for (text_id, verse_id), positions in word_positions.items():
        if sorted(positions) != list(range(1, max(positions) + 1)):
            issues.append(Issue(root, f"word positions not contiguous for {text_id} {verse_id}"))
        if len(set(positions)) != len(positions):
            issues.append(Issue(root, f"word positions not unique for {text_id} {verse_id}"))
    for (text_id, verse_id), positions in morph_positions.items():
        if sorted(set(positions)) != sorted(positions):
            issues.append(Issue(root, f"morpheme positions duplicate for {text_id} {verse_id}"))
        ordered = sorted(positions)
        if ordered != list(range(1, max(ordered) + 1)):
            warn(root, f"morpheme positions not contiguous for {text_id} {verse_id}")
    for (text_id, verse_id), positions in token_positions.items():
        ordered = sorted(positions)
        if len(set(positions)) != len(positions):
            issues.append(Issue(root, f"token positions not unique for {text_id} {verse_id}"))
        if ordered != list(range(1, max(ordered) + 1)):
            warn(root, f"token positions not contiguous for {text_id} {verse_id}")

    # Coverage: a source declaring books_included should have on-disk word
    # data for exactly the declared books.
    observed_books: Dict[str, set] = {}
    for w in words.values():
        verse = verses.get(w.get("verse_id"))
        if w.get("text_id") and verse:
            observed_books.setdefault(w["text_id"], set()).add(verse.get("book_id"))
    for text_id, src in sources.items():
        declared = src.get("books_included")
        if not declared:
            continue
        actual = observed_books.get(text_id, set())
        if set(declared) != actual:
            warn(
                core / "sources.json",
                f"source {text_id} books_included {sorted(set(declared))} "
                f"!= on-disk coverage {sorted(actual)}",
            )

    # Alignments
    if alignments_dir.exists():
        group_meta: Dict[Tuple[str, str, str, str], Tuple[str, float]] = {}
        for align_file in alignments_dir.glob("*.json"):
            for a in read_json(align_file):
                aid = a.get("alignment_id")
                if not ALIGNMENT_ID_RE.match(aid):
                    issues.append(Issue(align_file, f"alignment_id format {aid}"))
                if not ID_RE.match(aid):
                    issues.append(Issue(align_file, f"alignment_id invalid chars {aid}"))
                if a.get("source_text_id") not in sources:
                    issues.append(Issue(align_file, f"alignment source_text_id missing {aid}"))
                if a.get("target_text_id") not in sources:
                    issues.append(Issue(align_file, f"alignment target_text_id missing {aid}"))
                if a.get("source_text_id") == a.get("target_text_id"):
                    issues.append(Issue(align_file, f"alignment source=target {aid}"))
                if a.get("verse_id") not in verses:
                    issues.append(Issue(align_file, f"alignment verse_id missing {aid}"))
                if a.get("source_morpheme_id") not in morphemes:
                    issues.append(Issue(align_file, f"alignment source_morpheme missing {aid}"))
                if a.get("target_morpheme_id") not in morphemes:
                    issues.append(Issue(align_file, f"alignment target_morpheme missing {aid}"))
                conf = a.get("confidence")
                if not isinstance(conf, (int, float)) or not (0.0 <= conf <= 1.0):
                    issues.append(Issue(align_file, f"alignment confidence out of range {aid}"))
                else:
                    if isinstance(conf, float):
                        s = f"{conf:.10f}".rstrip("0").rstrip(".")
                        if "." in s and len(s.split(".")[1]) > 2:
                            warn(align_file, f"alignment confidence has >2 decimal places {aid}")
                group_id = a.get("alignment_group_id")
                if group_id is not None:
                    if not ID_RE.match(group_id):
                        issues.append(Issue(align_file, f"alignment_group_id invalid chars {aid}"))
                    key = (
                        a.get("verse_id"),
                        a.get("source_text_id"),
                        a.get("target_text_id"),
                        group_id,
                    )
                    group_type = a.get("alignment_type")
                    group_conf = a.get("confidence")
                    prior = group_meta.get(key)
                    if prior is None:
                        group_meta[key] = (group_type, group_conf)
                    else:
                        if prior[0] != group_type:
                            warn(align_file, f"alignment_group_id type mismatch {aid}")
                        if prior[1] != group_conf:
                            warn(align_file, f"alignment_group_id confidence mismatch {aid}")
                sm = morphemes.get(a.get("source_morpheme_id"))
                tm = morphemes.get(a.get("target_morpheme_id"))
                if sm and sm.get("text_id") != a.get("source_text_id"):
                    issues.append(Issue(align_file, f"alignment source_morpheme text mismatch {aid}"))
                if tm and tm.get("text_id") != a.get("target_text_id"):
                    issues.append(Issue(align_file, f"alignment target_morpheme text mismatch {aid}"))
                if sm and tm:
                    if sm.get("verse_id") != a.get("verse_id") or tm.get("verse_id") != a.get("verse_id"):
                        issues.append(Issue(align_file, f"alignment verse mismatch {aid}"))
                if a.get("source_token_id") is not None and a.get("source_token_id") not in tokens:
                    issues.append(Issue(align_file, f"alignment source_token_id missing {aid}"))
                if a.get("target_token_id") is not None and a.get("target_token_id") not in tokens:
                    issues.append(Issue(align_file, f"alignment target_token_id missing {aid}"))

    return issues


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate OpenBiblicalDataset datasets.")
    parser.add_argument(
        "--version",
        action="version",
        version=f"OBD Validator {__version__} (Schema {SUPPORTED_SCHEMA})",
    )
    parser.add_argument("paths", nargs="+", help="Dataset root path(s) to validate.")
    parser.add_argument(
        "--enforce-should",
        action="store_true",
        help="Treat SHOULD/RECOMMENDED checks as errors.",
    )
    parser.add_argument(
        "--partial",
        action="store_true",
        help=(
            "Indicates that the input represents a partial corpus. "
            "Suppresses completeness-assumption warnings only. "
            "Does NOT disable any MUST/MUST NOT validation rules."
        ),
    )
    args = parser.parse_args(argv)

    all_issues: List[Issue] = []
    for raw in args.paths:
        root = Path(raw)
        if not root.exists():
            all_issues.append(Issue(root, "path does not exist"))
            continue
        all_issues.extend(
            validate_dataset(root, enforce_should=args.enforce_should, partial=args.partial)
        )

    errors = [i for i in all_issues if not i.is_warning]
    warnings = [i for i in all_issues if i.is_warning]

    for issue in errors:
        print(f"ERROR: {issue.path}: {issue.message}")
    for issue in warnings:
        print(f"WARN:  {issue.path}: {issue.message}")

    if errors:
        return 1
    if warnings:
        print("OK: validation passed with warnings")
        return 0
    print("OK: validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
