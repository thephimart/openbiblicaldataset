"""The decision-3 four-step join — the only lexical join machinery
(design §3.7; decision-3 record "The join rule").

Ordered rule (decision 3, verbatim structure):

1. Index every dictionary entry by **all of its headword forms** (the
   greek elements in the entry headword region — before the first
   ``strongs_derivation``/``strongs_def`` child). Indexing every form
   is what makes proper-noun and variant entries joinable.
2. Primary key: the **deaccented form** (the DR-2 ``deaccent``
   function). A unique candidate is accepted.
3. Fallback on ambiguity: when step 2 yields more than one candidate,
   compare the **exact apostrophe-canonicalized NFC form** of the
   lemma against each candidate's headword forms and keep the unique
   exact match; if none matches exactly, the lemma remains ambiguous
   and is reported as such.
4. **Paren-alternation rule**: when the full lemma joins nothing,
   retry with the text before the parenthesis (e.g., ``οὕτω(ς)``).

Constraints (design §3.7): no position, index, or verse-offset
arithmetic joins any family pair; ``MORPHGNT_STRONGS_OVERRIDES`` is
abolished (U3); ``src`` values never participate in joins.

This module provides the dictionary-side index and the lemma-key
machinery. The verse-local application (number ↔ verse lemma
positions) lives in :mod:`obd.align`, which consumes these keys and
never positional evidence.
"""

import unicodedata

from . import normalize


def exact_key(value):
    """The step-3 exact comparison key: NFC + apostrophe
    canonicalization only (no deaccent, no lowercasing)."""
    value = unicodedata.normalize("NFC", value)
    return value.replace("\u02bc", "'").replace("\u2019", "'")


class DictionaryIndex:
    """Step-1 index over the lexical record set."""

    def __init__(self, lexical_records):
        # deaccent key -> set of strongs numbers
        self._deaccent = {}
        # exact key -> set of strongs numbers
        self._exact = {}
        # strongs number -> entry record
        self._entries = {}
        for rec in lexical_records:
            num = rec["strongs"]
            self._entries[num] = rec
            for form in rec["headword_forms"]:
                self._deaccent.setdefault(
                    normalize.deaccent(form), set()).add(num)
                self._exact.setdefault(exact_key(form), set()).add(num)

    def entry(self, strongs_number):
        return self._entries.get(strongs_number)

    def numbers_for_deaccent_key(self, key):
        return self._deaccent.get(key, set())

    def numbers_for_exact_key(self, key):
        return self._exact.get(key, set())

    def headword_deaccent_keys(self, strongs_number):
        """All step-2 keys of one entry's headword forms."""
        rec = self._entries.get(strongs_number)
        if rec is None:
            return set()
        return {normalize.deaccent(f) for f in rec["headword_forms"]}

    def headword_exact_keys(self, strongs_number):
        rec = self._entries.get(strongs_number)
        if rec is None:
            return set()
        return {exact_key(f) for f in rec["headword_forms"]}


def paren_alternation(lemma):
    """Step 4: the text before the parenthesis, or None when the lemma
    carries no parenthesis."""
    idx = lemma.find("(")
    if idx <= 0:
        return None
    return lemma[:idx]


def lemma_join_result(lemma, index):
    """Lemma → numbers assignment under the ordered rule.

    Returns ``(result, numbers, detail)`` where result is one of
    ``unique | ambiguous | zero`` (the lemma-level view used for
    evidence and reporting) and ``detail`` records which join step
    applied and which headword forms / lexical entries matched
    (design §4.3: evidence holds which headword form matched, which
    join step, which lexical entry — represented as provided, never
    enriched).
    """
    candidates = set()
    step = None
    for form, step_name in ((lemma, "deaccent"),
                            (paren_alternation(lemma), "paren_alternation")):
        if form is None:
            continue
        candidates |= index.numbers_for_deaccent_key(normalize.deaccent(form))
        if candidates:
            step = step_name
            break
    if not candidates:
        return "zero", set(), {"step": None, "matched_forms": {}}
    matched = _matched_forms(candidates, index)
    if len(candidates) == 1:
        return "unique", candidates, {"step": step, "matched_forms": matched}
    # Step 3: exact fallback among the deaccent candidates.
    for form, step_name in ((lemma, "exact"),
                            (paren_alternation(lemma), "exact+paren_alternation")):
        if form is None:
            continue
        ek = exact_key(form)
        exact_hits = {n for n in candidates
                      if ek in index.headword_exact_keys(n)}
        if len(exact_hits) == 1:
            return "unique", exact_hits, {
                "step": step_name, "matched_forms": _matched_forms(exact_hits, index)}
        if exact_hits:
            # More than one exact match: remains ambiguous (reported).
            return "ambiguous", exact_hits, {
                "step": step_name, "matched_forms": _matched_forms(exact_hits, index)}
    return "ambiguous", candidates, {"step": step, "matched_forms": matched}


def _matched_forms(numbers, index):
    """Evidence detail: headword forms (per number) that produced the
    candidate set — the decision-3 step-1 index views."""
    out = {}
    for num in sorted(numbers):
        rec = index.entry(num)
        out[str(num)] = list(rec["headword_forms"]) if rec else []
    return out
