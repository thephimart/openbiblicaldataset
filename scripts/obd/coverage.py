"""S4 — designed-absence registry and coverage reporting.

Authority: design §3.4 (absence classification and designed absence),
§10.3 (coverage reporting), §10.2 item 10 (absence rules), and the
stage plan's S4 text. This module composes the persisted S0–S3
artifacts — the manifest, the persisted IR tree, and the S2
classification reports — into the two S4 run artifacts:

1. The **designed-absence registry** (design §3.4, D-2 mechanism):
   a build-side report artifact — never a text-family record, placed
   with the run artifacts, never inside the IR — listing each designed
   absence with ``{slot, plan_absence_class, reason, governing_record}``.
   No ``"none"``-type alignment records are generated and no schema
   change is implied (D-2 as retained by the owner: the registry is
   the reporting approach; generating excluded records is not an
   available solution).

2. The **coverage report** (design §10.3): corpus completeness against
   the pinned source inventories; alignment coverage ratios per verse
   and per book; designed absences (registry) separated from gaps;
   the OD-1 v1 lemma-merge disclosure (the owner-approved
   transliteration-derived Greek merges, recorded by S3 and reported
   honestly here); every ratio declares its denominator — and states
   which layer's morpheme count the denominator uses (§8.2 cost iii) —
   and the excluded categories are listed, so Hebrew and Greek
   behavior compare without misleading ratios.

Inputs are read, never recomputed from source assets: the IR is the
persisted tree S1/S2 wrote (frozen at S2 completion, design §3.1),
the counts come from the build manifest, and the classification
reports are the S2 run artifacts. Determinism: no clock, no
iteration-order dependence; every list is sorted.

Class semantics (design §3.4; the pipeline never infers class (b)):

- ``a`` — source fact: the element supplies no English text
  (empty counterpart slot) or supplies no Strong's tag (Q4:
  ``strongs: []`` means the element exists and supplied no tag).
- ``c`` — pipeline resolution per decision 1: the chunk is left
  unresolved and no alignment record is emitted (zero join
  candidates).
- ``b`` — "no counterpart exists" is a linguistic conclusion the
  data does not establish; it is never inferred and never recorded.
"""

import json
from pathlib import Path

from . import books as books_mod, manifest as manifest_mod, \
    validate

# ---------------------------------------------------------------------------
# Designed-absence registry (design §3.4)
# ---------------------------------------------------------------------------

# The S2 classification-report reason → designed-absence class.
# empty_slot: the source fact "no English text supplied by that
# element", preserved as class (a); resolution policy is class (c)
# per decision 1 (no record). no_tag: Q4 semantics — the element
# exists and supplied no tag; no join evidence, no record. zero_join:
# the chunk has tags but no join candidates; the pipeline resolution
# is class (c) per decision 1 — never the inference of class (b).
REASON_TO_CLASS = {"empty_slot": "a", "no_tag": "a", "zero_join": "c"}

# The governing record for each reason: the approved decision record
# that governs whether the slot produces an alignment record, with
# the design section carrying the class semantics.
GOVERNING_RECORDS = {
    "empty_slot":
        "knowledge/decisions/decision-1-english-alignment.md "
        "(class (a) source fact preserved; class (c) resolution "
        "policy per decision 1; design §3.4)",
    "no_tag":
        "knowledge/decisions/decision-1-english-alignment.md "
        "(no join evidence, no record per decision 1; Q4 semantics: "
        "strongs [] means the element supplied no tag — design §3.4)",
    "zero_join":
        "knowledge/decisions/decision-1-english-alignment.md "
        "(unresolved per decision 1; no record emitted — design §3.4)",
}

# Q8 classification outcome (design §9.4): the six pre-existing
# sources.json baseline errors are disclosed as history, never
# carried into a passing tier and never silently fixed.
Q8_DISCLOSURE = ("the six pre-existing sources.json baseline errors "
                 "are disclosed per the Q8 classification outcome "
                 "(design §9.4); they are history, never carried "
                 "into a passing tier")

OT_VERIFICATION_SCOPE = ("structural and book-presence only (Gate 3 "
                         "limitation #12); every OT verse-count claim "
                         "remains VerseMap-bounded")


