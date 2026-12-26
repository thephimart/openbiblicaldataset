"""Post-Decision-2 downstream resolution extension (Act C, 2026-12-26).

Position and contract
---------------------
A distinct stage AFTER the frozen Decision-2 resolution (design §6.5;
decision-2 record). The extension:

- consumes the frozen Decision-2 outputs (the contract assets and the
  ``EnglishLemmaContract.derive`` results) without modifying them;
- preserves the original abstention status: it fires ONLY on tokens
  the frozen contract marked unknown, and it never reclassifies a
  frozen resolution;
- produces separate extension decisions and provenance (per-occurrence
  audit records) — an extension resolution is distinguishable from an
  original Decision-2 resolution in both data (separate record set)
  and documentation;
- applies only the explicitly defined deterministic transformations
  below; every newly assigned lemma requires lexical attestation in
  the corpus surface set (the Decision-2 step-6 gate, extended by one
  documented case-fold tier);
- distinguishes candidate generation (all transformations considered,
  recorded) from resolution (the single attested candidate);
- abstains on competing analyses (ambiguity), on insufficient
  evidence, and never touches the frozen abstention categories
  (internal apostrophe; invalid units);
- is pure: same inputs -> byte-identical outputs (rerunnable,
  idempotent; no clock, no randomness, no I/O).

Candidate transformations
-------------------------
All transformations operate on the lowercased token and the FIRST
frozen rule match — mirrored exactly from
``EnglishLemmaContract.derive`` step 5 (suffix, ``min_remainder``,
guards) — so the extension fires only where the frozen contract
abstained at its attestation gate:

- ``case-fold remainder``: the frozen rule's own remainder, attested
  case-insensitively (the frozen gate compares case-sensitively;
  "Jews" abstains although "Jew" is attested). The resolved surface is
  the lowercased remainder (Decision-2 representation: the lowercased
  base form).
- ``e-restoration`` (ed/ing/est): remainder + "e" (died→die,
  having→have, believed→believe).
- ``th-split`` (eth): token minus "th" — the frozen "eth" rule
  mis-splits e-final stems (cometh = come+th, not com+eth).
- ``gemination`` (any rule): a doubled final consonant in the
  remainder is restored (sinned→sinn→sin, beginning→beginn→begin,
  sitteth→sitt→sit).
- ``ies/y`` (s-rule final "ies"; ed-rule final "ied"): ies→y
  (cities→city, cried→cry).
- ``es`` (s-rule, actual final "-es"): token minus "es", guarded by
  the English plural morphological condition — the pre-"es" stem must
  end in s, x, z, ch, sh, or o (branches→branch, churches→church,
  bushes→bush). The guard operates at the rule level: false friends
  whose stems fail the condition (e.g. "whereas" — which does not end
  in "-es" at all) are never generated.

Attestation tiers (Decision-2 step-6 gate semantics)
----------------------------------------------------
- ``exact``: candidate in the corpus surface set or the table bases —
  case-sensitive, identical to the frozen gate;
- ``case-fold``: candidate.lower() in the lowercased sets; the
  decision records the attested corpus/table forms as evidence.

Resolution policy
-----------------
Exactly one distinct attested candidate resolves; more than one
distinct attested candidate is ``ambiguous`` (abstain; record all —
competing analyses are never forced); zero is ``no-evidence``
(abstain; the frozen abstention stands as the evidence statement).

Boundary
--------
This module is evidence and reporting, not canonical-dataset
injection: while irreducible nulls remain under schema v0.2.0
(Morpheme.lemma_id is required and non-null), the canonical Morpheme
layer cannot consume a partially-resolved population. Resolved cases
carry schema-compatible lemma references (``lemma.eng.<base>`` per the
Decision-2 representation) for any future owner-authorized wiring;
unresolved cases keep their unresolved status here. The frozen
Decision-2 assets and outputs are read-only inputs and are never
modified.
"""

from . import morphemes, q10

EXTENSION_ID = "decision-2-resolution-extension"
EXTENSION_VERSION = "1.0.0"

# The English plural "-es" morphological condition: the stem before
# "-es" must end in one of these (branches, boxes, wages, churches,
# bushes, tomatoes-class). A stem failing the condition never
# generates an "es" candidate (rule-level false-friend exclusion).
_PLURAL_ES_STEM_ENDINGS = ("s", "x", "z", "ch", "sh", "o")
_VOWELS = "aeiou"

