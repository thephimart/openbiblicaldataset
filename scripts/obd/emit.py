"""S3 — output generation orchestration (design §9.1–§9.5; delegated
specifications §4–§5).

Layout per spec/repository-layout.md:

    data/core/languages.json      build-generated (Q8)
    data/core/traditions.json     build-generated (Q8)
    data/core/verses.json         build-generated (Q8)
    data/core/strongs.json        build-generated (Q8)
    data/core/dataset.json        build-generated, LAST (§9.5)
    data/texts/<lang>/<text_id>/words.json + morphemes.json
    data/lemmas/lemmas_<lang>.json
    data/alignments/<family>.json (confirmed tiers only)

``books.json`` and ``sources.json`` are **maintained** (Q8 approved
classification): read here, never repaired here.

Generation unit is the book; corpus-wide family files are assembled
from per-book partitions in canonical order; deterministic ordering
within partitions; stable identifiers across partitions.
"""

import datetime
import hashlib
import json
import uuid
from pathlib import Path

from . import ids
from . import serialize

LANGUAGE_OF_TEXT_ID = {
    "wlc": "heb",
    "sblgnt": "grc",
    "kjv1769": "eng",
}

# Language table: the schema's own Language Codes / example values
# (spec/schema.md — frozen spec content, not invented metadata).
LANGUAGE_TABLE = {
    "heb": {"language_id": "heb", "name": "Biblical Hebrew",
            "iso639_3": "heb", "text_direction": "rtl"},
    "grc": {"language_id": "grc", "name": "Koine Greek",
            "iso639_3": "grc", "text_direction": "ltr"},
    "eng": {"language_id": "eng", "name": "English",
            "iso639_3": "eng", "text_direction": "ltr"},
}

# Tradition table: the project's own curated tradition identities for
# the three maintained sources.json tradition_ids (values as curated
# in examples/gen1_jhn1/core/traditions.json — project content, not
# invented here). A sources.json tradition_id outside this table is a
# fail-closed error (registry drift is reported, never silently
# absorbed).
TRADITION_TABLE = {
    "masoretic": {"tradition_id": "masoretic", "name": "Masoretic Text",
                  "language_id": "heb",
                  "description": "Traditional Hebrew Bible textual "
                                 "tradition"},
    "sblgnt": {"tradition_id": "sblgnt",
               "name": "SBL Greek New Testament",
               "language_id": "grc",
               "description": "Critical Greek New Testament tradition "
                              "(SBLGNT edition)"},
    "king_james": {"tradition_id": "king_james",
                   "name": "King James tradition",
                   "language_id": "eng",
                   "description": "King James English translation "
                                  "tradition"},
}

# Dataset version (owner direction 2027-01-01, final-audit follow-up):
# the 0.1.0 line is the development baseline. The completed release
# candidate built as 1.0.0 (content digest 4c2aee95…) is preserved
# unchanged as historical evidence; its version/provenance are never
# rewritten. Schema version is independent (SCHEMA_VERSION below).
DATASET_VERSION = "0.1.0"
SCHEMA_VERSION = "0.2.0"


class EmitError(Exception):
    """Output-generation contract violation (hard stop)."""


# -- text-family files -----------------------------------------------------

def emit_family(output_root, text_id, book_partitions):
    """Write one family's words.json / morphemes.json.

    ``book_partitions``: ordered list of (book_id, words, morphemes)
    in canonical book order — the per-book generation unit; the
    family file concatenates the partitions deterministically.
    """
    language = LANGUAGE_OF_TEXT_ID[text_id]
    base = Path(output_root) / "texts" / language / text_id
    words, morphemes = [], []
    for _book_id, w, m in book_partitions:
        words.extend(w)
        morphemes.extend(m)
    _assert_reading_order(words, f"{text_id} words")
    _assert_reading_order(morphemes, f"{text_id} morphemes")
    serialize.write_file(base / "words.json",
                         serialize.dumps_list(words, "out.word"))
    serialize.write_file(base / "morphemes.json",
                         serialize.dumps_list(morphemes, "out.morpheme"))
    return base