def build_registry(classification_by_family):
    """The designed-absence registry document from the S2
    classification reports.

    ``classification_by_family``: {family: [classification-report
    entries]} — each no-candidate entry is a designed absence (the
    pipeline emits no alignment record for it by design; the reason
    is recorded here, never in the IR). Entry shape per design §3.4:
    ``{slot, plan_absence_class, reason, governing_record}``. The
    ``class`` key mirrors ``plan_absence_class`` for the §10.2
    item-10 validator contract (``check_absence_rules`` names the
    entry's class); the value is identical.
    """
    entries = []
    for family in sorted(classification_by_family):
        for rec in classification_by_family[family]:
            reason = rec["reason"]
            if reason not in REASON_TO_CLASS:
                raise ValueError(
                    f"S4 registry: unknown classification reason "
                    f"{reason!r} in {family} — every no-candidate "
                    f"reason must carry a designed class")
            book_id = rec["verse_id"].split(".")[0]
            cls = REASON_TO_CLASS[reason]
            entries.append({
                "slot": {"family": family, "book_id": book_id,
                         "verse_id": rec["verse_id"],
                         "element_position": rec["position"]},
                "plan_absence_class": cls,
                "class": cls,  # mirror: §10.2 item-10 validator
                "reason": reason,
                "governing_record": GOVERNING_RECORDS[reason],
            })
    entries.sort(key=lambda e: (e["slot"]["family"],
                                e["slot"]["verse_id"],
                                e["slot"]["element_position"]))
    return {
        "artifact": "designed-absence-registry",
        "entries": entries,
        "governance_notes": {
            "classes": ("a = source fact (text or tag not supplied); "
                        "c = pipeline resolution per decision 1 "
                        "(unresolved, no record); b is never inferred "
                        "(design §3.4)"),
            "placement": ("build-side report artifact; placed with "
                          "the run artifacts, never inside the IR "
                          "(design §3.4, §10.1)"),
        },
    }


# ---------------------------------------------------------------------------
# Persisted-artifact loading (the IR is read, never recomputed)
# ---------------------------------------------------------------------------

def load_classification_reports(classification_dir):
    """The S2 classification reports from their run-artifact
    location. Returns {family: [entries]}."""
    classification_dir = Path(classification_dir)
    reports = {}
    for path in sorted(classification_dir.glob("*.json")):
        reports[path.stem] = json.loads(
            path.read_text(encoding="utf-8"))
    if not reports:
        raise ValueError(
            f"S4: no classification reports under "
            f"{classification_dir} — S4 consumes the S2 run "
            f"artifacts; run S2 with classification persistence")
    return reports


def _load_ir_list(ir_root, relpath):
    path = Path(ir_root) / relpath
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Coverage report (design §10.3)
# ---------------------------------------------------------------------------

FAMILY_SOURCE = {"wlc-kjv1769": "wlc", "sblgnt-kjv1769": "sblgnt"}


