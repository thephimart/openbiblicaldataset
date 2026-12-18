"""S2 — alignment builder (design §4; alignment record contract
§3.5 carried from v11 §2.3; evidence §4.3/v11 §2.8; tier rules
§4.2; Q9/Q10/Q11 dispositions).

Cardinality (O-1 Reading 1, APPROVED): **one IR record represents one
alignment relationship**, with full-span source and target references.
Individual pairwise correspondences are never manufactured; grouping
is intrinsic (the refs arrays are the group); serialization expansion
is an S3 representation operation carrying no evidential weight.

No-candidate conditions (checked before any tier, design §4.2):
(1) chunk carries no Strong's number; (2) element is an empty slot;
(3) any Strong's number on the chunk fails to join (zero result) —
no candidate; classified per the decision-3 taxonomy in the S2 run
classification report (a run artifact, never an IR record and never
an absence statistic).

Tiers (decision 1 fixed text): T1 word-level confirmed; T2
group-level confirmed (all three tests: source-native element —
split fragments fail test 1 under the strict Q10 x-split reading —
complete join coverage, distinct joined source morphemes); T3
candidate only (repeated numbers, ambiguous joins, contradictions),
never emitted to output. Q11 Option A: the three T2 tests govern
confirmation; a number matching multiple source morphemes is
ambiguous, not a successful join; uniform application, no
case-by-case exceptions; the full ambiguous-join population is
measured (expected data condition, not an automatic hard stop).

Evidence (v11 §2.8): ``strongs_tags`` (module order, ≥1);
``src_values`` (informational; never participate in joins —
limitation #8); ``joins`` exactly one entry per tag, same order,
each ``{strongs, result, source_positions}`` plus the §4.3 detail
(which headword form matched, which join step, which lexical
entry).

Classification (T3 only; v11 §2.8 assignment rules — the contracted
skeleton implemented here; the per-case heuristic policy is an S2
design item documented in DERIVATION.md with measured rates):
NT — module-tag vs MorphGNT-lemma-joint disagreement where the lemma
exists and the dictionary join succeeded → ``tr_sblgnt_divergence``;
contradiction → ``technical_join_failure``; otherwise
``lexical_ambiguity``. OT — repeated-number ambiguity →
``lexical_ambiguity``; contradiction → ``technical_join_failure``.

Q9: confidence is the tier's ordinal tier marker (T1/T2 → 1.0;
T3 → null) per the owner-approved fixing record; the builder asserts
the referenced record exists before building (design §8.1).
"""

import os
import re

from . import ids
from . import join as join_mod
from . import q10

ALIGNMENT_TYPE = "translation"
FAMILIES = {
    "wlc-kjv1769": {"source_text_id": "wlc", "target_text_id": "kjv1769"},
    "sblgnt-kjv1769": {"source_text_id": "sblgnt",
                       "target_text_id": "kjv1769"},
}

_DIGITS_RE = re.compile(r"\d+")


class AlignError(Exception):
    """Contract violation during alignment construction."""


def check_q9_record(path):
    """The manifest's ``configuration.alignment.tier_confidence_mapping``
    references an owner-approved fixing record; it must exist before
    S2 builds (design §8.1; validator re-asserts)."""
    if not path or not os.path.exists(path):
        raise AlignError(
            f"Q9 fixing record not found at {path!r} — S2 cannot run "
            f"before the record is filed at the referenced store path"
        )
    return path


def tag_number(tag):
    """Strong's tag → integer identity (zero-padding normalization,
    design §6.2: H0853 ↔ 853; comparison-key normalization only)."""
    return int(tag[1:])


def wlc_lemma_root(lemma_attr):
    """The documented ``strongs_root`` derivation rule (Q3-R2, design
    §6.2): the numeric part of the OSHB lemma attribute, compared
    with zero-padding normalization. ``strongs_root`` is never stored
    on IR records (Q3-R2 contract difference, disclosed). Returns
    None when the attribute carries no digits (measured and reported
    at S2 runtime, never guessed)."""
    if not lemma_attr:
        return None
    digits = "".join(_DIGITS_RE.findall(lemma_attr))
    return int(digits) if digits else None


