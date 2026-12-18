"""S1 ingester — sblgnt via MorphGNT (verse-scoped NT Greek source;
design §5.2, record contract §3.3.1 / v11 §3.1).

Format evidence (contract stated against the verified format):

- 27 per-book files; every line is exactly seven
  whitespace-separated fields with a six-digit reference. The
  TAB/TSV documentation discrepancy is recorded, not fixed.
- Reference numbering is the SBLGNT-edition book numbering
  (verified against the pinned Jn file: John is edition book ``04``,
  chapters/verses two digits each). The edition book code maps to the
  NT canonical index from books.json (John, canon_order 43, is NT
  index 4).
- Field roles (verified against the pinned file and the
  decision-3-validated example builder's column mapping):
  ``ref, pos, parse, text, word, normalized, lemma`` —
  ``morph_tag`` = field 2 (``pos``, e.g. ``N-``), ``features`` =
  field 3 (``parse``), surface = the clean word column (field 5),
  lemma = field 7.
- MorphGNT is the sole Greek NT authority; a missing/empty lemma is a
  malformed-line hard error, never a null.
"""

from . import normalize

SOURCE_ID = "sblgnt"


class MorphGntParseError(Exception):
    """Deterministic parse failure (malformed line; never retried)."""


def _ref_to_verse(ref, registry):
    if len(ref) != 6 or not ref.isdigit():
        raise MorphGntParseError(f"malformed reference {ref!r}")
    edition_book = int(ref[0:2])
    chapter = int(ref[2:4])
    verse = int(ref[4:6])
    nt_books = registry.nt_books()
    if not (1 <= edition_book <= len(nt_books)):
        raise MorphGntParseError(
            f"SBLGNT-edition book code {edition_book} outside 1.."
            f"{len(nt_books)}"
        )
    book = nt_books[edition_book - 1]
    return f"{book['book_id']}.{chapter}.{verse}", book["book_id"]


def parse_file(text, registry):
    """Parse one MorphGNT per-book file into sblgnt word records.

    Returns ``(records, statistics)``. Every line must be exactly
    seven whitespace-separated fields; any deviation is a
    malformed-line hard error naming the line number.
    """
    records = []
    stats = {"lines": 0, "malformed_lines": 0}
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split()
        stats["lines"] += 1
        if len(parts) != 7:
            stats["malformed_lines"] += 1
            raise MorphGntParseError(
                f"line {lineno}: expected exactly 7 whitespace-separated "
                f"fields, found {len(parts)}"
            )
        ref, pos, parse, _text, word, _normalized, lemma = parts
        if not lemma:
            raise MorphGntParseError(
                f"line {lineno}: missing/empty lemma in MorphGNT line — "
                f"malformed-line hard error (never a null)"
            )
        verse_id, _book = _ref_to_verse(ref, registry)
        records.append({
            "verse_id": verse_id,
            "source_id": SOURCE_ID,
            "position": None,  # assigned below, contiguous per verse
            "surface": normalize.nfc(word),
            "normalized": normalize.greek_normalized(word),
            "lemma": lemma,
            "morph_tag": pos,
            "features": parse,
            "native": {"ref": ref, "fields": list(parts)},
        })

    # Contiguous positions per verse, in file order (source order is
    # canonical verse order within a book file).
    per_verse = {}
    for rec in records:
        per_verse.setdefault(rec["verse_id"], 0)
        per_verse[rec["verse_id"]] += 1
        rec["position"] = per_verse[rec["verse_id"]]

    verses = len({r["verse_id"] for r in records})
    stats["verses"] = verses
    stats["words"] = len(records)
    return records, stats
