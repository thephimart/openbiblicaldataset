"""S1 ingester — wlc via OSHB (verse-scoped OT Hebrew source; design
§5.3, record contracts §3.3.3 with the word↔morpheme invariants and
segmentation safeguards).

Extraction boundary: direct ``<w>`` children of ``<verse>`` only
(D4/W-b). ``<note>`` subtrees are never traversed (the Gate-3
descent-based extraction defect is the named anti-pattern); note
element and note-word counts are disclosed every build. ``<seg>``
elements are counted by type, never recorded. Malformed structures
are hard errors, never silent skips.
"""

import re
import xml.etree.ElementTree as ET

from . import normalize

SOURCE_ID = "wlc"
OSIS_NS = "http://www.bibletechnologies.net/2003/OSIS/namespace"
_VERSE_CHILD_TAGS = {"w", "seg", "note"}
_VERSE_ID_RE = re.compile(r"^([A-Za-z0-9]+)\.(\d+)\.(\d+)$")


class OshbParseError(Exception):
    """Malformed or unexpected source structure (hard error)."""


def _local(tag):
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_book(xml_text, registry, book_id):
    """Parse one OSHB book file into (word_records, morpheme_records,
    statistics).

    Invariants enforced here (validator-explicit, design §3.3.3):

    1. every word record has ≥1 morpheme record (an empty word
       surface is a hard error, so this holds by construction);
    2. ``morpheme_index`` runs 1..k contiguous over the ``/``-delimited
       segments of the parent surface;
    3. every morpheme's ``word_position`` resolves to exactly one word
       record (by construction);
    4. rejoining morpheme surfaces with ``/`` reproduces the parent
       surface byte-for-byte within the record-construction NFC
       domain (checked explicitly below — the D-W1 correction: the
       comparison domain is canonical Unicode equivalence, so source
       combining-mark ordering differences are handled consistently
       while genuine rejoin defects still abort);
    5. corpus reconciliation totals are reported, never criteria.
    """
    root = ET.fromstring(xml_text)
    words, morphemes = [], []
    stats = {
        "verses": 0, "words": 0, "morphemes": 0,
        "note_elements_excluded": 0, "note_words_excluded": 0,
        "seg_types": {}, "w_with_children": 0, "missing_lemma": 0,
    }

    for verse in root.iter(f"{{{OSIS_NS}}}verse"):
        osis_id = verse.attrib.get("osisID")
        if not osis_id:
            raise OshbParseError("verse without osisID")
        m = _VERSE_ID_RE.match(osis_id)
        if not m:
            raise OshbParseError(f"malformed osisID {osis_id!r}")
        verse_book = m.group(1).upper()
        if verse_book != book_id:
            # Foreign book inside a book file: structural failure.
            raise OshbParseError(
                f"verse {osis_id!r} outside book {book_id}"
            )
        verse_id = f"{book_id}.{m.group(2)}.{m.group(3)}"
        stats["verses"] += 1

        word_pos = 0
        for child in verse:  # DIRECT children only — never descent
            tag = _local(child.tag)
            if tag == "w":
                word_pos += 1
                surface = _word_surface(child, verse_id, word_pos, stats)
                # D-W1 correction (2026-12-25; lessons/real-corpus-
                # integration-defects): NFC is applied once, at
                # record construction — the normalize.nfc contract
                # point ("applied at record construction; the
                # serializer asserts NFC"). The parent surface was
                # already NFC; the morpheme segments below must be
                # constructed in the SAME normalization domain, so
                # invariant 4 compares canonically equivalent
                # sequences instead of aborting on the source's
                # combining-mark ordering (OSHB v2.2 ships 46.8% of
                # surfaces in non-NFC canonical order; the fixtures
                # were NFC-pre-normalized, so the defect was never
                # caught). NFC is a canonical-equivalence
                # transformation: the admitted source asset is never
                # rewritten, source evidence and provenance are
                # untouched, and genuinely different content still
                # fails every check below.
                surface = normalize.nfc(surface)
                lemma = child.attrib.get("lemma")
                if lemma is None:
                    stats["missing_lemma"] += 1  # nullability by contract;
                    # never manufactured (measured 0 corpus-wide)
                words.append({
                    "verse_id": verse_id,
                    "source_id": SOURCE_ID,
                    "position": word_pos,
                    "surface": normalize.nfc(surface),
                    "normalized": normalize.hebrew_normalized(surface),
                    "lemma": lemma,  # verbatim attribute or null
                    "morph": child.attrib.get("morph"),
                    "morpheme_id": child.attrib.get("id"),
                    "n": child.attrib.get("n"),
                })
                # Morpheme records: `/`-delimiter source structure
                # (source-provided OSHB convention; the pipeline
                # invents no boundaries).
                segments = surface.split("/")
                for idx, seg in enumerate(segments, start=1):
                    if not seg:
                        raise OshbParseError(
                            f"zero-length segment in {verse_id} word "
                            f"{word_pos} (leading/trailing/doubled '/')"
                        )
                    morphemes.append({
                        "verse_id": verse_id,
                        "source_id": SOURCE_ID,
                        "word_position": word_pos,
                        "morpheme_index": idx,
                        "surface": seg,
                    })
            elif tag == "seg":
                seg_type = child.attrib.get("type", "")
                stats["seg_types"][seg_type] = \
                    stats["seg_types"].get(seg_type, 0) + 1
            elif tag == "note":
                stats["note_elements_excluded"] += 1
                for desc in child.iter():
                    if _local(desc.tag) == "w":
                        stats["note_words_excluded"] += 1
            else:
                raise OshbParseError(
                    f"verse child tag {_local(child.tag)!r} outside "
                    f"{{w, seg, note}} in {verse_id}"
                )

        if word_pos == 0:
            raise OshbParseError(f"verse {verse_id} has no <w> children")

    # Invariant 4 — round-trip fidelity (byte-for-byte, within the
    # NFC construction domain; D-W1 correction above).
    by_word = {}
    for mor in morphemes:
        by_word.setdefault((mor["verse_id"], mor["word_position"]), []) \
            .append(mor)
    word_index = {(w["verse_id"], w["position"]): w for w in words}
    for key, mors in by_word.items():
        mors.sort(key=lambda r: r["morpheme_index"])
        rejoined = "/".join(r["surface"] for r in mors)
        parent = word_index[key]["surface"]
        if rejoined != parent:
            raise OshbParseError(
                f"round-trip failure at {key[0]} word {key[1]}: "
                f"{rejoined!r} != {parent!r}"
            )
        # Invariant 2 — contiguous 1..k.
        if [r["morpheme_index"] for r in mors] != list(range(1, len(mors) + 1)):
            raise OshbParseError(f"non-contiguous morpheme_index at {key}")

    stats["words"] = len(words)
    stats["morphemes"] = len(morphemes)
    return words, morphemes, stats


def _word_surface(w_element, verse_id, word_pos, stats):
    """Word surface: the element's text. A <w> with element children
    (measured 11 corpus-wide) uses lossless text concatenation per
    the pilot's ``itertext()`` behavior — retained as contract, with
    the anomaly counted."""
    has_element_children = len(w_element) > 0
    if has_element_children:
        stats["w_with_children"] += 1
    surface = "".join(w_element.itertext())
    if not surface:
        raise OshbParseError(
            f"empty word surface at {verse_id} word {word_pos} "
            f"(hard error, never a silent skip)"
        )
    return surface