def emit_lemmas(output_root, language, lemma_records):
    """Write data/lemmas/lemmas_<language>.json (sorted by lemma_id)."""
    path = Path(output_root) / "lemmas" / f"lemmas_{language}.json"
    serialize.write_file(path,
                         serialize.dumps_list(lemma_records, "out.lemma"))
    return path


# -- alignment expansion and emission (design §9.3; spec §4) --------------

def output_group_ids_scoped(ir_records, verse_key_fn):
    """The finalized group-ID function (delegated spec §4).

    Per (verse, family) scope: distinct non-null IR group IDs ordered
    by first appearance of any of their records in canonical order;
    output IDs ``agrp.<VERSE>.<NN>``. Never merges, splits, or
    creates groups. Returns ``(group_map, scopes)`` where ``group_map``
    maps IR group ID → output group ID.
    """
    scopes = {}
    for rec in ir_records:
        if rec["alignment_group_id"] is not None:
            scopes.setdefault((rec["verse_id"], rec["family"]), {})
    # First-appearance order over canonically ordered records.
    for rec in sorted(ir_records, key=lambda r: ids.alignment_sort_key(
            r, verse_key_fn)):
        gid = rec["alignment_group_id"]
        if gid is None:
            continue
        scope = scopes[(rec["verse_id"], rec["family"])]
        if gid not in scope:
            scope[gid] = ids.output_group_id(rec["verse_id"],
                                             len(scope) + 1)
    group_map = {gid: out for scope in scopes.values()
                 for gid, out in scope.items()}
    return group_map, scopes


def emit_alignments(output_root, family, ir_records, entity_maps,
                    registry):
    """Emit one family's alignment file (confirmed tiers only).

    ``entity_maps``:
      ``source_entity(verse_id, position)`` → source-side morpheme
      entity ID (WLC 1:1/C3 anchor; SBLGNT 1:1);
      ``target_entities(verse_id, element_position)`` → ordered list
      of derived morpheme entity IDs for the chunk element.

    Output alignment IDs: ``align.<VERSE>.<source>-<target>.<NN>``
    numbered sequentially over the expanded entities in canonical
    order within each verse scope (target-first expansion order,
    design §9.3). Group IDs per the finalized group-ID function; T1
    entities carry null.
    """
    confirmed = [r for r in ir_records if r["tier"] in ("T1", "T2")]
    confirmed.sort(key=lambda r: ids.alignment_sort_key(
        r, registry.verse_sort_key))

    group_map, _scopes = output_group_ids_scoped(
        confirmed, registry.verse_sort_key)

    out_records = []
    per_verse_number = {}
    for rec in confirmed:
        verse = rec["verse_id"]
        source_ids = [entity_maps["source_entity"](verse, ref["position"])
                      for ref in rec["source_refs"]]
        target_ids = []
        for ref in rec["target_refs"]:
            target_ids.extend(entity_maps["target_entities"](
                verse, ref["position"]))
        if not source_ids or not target_ids:
            raise EmitError(
                f"alignment {rec.get('alignment_id')} has an empty "
                f"entity mapping side — expansion requires full spans")
        gid = rec["alignment_group_id"]
        output_gid = group_map.get(gid) if gid is not None else None
        n = per_verse_number.get(verse, 0)
        ents = serialize.expand_alignment(rec, source_ids, target_ids,
                                          output_gid, n + 1)
        out_records.extend(ents)
        per_verse_number[verse] = n + len(ents)

    path = Path(output_root) / "alignments" / f"{family}.json"
    serialize.write_file(path,
                         serialize.dumps_list(out_records, "out.alignment"))
    return path, len(out_records)


# -- core-table population (design §9.4, Q8 classification) ---------------

