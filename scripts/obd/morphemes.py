"""S3 — morpheme-entity layer and lemma layer (design §9.2, §6.5;
spec/canonical-id-rules.md; delegated specifications §1).

Terminology is fixed (delegated spec §3): **derived anchors** (C3
multi-segment WLC output morphemes), **derived morphemes** (KJV
output-layer entities).

Per-family rules:

- **WLC** (`wlc`): the primary output morpheme population is **one
  entity per word** (design §9.2). Single-segment words map 1:1 from
  native ingestion records (no extension). Multi-segment words yield
  one **derived anchor** carrying the approved P1 `x_obd_provenance`
  extension (delegated spec §1, exact shape and fixed summary
  template); native segments are never published in the primary
  layer.
- **sblgnt** (`grc`): morpheme entities map 1:1 from word records
  (single-segment surfaces; the mapping rule is a design item
  documented in DERIVATION.md).
- **kjv1769** (`eng`): **derived morphemes** from the contracted Q10
  split rule; origin class derived; source elements drive boundaries
  (DR-3); U+2019 preserved; empty elements create no morphemes;
  split-marker elements are treated uniformly (the marker creates no
  additional morphemes). Traceability: `word_id` points at the source
  element's Word entity; S3 maps (element position, word ordinal) →
  derived morpheme ID deterministically (the split is deterministic,
  so the mapping is recomputable, never stored redundantly).

Lemma layer (design §6.5; decision 2 for English):

- origin classification: **source-provided** (OSHB `lemma` attribute,
  MorphGNT lemma — used as-is), **derived** (decision-2 closed
  contract, English), **unknown / not supplied** (permitted; never
  manufactured).
- lemma_id encoding: the schema's ID format is
  ``lemma.<language>.<transliteration>.<strongs_id?>``; the project
  standard is SBL transliteration (spec/transliteration.md), but no
  frozen SBL transliteration asset exists in the repository and the
  design does not fix the Greek lemma_id derivation — a missing
  frozen transliterator is a fail-closed runtime error naming the
  dependency (never a fabricated scheme). Hebrew needs no
  transliterator: design §8.2 fixes the lemma identity as "honestly
  the word's OSHB lemma attribute", and the attribute class is ASCII
  (verified: ``b/7225``, ``1254 a``, ``430``); the encoding is
  ``lemma.heb.`` + deterministic sanitization (non-alphanumeric runs
  → a single ``.``). English transliteration is the lowercased base
  form (decision 2 representation). Collisions are a build-time hard
  stop (validator uniqueness assert), never a repair.
- English derived lemmas per the decision-2 contract: the irregular
  table, guarded-rule set, and guard lists are pilot-frozen assets
  (decision 2: "frozen in DERIVATION.md before implementation
  proceeds"); they load from declared asset paths and a missing asset
  is a fail-closed runtime error naming the dependency (Act B does
  not fabricate them).

Output entity field names follow spec/schema.md listings (``word_id``
/ ``morpheme_id``); positions follow spec/schema.md Position
Semantics: Morpheme.position is unique per verse in reading order;
position_in_word orders segments within the parent word.
"""

from . import ids
from . import normalize
from . import q10

# Fixed summary template (delegated spec §1.4) — emitted byte-for-byte
# with no per-entity variation; validation asserts equality.
ANCHOR_DERIVATION = "word-level-alignment-anchor"
ANCHOR_SUMMARY = (
    "This morpheme entity is a derived word-level alignment anchor "
    "for the whole source word shown in `word`; it is not a native "
    "Hebrew morpheme. The word is composed of the "
    "`native_segment_count` native segments listed in "
    "`native_segments`, in order, as preserved in the build's "
    "ingestion records. The anchor exists because the alignment "
    "evidence for this word is word-level."
)


class MorphemeError(Exception):
    """Morpheme/lemma-layer contract violation (hard stop)."""


# -- lemma identity ------------------------------------------------------