class VerseJoin:
    """Per-verse join context for one family.

    Joins are verse-local by contract ("joins to exactly one source
    morpheme **in the verse**", design §4.2 T1); the constructor
    receives only the source words of ONE verse.
    """

    def __init__(self, family, verse_id, sblgnt_words=None,
                 wlc_words=None, index=None):
        self.family = family
        self.verse_id = verse_id
        self.spec = FAMILIES[family]
        self.index = index
        if family == "sblgnt-kjv1769":
            # Lemma assignment per the decision-3 rule, once per
            # verse.
            self._lemma_assignment = {}
            for w in (sblgnt_words or []):
                result, numbers, detail = join_mod.lemma_join_result(
                    w["lemma"], index)
                self._lemma_assignment[w["position"]] = (
                    result, numbers, w["lemma"], detail)
        if family == "wlc-kjv1769":
            self._wlc_roots = {w["position"]: wlc_lemma_root(w["lemma"])
                               for w in (wlc_words or [])}
            self._wlc_lemmas = {w["position"]: w["lemma"]
                                for w in (wlc_words or [])}

    def join_tag(self, tag):
        """One Strong's tag → ``(result, source_positions, detail)``.

        result: ``unique`` | ``ambiguous`` | ``zero`` (contradiction
        is assigned by the caller when two tags join the same
        position). Position multiplicity governs ambiguity (Q11).
        detail carries the §4.3 evidence facts (join step, matched
        forms / lemma attribute).
        """
        num = tag_number(tag)
        positions = []
        if self.family == "wlc-kjv1769":
            for pos, root in sorted(self._wlc_roots.items()):
                if root == num:
                    positions.append(pos)
            if not positions:
                return "zero", [], {"step": "strongs_root",
                                    "matches": []}
            detail = {
                "step": "strongs_root",
                "matches": [
                    {"position": p, "lemma": self._wlc_lemmas.get(p),
                     "root": self._wlc_roots[p]} for p in positions
                ],
            }
            result = "unique" if len(positions) == 1 else "ambiguous"
            return result, positions, detail
        for pos, (result, numbers, lemma, ldetail) in \
                sorted(self._lemma_assignment.items()):
            if num in numbers:
                positions.append(pos)
        if not positions:
            return "zero", [], {"step": "deaccent-join", "matches": []}
        detail = {
            "step": "deaccent-join",
            "matches": [
                {"position": p, "lemma": self._lemma_assignment[p][2],
                 "lemma_join_step": self._lemma_assignment[p][3]["step"]}
                for p in positions
            ],
        }
        return ("unique" if len(positions) == 1 else "ambiguous"), \
            positions, detail

    def lemma_divergence_context(self, position):
        """NT-only: does the verse lemma at ``position`` exist with a
        successful dictionary join (unique or ambiguous)? The
        TR/SBLGNT evidence-noise condition (v11 §2.8) requires the
        lemma to exist and its dictionary join to have succeeded."""
        if self.family != "sblgnt-kjv1769":
            return False
        result = self._lemma_assignment[position][0]
        return result in ("unique", "ambiguous")


def classify_t3(family, joins, repeated_numbers):
    """The contracted T3 classification assignment (v11 §2.8).

    NT: contradiction → technical_join_failure; disagreement where
    the lemma exists and the dictionary join succeeded →
    tr_sblgnt_divergence; otherwise lexical_ambiguity.
    OT: contradiction → technical_join_failure; otherwise
    lexical_ambiguity (repeated-number ambiguity included, per the
    decision-3 taxonomy).

    The per-case heuristic policy (measured rates, DERIVATION.md) is
    an S2 execution design item; this function implements the
    contracted category assignment only — it never upgrades or
    downgrades a tier.
    """
    results = [j["result"] for j in joins]
    if "contradiction" in results:
        return "technical_join_failure"
    if family == "sblgnt-kjv1769":
        ambiguous = [j for j in joins if j["result"] == "ambiguous"]
        # Divergence: every ambiguous join sits on positions whose
        # lemma join succeeded (lemma exists, dictionary join OK) —
        # expected TR/SBLGNT evidence noise.
        if ambiguous and all(
                j["detail"].get("lemma_join_succeeded") for j in ambiguous):
            return "tr_sblgnt_divergence"
    return "lexical_ambiguity"


