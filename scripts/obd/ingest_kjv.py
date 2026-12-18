"""S1 ingester — kjv1769 (verse-scoped English source; design §5.1).

Acquisition: book-addressed plain bare-book diatheke calls (one call
per book, 66 calls derived from books.json — never hard-coded, never
per chapter), cached request-level under the D-17 cache contract
(``obd.cache``). This module implements the **parse layer**: the
deterministic transformation of cached Raw output into kjv1769 IR
records (design §3.3.2 / v11 §3.2 — the full carried contract,
including the ``split`` and ``src_suffixed`` fields).

Module-structure evidence (decision-3 record, "Module structure
observed" — the authoritative local evidence base):

- Strong's tags and TR lemma forms live in the ``savlm`` attribute of
  each ``<w>`` element as space-separated ``strong:G####`` and
  ``lemma.TR:...`` pairs; the capture excludes the closing quote.
  ``lemma.TR`` is never consumed or stored (manifest
  ``configuration.lemma_tr_policy``).
- ``src`` attributes index TR word positions; some carry a letter
  suffix (e.g., ``13n``); the digit part is the position
  (``src_suffixed`` counts suffixed tokens).
- Self-closing ``<w .../>`` elements are empty English slots.
- ``type="x-split-####"`` marks split-marker elements (``split``).

Failure handling: deterministic parse failure is an error, never
retried; persistent failure aborts naming the book; no partial book
ever enters the corpus.
"""

import re
import xml.sax.saxutils

from . import normalize

SOURCE_ID = "kjv1769"

# Verse header line: "<Book display name> <chapter>:<verse>: <text>".
# Display names differ from OSIS names ("I John", "II John",
# "III John", "Jude", "Revelation of John") and are taken from the
# output, not assumed — the parser matches the book name it was
# invoked with and stops at the first foreign-book header.
_HEADER_RE = re.compile(
    r"^(?P<book>.+?)\s+(?P<chapter>\d+):(?P<verse>\d+):\s?(?P<rest>.*)$"
)
_W_ELEMENT_RE = re.compile(r"<w\b(?P<attrs>[^>]*?)(?P<selfclose>/)?>(?P<text>.*?)</w>",
                           re.DOTALL)
_W_SELFCLOSE_RE = re.compile(r"<w\b(?P<attrs>[^>]*?)/>", re.DOTALL)
_SAVLM_RE = re.compile(r'savlm="([^"]*)"')
_STRONG_RE = re.compile(r"strong:([HG]\d+)")
_SRC_ATTR_RE = re.compile(r'\bsrc="([^"]*)"')
_TYPE_ATTR_RE = re.compile(r'\btype="([^"]*)"')
_SRC_TOKEN_RE = re.compile(r"^(\d+)([A-Za-z]*)$")


class KjvParseError(Exception):
    """Deterministic parse failure (never retried; aborts naming book)."""


def _element_attrs(attrs_str):
    return {
        "savlm": (_SAVLM_RE.search(attrs_str).group(1)
                  if _SAVLM_RE.search(attrs_str) else None),
        "src": (_SRC_ATTR_RE.search(attrs_str).group(1)
                if _SRC_ATTR_RE.search(attrs_str) else None),
        "type": (_TYPE_ATTR_RE.search(attrs_str).group(1)
                 if _TYPE_ATTR_RE.search(attrs_str) else None),
    }


def _parse_element(attrs_str, text):
    """One <w> element -> parsed facts (contract fields + observations).

    ``lemma.TR`` values are visible here for audit but are never
    consumed or stored as IR (manifest lemma_tr_policy).
    """
    attrs = _element_attrs(attrs_str)
    savlm = attrs["savlm"] or ""
    strongs = _STRONG_RE.findall(savlm)  # module element order, verbatim
    lemma_tr = re.findall(r"lemma\.TR:(\S+)", savlm)  # audit only

    src_values = []
    src_suffixed = 0
    if attrs["src"]:
        for token in attrs["src"].split():
            m = _SRC_TOKEN_RE.match(token)
            if not m:
                raise KjvParseError(f"unparsable src token {token!r}")
            src_values.append(int(m.group(1)))
            if m.group(2):
                src_suffixed += 1

    split = bool(attrs["type"] and attrs["type"].startswith("x-split"))

    inner = xml.sax.saxutils.unescape(text or "")
    surface = inner
    empty = not surface.split()  # no whitespace-separated word
    if empty:
        surface = ""

    return {
        "surface": surface,
        "normalized": normalize.english_normalized(surface) if surface else "",
        "strongs": strongs,
        "src": src_values,
        "src_suffixed": src_suffixed,
        "split": split,
        "empty": empty,
        "_lemma_tr_audit": lemma_tr,
    }