def lemma_id(language, value):
    """Deterministic lemma ID from a source-provided value whose ID
    component is already resolved (Hebrew: the sanitized OSHB lemma
    attribute, design §8.2; English: the lowercased base form,
    decision 2).

    Hebrew components apply the documented charset rule without the
    leading/trailing-dot trim (owner-approved 2026-12-29, decision
    ``heb-lemma-type-encoding``): the source's lemma-type markers —
    the trailing '+' convention and the letter suffixes — remain
    distinct ('6914+' -> ``lemma.heb.6914.``, '1254 a' ->
    ``lemma.heb.1254.a``). The English path, the Greek path, and the
    shared sanitizer default are unchanged."""
    if value is None:
        return None
    component = ids.sanitize_id_component(value,
                                          trim=(language != "heb"))
    if not component:
        raise MorphemeError(
            f"lemma value {value!r} encodes to an empty ID component")
    return f"lemma.{language}.{component}"


def greek_lemma_id(value, transliterator):
    """Greek lemma ID: requires the frozen SBL transliterator asset
    (spec/transliteration.md declares SBL as the project standard;
    no frozen implementation exists in the repository — fail-closed
    named dependency, never a fabricated scheme)."""
    if transliterator is None:
        raise MorphemeError(
            "Greek lemma identifiers require the frozen SBL "
            "transliteration asset (spec/transliteration.md); the "
            "asset is a declared build dependency and Act B does not "
            "fabricate a scheme")
    component = transliterator(value)
    if not component:
        raise MorphemeError(
            f"SBL transliteration produced no component for {value!r}")
    return f"lemma.grc.{ids.sanitize_id_component(component)}"


def lemma_entity(lemma_id_value, language_id, surface, transliteration):
    """Lemma entity (schema fields). gloss is always the empty array
    in v1: no lawful gloss source exists in the five-source set
    (decision 2, G3 abolished; DR-4). strongs_id omitted (optional;
    never attached — fabricating a source relationship is excluded).
    """
    return {
        "lemma_id": lemma_id_value,
        "language_id": language_id,
        "surface": surface,
        "transliteration": transliteration,
        "gloss": [],
        "gloss_detail": None,
    }


# -- decision-2 English lemma contract ------------------------------------

class EnglishLemmaContractError(Exception):
    """Decision-2 contract asset missing or violated (fail-closed)."""