def emit_core_tables(output_root, registry, sources_records,
                     verse_ids, lexical_records):
    """Regenerate the Q8 build-generated core tables.

    Resolves the six pre-existing sources.json validator errors
    (languages.json/traditions.json were empty) — the S3 structural
    tier must then show zero structural errors. Maintained files
    (books.json, sources.json) are read, never written, here.
    """
    core = Path(output_root) / "core"

    languages = [dict(LANGUAGE_TABLE[lid])
                 for lid in sorted({s["language_id"]
                                    for s in sources_records})]
    serialize.write_file(core / "languages.json",
                         serialize.dumps_list(languages, "out.language"))

    traditions, seen = [], set()
    for s in sources_records:
        tid = s["tradition_id"]
        if tid in seen:
            continue
        seen.add(tid)
        if tid not in TRADITION_TABLE:
            raise EmitError(
                f"sources.json tradition_id {tid!r} outside the "
                f"declared tradition table — registry drift is a "
                f"hard stop, never silently absorbed")
        traditions.append(dict(TRADITION_TABLE[tid]))
    serialize.write_file(core / "traditions.json",
                         serialize.dumps_list(traditions, "out.tradition"))

    # chapters.json: the Chapter population projected from the verse
    # inventory (owner direction 2026-12-25, Act C structural-gate
    # resolution — the validator requires every non-null
    # verse.chapter_id to resolve against the Chapter registry). A
    # chapter exists exactly when at least one source-supplied verse
    # record supports it: unsupported empty chapters are never
    # manufactured. Deterministic order: registry canon order, then
    # chapter number.
    canon = {b["book_id"]: b["canon_order"] for b in registry.books}
    chapters_by_id = {}
    for vid in verse_ids:
        book_id, chapter, _verse = vid.split(".")
        if book_id not in canon:
            raise EmitError(
                f"verse {vid} references book {book_id} outside the "
                f"registry — chapter derivation is a hard stop, never "
                f"a silent skip")
        chapter_id = f"{book_id}.{chapter}"
        entry = (book_id, int(chapter))
        previous = chapters_by_id.get(chapter_id)
        if previous is not None and previous != entry:
            raise EmitError(
                f"chapter {chapter_id} derived inconsistently "
                f"({previous} vs {entry})")
        chapters_by_id[chapter_id] = entry
    chapters = [
        {"chapter_id": chapter_id, "book_id": book_id,
         "chapter": number}
        for chapter_id, (book_id, number) in sorted(
            chapters_by_id.items(),
            key=lambda item: (canon[item[1][0]], item[1][1]))
    ]
    serialize.write_file(core / "chapters.json",
                         serialize.dumps_list(chapters, "out.chapter"))

    verses = []
    for vid in sorted(verse_ids, key=registry.verse_sort_key):
        book_id, chapter, verse = vid.split(".")
        verses.append({
            "verse_id": vid,
            "book_id": book_id,
            "chapter_id": f"{book_id}.{chapter}",
            "chapter": int(chapter),
            "verse": int(verse),
        })
    serialize.write_file(core / "verses.json",
                         serialize.dumps_list(verses, "out.verse"))

    # strongs.json: projected from the lexical set (DR-4: the Greek
    # lexical source is registered here in the build metadata layer,
    # never in sources.json). Gloss is empty — no lawful gloss source
    # is consumed (G3 abolished; §6.5). No-headword entries carry a
    # null lemma (permitted; never manufactured) and are disclosed
    # by count.
    strongs = []
    for rec in lexical_records:
        strongs.append({
            "strongs_id": f"G{rec['strongs']}",
            "language_id": "grc",
            "lemma": rec["headword"],
            "gloss": [],
        })
    serialize.write_file(core / "strongs.json",
                         serialize.dumps_list(strongs, "out.strongs"))
    return core


# -- lemma-origin metadata (decision 2, machine-readable marking) ----------