def _coverage_for_family(family, registry, ir_root, registry_doc):
    """Per-book and per-verse coverage for one alignment family.

    Denominators (declared in the report): all source word records in
    the family's IR word layer; for the WLC family also all source
    morphemes in the WLC morpheme layer (§8.2 cost iii — the
    denominator states its layer); source words in verses with
    candidate supply (at least one non-empty tagged KJV element); all
    KJV ingestion elements; and KJV elements carrying Strong's
    evidence. Excluded categories are listed per family.
    """
    source_key = FAMILY_SOURCE[family]
    ot = source_key == "wlc"
    books = registry.ot_books() if ot else registry.nt_books()

    # Registry entries indexed by verse (designed absences).
    designed_by_verse = {}
    for entry in registry_doc["entries"]:
        if entry["slot"]["family"] == family:
            designed_by_verse.setdefault(
                entry["slot"]["verse_id"], set()) \
                .add(entry["slot"]["element_position"])

    totals = {"source_words": 0, "source_words_covered": 0,
              "source_words_t3_candidate_only": 0,
              "source_words_alignable": 0,
              "source_morphemes": 0,
              "source_morphemes_under_covered_words": 0,
              "kjv_elements": 0, "kjv_elements_covered": 0,
              "kjv_elements_t3_candidate_only": 0,
              "kjv_elements_with_strongs_evidence": 0,
              "designed_absences": 0, "unaccounted_elements": 0}
    per_book = {}
    per_verse = {}

    def bucket(pairs):
        """[(verse, position)] -> {verse: {position}} (verse-grouped
        index; per-verse work stays local to the verse)."""
        out = {}
        for verse, pos in pairs:
            out.setdefault(verse, set()).add(pos)
        return out

    for book in books:
        book_id = book["book_id"]
        if ot:
            src_words = _load_ir_list(
                ir_root, f"wlc/{book_id}.words.json")
            src_morphs = _load_ir_list(
                ir_root, f"wlc/{book_id}.morphemes.json")
        else:
            src_words = _load_ir_list(
                ir_root, f"sblgnt/{book_id}.json")
            # SBLGNT is a 1:1 word↔morpheme family (plan S3): the
            # morpheme layer count equals the word layer count.
            src_morphs = src_words

        kjv_elements = _load_ir_list(
            ir_root, f"kjv1769/{book_id}.json")
        align_recs = _load_ir_list(
            ir_root, f"alignments/{family}/{book_id}.json")

        # Verse-grouped indexes: confirmed (T1/T2) vs T3-only.
        t12_src, t3_src = [], []
        t12_tgt, t3_tgt = [], []
        for rec in align_recs:
            confirmed = rec["tier"] in ("T1", "T2")
            for ref in rec["source_refs"]:
                (t12_src if confirmed else t3_src) \
                    .append((rec["verse_id"], ref["position"]))
            for ref in rec["target_refs"]:
                (t12_tgt if confirmed else t3_tgt) \
                    .append((rec["verse_id"], ref["position"]))
        t12_src_v = bucket(t12_src)
        t3_src_v = bucket(t3_src)
        t12_tgt_v = bucket(t12_tgt)
        t3_tgt_v = bucket(t3_tgt)

        # Candidate supply per verse: at least one non-empty tagged
        # KJV element (the only elements that can produce join
        # candidates).
        supply_verses = {rec["verse_id"] for rec in kjv_elements
                         if not rec["empty"] and rec["strongs"]}
        kjv_by_verse, tagged_by_verse = {}, {}
        for rec in kjv_elements:
            kjv_by_verse.setdefault(rec["verse_id"], []).append(rec)
            if rec["strongs"]:
                tagged_by_verse[rec["verse_id"]] = \
                    tagged_by_verse.get(rec["verse_id"], 0) + 1

        src_by_verse = {}
        for w in src_words:
            src_by_verse.setdefault(w["verse_id"], set()) \
                .add(w["position"])
        morph_counts = {}   # {verse: {word_position: count}}
        for m in (src_morphs if ot else []):
            verse_m = morph_counts.setdefault(m["verse_id"], {})
            verse_m[m["word_position"]] = \
                verse_m.get(m["word_position"], 0) + 1

        # Book scoping (F-4, final-audit 2027-01-01): a book's verse
        # loop may only iterate designed absences that belong to that
        # book. The registry is family-wide; unioning its keys into
        # every book re-counted every other book's designed absences
        # against that book's kj_total (zero KJV elements for foreign
        # verses), producing negative unaccounted residuals and
        # foreign verse documents.
        designed_book = {v: p for v, p in designed_by_verse.items()
                         if v.startswith(book_id + ".")}

        verses = sorted(set(src_by_verse)
                        | {rec["verse_id"] for rec in kjv_elements}
                        | set(t12_src_v) | set(t3_src_v)
                        | set(designed_book),
                        key=registry.verse_sort_key)

        book_agg = {k: 0 for k in totals}
        book_verses = {}
        for verse_id in verses:
            sw_covered = len(t12_src_v.get(verse_id, ()))
            sw_total = len(src_by_verse.get(verse_id, ()))
            sw_t3 = len(t3_src_v.get(verse_id, set())
                        - t12_src_v.get(verse_id, set()))
            sw_alignable = sw_total if verse_id in supply_verses else 0
            v_morph = morph_counts.get(verse_id, {})
            v_covered_pos = t12_src_v.get(verse_id, ())
            sm_total = sum(v_morph.values())
            sm_covered = sum(n for p, n in v_morph.items()
                             if p in v_covered_pos)
            kj_total = len(kjv_by_verse.get(verse_id, ()))
            kj_covered = len(t12_tgt_v.get(verse_id, ()))
            kj_t3 = len(t3_tgt_v.get(verse_id, set())
                        - t12_tgt_v.get(verse_id, set()))
            kj_tagged = tagged_by_verse.get(verse_id, 0)
            designed = designed_book.get(verse_id, set())
            designed_n = len(designed)
            accounted = (t12_tgt_v.get(verse_id, set())
                         | t3_tgt_v.get(verse_id, set()) | designed)
            unaccounted = kj_total - len(accounted)

            vdoc = {
                "source": {
                    "words_total": sw_total,
                    "words_covered_t1_t2": sw_covered,
                    "words_t3_candidate_only": sw_t3,
                    "words_in_verses_with_candidate_supply":
                        sw_alignable,
                    "morphemes_total": sm_total,
                    "morphemes_under_covered_words": sm_covered,
                },
                "kjv_elements": {
                    "total": kj_total,
                    "covered_t1_t2": kj_covered,
                    "t3_candidate_only": kj_t3,
                    "with_strongs_evidence": kj_tagged,
                    "designed_absences": designed_n,
                    "unaccounted": unaccounted,
                },
            }
            book_verses[verse_id] = vdoc
            for key, value in (
                    ("source_words", sw_total),
                    ("source_words_covered", sw_covered),
                    ("source_words_t3_candidate_only", sw_t3),
                    ("source_words_alignable", sw_alignable),
                    ("source_morphemes", sm_total),
                    ("source_morphemes_under_covered_words",
                     sm_covered),
                    ("kjv_elements", kj_total),
                    ("kjv_elements_covered", kj_covered),
                    ("kjv_elements_t3_candidate_only", kj_t3),
                    ("kjv_elements_with_strongs_evidence", kj_tagged),
                    ("designed_absences", designed_n),
                    ("unaccounted_elements", unaccounted)):
                book_agg[key] += value
                totals[key] += value
        per_book[book_id] = {"totals": book_agg, "verses": book_verses}
        per_verse.update(book_verses)

    return {"totals": totals, "books": per_book, "verses": per_verse}