class EnglishLemmaContract:
    """The decision-2 ordered contract, form-only.

    Steps: 1 unit validity; 2 internal apostrophe → unknown; 3
    lowercase; 4 irregular table (primary); 5 guarded regular rules;
    6 attestation gate (corpus surface set or table base column); 7
    default (lowercased surface); 8 unknown (explicit conditions
    only).

    ``table`` maps lowercased surface → base form (the pilot-frozen
    irregular table asset). ``rules`` is the ordered list of
    ``{"suffix": str, "guards": [str], "min_remainder": int}``
    (the pilot-frozen guarded-rule asset). Both assets are loaded
    from declared paths at build time; a missing asset is a hard
    error naming the dependency — Act B never fabricates table
    contents or guard lists.
    """

    def __init__(self, table, rules):
        self.table = dict(table)
        self.rules = list(rules)
        self._bases = set(table.values())

    @classmethod
    def load(cls, table_path, rules_path):
        import json
        from pathlib import Path
        for path, label in ((table_path, "irregular table"),
                            (rules_path, "guarded-rule set")):
            if not Path(path).exists():
                raise EnglishLemmaContractError(
                    f"decision-2 frozen asset missing: {label} at "
                    f"{path!r} — the table/rules are pilot-frozen and "
                    f"fixed in DERIVATION.md before implementation; "
                    f"Act C execution requires the frozen asset")
        with open(table_path, encoding="utf-8") as fh:
            table = json.load(fh)
        with open(rules_path, encoding="utf-8") as fh:
            rules = json.load(fh)
        return cls(table, rules)

    def derive(self, token, attested_surfaces):
        """One derived orthographic word → lemma result.

        Returns ``(lemma_surface_or_None, mechanism)`` where mechanism
        is ``table | rule+attestation | default | unknown`` (the
        per-mechanism reporting split decision 2 requires).
        ``attested_surfaces`` is the corpus-wide set of surface forms
        (the step-6 attestation gate; the first pass runs over the
        full text regardless of output partitioning).
        """
        # Step 1 — unit validity (defensive; this source produces
        # letters with an optional internal apostrophe only).
        if not q10.is_unit_valid_english(token):
            return None, "unknown"
        # Step 2 — internal apostrophe: unknown, explicitly (the
        # source apostrophe is U+2019; U+0027 accepted defensively).
        if "\u2019" in token or "'" in token:
            return None, "unknown"
        # Step 3 — case.
        lower = token.lower()
        # Step 4 — irregular table (primary mechanism).
        if lower in self.table:
            return self.table[lower], "table"
        # Step 5 — guarded regular rules (ordered).
        for rule in self.rules:
            suffix = rule["suffix"]
            if not lower.endswith(suffix):
                continue
            remainder = lower[: -len(suffix)]
            if len(remainder) < rule.get("min_remainder", 1):
                continue
            if lower in rule.get("guards", []):
                # Guard list = base forms that end in the suffix
                # string without being inflected (west, seed, his,
                # is, this ...): the guard prevents the suffix rule
                # from applying to its token; the token proceeds.
                continue
            # Step 6 — attestation gate.
            if remainder in attested_surfaces or remainder in self._bases:
                return remainder, "rule+attestation"
            return None, "unknown"  # gate failure: unknown, never forced
        # Step 7 — default: lowercased surface (orthographic
        # normalization claim, covered by the derived marking).
        return lower, "default"


# -- entity builders -------------------------------------------------------

def build_family(text_id, word_records, morpheme_records=None,
                 alignments_by_verse=None, english_contract=None,
                 corpus_surfaces=None, transliterator=None,
                 additive_stack=None):
    """Build the Word + Morpheme entity lists and Lemma entities for
    one book in one family.

    ``alignments_by_verse``: {verse_id: [IR alignment records]} — used
    for C3 anchor join-bearing detection (hard stop) and evidence.
    ``english_contract`` / ``corpus_surfaces``: required for kjv1769
    (decision-2 mechanism). ``transliterator``: the frozen SBL Greek
    transliterator (callable value→component); required for sblgnt.
    ``additive_stack``: the approved post-Decision-2 emission stack
    from ``unresolved.build_resolution_stack`` (owner-authorized
    2026-12-28); kjv1769 only. When present, a token the frozen
    contract leaves unknown consults the stack (extension, then
    class-gated mechanism dispositions — explicit precedence, never
    overriding a frozen result). When absent, emission is exactly the
    frozen-contract-only behavior.
    """
    words_out, morphemes_out, lemmas_out = [], [], {}
    observations = {"c3_anchors": 0, "empty_elements": 0,
                    "dropped_edge_strip_tokens": 0,
                    "lemma_mechanisms": {},
                    "additive_mechanisms": {}}

    if text_id == "wlc":
        _build_wlc(word_records, morpheme_records or [],
                   alignments_by_verse or {}, words_out, morphemes_out,
                   lemmas_out, observations)
    elif text_id == "sblgnt":
        _build_sblgnt(word_records, words_out, morphemes_out,
                      lemmas_out, transliterator)
    elif text_id == "kjv1769":
        if english_contract is None or corpus_surfaces is None:
            raise MorphemeError(
                "kjv1769 morpheme layer requires the decision-2 "
                "contract and the corpus attestation surface set")
        _build_kjv(word_records, english_contract, corpus_surfaces,
                   words_out, morphemes_out, lemmas_out, observations,
                   additive_stack=additive_stack)
    else:
        raise MorphemeError(f"unknown family text_id {text_id!r}")

    return words_out, morphemes_out, sorted(
        lemmas_out.values(), key=lambda r: r["lemma_id"]), observations