# Documented false-friend exclusions: tokens the deterministic
# transformations would resolve but a reviewed morphological analysis
# rejects. Populated ONLY with corpus-reviewed, test-pinned,
# evidence-documented entries (never to raise coverage — only to
# protect accuracy). Every entry below was reviewed against its corpus
# context on 2026-12-26 (review trail: the conflict-2 census artifact
# and the Part VII report). Matching is on the lowercased token.
FALSE_FRIEND_EXCLUSIONS = frozenset({
    # Base-form verb whose paradigm already ends in "-ed"
    # (shed/shed/shed); e-restoration would mint "she" from
    # "Thou hast shed blood" (GEN 37:22 "Shed no blood" included).
    "shed",
    # Personal name — the genealogical spelling of Seth
    # (1CH 1:1 "Adam Sheth Enosh"; NUM 24:17); th-split would mint
    # "she".
    "sheth",
    # Place name — the wood Hareth (1SA 22:5); th-split would mint
    # the animal "hare" (DEU 14:7 / LEV 11:6 attestations).
    "hareth",
    # Personal name — Annas the high priest (ACT 4:6; JHN 18:13);
    # distinct person from Anna the prophetess (LUK 2:36), the
    # case-fold attestation source.
    "annas",
    # Personal name — Jonas (JHN 21:15); "Jona" (JHN 1:42) is an
    # Aramaic name variant, not a plural base.
    "jonas",
    # Personal name — Joses (ACT 4:36); "Jose" (LUK 3:29) is a
    # genealogy name variant, not a plural base.
    "joses",
    # Personal name — Judas (33 occurrences; the apostle/traitor);
    # "Juda" (HEB 7:14; LUK 1:39) is the tribe/city Judah — a
    # different entity entirely.
    "judas",
    # Personal name — Baalis king of the Ammonites (JER 40:14);
    # "Baali" (HOS 2:16) is a different name-word ("my husband").
    "baalis",
    # Demonym plural — Cretes (ACT 2:11); the true singular is
    # Cretan (unattested); "Crete" (TIT 1:5) is the island.
    "cretes",
    # Place name — the brook Zered (DEU 2:13); "Zer"
    # (JOS 19:35) is a single-occurrence toponym, not a base form.
    "zered",
    # Personal/place name — Zereth (1CH 4:7); same "Zer" fragment.
    "zereth",
    # Adjective — "dishonest gain" (EZK 22:13); case-fold remainder
    # would mint "Dishon", an Edomite chief (1CH 1:38).
    "dishonest",
})