def build_chapter_inventory(ir_root, registry):
    """Chapter completeness and structural consistency (owner
    direction 2026-12-25, chapter correction): the Chapter
    population derived from the admitted verse inventory — the same
    derivation S3's emission uses — reported per book with
    contiguity and support checks.

    The authoritative source is the union of the three sources'
    verse records (the admitted corpus inventory reconciled against
    the pinned baselines at S1): a chapter is reported supported
    exactly when at least one source-supplied verse record carries
    it. Unsupported empty chapters are never manufactured, so none
    can be reported. Contiguity (1..N per book) is a structural
    consistency check; the OT scope remains structural and
    book-presence only (Gate 3 limitation #12), VerseMap-bounded.
    """
    canon = {b["book_id"]: b["canon_order"] for b in registry.books}
    chapters_by_book = {}
    for text_id, pattern in (("wlc", "wlc/{book}.words.json"),
                             ("sblgnt", "sblgnt/{book}.json"),
                             ("kjv1769", "kjv1769/{book}.json")):
        for book in (registry.ot_books() if text_id == "wlc"
                     else registry.nt_books() if text_id == "sblgnt"
                     else registry.books):
            book_id = book["book_id"]
            for rec in _load_ir_list(ir_root, pattern.format(
                    book=book_id)):
                parts = rec["verse_id"].split(".")
                chapters_by_book.setdefault(book_id, set()) \
                    .add(int(parts[1]))
    per_book = {}
    totals = {"books": 0, "chapters": 0, "non_contiguous_books": 0}
    for book_id in sorted(chapters_by_book, key=lambda b: canon[b]):
        numbers = sorted(chapters_by_book[book_id])
        contiguous = numbers == list(range(1, len(numbers) + 1))
        per_book[book_id] = {
            "chapters": len(numbers),
            "first": numbers[0],
            "last": numbers[-1],
            "contiguous_from_1": contiguous,
            "supported_by_verses": True,
        }
        totals["books"] += 1
        totals["chapters"] += len(numbers)
        totals["non_contiguous_books"] += 0 if contiguous else 1
    return {
        "derivation": ("union of the three sources' verse records "
                       "(the admitted corpus inventory reconciled "
                       "at S1); a chapter is supported exactly when "
                       "at least one source-supplied verse record "
                       "carries it; unsupported empty chapters are "
                       "never manufactured"),
        "ot_verification_scope": OT_VERIFICATION_SCOPE,
        "totals": totals,
        "books": per_book,
    }