def _add_lemma(lemmas_out, lid, language, surface):
    if lid is None or lid in lemmas_out:
        return
    lemmas_out[lid] = lemma_entity(lid, language, surface,
                                   ids.sanitize_id_component(surface))


def _build_wlc(word_records, morpheme_records, alignments_by_verse,
               words_out, morphemes_out, lemmas_out, observations):
    by_word = {}
    for mor in morpheme_records:
        by_word.setdefault((mor["verse_id"], mor["word_position"]), []) \
            .append(mor)
    for mors in by_word.values():
        mors.sort(key=lambda r: r["morpheme_index"])

    # Join-bearing detection (C3 hard stop): a multi-segment word
    # referenced by any confirmed (T1/T2) alignment source_refs.
    join_bearing = set()
    for verse_id, aligns in alignments_by_verse.items():
        for rec in aligns:
            if rec["tier"] not in ("T1", "T2"):
                continue
            for ref in rec["source_refs"]:
                join_bearing.add((verse_id, ref["position"]))

    for w in sorted(word_records,
                    key=lambda r: (r["verse_id"], r["position"])):
        vid, pos = w["verse_id"], w["position"]
        mors = by_word.get((vid, pos), [])
        if not mors:
            raise MorphemeError(
                f"word {vid}.{pos} has no native morphemes "
                "(WLC invariant 1)")
        wid = ids.word_id(vid, "wlc", pos)
        lid = lemma_id("heb", w.get("lemma"))
        _add_lemma(lemmas_out, lid, "heb", w["lemma"])

        words_out.append({
            "word_id": wid,
            "verse_id": vid,
            "text_id": "wlc",
            "position": pos,
            "surface": w["surface"],
            "normalized": w["normalized"],
        })

        if len(mors) > 1:
            # C3 derived anchor (delegated spec §1 exact shape).
            if (vid, pos) in join_bearing and w.get("lemma") is None:
                raise MorphemeError(
                    f"join-bearing multi-segment word {vid}.{pos} "
                    f"carries no OSHB lemma attribute — hard stop "
                    f"(delegated spec §1.6; never guessed)")
            observations["c3_anchors"] += 1
            morphemes_out.append({
                "morpheme_id": ids.morpheme_id(vid, "wlc", pos),
                "word_id": wid,
                "verse_id": vid,
                "text_id": "wlc",
                "position": pos,
                "position_in_word": 1,
                "surface": w["surface"],
                "lemma_id": lid,
                "type": None,
                "pos": None,
                "x_obd_provenance": {
                    "derivation": ANCHOR_DERIVATION,
                    "summary": ANCHOR_SUMMARY,
                    "word": {
                        "text_id": "wlc",
                        "verse_id": vid,
                        "word_position": pos,
                        "surface": w["surface"],
                    },
                    "native_segment_count": len(mors),
                    "native_segments": [
                        {"morpheme_index": m["morpheme_index"],
                         "surface": m["surface"]} for m in mors
                    ],
                    "build_reference": {
                        "ir_family": "wlc-morphemes",
                        "verse_id": vid,
                        "word_position": pos,
                    },
                },
            })
        else:
            # Single-segment word: 1:1 from the native record, no
            # extension (delegated spec §1.1).
            m = mors[0]
            morphemes_out.append({
                "morpheme_id": ids.morpheme_id(vid, "wlc", pos),
                "word_id": wid,
                "verse_id": vid,
                "text_id": "wlc",
                "position": pos,
                "position_in_word": 1,
                "surface": m["surface"],
                "lemma_id": lid,
                "type": None,
                "pos": None,
            })