class ResolutionExtension:
    """The downstream resolution stage (see module docstring)."""

    def __init__(self, contract, corpus_surfaces):
        self.contract = contract
        self.surfaces = frozenset(corpus_surfaces)
        self.bases = frozenset(contract.table.values())

    # -- attestation ------------------------------------------------------

    def _attest(self, candidate):
        """(tier, evidence) for one candidate. Tier is ``exact``,
        ``case-fold``, or ``None``. Evidence records the attested
        corpus surfaces and table bases (case-folded comparison) —
        the audit trail for the decision."""
        lower = candidate.lower()
        corpus_forms = sorted(s for s in self.surfaces
                              if s.lower() == lower)
        base_forms = sorted(b for b in self.bases if b.lower() == lower)
        if candidate in self.surfaces or candidate in self.bases:
            tier = "exact"
        elif corpus_forms or base_forms:
            tier = "case-fold"
        else:
            tier = None
        return tier, {"corpus_forms": corpus_forms,
                      "table_base_forms": base_forms}

    # -- candidate generation ----------------------------------------------

    def _first_rule_match(self, lower):
        """The frozen derive() step-5 rule selection, mirrored exactly:
        the first rule whose suffix matches, whose min_remainder is
        met, and whose guards do not list the token. Returns
        ``(suffix, remainder)`` or ``None``."""
        for rule in self.contract.rules:
            suffix = rule["suffix"]
            if not lower.endswith(suffix):
                continue
            remainder = lower[: -len(suffix)]
            if len(remainder) < rule.get("min_remainder", 1):
                continue
            if lower in rule.get("guards", []):
                continue
            return suffix, remainder
        return None

    def _candidates(self, token):
        """Deterministic candidate generation for one extension-eligible
        token: ``(suffix, remainder, [(transform, candidate), ...])``
        or ``None`` when no frozen rule matches (defensive — derive()
        defaults such tokens, so an unknown token always matches)."""
        matched = self._first_rule_match(token.lower())
        if matched is None:
            return None
        suffix, remainder = matched
        lower = token.lower()
        cands = [("case-fold remainder", remainder)]
        if suffix == "eth" and len(lower) >= 4:
            # e-final stems: cometh = come + th (the frozen eth rule
            # splits com|eth and its remainder never attests).
            cands.append(("th-split", lower[:-2]))
        if suffix in ("ed", "ing", "est"):
            cands.append(("e-restoration", remainder + "e"))
        if suffix == "ed" and lower.endswith("ied") and len(lower) > 4:
            cands.append(("ies/y", lower[:-3] + "y"))
        if suffix == "s":
            if lower.endswith("ies") and len(lower) > 4:
                cands.append(("ies/y", lower[:-3] + "y"))
            if lower.endswith("es") and len(lower) > 3:
                stem = lower[:-2]
                if (len(stem) >= 2
                        and stem.endswith(_PLURAL_ES_STEM_ENDINGS)):
                    cands.append(("es", stem))
        if (len(remainder) >= 3
                and remainder[-1] == remainder[-2]
                and remainder[-1].isalpha()
                and remainder[-1] not in _VOWELS):
            cands.append(("gemination", remainder[:-1]))
        return suffix, remainder, cands

    # -- resolution ----------------------------------------------------------

    def resolve_token(self, token):
        """One derived orthographic word -> extension decision dict.

        Pure: no state, no I/O. The decision distinguishes candidate
        generation (``candidates_considered``) from resolution
        (``candidate``/``lemma_id``), and records the frozen
        mechanism whose abstention this decision answers.
        """
        base, mechanism = self.contract.derive(token, self.surfaces)
        if base is not None:
            return {"token": token, "status": "not-eligible",
                    "frozen_mechanism": mechanism}
        # Frozen abstention categories — never touched by the
        # extension (Decision-2 contract steps 1 and 2).
        if not q10.is_unit_valid_english(token):
            return {"token": token, "status": "abstained-invalid-unit",
                    "frozen_mechanism": mechanism}
        if "\u2019" in token or "'" in token:
            return {"token": token, "status": "abstained-apostrophe",
                    "frozen_mechanism": mechanism}
        if token.lower() in FALSE_FRIEND_EXCLUSIONS:
            return {"token": token, "status": "excluded-false-friend",
                    "frozen_mechanism": mechanism}
        matched = self._candidates(token)
        if matched is None:
            # Defensive: derive() defaults when no rule matches, so an
            # unknown token always carries a first-matched rule.
            return {"token": token, "status": "abstained-no-rule",
                    "frozen_mechanism": mechanism}
        suffix, remainder, cands = matched
        seen = set()
        considered = []
        resolved = {}  # candidate -> transform (insertion-ordered)
        for transform, cand in cands:
            if not cand or cand in seen:
                continue
            seen.add(cand)
            tier, evidence = self._attest(cand)
            considered.append({"transform": transform,
                               "candidate": cand,
                               "attestation": tier,
                               "evidence": evidence})
            if tier is not None and cand not in resolved:
                resolved[cand] = transform
        common = {"token": token, "frozen_mechanism": mechanism,
                  "frozen_suffix": suffix,
                  "frozen_remainder": remainder,
                  "candidates_considered": considered}
        if len(resolved) == 1:
            cand, transform = next(iter(resolved.items()))
            tier, evidence = self._attest(cand)
            decision = dict(common)
            decision.update({
                "status": "resolved",
                "rule": f"{suffix}+{transform}",
                "transform": transform,
                "candidate": cand,
                # Decision-2 representation: the lowercased base form.
                "lemma_surface": cand,
                "lemma_id": morphemes.lemma_id("eng", cand),
                "attestation_tier": tier,
                "evidence": evidence,
            })
            return decision
        if resolved:
            decision = dict(common)
            decision.update({
                "status": "ambiguous",
                "competing_candidates": sorted(resolved),
            })
            return decision
        decision = dict(common)
        decision.update({"status": "no-evidence"})
        return decision

    # -- corpus run -----------------------------------------------------------

    def resolve_corpus(self, kjv_books):
        """Full-corpus extension run over the S1 kjv1769 IR shape
        (``{book_id: [word records]}``). Deterministic: books and
        records iterated in sorted order; no clock, no randomness.
        Returns the extension report (decisions + summary)."""
        decisions = []
        frozen_mechanisms = {}
        for book_id in sorted(kjv_books):
            records = sorted(kjv_books[book_id],
                             key=lambda r: (r["verse_id"], r["position"]))
            for rec in records:
                if rec.get("empty"):
                    continue
                for ordinal, token in q10.split_orthographic_words(
                        rec["surface"]):
                    decision = self.resolve_token(token)
                    frozen_mechanisms[
                        decision["frozen_mechanism"]] = \
                        frozen_mechanisms.get(
                            decision["frozen_mechanism"], 0) + 1
                    decision = dict(decision)
                    decision.update({"book_id": book_id,
                                     "verse_id": rec["verse_id"],
                                     "word_position": rec["position"],
                                     "token_ordinal": ordinal})
                    decisions.append(decision)
        # Key order: decision fields first (book/verse context appended
        # by the caller loop) — reorder for a stable audit layout.
        decisions = [{k: d[k] for k in
                      ("book_id", "verse_id", "word_position",
                       "token_ordinal", "token", "status",
                       "frozen_mechanism") if k in d}
                     | {k: v for k, v in d.items()
                        if k not in ("book_id", "verse_id",
                                     "word_position", "token_ordinal",
                                     "token", "status",
                                     "frozen_mechanism")}
                     for d in decisions]
        summary = self._summarize(decisions, frozen_mechanisms)
        return {"extension_id": EXTENSION_ID,
                "version": EXTENSION_VERSION,
                "summary": summary,
                "decisions": decisions}

    def _summarize(self, decisions, frozen_mechanisms):
        by_status = {}
        by_rule = {}
        by_tier = {}
        distinct_resolved_tokens = set()
        resolved_occurrences = 0
        for d in decisions:
            status = d["status"]
            by_status[status] = by_status.get(status, 0) + 1
            if status == "resolved":
                resolved_occurrences += 1
                distinct_resolved_tokens.add(d["token"])
                by_rule[d["rule"]] = by_rule.get(d["rule"], 0) + 1
                by_tier[d["attestation_tier"]] = \
                    by_tier.get(d["attestation_tier"], 0) + 1
        frozen_unknown = sum(1 for d in decisions
                             if d["status"] == "not-eligible")
        # Reconciliation invariant: every evaluated token is either
        # frozen-resolved or carries an extension decision; the
        # remaining null population is exactly the unresolved
        # extension statuses.
        unresolved = sum(count for status, count in by_status.items()
                         if status not in ("not-eligible", "resolved"))
        return {
            "tokens_evaluated": len(decisions),
            "frozen_mechanisms": dict(sorted(frozen_mechanisms.items())),
            "by_status": dict(sorted(by_status.items())),
            "resolved_occurrences": resolved_occurrences,
            "distinct_resolved_tokens": len(distinct_resolved_tokens),
            "resolved_by_rule": dict(sorted(by_rule.items())),
            "resolved_by_attestation_tier": dict(sorted(by_tier.items())),
            "remaining_null_occurrences": unresolved,
            "reconciles": (len(decisions)
                           == frozen_unknown + resolved_occurrences
                           + unresolved),
        }


def corpus_surfaces_from_ir(kjv_books):
    """The corpus attestation surface set, built exactly as the S1/S3
    production path builds it (every derived orthographic word token
    across the full kjv1769 text — the Decision-2 step-6 gate input).
    """
    surfaces = set()
    for records in kjv_books.values():
        for rec in records:
            surfaces.update(tok for _ordinal, tok in
                            q10.split_orthographic_words(rec["surface"]))
    return surfaces


def build_extension(kjv_books, contract, corpus_surfaces=None):
    """Convenience entry: build the attestation set from the IR (or
    accept a precomputed one) and run the extension."""
    if corpus_surfaces is None:
        corpus_surfaces = corpus_surfaces_from_ir(kjv_books)
    return ResolutionExtension(contract, corpus_surfaces).resolve_corpus(
        kjv_books)
