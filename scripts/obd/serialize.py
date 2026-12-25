"""Deterministic serializer (design §3.8; spec/repository-layout.md).

Single FIELD_ORDER table — the one declared field order for every
record family and output entity. Rules:

- UTF-8, LF, NFC (asserted at construction; the serializer never
  re-normalizes at dump time — it asserts);
- ``json.dumps(..., ensure_ascii=False, indent=2,
  separators=(",", ": "))`` + trailing newline;
- no timestamps inside IR/output records (byte-identical
  reproduction required);
- key order = FIELD_ORDER; unknown keys are a serialization error
  (fail-closed: no silent field loss or addition).
"""

import json
import unicodedata

from . import ids

# The single FIELD_ORDER table.
FIELD_ORDER = {
    # -- IR records (v11 §3 contracts, carried in full) ---------------
    "ir.sblgnt": [
        "verse_id", "source_id", "position", "surface", "normalized",
        "lemma", "morph_tag", "features", "native",
    ],
    "ir.kjv1769": [
        "verse_id", "source_id", "position", "surface", "normalized",
        "strongs", "src", "src_suffixed", "split", "empty",
    ],
    "ir.wlc.word": [
        "verse_id", "source_id", "position", "surface", "normalized",
        "lemma", "morph", "morpheme_id", "n",
    ],
    "ir.wlc.morpheme": [
        "verse_id", "source_id", "word_position", "morpheme_index",
        "surface",
    ],
    "ir.lexical": [
        "source_id", "strongs", "headword", "headword_forms",
    ],
    "ir.alignment": [
        "alignment_id", "verse_id", "family", "source_text_id",
        "target_text_id", "tier", "alignment_group_id", "source_refs",
        "target_refs", "chunk_anchor", "confidence", "alignment_type",
        "evidence", "classification",
    ],
    # -- Output entities (spec/schema.md field listings — the order
    #    authority per delegated spec §5.1) -------------------------------
    "out.word": [
        "word_id", "verse_id", "text_id", "position", "surface",
        "normalized",
    ],
    "out.morpheme": [
        "morpheme_id", "word_id", "verse_id", "text_id", "position",
        "position_in_word", "surface", "lemma_id", "type", "pos",
        "x_obd_provenance",
    ],
    "out.lemma": [
        "lemma_id", "language_id", "surface", "transliteration",
        "gloss", "gloss_detail", "strongs_id",
    ],
    "out.alignment": [
        "alignment_id", "alignment_group_id", "verse_id",
        "source_text_id", "target_text_id", "source_morpheme_id",
        "target_morpheme_id", "source_token_id", "target_token_id",
        "confidence", "alignment_type",
    ],
    "out.verse": [
        "verse_id", "book_id", "chapter_id", "chapter", "verse",
    ],
    "out.chapter": [
        "chapter_id", "book_id", "chapter",
    ],
    "out.language": [
        "language_id", "name", "iso639_3", "text_direction",
    ],
    "out.tradition": [
        "tradition_id", "name", "language_id", "description",
    ],
    "out.strongs": [
        "strongs_id", "language_id", "lemma", "gloss",
    ],
    # -- Output core files ------------------------------------------------
    # dataset.json identity fields (spec/dataset-metadata.md) with the
    # content_digest Extension-Policy field last. Volatile fields
    # (dataset_id, build_timestamp) exist only here (design §9.5).
    "out.dataset": [
        "dataset_id", "dataset_name", "dataset_version",
        "parent_dataset_id", "build_timestamp", "dataset_license",
        "dataset_copyright", "dataset_publisher", "dataset_url",
        "schema_version", "content_digest",
    ],
}


class SerializeError(Exception):
    """Serialization contract violation (fail-closed)."""


def _assert_nfc_strings(value, path=""):
    if isinstance(value, str):
        if unicodedata.normalize("NFC", value) != value:
            raise SerializeError(
                f"non-NFC string at {path or '<root>'}: {value!r}")
    elif isinstance(value, dict):
        for k, v in value.items():
            _assert_nfc_strings(k, f"{path}.{k}")
            _assert_nfc_strings(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _assert_nfc_strings(v, f"{path}[{i}]")


def _order_record(record, kind):
    order = FIELD_ORDER[kind]
    unknown = set(record) - set(order)
    if unknown:
        raise SerializeError(
            f"{kind}: unknown field(s) {sorted(unknown)} — fail-closed")
    out = {}
    for key in order:
        if key in record:
            out[key] = record[key]
        # Fields absent from a record are omitted (schema-optional
        # fields: strongs_id, source_token_id, target_token_id,
        # x_obd_provenance, dataset identity optionals).
    return out


def dumps(record, kind):
    """Serialize one record deterministically (returns the exact
    file body string, including the trailing newline)."""
    _assert_nfc_strings(record)
    ordered = _order_record(record, kind)
    return json.dumps(ordered, ensure_ascii=False, indent=2,
                      separators=(",", ": ")) + "\n"


def dumps_list(records, kind):
    _assert_nfc_strings(records)
    ordered = [_order_record(r, kind) for r in records]
    return json.dumps(ordered, ensure_ascii=False, indent=2,
                      separators=(",", ": ")) + "\n"


def write_file(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


# -- output alignment expansion (design §9.3; delegated spec §4) -------
# T1 → one output entity; T2 → one entity per target-side morpheme
# entity against the source-side entity mapping, all sharing one
# output group ID. Expansion carries no evidential weight (O-1
# approved consequence); the group reading governs.
def expand_alignment(ir_record, source_entity_ids, target_entity_ids,
                     output_group_id, alignment_number):
    """Expand one confirmed IR relationship record into schema
    Alignment entities.

    ``source_entity_ids``: the source-side morpheme entity IDs for the
    record's ``source_refs`` (WLC 1:1 / C3 anchor mapping; SBLGNT
    1:1), in ascending source position order.
    ``target_entity_ids``: the derived morpheme entity IDs for the
    chunk element (element position ascending, then word ordinal
    ascending).
    ``output_group_id``: ``agrp.<VERSE>.<NN>`` for T2; None for T1.
    ``alignment_number``: the entity's canonical sequence number in
    the (verse, family) scope (schema ID format).
    """
    if ir_record["tier"] == "T3":
        raise SerializeError("T3 records are never emitted to output")
    if not source_entity_ids or not target_entity_ids:
        raise SerializeError(
            "alignment expansion requires non-empty entity mappings "
            "on both sides (full-span refs; §9.3)")
    out = []
    # Deterministic order: target morphemes (element position, then
    # word ordinal — the callers' ascending order), each against the
    # source-side entities in ascending position order. Output
    # alignment IDs number sequentially over the expanded entities
    # (uniqueness is asserted, never assumed).
    for target_id in target_entity_ids:
        for source_id in source_entity_ids:
            out.append({
                "alignment_id": ids.output_alignment_id(
                    ir_record["verse_id"], ir_record["source_text_id"],
                    ir_record["target_text_id"],
                    alignment_number + len(out)),
                "alignment_group_id": output_group_id,
                "verse_id": ir_record["verse_id"],
                "source_text_id": ir_record["source_text_id"],
                "target_text_id": ir_record["target_text_id"],
                "source_morpheme_id": source_id,
                "target_morpheme_id": target_id,
                "confidence": ir_record["confidence"],
                "alignment_type": ir_record["alignment_type"],
            })
    return out