def _build_sblgnt(word_records, words_out, morphemes_out, lemmas_out,
                  transliterator):
    for w in sorted(word_records,
                    key=lambda r: (r["verse_id"], r["position"])):
        vid, pos = w["verse_id"], w["position"]
        wid = ids.word_id(vid, "sblgnt", pos)
        # MorphGNT lemma: source-provided, authoritative, used as-is
        # (hard non-empty by S1 contract — never null here). The ID
        # component requires the frozen SBL transliterator.
        lid = greek_lemma_id(w["lemma"], transliterator)
        if lid not in lemmas_out:
            lemmas_out[lid] = lemma_entity(
                lid, "grc", w["lemma"], transliterator(w["lemma"]))
        words_out.append({
            "word_id": wid,
            "verse_id": vid,
            "text_id": "sblgnt",
            "position": pos,
            "surface": w["surface"],
            "normalized": w["normalized"],
        })
        morphemes_out.append({
            "morpheme_id": ids.morpheme_id(vid, "sblgnt", pos),
            "word_id": wid,
            "verse_id": vid,
            "text_id": "sblgnt",
            "position": pos,
            "position_in_word": 1,
            "surface": w["surface"],
            "lemma_id": lid,
            "type": None,
            "pos": None,
        })


def _build_kjv(word_records, contract, corpus_surfaces, words_out,
               morphemes_out, lemmas_out, observations,
               additive_stack=None):
    """Derived English morphemes: the Q10 contracted split; per-verse
    contiguous morpheme positions in reading order (element position
    ascending, then word ordinal ascending — design §9.2 item 5).

    With ``additive_stack`` (the approved emission stack from
    ``unresolved.build_resolution_stack``), a token the frozen
    contract leaves unknown consults the stack — extension tier first,
    then class-gated mechanism dispositions, in the stack's explicit
    precedence. The frozen result is never overridden, and tokens the
    stack deliberately does not resolve (protected, pending,
    judgment, abstained) keep the honest null lemma_id."""
    per_verse_pos = {}
    stack_by_token = ((additive_stack or {}).get("by_token") or {})
    for w in sorted(word_records,
                    key=lambda r: (r["verse_id"], r["position"])):
        vid, pos = w["verse_id"], w["position"]
        wid = ids.word_id(vid, "kjv1769", pos)
        words_out.append({
            "word_id": wid,
            "verse_id": vid,
            "text_id": "kjv1769",
            "position": pos,
            "surface": w["surface"],
            "normalized": w["normalized"],
        })
        if w["empty"]:
            # Empty element: no morpheme entity; nothing manufactured.
            observations["empty_elements"] += 1
            continue
        tokens = q10.split_orthographic_words(w["surface"])
        if not tokens and w["surface"]:
            observations["dropped_edge_strip_tokens"] += 1
        for _ordinal, token in tokens:
            n = per_verse_pos.get(vid, 0) + 1
            per_verse_pos[vid] = n
            base, mechanism = contract.derive(token, corpus_surfaces)
            observations["lemma_mechanisms"][mechanism] = \
                observations["lemma_mechanisms"].get(mechanism, 0) + 1
            if base is None and additive_stack is not None:
                entry = stack_by_token.get(token)
                if entry is not None:
                    base = entry["lemma_surface"]
                    label = f"{entry['tier']}:{entry['mechanism']}"
                    observations["additive_mechanisms"][label] = \
                        observations["additive_mechanisms"].get(
                            label, 0) + 1
            lid = lemma_id("eng", base) if base is not None else None
            if base is not None:
                # Decision 2 representation: surface and
                # transliteration are the lowercased base form; gloss
                # empty; no strongs_id (fabricating a source
                # relationship is excluded).
                _add_lemma(lemmas_out, lid, "eng", base)
            morphemes_out.append({
                "morpheme_id": ids.morpheme_id(vid, "kjv1769", n),
                "word_id": wid,
                "verse_id": vid,
                "text_id": "kjv1769",
                "position": n,
                "position_in_word": _ordinal,
                "surface": token,
                "lemma_id": lid,  # null = unknown: an evidence
                # statement, never a defect (decision 2)
                "type": None,
                "pos": None,
            })