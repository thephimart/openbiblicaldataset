"""Deterministic identifier functions.

IR-level numbering per v11 §2.7 (carried by design §3.5):

- ``alignment_id``: ``align.<VERSE>.<family>.<NNNN>`` — the record's
  1-based rank within its ``(verse_id, family)`` scope in the §2.7
  sort order, zero-padded to 4 digits.
- ``alignment_group_id``: ``grp.<VERSE>.<family>.<NNNN>`` — 1-based
  rank of the group's first appearance in sort order within
  ``(verse_id, family)``, zero-padded.

Output-level numbering per design §9.3 and the finalized delegated
specifications:

- output ``alignment_id``: ``align.<VERSE>.<source>-<target>.<NN>``
  derived deterministically from the IR record;
- output group ID: ``agrp.<VERSE>.<NN>`` — per (verse, family) scope,
  ordinals by canonical first-appearance order over the scope's IR
  group IDs; deterministic, scope-unique, never merges/splits/creates
  groups.

Output entity IDs per spec/canonical-id-rules.md:
``VERSE.TEXTID.w#`` / ``VERSE.TEXTID.m#``.
"""

import re

_ID_CHARSET = re.compile(r"^[a-zA-Z0-9._-]+$")

# v11 §2.7 normative sort order for a family file:
# (verse canonical order — supplied by the caller via books registry —,
#  chunk_anchor.position, tier order T1<T2<T3,
#  first source_refs position, first target_refs position).
_TIER_ORDER = {"T1": 0, "T2": 1, "T3": 2}


def alignment_sort_key(record, verse_key_fn):
    """Total sort order per v11 §2.7; the chain is total under the
    record-per-relationship rule (tail tie-breaks retained for
    defense)."""
    refs_s = record.get("source_refs") or [{}]
    refs_t = record.get("target_refs") or [{}]
    return (
        verse_key_fn(record["verse_id"]),
        record["chunk_anchor"]["position"],
        _TIER_ORDER[record["tier"]],
        refs_s[0]["position"],
        refs_t[0]["position"],
    )


def ir_alignment_id(verse_id, family, rank):
    return f"align.{verse_id}.{family}.{rank:04d}"


def ir_group_id(verse_id, family, rank):
    return f"grp.{verse_id}.{family}.{rank:04d}"


def output_alignment_id(verse_id, source_text_id, target_text_id, number):
    return f"align.{verse_id}.{source_text_id}-{target_text_id}.{number:02d}"


def output_group_id(verse_id, number):
    return f"agrp.{verse_id}.{number:02d}"


def word_id(verse_id, text_id, position):
    return f"{verse_id}.{text_id}.w{position}"


def morpheme_id(verse_id, text_id, position):
    return f"{verse_id}.{text_id}.m{position}"


def assert_identifier(value):
    """spec/canonical-id-rules.md: IDs are ASCII and match
    [a-zA-Z0-9._-]."""
    if not _ID_CHARSET.match(value):
        raise ValueError(f"identifier violates ID charset: {value!r}")
    return value


def sanitize_id_component(value, trim=True):
    """Deterministic sanitization of a source-provided value into an
    ID-charset component (non [a-zA-Z0-9] characters become '.';
    runs collapse; leading/trailing '.' trimmed when ``trim``). Used
    for the source-provided Hebrew lemma identity (design §9.2: the
    anchor's lemma_id is honestly the word's OSHB lemma attribute;
    the charset rule forces deterministic encoding, never semantic
    invention).

    ``trim`` defaults to true for every existing caller (Greek,
    English, the transliteration field). The Hebrew lemma-id path
    passes ``trim=False`` (owner-approved 2026-12-29, decision
    ``heb-lemma-type-encoding``): the documented charset rule then
    applies as written, so the source's trailing '+' lemma-type
    markers ('6914+') stay distinct from base values ('6914')
    instead of collapsing onto them. See docs/DERIVATION-v1.0.md."""
    out = []
    prev_dot = False
    for ch in value:
        if ch.isascii() and (ch.isalnum()):
            out.append(ch)
            prev_dot = False
        elif not prev_dot:
            out.append(".")
            prev_dot = True
    result = "".join(out)
    return result.strip(".") if trim else result