def build_book(family, book_id, kjv_records, source_words, index,
               registry, q9_record_path=None):
    """Build one book's alignment records for one family.

    ``source_words``: the family's source-side ingestion records
    (wlc word records or sblgnt word records) for this book.
    Returns ``(records, stats, classification_report)``.
    """
    if q9_record_path:
        check_q9_record(q9_record_path)

    kjv_by_verse = {}
    for rec in kjv_records:
        kjv_by_verse.setdefault(rec["verse_id"], []).append(rec)
    for verse in kjv_by_verse:
        kjv_by_verse[verse].sort(key=lambda r: r["position"])

    book_prefix = book_id + "."
    book_source_words = [w for w in (source_words or [])
                         if w["verse_id"].startswith(book_prefix)]

    records = []
    report = []
    stats = {"t1": 0, "t2": 0, "t2_groups": 0, "t3": 0,
             "ambiguous_join_population": 0,
             "no_candidate": {"no_tag": 0, "empty_slot": 0, "zero_join": 0},
             "classification_counts": {}}

    verses = sorted(kjv_by_verse, key=registry.verse_sort_key)
    for verse_id in verses:
        # Verse-local join context (contract: joins are verse-scoped).
        jv = VerseJoin(
            family, verse_id,
            sblgnt_words=[w for w in book_source_words
                          if w["verse_id"] == verse_id]
            if family == "sblgnt-kjv1769" else None,
            wlc_words=[w for w in book_source_words
                       if w["verse_id"] == verse_id]
            if family == "wlc-kjv1769" else None,
            index=index)
        pending = []
        for elem in kjv_by_verse[verse_id]:
            tags = elem["strongs"]
            pos = elem["position"]
            anchor = {"source_id": "kjv1769", "position": pos}

            # -- no-candidate checks (before any tier) ----------------
            if elem["empty"]:
                stats["no_candidate"]["empty_slot"] += 1
                report.append({"verse_id": verse_id, "position": pos,
                               "kind": "no_candidate",
                               "reason": "empty_slot"})
                continue
            if not tags:
                stats["no_candidate"]["no_tag"] += 1
                report.append({"verse_id": verse_id, "position": pos,
                               "kind": "no_candidate", "reason": "no_tag"})
                continue

            # -- per-tag joins: exactly one entry per tag, in order --
            joins = []
            claimed = {}
            zero = False
            for tag in tags:
                result, positions, detail = jv.join_tag(tag)
                if result == "zero":
                    zero = True
                    joins.append({"strongs": tag, "result": "zero",
                                  "source_positions": [], "detail": detail})
                    continue
                conflicting = [p for p in positions if p in claimed]
                if conflicting:
                    detail = dict(detail)
                    detail["contradicts_tag"] = claimed[positions[0]]
                    result = "contradiction"
                else:
                    for p in positions:
                        claimed[p] = tag
                if result == "ambiguous":
                    stats["ambiguous_join_population"] += 1
                if family == "sblgnt-kjv1769":
                    detail["lemma_join_succeeded"] = all(
                        jv.lemma_divergence_context(m["position"])
                        for m in detail.get("matches", [])) \
                        and bool(detail.get("matches"))
                joins.append({"strongs": tag, "result": result,
                              "source_positions": positions,
                              "detail": detail})

            if zero:
                stats["no_candidate"]["zero_join"] += 1
                report.append({"verse_id": verse_id, "position": pos,
                               "kind": "no_candidate", "reason": "zero_join",
                               "tags": list(tags)})
                continue

            # -- tier assignment (design §4.2) -------------------------
            words = q10.split_orthographic_words(elem["surface"])
            results = [j["result"] for j in joins]
            all_unique = all(r == "unique" for r in results)
            joined_positions = [p for j in joins
                                for p in j["source_positions"]]
            distinct = len(set(joined_positions)) == len(joined_positions)
            repeated_numbers = len(set(tags)) != len(tags)
            source_native = not elem.get("split", False)

            source_text_id = FAMILIES[family]["source_text_id"]
            target_text_id = FAMILIES[family]["target_text_id"]
            source_refs = [{"source_id": source_text_id, "position": p}
                           for p in sorted(set(joined_positions))]
            target_refs = [{"source_id": "kjv1769", "position": pos}]

            if (len(words) == 1 and len(tags) == 1
                    and results == ["unique"] and len(source_refs) == 1):
                tier = "T1"
            elif (source_native and all_unique and distinct
                  and not repeated_numbers):
                tier = "T2"
            else:
                tier = "T3"

            classification = None
            if tier == "T3":
                classification = classify_t3(family, joins,
                                             repeated_numbers)
                stats["classification_counts"][classification] = \
                    stats["classification_counts"].get(classification, 0) + 1

            confidence = 1.0 if tier in ("T1", "T2") else None

            rec = {
                "verse_id": verse_id,
                "family": family,
                "source_text_id": source_text_id,
                "target_text_id": target_text_id,
                "tier": tier,
                "source_refs": source_refs,
                "target_refs": target_refs,
                "alignment_group_id": None,  # assigned below for T2
                "chunk_anchor": anchor,
                "confidence": confidence,
                "alignment_type": ALIGNMENT_TYPE,
                "evidence": {
                    "strongs_tags": list(tags),
                    "src_values": list(elem.get("src", [])),
                    "joins": joins,
                },
                "classification": classification,
            }
            stats[tier.lower()] += 1
            pending.append((
                ids.alignment_sort_key(rec, registry.verse_sort_key), rec))

        # v11 §2.7 numbering: rank in sort order within
        # (verse_id, family); group IDs by first appearance.
        pending.sort(key=lambda pair: pair[0])
        group_rank = 0
        for rank, (_key, rec) in enumerate(pending, start=1):
            rec = dict(rec)
            rec["alignment_id"] = ids.ir_alignment_id(
                rec["verse_id"], rec["family"], rank)
            if rec["tier"] == "T2":
                group_rank += 1
                rec["alignment_group_id"] = ids.ir_group_id(
                    rec["verse_id"], rec["family"], group_rank)
            records.append(rec)
        stats["t2_groups"] += sum(1 for _k, r in pending
                                  if r["tier"] == "T2")

    records.sort(key=lambda r: ids.alignment_sort_key(
        r, registry.verse_sort_key))
    return records, stats, report