def build_coverage_report(repo_root, ir_root, manifest,
                          classification_by_family, registry_doc,
                          baselines=None):
    """The S4 coverage report document. Reads the persisted IR and
    the manifest; recomputes nothing from source assets. Any
    unaccounted KJV element is reported as a gap (never silently
    dropped); kind-3 and structural failures are hard stops handled
    by the caller (``stage_s4``)."""
    baselines = dict(manifest_mod.BASELINES["corpus_baselines"]
                     if baselines is None else baselines)
    registry = books_mod.BookRegistry.load(
        Path(repo_root) / "data" / "core" / "books.json")

    # Corpus completeness: the manifest's reconciled counts against
    # the pinned inventories (S1 already reconciled; S4 reports the
    # attestation, it does not re-acquire or re-parse).
    rc = manifest["record_counts"]
    completeness = {}
    for source, key in (("sblgnt", "morphgnt"), ("kjv1769", "kjv1769"),
                        ("wlc", "wlc")):
        blk = manifest["absence_statistics"]["kind1"][source]
        base = baselines.get(key, {})
        completeness[source] = {
            "expected_books": blk["expected_books"],
            "observed_books": blk["observed_books"],
            "expected_verses": blk["expected_verses"],
            "observed_verses": blk["observed_verses"],
            "baseline_books": base.get("books"),
            "baseline_verses": base.get("verses"),
            "matches_baseline": (
                blk["observed_books"] == base.get("books")
                and blk["observed_verses"] == base.get("verses")),
            "versemap_bounded": blk["versemap_bounded"],
        }
    lex_base = baselines.get("lexical", {})
    completeness["strongs-dictionary-xml"] = {
        "expected_entries": lex_base.get("entries"),
        "observed_entries": rc["lexical"]["entries"],
        "matches_baseline":
            rc["lexical"]["entries"] == lex_base.get("entries"),
    }

    families = {}
    for family in sorted(classification_by_family):
        cov = _coverage_for_family(family, registry, ir_root,
                                   registry_doc)
        ot = FAMILY_SOURCE[family] == "wlc"
        families[family] = {
            "denominator_declarations": [
                "source word ratios: denominator = all source word "
                "records in the family's IR word layer"
                + (" (WLC word layer)" if ot
                   else " (SBLGNT word layer; 1:1 with morphemes)"),
                "source morpheme ratio: denominator = all source "
                "morphemes in the "
                + ("WLC morpheme layer (§8.2 cost iii: the morpheme "
                   "layer, not the word layer)" if ot
                   else "SBLGNT morpheme layer (1:1 word↔morpheme; "
                        "equal to the word layer)"),
                "alignable word ratio: denominator = source words in "
                "verses where the KJV supplied at least one "
                "non-empty tagged element (candidate supply)",
                "KJV element ratios: denominator = all KJV ingestion "
                "elements in the family's verses",
                "Strong's-evidence ratio: denominator = KJV elements "
                "carrying at least one Strong's tag (morphemes "
                "carrying Strong's evidence)",
            ],
            "excluded_categories": [
                "empty KJV elements (kind-2 source fact; registered "
                "as designed absences where they carry a Strong's "
                "number, never manufactured)",
                "untagged KJV elements (Q4: strongs [] — no join "
                "evidence; registered as designed absences)",
                "T3 candidate records (never emitted to output; "
                "counted separately, never as covered)",
            ] + ([] if ot else [
                "no source morpheme layer of its own in the IR (S3 "
                "derives 1:1 morphemes; the word layer is the "
                "declared denominator)"]),
            **cov,
        }

    # Absence accounting: designed absences separated from gaps.
    by_reason = {}
    for entry in registry_doc["entries"]:
        by_reason[entry["reason"]] = by_reason.get(entry["reason"], 0) + 1
    gaps = {family: cov["totals"]["unaccounted_elements"]
            for family, cov in families.items()}

    # OD-1 v1 lemma-merge disclosure (owner decision 2026-12-24, U2
    # freeze record; production application owner-approved
    # 2026-12-29): S3 records the merge summary in the manifest; S4
    # reports it honestly — the merged lemma entities and this
    # disclosure are the accepted limitation of the frozen
    # transliterator's documented collision behavior. The counts
    # reconcile exactly: emitted entities plus merged-away surfaces
    # equal the distinct source lemma population.
    lemma_merges = manifest.get("lemma_merges")
    merge_disclosure = None
    disclosures = [
        Q8_DISCLOSURE,
        "the S3 structural tier and its members are the S3 "
        "gate's recorded results; S4 reports coverage, it does "
        "not re-run or re-adjudicate the S3 gate",
    ]
    if lemma_merges is not None:
        recon = lemma_merges["greek_corpus_wide_reconciliation"]
        merge_disclosure = {
            "policy": lemma_merges["policy"],
            "surface_selection": lemma_merges["surface_selection"],
            "by_language": lemma_merges["by_language"],
            "greek_corpus_wide_reconciliation": recon,
            "inventory_artifact":
                lemma_merges.get("inventory_artifact"),
            "statement": (
                "Greek lemma identity: "
                f"{recon['colliding_components']} transliteration-"
                "derived collision components absorb "
                f"{recon['surfaces_absorbed']} distinct source lemma "
                f"surfaces under the owner-approved OD-1 v1 "
                f"merge-with-disclosure policy: "
                f"{recon['distinct_source_surfaces']} distinct source "
                f"surfaces emit {recon['emitted_entities']} Greek "
                f"lemma entities. "
                f"{recon['absorbed_at_merge_layer_components']} "
                "components are accepted at the S3 merge layer "
                "(inventoried); the remainder collapse within book "
                "family construction (the existing per-book "
                "first-wins; the same accepted mapping behavior "
                "OD-1 covers). The retained surface is the first "
                "occurrence in canonical book-registry order. "
                "Token-level surfaces, morpheme identities, and "
                "alignments are unchanged; the merged lemma entities "
                "are the disclosed limitation."),
        }
        disclosures.append("lemma merge disclosure: "
                           + merge_disclosure["statement"])

    return {
        "artifact": "s4-coverage-report",
        "corpus_completeness": {
            "by_source": completeness,
            "ot_verification_scope": OT_VERIFICATION_SCOPE,
            "baseline_source": "manifest BASELINES corpus_baselines "
                               "(the accepted measurements)",
        },
        "chapters": build_chapter_inventory(ir_root, registry),
        "families": families,
        "absence_accounting": {
            "designed_absence_entries": len(registry_doc["entries"]),
            "designed_by_reason": dict(sorted(by_reason.items())),
            "gaps_unaccounted_kjv_elements": gaps,
            "gap_semantics": ("an unaccounted KJV element is a gap: "
                              "neither aligned (T1/T2/T3) nor a "
                              "registered designed absence; reported "
                              "here, never silently dropped"),
        },
        "lemma_merge_disclosure": merge_disclosure,
        "disclosures": disclosures,
        "named_future_decisions": [
            "Q1-B — an independent pinned KJV OT verse reference "
            "(preserved as a named future decision, never silently "
            "assumed)",
        ],
    }


def write_report(path, doc):
    """Deterministic JSON report write (run artifact; never IR)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def check_absence_rules(manifest, registry_doc):
    """The §10.2 item-10 gate: kind-3 = 0 and every registry entry
    names its class and governing record. Returns the results doc;
    raises ``validate.ValidationFailure`` on FAIL (hard stop 3)."""
    doc = validate.check_absence_rules(
        manifest["absence_statistics"], registry_doc)
    if doc["status"] == validate.FAIL:
        raise validate.ValidationFailure(
            f"check {doc['check_id']} FAILED: {doc['evidence']}")
    return doc