def parse_raw_book(raw_text, book_name, book_id):
    """Parse one book's Raw diatheke output into verse-ordered
    element records.

    Terminates at the first foreign-book header; structural boundary
    integrity is checked against the source-provided references
    (chapters and verses non-decreasing within the book — structural
    check only; OT verse-count assertions remain VerseMap-bounded).
    """
    verses = {}  # (chapter, verse) -> list of parsed elements
    order = []
    current = None
    book_seen = False

    def _flush():
        pass

    buffer_text = []

    def _commit():
        if current is None:
            return
        body = " ".join(buffer_text)
        elements = []
        # Elements in document order: full and self-closing forms.
        pos = 0
        for m in re.finditer(r"<w\b[^>]*?/>|<w\b.*?</w>", body, re.DOTALL):
            token = m.group(0)
            if token.endswith("/>"):
                attrs_m = re.match(r"<w\b([^>]*?)/>", token, re.DOTALL)
                elements.append(_parse_element(attrs_m.group(1), ""))
            else:
                attrs_m = re.match(r"<w\b([^>]*?)>", token, re.DOTALL)
                inner = token[attrs_m.end():]
                inner = inner[: inner.rfind("</w>")] if "</w>" in inner else inner
                elements.append(_parse_element(attrs_m.group(1), inner))
        verses[current] = elements
        order.append(current)

    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line == f"({book_name})":
            continue
        m = _HEADER_RE.match(line)
        if m:
            header_book = m.group("book").strip()
            if header_book != book_name:
                # First foreign-book header: terminate (book-block
                # boundary rule; book-addressed calls never include
                # the next book, but the guard is the contract).
                break
            book_seen = True
            _commit()
            current = (int(m.group("chapter")), int(m.group("verse")))
            buffer_text = [m.group("rest")] if m.group("rest") else []
        else:
            if current is not None:
                buffer_text.append(line)
    _commit()

    if not book_seen:
        raise KjvParseError(
            f"no {book_name!r} verse headers found in cached output"
        )

    # Structural boundary integrity: chapters/verses non-decreasing.
    prev = None
    for ref in order:
        if prev is not None:
            if ref[0] < prev[0] or (ref[0] == prev[0] and ref[1] < prev[1]):
                raise KjvParseError(
                    f"book-block boundary integrity failure in {book_id}: "
                    f"{ref} follows {prev}"
                )
        prev = ref

    records = []
    for (chapter, verse) in order:
        verse_id = f"{book_id}.{chapter}.{verse}"
        for position, el in enumerate(verses[(chapter, verse)], start=1):
            rec = {
                "verse_id": verse_id,
                "source_id": SOURCE_ID,
                "position": position,
                "surface": el["surface"],
                "normalized": el["normalized"],
                "strongs": list(el["strongs"]),
                "src": list(el["src"]),
                "src_suffixed": el["src_suffixed"],
                "split": el["split"],
                "empty": el["empty"],
            }
            records.append(rec)
    return records


def book_statistics(records):
    """Per-book counts for the manifest record_counts block."""
    verses = {r["verse_id"] for r in records}
    return {
        "verses": len(verses),
        "words": len(records),
        "empty_words": sum(1 for r in records if r["empty"]),
        "split_words": sum(1 for r in records if r["split"]),
        "u2019_surfaces": sum(1 for r in records if "\u2019" in r["surface"]),
        "untagged_elements": sum(1 for r in records if not r["strongs"]),
    }


def crosscheck(files_records):
    """Cross-file parse-consistency check (design §5.1): verses
    appearing in multiple cached files must parse identically.

    ``files_records`` maps file label -> record list. Comparison is
    per verse (the full parsed verse population), never per record.
    Returns the list of mismatches (verse_id, file_a, file_b);
    empty = consistent.
    """
    import json
    by_file = {}
    for label, records in files_records.items():
        verses = {}
        for rec in records:
            verses.setdefault(rec["verse_id"], []).append(rec)
        for vid, vrecs in verses.items():
            vrecs.sort(key=lambda r: r["position"])
            by_file.setdefault(vid, []).append(
                (label, json.dumps(vrecs, sort_keys=True,
                                   ensure_ascii=False)))
    mismatches = []
    for vid, entries in sorted(by_file.items()):
        first_label, first_json = entries[0]
        for label, rec_json in entries[1:]:
            if rec_json != first_json:
                mismatches.append((vid, first_label, label))
    return mismatches