def emit_dataset_metadata(output_root, contract_version="decision-2 "
                          "revision 1"):
    """Informational metadata file: the per-language lemma-origin map
    (decision 2 Representation — "a per-language lemma-origin map
    (heb and grc: source-provided, with their source identifiers;
    eng: derived, with a pointer to DERIVATION.md and the contract
    version)"). MUST NOT contradict the descriptor; lives outside
    data/core/dataset.json (identity stays normative-only)."""
    metadata = {
        "lemma_origins": {
            "heb": {
                "origin": "source-provided",
                "source": "OSHB v2.2 <w lemma> attribute (verbatim)",
                "identifier_basis": "sanitized OSHB lemma attribute "
                                    "(design §8.2)",
            },
            "grc": {
                "origin": "source-provided",
                "source": "MorphGNT (SBLGNT Edition) lemma column "
                          "(authoritative, used as-is)",
                "identifier_basis": "SBL transliteration of the lemma "
                                    "surface (spec/transliteration.md)",
            },
            "eng": {
                "origin": "derived",
                "contract": contract_version,
                "pointer": "DERIVATION.md (the full contract, table, "
                           "guard lists, and rule versions are frozen "
                           "there)",
                "additive_stack": (
                    "Post-Decision-2 additive resolution stack "
                    "(owner-authorized 2026-12-28; documented in "
                    "docs/DERIVATION-v1.0.md, addendum 'Canonical "
                    "English lemma emission integration'): frozen "
                    "Decision-2 first (never overridden), then the "
                    "deterministic extension, then class-gated "
                    "mechanism dispositions (adjudication asset "
                    "unresolved-adjudications.json v1.1.0; pinned "
                    "external lexicon external-lexicon-en-v1.json, "
                    "fail-closed). Protected, pending, judgment, and "
                    "abstained tokens keep null lemmas — never "
                    "manufactured. Per-occurrence audit: the build's "
                    "resolution-stack-report.json validation "
                    "artifact; full re-derivation is deterministic "
                    "from the pinned inputs."),
            },
        },
    }
    path = Path(output_root) / "dataset-metadata.json"
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(metadata, fh, ensure_ascii=False, indent=2,
                  sort_keys=True)
        fh.write("\n")
    return path


# -- digest and dataset.json (design §9.5) ----------------------------------

def content_digest(output_root):
    """Deterministic content digest: SHA-256 over sorted relative
    paths + exact file bytes of the generated output tree, excluding
    dataset.json (it carries the digest) and dataset-metadata.json
    (informational, non-content). Sorted iteration; no timestamps."""
    h = hashlib.sha256()
    root = Path(output_root)
    paths = sorted(p for p in root.rglob("*") if p.is_file())
    for p in paths:
        rel = p.relative_to(root).as_posix()
        if rel in ("core/dataset.json", "dataset-metadata.json"):
            continue
        h.update(rel.encode("utf-8"))
        with open(p, "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()


def finalize_dataset(output_root, dataset_name=None,
                     dataset_license=None):
    """Generate ``data/core/dataset.json`` — LAST (design §9.1/§9.5).

    Fresh UUIDv4 ``dataset_id`` (never reused, even on matching
    content); ``build_timestamp`` actual UTC with fractional-second
    precision; ``content_digest`` as the documented Extension-Policy
    field; ``dataset_version`` 0.1.0 (development baseline; owner
    direction 2027-01-01); ``schema_version`` 0.2.0.
    Volatile identity fields exist only here — outside the IR and
    outside content comparison (S5).
    """
    digest = content_digest(output_root)
    dataset = {
        "dataset_id": str(uuid.uuid4()),
        "dataset_version": DATASET_VERSION,
        "build_timestamp": datetime.datetime.now(
            datetime.timezone.utc).isoformat(),
        "schema_version": SCHEMA_VERSION,
        "content_digest": digest,
    }
    if dataset_name is not None:
        dataset["dataset_name"] = dataset_name
    if dataset_license is not None:
        dataset["dataset_license"] = dataset_license
    serialize._assert_nfc_strings(dataset)
    ordered = {k: dataset[k]
               for k in serialize.FIELD_ORDER["out.dataset"]
               if k in dataset}
    payload = json.dumps(ordered, ensure_ascii=False, indent=2,
                         separators=(",", ": ")) + "\n"
    path = Path(output_root) / "core" / "dataset.json"
    serialize.write_file(path, payload)
    return path, digest


# -- internal helpers --------------------------------------------------------

def _assert_reading_order(records, label):
    """Per-verse positions unique and ascending in reading order
    (schema Position Semantics; family files are assembled in
    canonical book order)."""
    prev_verse, prev_pos = None, None
    for r in records:
        if r["verse_id"] != prev_verse:
            prev_verse, prev_pos = r["verse_id"], None
        if prev_pos is not None and r["position"] <= prev_pos:
            raise EmitError(
                f"{label}: position order violation at "
                f"{r['verse_id']} position {r['position']} after "
                f"{prev_pos}")
        prev_pos = r["position"]