"""S1 ingester — lexical (Greek Strong's Dictionary; design §5.4,
record contract §3.3.4).

Single record set, no book/verse partition (DR-4). Registered in the
dataset/build metadata layer, **never in ``sources.json``**. The
Hebrew lexicon (strongshebrew) is excluded from v1 per DR-4 and
appears in the manifest only as an excluded-source entry.

Headword-form evidence (decision-3 join rule, step 1): "A headword
form is a greek element appearing in the entry headword region, that
is before the first ``strongs_derivation`` or ``strongs_def`` child.
70 entries carry more than one headword form."
"""

import xml.etree.ElementTree as ET

from . import normalize

SOURCE_ID = "strongs-dictionary-xml"
_HEADWORD_REGION_STOP = {"strongs_derivation", "strongs_def"}


class LexiconParseError(Exception):
    """Deterministic parse failure."""


def parse(xml_text):
    """Parse strongsgreek.xml into lexical records + statistics.

    Record fields (design §3.3.4): ``source_id``, ``strongs``
    (integer, unique, sort key), ``headword`` (string|null — null for
    the no-headword class, never manufactured), ``headword_forms``
    (all headword forms; may be empty exactly when ``headword`` is
    null).
    """
    root = ET.fromstring(xml_text)
    records = []
    seen = set()
    no_headword = 0
    for entry in root.findall(".//entry"):
        num = int(entry.attrib["strongs"])
        if num in seen:
            raise LexiconParseError(f"duplicate Strong's number {num}")
        seen.add(num)

        forms = []
        for child in entry:
            tag = child.tag.split("}", 1)[-1] if "}" in child.tag else child.tag
            if tag in _HEADWORD_REGION_STOP:
                break  # headword region ends here
            if tag == "greek":
                unicode_form = child.attrib.get("unicode")
                if unicode_form:
                    # D-L1 correction (2026-12-26; discovered during
                    # integrated verification): NFC at record
                    # construction — the serializer asserts NFC and
                    # never re-normalizes at dump time, and the
                    # admitted asset carries decomposed headword
                    # forms (e.g. Strong's 616 region). NFC is a
                    # canonical-equivalence transformation: the
                    # admitted asset is never rewritten, and the
                    # decision-3 join keys (deaccent -> greek_
                    # normalized, NFC-first) are unaffected.
                    forms.append(normalize.nfc(unicode_form))

        if forms:
            headword = forms[0]
            no_headword_entries = False
        else:
            headword = None
            no_headword_entries = True
        if no_headword_entries:
            no_headword += 1

        records.append({
            "source_id": SOURCE_ID,
            "strongs": num,
            "headword": headword,
            "headword_forms": forms,
        })

    records.sort(key=lambda r: r["strongs"])
    stats = {
        "entries": len(records),
        "headword_bearing": len(records) - no_headword,
        "no_headword": no_headword,
    }
    return records, stats
