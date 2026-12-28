"""Unresolved-lemma resolution mechanisms (Act C, 2026-12-27).

Position and contract
---------------------
A second additive stage AFTER the post-Decision-2 resolution
extension (``resolution.py``). This module consumes the extension's
unresolved population (15,847 occurrences / 1,998 tokens on the
production kjv1769 IR; the unresolved-lemma census, Archivum-data
lesson d6e39e6) and applies the census-tested mechanisms M1–M6. It:

- never reclassifies a frozen Decision-2 resolution and never touches
  the extension's frozen abstention categories or its reviewed
  false-friend exclusions (those occurrences pass through protected);
- applies mechanisms in the documented order below; every mechanism
  is deterministic, pure, and single-candidate (competing analyses
  abstain, never forced);
- records, per occurrence: the original surface (verbatim, including
  markup and apostrophes), the normalized/base form when a mechanism
  transformed it, the mechanism chain, the rule, the candidate, the
  attestation tier, the evidence, and the adjudication class and
  rationale;
- keeps source-aware normalization (M5) structurally separate from
  lexical resolution (M1/M2/M6): normalization only unwraps a strict
  structural annotation and re-enters the ordinary pipeline; it never
  concatenates text across markup boundaries and rejects every
  malformed structure explicitly;
- is evidence and reporting only: nothing here is wired into canonical
  emission; while irreducible nulls remain under schema v0.2.0 the
  canonical Morpheme layer cannot consume a partially-resolved
  population (same boundary as ``resolution.py``).

Stage order (fixed, documented)
-------------------------------
For each unresolved occurrence, in order:

1. **M5 markup normalization** — a token that is exactly one
   ``<divineName>…</divineName>`` wrapper around a single well-formed
   inner word is normalized to that inner word (provenance recorded);
   every other markup-bearing shape is rejected explicitly. The inner
   word re-enters the ordinary pipeline (frozen contract, then the
   extension, then the mechanisms below).
2. **Frozen contract / extension re-entry** — the (possibly
   normalized) token is passed to ``EnglishLemmaContract.derive``; a
   frozen resolution ends the chain (this fires only for
   markup-normalized tokens in the unresolved population).
3. **M6 possessive handling** — tokens whose unit validity or step-2
   abstention is caused by possessive apostrophe morphology are
   parsed into (form, base): internal singular possessive ``X’s``
   (base ``X``), trailing plural possessive ``Xs’`` (base ``Xs``),
   trailing singular possessive ``X’`` (base ``X``). The base is
   resolved through the FULL existing stack — frozen contract, then
   the extension, then (when the base is itself a census-adjudicated
   population token) the mechanism pipeline — delegation, no new
   attestation tier: the possessive occurrence inherits the base's
   own evidence-backed fate (resolved lemma, pending mechanism,
   judgment, or protected exclusion). A base that does not resolve
   anywhere keeps the occurrence unresolved (``base-unresolved``).
   An apostrophe that is not possessive morphology on an otherwise
   valid unit is rejected explicitly; an apostrophe on a token that
   is invalid for another reason (en-dash names, hyphen compounds)
   falls through to the invalid-unit class disposition.
4. **M1 archaic/irregular inflections** — class-gated to the census
   adjudicated verb sets only (proper names never reach a lexical
   mechanism):
   - M1a ``-eth`` ladder: i-drop+y (crieth→cry), bare stem
     (fluttereth→flutter), silent-e recovery (challengeth→challenge),
     doubled-consonant strip (plotteth→plot); ordinal exclusion list
     enforced (ordinals route to M1x instead).
   - M1b ``-iest``→``-y`` with the superlative false-friend exclusion
     list (holiest/goodliest/mightiest are lexicalized, adjudicated
     BASE_FORM_EST, never M1b).
   - M1c ``-ves`` explicit adjudicated map (f→v alternation is not
     rule-derivable).
   - M1d ``-ying`` explicit adjudicated map.
   - M1x ordinal→cardinal explicit adjudicated map.
   Attestation for every M1 candidate is the Decision-2 step-6 gate
   (corpus surface set or table bases; exact then case-fold tier, as
   in ``resolution.py``). A base with no attested candidate stays
   unresolved (``pending-external-lexicon`` — the M3 source decision);
   adjudicated judgment tokens (dureth) route to M7.
5. **M2 identity** — the token IS the base word:
   - M2-mechanical: census-adjudicated BASE_FORM_NESS/-OUS/-SS
     families; guards: the final ``s`` is part of a derivational
     suffix, the s-stripped stem is NOT attested (uniqueness — no
     competing inflectional reading exists; census measured 0/256),
     and the token is attested as itself. This is the contract's own
     default treatment restored where the s-rule over-fired on a
     derivational ``s`` — not a new lemma tier.
   - M2-adjudicated: census-adjudicated base-form families
     (BASE_FORM_ED/-EST/-ING/-MISC, PLURALE_TANTUM) carry their
     documented per-token census rationale as evidence.
   Lemma representation is the Decision-2 lowercased base form; the
   record preserves the original spelling and case verbatim.
6. **M4 proper-name identity** (owner-approved 2026-12-27, Option
   A) — for the exact adjudicated plain proper-name inventory
   (class ``PROPER_NAME``; never inferred from capitalization or
   heuristics), the lemma is the token's own lowercased surface
   under the existing lemma-ID convention, gated on the approved
   corpus-surface evidence gate. En-dash compound names are
   explicitly deferred to the pending normalization policy and are
   never resolved, split, or normalized here.
7. **Documented dispositions for the remainder** — M3
   (``pending-external-lexicon``: regular inflections whose bases are
   valid English but unsurfaced in the KJV, plus unattested M1
   candidates), the en-dash deferral
   (``pending-proper-noun-policy``), the normalization-pending
   punctuation artifacts, M7 (``requires-scholarly-judgment``,
   carrying the census rationale), and the protected false-friend
   exclusions.

Boundary
--------
Additive: no frozen asset, no Decision-2 output, no schema, and no
canonical emission is modified. The adjudication asset
(``assets/unresolved-adjudications.json``) is evidence (the census
classification distilled to token→class/rationale), not a frozen
rule; mechanisms are gated by it so that no lexical mechanism can
ever fire on a census-adjudicated proper name.
"""

import json
import re
from pathlib import Path

from . import morphemes, q10, resolution

UNRESOLVED_STATUSES = ("no-evidence", "abstained-apostrophe",
                       "abstained-invalid-unit", "excluded-false-friend",
                       "ambiguous", "abstained-no-rule")

# ---------------------------------------------------------------- M5 markup

# A divineName wrapper: exactly one <divineName>…</divineName> pair.
_WRAPPED = re.compile(r"^<divineName>(.*)</divineName>$", re.DOTALL)
_TAG = re.compile(r"<[^>]*>")


def normalize_markup_token(token):
    """M5: strict, source-aware markup normalization.

    Returns ``(normalized_token_or_None, reason)``. Normalization
    succeeds only when the token is exactly one ``<divineName>``
    wrapper around a single well-formed inner word (letters, with an
    optional single internal apostrophe after Q10 edge stripping).
    Every other shape — nested or unknown tags, empty inner, multiple
    inner words, surrounding text, double wrappers — is rejected with
    an explicit reason (never silently stripped, never concatenated
    across a markup boundary).
    """
    m = _WRAPPED.match(token)
    if m is None:
        # Not wrapper-shaped. Any residual tag is a rejection, not a
        # strip target (blind tag stripping is excluded by design).
        if _TAG.search(token):
            return None, "unsupported-markup"
        return None, "not-markup"
    inner = m.group(1)
    if not inner:
        return None, "empty-inner"
    if _TAG.search(inner):
        return None, "nested-markup"
    if token.count("<divineName>") > 1 or token.count("</divineName>") > 1:
        return None, "double-wrapper"
    parts = q10.split_orthographic_words(inner)
    if len(parts) != 1:
        return None, "inner-not-single-word"
    inner_token = parts[0][1]
    if not inner_token:
        return None, "empty-inner"
    # The inner word must be a well-formed lexical unit on its own:
    # letters, optionally with one internal apostrophe (Q10 unit
    # validity), so normalization can never mint a hybrid form.
    if not q10.is_unit_valid_english(inner_token):
        return None, "inner-not-unit-valid"
    return inner_token, "ok"


# ---------------------------------------------------------------- M6 possessive

# Internal singular possessive: X’s / X's  (base X).
_POSSESSIVE_INTERNAL = re.compile(r"^([A-Za-z]+)['\u2019]s$")
# Trailing plural possessive: Xs’ / Xs'  (base Xs — the base's own
# resolution decides singularization; e.g. sons’ -> sons -> son).
_POSSESSIVE_EDGE_PLURAL = re.compile(r"^([A-Za-z]+s)['\u2019]$")
# Trailing singular possessive: X’ / X'  (base X; e.g. Felix’,
# cockatrice’ — census-verified trailing possessives).
_POSSESSIVE_EDGE_SINGULAR = re.compile(r"^([A-Za-z]+)['\u2019]$")


def analyze_possessive(token):
    """M6: parse possessive apostrophe morphology.

    Returns ``(kind, base_or_None, reason)`` where kind is one of
    ``internal`` / ``edge-plural`` / ``edge-singular`` / ``none``.
    The base never contains an apostrophe and is always a well-formed
    unit; anything else is an explicit rejection.
    """
    m = _POSSESSIVE_INTERNAL.match(token)
    if m:
        return "internal", m.group(1), "ok"
    m = _POSSESSIVE_EDGE_PLURAL.match(token)
    if m:
        return "edge-plural", m.group(1), "ok"
    m = _POSSESSIVE_EDGE_SINGULAR.match(token)
    if m:
        return "edge-singular", m.group(1), "ok"
    if "'" in token or "\u2019" in token:
        return "none", None, "apostrophe-not-possessive-morphology"
    return "none", None, "no-apostrophe"


# ---------------------------------------------------------------- M1 maps

# Ordinals are derivational (cardinal + -tieth), not -eth inflections:
# excluded from the M1a ladder by name AND by class gating. Resolving
# them through the i-drop+y rung would mint cardinals as if they were
# y-verb forms (census false-positive finding).
ORDINAL_EXCLUSIONS = frozenset({
    "twentieth", "thirtieth", "fortieth", "fiftieth", "eightieth",
})

# M1x: the adjudicated ordinal→cardinal map (census ORDINAL class,
# 5 tokens / 54 occurrences). Derivational mapping, recorded as such;
# every cardinal must pass the Decision-2 attestation gate.
ORDINAL_MAP = {
    "twentieth": "twenty",
    "thirtieth": "thirty",
    "fortieth": "forty",
    "fiftieth": "fifty",
    "eightieth": "eighty",
}

# M1b superlative false-friend exclusion: lexicalized superlatives
# whose -iest is not an archaic 2sg inflection. holy/goodly/mighty
# are all attested bases; the rule must never mint them (census
# finding). These tokens are census-adjudicated BASE_FORM_EST
# (identity), so class gating already excludes them; the list is a
# second, rule-level guard.
IEST_SUPERLATIVE_EXCLUSIONS = frozenset({
    "holiest", "goodliest", "mightiest",
})

# M1c: the adjudicated irregular -ves map (f→v / →ves alternation is
# not rule-derivable; census IRREGULAR_VES class). Bases must pass
# the attestation gate like every other candidate.
VES_MAP = {
    "loaves": "loaf",
    "thieves": "thief",
    "sheaves": "sheaf",
    "wolves": "wolf",
    "selves": "self",
    "midwives": "midwife",
    "slaves": "slave",
}

# M1d: the adjudicated -ying map (census INFLECT_YING class).
YING_MAP = {
    "lying": "lie",
    "dying": "die",
    "miscarrying": "miscarry",
}

# M7 judgment tokens inside the M1 classes (census carve-outs): the
# base is archaic beyond corpus and modern-proxy attestation.
M1_JUDGMENT = {
    "dureth": "archaic 3sg of 'dure' (Mat 13:20 'dureth for a "
              "while'); the base 'dure' is attested neither in the "
              "KJV surface set nor in a modern English lexicon — "
              "requires a period lexicon or scholarly judgment",
}


def eth_ladder_candidates(token):
    """M1a candidate bases for a 3sg -eth form, most-specific first.

    -eth off → S:
      S ends in 'i'  → S without final i + 'y' (crieth→cry,
                       carrieth→carry, studieth→study)
      S               → as-is (fluttereth→flutter, wakeneth→waken)
      S + 'e'         → silent-e recovery (challengeth→challenge,
                        craveth→crave, backbiteth→backbite,
                        rattleth→rattle, foreseeth→foresee)
      doubled final consonant stripped (plotteth→plot)
    Ordinal-shaped tokens are excluded at the caller (class gating +
    ORDINAL_EXCLUSIONS).
    """
    s = token.lower()
    if not s.endswith("eth") or s in ORDINAL_EXCLUSIONS:
        return []
    s = s[:-3]
    cands = []
    if s.endswith("i") and len(s) > 1:
        cands.append(s[:-1] + "y")
    if s:
        cands.append(s)
        cands.append(s + "e")
        if (len(s) > 2 and s[-1] == s[-2] and s[-1].isalpha()
                and s[-1] not in "aeiou"):
            cands.append(s[:-1])
    seen, out = set(), []
    for c in cands:
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def iest_base(token):
    """M1b: the -iest→-y base (every -iest form in the population is
    a y-verb 2sg; superlatives are excluded by class and by
    IEST_SUPERLATIVE_EXCLUSIONS)."""
    lower = token.lower()
    if (not lower.endswith("iest")
            or lower in IEST_SUPERLATIVE_EXCLUSIONS):
        return None
    base = lower[:-4] + "y"
    return base if len(base) >= 3 else None


# ---------------------------------------------------------------- M2 identity

# Census-adjudicated derivational identity families (mechanical:
# family membership + uniqueness + self-attestation).
IDENTITY_FAMILIES = {
    "ness": "BASE_FORM_NESS",
    "ous": "BASE_FORM_OUS",
    "ss": "BASE_FORM_SS",
}

# Census-adjudicated base-form identity classes (per-token documented
# rationales live in the adjudication asset).
ADJUDICATED_IDENTITY_CLASSES = frozenset({
    "BASE_FORM_ED", "BASE_FORM_EST", "BASE_FORM_ING",
    "BASE_FORM_MISC", "PLURALE_TANTUM",
})

# Class-gated disposition sets.
M1_CLASSES = frozenset({
    "ARCH_3SG_IETH", "INFLECT_ETH", "ARCH_2SG_IEST",
    "IRREGULAR_VES", "INFLECT_YING", "ORDINAL",
})
PENDING_LEXICON_CLASSES = frozenset({
    "INFLECT_ED", "INFLECT_PLURAL", "INFLECT_ING_UNATTESTED",
})
# Owner-approved M4 policy (2026-12-27): identity lemmas for the
# exact adjudicated plain proper-name inventory. En-dash compound
# names are explicitly DEFERRED pending the separate normalization
# policy — they stay pending and are never normalized here.
PROPER_NAME_IDENTITY_CLASSES = frozenset({"PROPER_NAME"})
PENDING_PROPER_NOUN_CLASSES = frozenset({
    "PROPER_NAME_ENDASH",
})
JUDGMENT_CLASSES = frozenset({"AMBIGUOUS_JUDGMENT", "ARCHAIC_FORMS"})
PROTECTED_CLASSES = frozenset({"EXCLUDED_FALSE_FRIEND"})
NORMALIZATION_PENDING_CLASSES = frozenset({"PUNCT_ARTIFACT"})

# Dispositions a possessive inherits when its base is itself an
# adjudicated population token resolved through the pipeline: the
# possessive follows the base's fate, so the same owner decision
# unblocks both occurrences.
PENDING_INHERITED_STATUSES = frozenset({
    "pending-external-lexicon", "pending-proper-noun-policy",
    "pending-normalization-policy",
})


# M2-C note-required safeguard (owner decision 2026-12-28):
# defense-in-depth over the adjudicated identity families. An
# adjudicated identity resolution rests entirely on the per-token
# documented rationale (the self-attestation gate is weak — every
# population token attests itself), so the note IS the evidence; an
# empty note let three misadjudications through in census v1.0.0.
# Calibration against the asset: the shortest valid adjudicated
# identity note is 16 characters; mechanical-family notes (8 chars,
# e.g. "-ss base word") are outside this gate's scope — mechanical
# identity is gated by the mechanism's own uniqueness and
# self-attestation checks, not by per-token notes. The gate is
# deliberately narrow: only ADJUDICATED_IDENTITY_CLASSES, never the
# other resolver tiers.
ADJUDICATED_NOTE_MIN_LENGTH = 10
ADJUDICATED_NOTE_PLACEHOLDERS = frozenset({
    "n/a", "na", "none", "null", "todo", "tbd", "unknown", "-",
    "--", "?", "??", "...", "xxx", "placeholder", "see note",
    "same", "ok", "yes", "no", "test",
})


def validate_adjudication_notes(adjudications):
    """Enforce the M2-C note-required safeguard (fail-closed).

    Every adjudicated identity record (classes in
    ``ADJUDICATED_IDENTITY_CLASSES``) must carry a meaningful,
    auditable rationale note: present, a string, non-placeholder,
    at least ``ADJUDICATED_NOTE_MIN_LENGTH`` characters after
    stripping, containing at least one alphabetic character, and not
    merely repeating the token or class name. All violations are
    collected and raised together, naming each token.
    """
    violations = []
    for token, entry in sorted(adjudications.items()):
        cls = entry.get("class")
        if cls not in ADJUDICATED_IDENTITY_CLASSES:
            continue
        note = entry.get("note")
        if not isinstance(note, str):
            violations.append(f"{token!r} ({cls}): note missing or "
                              "not a string")
            continue
        stripped = note.strip()
        if not stripped:
            violations.append(f"{token!r} ({cls}): note empty")
            continue
        if stripped.lower() in ADJUDICATED_NOTE_PLACEHOLDERS:
            violations.append(f"{token!r} ({cls}): note is a "
                              f"placeholder ({stripped!r})")
            continue
        if len(stripped) < ADJUDICATED_NOTE_MIN_LENGTH:
            violations.append(f"{token!r} ({cls}): note shorter than "
                              f"{ADJUDICATED_NOTE_MIN_LENGTH} "
                              f"characters ({stripped!r})")
            continue
        if not any(ch.isalpha() for ch in stripped):
            violations.append(f"{token!r} ({cls}): note carries no "
                              "alphabetic content")
            continue
        if (stripped.lower() == token.lower()
                or stripped.lower() == cls.lower()):
            violations.append(f"{token!r} ({cls}): note merely "
                              "repeats the token or class name")
    if violations:
        raise ValueError(
            "adjudicated identity records lack meaningful notes "
            "(M2-C safeguard):\n" + "\n".join(violations))


def load_adjudications(path=None):
    """Load the census adjudication asset (token → class/note).

    Fail-closed: a missing or structurally invalid asset is an error
    naming the dependency (never a silently empty classification).
    The M2-C note-required safeguard runs over every adjudicated
    identity record (defense-in-depth; owner decision 2026-12-28).
    """
    if path is None:
        path = (Path(__file__).resolve().parent
                / "assets" / "unresolved-adjudications.json")
    with open(path, encoding="utf-8") as fh:
        asset = json.load(fh)
    if asset.get("asset") != "unresolved-adjudications":
        raise ValueError("not an unresolved-adjudications asset")
    tokens = asset["tokens"]
    rec = asset.get("reconciliation", {})
    if (rec.get("tokens") != len(tokens)
            or rec.get("occurrences")
            != sum(e["occurrences"] for e in tokens.values())):
        raise ValueError("adjudication asset reconciliation mismatch")
    tokens = {t: e for t, e in tokens.items()}
    validate_adjudication_notes(tokens)
    return tokens


class UnresolvedResolver:
    """The unresolved-lemma mechanism stage (see module docstring).

    Pure: same inputs → identical outputs; no clock, no randomness,
    no I/O after construction. The contract object is never mutated
    and frozen resolutions are never reclassified (the resolver only
    ever receives extension-unresolved decisions).
    """

    def __init__(self, contract, corpus_surfaces, adjudications,
                 extension=None, lexicon=None):
        self.contract = contract
        self.surfaces = frozenset(corpus_surfaces)
        self.adjudications = dict(adjudications)
        self._extension = (extension if extension is not None
                           else resolution.ResolutionExtension(
                               contract, self.surfaces))
        # M3 (owner-approved 2026-12-27): the pinned external
        # lexicon asset (scripts.obd.external_lexicon.ExternalLexicon).
        # None disables the tier entirely — the resolver then behaves
        # exactly as the pre-approval mechanism stage.
        self._lexicon = lexicon

    # -- attestation (Decision-2 step-6 gate semantics, as in
    #    resolution.py: exact then case-fold, corpus surfaces plus
    #    table bases) ---------------------------------------------------

    def _attest(self, candidate):
        return self._extension._attest(candidate)

    # -- one occurrence --------------------------------------------------

    def resolve_token(self, token, extension_status=None,
                      adjudication=None, _seen=frozenset()):
        """One unresolved token → disposition dict (no corpus context;
        the caller appends book/verse/position/ordinal provenance).

        ``extension_status`` is the extension decision status the
        token arrived with (used for provenance only — the mechanism
        pipeline is class-gated by the adjudication, never by the
        status alone). ``_seen`` is the delegation cycle-guard used by
        M6 base recursion; callers do not pass it.
        """
        adj = adjudication if adjudication is not None \
            else self.adjudications.get(token)
        cls = adj["class"] if adj else None
        note = adj["note"] if adj else ""
        disposition = {
            "token": token,
            "adjudication_class": cls,
            "extension_status": extension_status,
            "chain": [],
            "normalized": None,
        }
        if adj is None:
            disposition.update({
                "status": "unclassified",
                "mechanism": None,
                "evidence": {"reason": "token absent from the "
                             "adjudication asset"},
            })
            return disposition

        # ---- 1. M5 markup normalization -------------------------------
        working = token
        if cls == "MARKUP_ARTIFACT":
            inner, reason = normalize_markup_token(token)
            if inner is None:
                disposition.update({
                    "status": "rejected-markup",
                    "mechanism": "M5",
                    "evidence": {"reason": reason,
                                 "original": token},
                })
                return disposition
            disposition["chain"].append("M5")
            disposition["normalized"] = inner
            working = inner

        # ---- 2. frozen re-entry (fires for normalized tokens) ---------
        base, mechanism = self.contract.derive(
            working, self.surfaces)
        if base is not None:
            disposition.update({
                "status": "resolved",
                "mechanism": "+".join(disposition["chain"]
                                      + [f"frozen:{mechanism}"]),
                "rule": f"frozen:{mechanism}",
                "lemma_surface": base,
                "lemma_id": morphemes.lemma_id("eng", base),
                "attestation_tier": "frozen-contract",
                "evidence": {"frozen_mechanism": mechanism,
                             "normalized_from": (working if
                                                 disposition["chain"]
                                                 else None),
                             "note": note},
            })
            return disposition

        # ---- 3. M6 possessive handling ---------------------------------
        if ("\u2019" in working or "'" in working
                or extension_status == "abstained-apostrophe"):
            kind, pos_base, reason = analyze_possessive(working)
            if kind != "none":
                disposition["chain"].append("M6")
                disposition["normalized"] = (disposition["normalized"]
                                             or pos_base)
                return self._delegate_possessive(
                    disposition, kind, pos_base, token, note, _seen)
            # The apostrophe is not possessive morphology. If it is
            # the ONLY obstacle to unit validity, reject explicitly;
            # if the unit is invalid for another reason as well
            # (en-dash compound names, hyphen compounds), the
            # apostrophe is incidental and the token falls through to
            # the class dispositions below.
            stripped = working.replace("\u2019", "").replace("'", "")
            if q10.is_unit_valid_english(stripped):
                disposition.update({
                    "status": "rejected-possessive",
                    "mechanism": "M6",
                    "evidence": {"reason": reason,
                                 "note": note},
                })
                return disposition

        # ---- invalid units that are not markup/possessive --------------
        if not q10.is_unit_valid_english(working):
            if cls in PENDING_PROPER_NOUN_CLASSES:
                disposition.update({
                    "status": "pending-proper-noun-policy",
                    "mechanism": "M4",
                    "evidence": {"invalid_unit": True,
                                 "note": note},
                })
                return disposition
            if cls in NORMALIZATION_PENDING_CLASSES:
                disposition.update({
                    "status": "pending-normalization-policy",
                    "mechanism": "M5b",
                    "evidence": {"invalid_unit": True,
                                 "note": note},
                })
                return disposition
            disposition.update({
                "status": "unclassified",
                "mechanism": None,
                "evidence": {"reason": "invalid unit without a "
                             "governing adjudicated class",
                             "note": note},
            })
            return disposition

        # ---- 4. M1 archaic/irregular inflections (class-gated) --------
        if cls in M1_CLASSES:
            return self._resolve_m1(token, working, disposition, cls,
                                    note)

        # ---- 5. M2 identity --------------------------------------------
        if cls in IDENTITY_FAMILIES.values():
            return self._resolve_identity_mechanical(
                working, disposition, note)
        if cls in ADJUDICATED_IDENTITY_CLASSES:
            return self._resolve_identity_adjudicated(
                working, disposition, note)

        # ---- 5b. M4 proper-name identity (owner-approved) --------------
        if cls in PROPER_NAME_IDENTITY_CLASSES:
            return self._resolve_proper_name_identity(
                working, disposition, note)

        # ---- 6. documented dispositions --------------------------------
        if cls in PENDING_LEXICON_CLASSES:
            lex = self._try_lexicon(disposition, working, note)
            if lex is not None:
                return lex
            disposition.update({
                "status": "pending-external-lexicon",
                "mechanism": "M3",
                "evidence": {"reason": "regular inflection; the base "
                             "is valid English but unsurfaced in the "
                             "KJV corpus and the pinned external "
                             "lexicon carries no unambiguous evidence",
                             "note": note},
            })
            return disposition
        if cls in PENDING_PROPER_NOUN_CLASSES:
            disposition.update({
                "status": "pending-proper-noun-policy",
                "mechanism": "M4",
                "evidence": {"note": note},
            })
            return disposition
        if cls in JUDGMENT_CLASSES:
            disposition.update({
                "status": "requires-scholarly-judgment",
                "mechanism": "M7",
                "evidence": {"note": note},
            })
            return disposition
        if cls in PROTECTED_CLASSES:
            disposition.update({
                "status": "excluded-false-friend",
                "mechanism": None,
                "evidence": {"reason": "frozen reviewed exclusion; "
                             "protected (never resolved)",
                             "note": note},
            })
            return disposition
        if cls == "MARKUP_ARTIFACT":
            # Markup-class token that did not normalize: rejected at
            # step 1 already; unreachable defensively.
            disposition.update({
                "status": "rejected-markup",
                "mechanism": "M5",
                "evidence": {"reason": "unreachable-markup-class"},
            })
            return disposition
        disposition.update({
            "status": "unclassified",
            "mechanism": None,
            "evidence": {"reason": f"no mechanism governs class "
                           f"{cls!r}", "note": note},
        })
        return disposition

    # -- M4 proper-name identity --------------------------------------------

    def _resolve_proper_name_identity(self, working, disposition,
                                      note):
        """M4 identity policy (owner-approved 2026-12-27, Option A):
        for the exact adjudicated plain proper-name inventory
        (class PROPER_NAME — never inferred from capitalization or
        any heuristic), the citation form of a proper name IS the
        name: the lemma is the token's own lowercased surface under
        the existing English lemma-ID convention, gated on the
        approved corpus-surface evidence gate (exact then case-fold,
        as everywhere else). A name that fails the gate abstains; it
        is never force-resolved. En-dash compound names are NOT in
        this inventory — they remain deferred to the normalization
        policy and never reach this mechanism."""
        lower = working.lower()
        tier, evidence = self._attest(lower)
        disposition["chain"].append("M4")
        if tier is None:
            disposition.update({
                "status": "abstained-no-evidence",
                "mechanism": "M4",
                "evidence": {"reason": "adjudicated proper name "
                             "fails the corpus-surface evidence "
                             "gate; never force-resolved",
                             "note": note},
            })
            return disposition
        disposition.update({
            "status": "resolved",
            "mechanism": "+".join(disposition["chain"]),
            "rule": "identity-proper-name",
            "lemma_surface": lower,
            "lemma_id": morphemes.lemma_id("eng", lower),
            "attestation_tier": tier,
            "evidence": {"adjudication_note": note,
                         "self_attestation": evidence},
        })
        return disposition

    # -- M6 delegation helpers ---------------------------------------------

    def _delegate_possessive(self, disposition, kind, pos_base, token,
                             note, seen):
        """Resolve a possessive base through the FULL existing stack —
        delegation, no new attestation tier:

        - base is itself a census-adjudicated population token → the
          same mechanism pipeline resolves it (recursion, cycle-
          guarded), and the possessive inherits the base's fate;
        - otherwise the frozen contract, then the extension, resolves
          the base exactly as they would for any corpus token.
        """
        if pos_base in self.adjudications:
            if pos_base in seen:
                disposition.update({
                    "status": "abstained-base-unresolved",
                    "mechanism": "M6",
                    "evidence": {"possessive_kind": kind,
                                 "base": pos_base,
                                 "reason": "delegation cycle between "
                                 "possessive bases",
                                 "note": note},
                })
                return disposition
            base_disp = self.resolve_token(pos_base, _seen=seen
                                           | {token, pos_base})
            return self._inherit_base(
                disposition, kind, pos_base, base_disp, note)
        base2, mech2 = self.contract.derive(pos_base, self.surfaces)
        if base2 is not None:
            disposition.update({
                "status": "resolved",
                "mechanism": "+".join(disposition["chain"]
                                      + [f"frozen:{mech2}"]),
                "rule": f"possessive({kind})+frozen:{mech2}",
                "lemma_surface": base2,
                "lemma_id": morphemes.lemma_id("eng", base2),
                "attestation_tier": "frozen-contract",
                "evidence": {"possessive_kind": kind,
                             "base": pos_base,
                             "frozen_mechanism": mech2,
                             "note": note},
            })
            return disposition
        ext_decision = self._extension.resolve_token(pos_base)
        ext_status = ext_decision["status"]
        if ext_status == "resolved":
            disposition.update({
                "status": "resolved",
                "mechanism": "+".join(disposition["chain"]
                                      + ["extension"]),
                "rule": (f"possessive({kind})+extension:"
                         f"{ext_decision['rule']}"),
                "lemma_surface": ext_decision["lemma_surface"],
                "lemma_id": ext_decision["lemma_id"],
                "attestation_tier": ext_decision["attestation_tier"],
                "evidence": {"possessive_kind": kind,
                             "base": pos_base,
                             "extension_rule": ext_decision["rule"],
                             "extension_evidence":
                                 ext_decision.get("evidence"),
                             "note": note},
            })
            return disposition
        if ext_status == "excluded-false-friend":
            disposition.update({
                "status": "abstained-base-excluded",
                "mechanism": "M6",
                "evidence": {"possessive_kind": kind,
                             "base": pos_base,
                             "reason": "base is a reviewed "
                             "false-friend exclusion (protected)",
                             "note": note},
            })
            return disposition
        if ext_status == "ambiguous":
            disposition.update({
                "status": "abstained-base-ambiguous",
                "mechanism": "M6",
                "evidence": {"possessive_kind": kind,
                             "base": pos_base,
                             "competing_candidates":
                                 ext_decision.get(
                                     "competing_candidates"),
                             "note": note},
            })
            return disposition
        disposition.update({
            "status": "abstained-base-unresolved",
            "mechanism": "M6",
            "evidence": {"possessive_kind": kind,
                         "base": pos_base,
                         "base_status": ext_status,
                         "reason": "the base does not resolve under "
                         "the frozen contract or the extension; the "
                         "possessive follows the base's fate",
                         "note": note},
        })
        return disposition

    def _inherit_base(self, disposition, kind, pos_base, base_disp,
                      note):
        """Map a base's pipeline disposition onto the possessive
        occurrence: the possessive follows the base's fate."""
        bstatus = base_disp["status"]
        evidence = {"possessive_kind": kind,
                    "base": pos_base,
                    "base_status": bstatus,
                    "note": note}
        if bstatus == "resolved":
            disposition.update({
                "status": "resolved",
                "mechanism": "+".join(disposition["chain"]
                                      + [base_disp["mechanism"]]),
                "rule": (f"possessive({kind})+"
                         f"{base_disp.get('rule', '')}"),
                "lemma_surface": base_disp["lemma_surface"],
                "lemma_id": base_disp["lemma_id"],
                "attestation_tier": base_disp["attestation_tier"],
                "evidence": dict(evidence,
                                 base_mechanism=base_disp[
                                     "mechanism"],
                                 base_attestation_tier=base_disp[
                                     "attestation_tier"]),
            })
            return disposition
        if bstatus == "excluded-false-friend":
            disposition.update({
                "status": "abstained-base-excluded",
                "mechanism": "M6",
                "evidence": dict(evidence,
                                 reason="base is a reviewed "
                                 "false-friend exclusion (protected)"),
            })
            return disposition
        if bstatus in PENDING_INHERITED_STATUSES:
            disposition.update({
                "status": bstatus,
                "mechanism": "+".join(disposition["chain"]
                                      + [base_disp["mechanism"]]),
                "evidence": dict(evidence,
                                 reason="the possessive follows the "
                                 "base's fate; the same owner "
                                 "decision unblocks both"),
            })
            return disposition
        if bstatus == "requires-scholarly-judgment":
            disposition.update({
                "status": "requires-scholarly-judgment",
                "mechanism": "+".join(disposition["chain"]
                                      + [base_disp["mechanism"]]),
                "evidence": dict(evidence,
                                 base_adjudication_note=(
                                     base_disp.get("evidence") or {}
                                 ).get("note", "")),
            })
            return disposition
        if bstatus == "abstained-ambiguous":
            disposition.update({
                "status": "abstained-base-ambiguous",
                "mechanism": "M6",
                "evidence": dict(evidence,
                                 base_competing_candidates=(
                                     base_disp.get("evidence") or {}
                                 ).get("competing_candidates"),
                                 reason="the base's lexicon analysis "
                                 "is ambiguous; the possessive "
                                 "follows the base's fate"),
            })
            return disposition
        disposition.update({
            "status": "abstained-base-unresolved",
            "mechanism": "M6",
            "evidence": dict(evidence,
                             reason="the base does not resolve; the "
                             "possessive follows the base's fate"),
        })
        return disposition

    # -- M1 ----------------------------------------------------------------

    def _resolve_m1(self, token, working, disposition, cls, note):
        lower = working.lower()
        if cls == "ORDINAL":
            base = ORDINAL_MAP.get(lower)
            if base is None or lower not in ORDINAL_EXCLUSIONS:
                disposition.update({
                    "status": "unclassified",
                    "mechanism": "M1x",
                    "evidence": {"reason": "ordinal without a mapped "
                                 "adjudicated cardinal"},
                })
                return disposition
            disposition["chain"].append("M1x")
            return self._attest_and_resolve(
                disposition, base, "M1x", f"ordinal-map({lower})",
                note, cls, form=working)
        if cls in ("ARCH_3SG_IETH", "INFLECT_ETH"):
            if lower in ORDINAL_EXCLUSIONS:
                # Rule-level ordinal guard (class gating already
                # prevents this; defence in depth).
                disposition.update({
                    "status": "requires-scholarly-judgment",
                    "mechanism": "M1a",
                    "evidence": {"reason": "ordinal-shaped token in "
                                 "a verb class — excluded from the "
                                 "-eth ladder", "note": note},
                })
                return disposition
            cands = eth_ladder_candidates(working)
            if lower in M1_JUDGMENT:
                disposition.update({
                    "status": "requires-scholarly-judgment",
                    "mechanism": "M7",
                    "evidence": {"reason": M1_JUDGMENT[lower],
                                 "candidates": cands,
                                 "note": note},
                })
                return disposition
            return self._attest_ladder(disposition, cands, "M1a",
                                       note, cls, form=working)
        if cls == "ARCH_2SG_IEST":
            if lower in IEST_SUPERLATIVE_EXCLUSIONS:
                disposition.update({
                    "status": "requires-scholarly-judgment",
                    "mechanism": "M1b",
                    "evidence": {"reason": "superlative false friend "
                                 "— excluded from the -iest rule",
                                 "note": note},
                })
                return disposition
            base = iest_base(working)
            if base is None:
                disposition.update({
                    "status": "unclassified",
                    "mechanism": "M1b",
                    "evidence": {"reason": "-iest token without a "
                                 "valid y-base"},
                })
                return disposition
            disposition["chain"].append("M1b")
            return self._attest_and_resolve(
                disposition, base, "M1b", f"iest-y({lower})", note,
                cls, form=working)
        if cls == "IRREGULAR_VES":
            base = VES_MAP.get(lower)
            if base is None:
                disposition.update({
                    "status": "unclassified",
                    "mechanism": "M1c",
                    "evidence": {"reason": "-ves token without an "
                                 "adjudicated map entry"},
                })
                return disposition
            disposition["chain"].append("M1c")
            return self._attest_and_resolve(
                disposition, base, "M1c", f"ves-map({lower})", note,
                cls, form=working)
        if cls == "INFLECT_YING":
            base = YING_MAP.get(lower)
            if base is None:
                disposition.update({
                    "status": "unclassified",
                    "mechanism": "M1d",
                    "evidence": {"reason": "-ying token without an "
                                 "adjudicated map entry"},
                })
                return disposition
            disposition["chain"].append("M1d")
            return self._attest_and_resolve(
                disposition, base, "M1d", f"ying-map({lower})", note,
                cls, form=working)
        disposition.update({
            "status": "unclassified",
            "mechanism": None,
            "evidence": {"reason": f"M1 class {cls!r} unhandled"},
        })
        return disposition

    # -- M1 resolution helpers --------------------------------------------

    def _attest_ladder(self, disposition, candidates, mech, note, cls,
                       form=None):
        """Single-candidate policy over the ladder: exactly one
        distinct attested candidate resolves; more abstain (recorded);
        none falls to the pinned external lexicon (M3, owner-approved)
        or stays pending."""
        attested = []
        considered = []
        for cand in candidates:
            tier, evidence = self._attest(cand)
            considered.append({"candidate": cand,
                               "attestation": tier})
            if tier is not None and cand not in attested:
                attested.append(cand)
        disposition["chain"].append(mech)
        common = {"candidates_considered": considered, "note": note}
        if len(attested) == 1:
            cand = attested[0]
            tier, evidence = self._attest(cand)
            disposition.update({
                "status": "resolved",
                "mechanism": "+".join(disposition["chain"]),
                "rule": f"{mech}({cand})",
                "lemma_surface": cand,
                "lemma_id": morphemes.lemma_id("eng", cand),
                "attestation_tier": tier,
                "evidence": dict(common, candidate=cand,
                                 attestation_evidence=evidence),
            })
            return disposition
        if attested:
            disposition.update({
                "status": "abstained-ambiguous",
                "mechanism": mech,
                "evidence": dict(common,
                                 competing_candidates=sorted(attested)),
            })
            return disposition
        lex = self._try_lexicon(disposition, form or "",
                                common.get("note", ""))
        if lex is not None:
            return lex
        disposition.update({
            "status": "pending-external-lexicon",
            "mechanism": "M3",
            "evidence": dict(common,
                             reason="no corpus/table-attested base; "
                             "the pinned external lexicon carries no "
                             "unambiguous evidence"),
        })
        return disposition

    def _attest_and_resolve(self, disposition, base, mech, rule, note,
                            cls, form=None):
        tier, evidence = self._attest(base)
        if tier is None:
            lex = self._try_lexicon(disposition, form or "", note)
            if lex is not None:
                return lex
            disposition.update({
                "status": "pending-external-lexicon",
                "mechanism": "M3",
                "evidence": {"candidate": base,
                             "reason": "base not attested in the "
                             "corpus surface set or the table bases; "
                             "the pinned external lexicon carries no "
                             "unambiguous evidence",
                             "note": note},
            })
            return disposition
        disposition.update({
            "status": "resolved",
            "mechanism": "+".join(disposition["chain"]),
            "rule": rule,
            "lemma_surface": base,
            "lemma_id": morphemes.lemma_id("eng", base),
            "attestation_tier": tier,
            "evidence": {"candidate": base,
                         "attestation_evidence": evidence,
                         "note": note},
        })
        return disposition

    # -- M3 external lexicon (owner-approved 2026-12-27) --------------------

    def _try_lexicon(self, disposition, working, note):
        """Consult the pinned external lexicon for ``working``.

        Returns a disposition when the lexicon carries evidence
        (unique headword → resolved; competing headwords → abstain),
        or None when it has no evidence — the caller then keeps its
        pending disposition. The lexicon never overrides corpus
        attestation (it is only consulted where the corpus gate and
        the Decision-2 tables are silent) and never fires on
        judgment-routed or protected tokens (call sites are
        class-gated)."""
        if self._lexicon is None:
            return None
        status, headword, evidence = self._lexicon.attest(working)
        if status == "none":
            return None
        disposition["chain"].append("M3")
        if status == "ambiguous":
            disposition.update({
                "status": "abstained-ambiguous",
                "mechanism": "M3",
                "evidence": {"reason": "external lexicon attests "
                             "competing headword analyses; abstain",
                             "competing_candidates":
                                 evidence["competing_headwords"],
                             "lexicon_evidence": evidence,
                             "note": note},
            })
            return disposition
        disposition.update({
            "status": "resolved",
            "mechanism": "+".join(disposition["chain"]),
            "rule": f"external-lexicon({headword})",
            "lemma_surface": headword,
            "lemma_id": morphemes.lemma_id("eng", headword),
            "attestation_tier": self._lexicon.attestation_tier,
            "evidence": {"lexicon_evidence": evidence,
                         "note": note},
        })
        return disposition

    # -- M2 identity --------------------------------------------------------

    def _resolve_identity_mechanical(self, working, disposition, note):
        """M2-mechanical: derivational identity with the uniqueness
        guard. The final ``s`` is part of a derivational suffix
        (-ness/-ous/-ss); the s-stripped stem must NOT be attested
        (no competing inflectional reading exists); the token must be
        attested as itself. This restores the contract's default
        treatment where the s-rule over-fired on a derivational ``s``
        — it is not a new lemma tier."""
        lower = working.lower()
        family = next((suf for suf in IDENTITY_FAMILIES
                       if lower.endswith(suf)), None)
        if family is None or len(lower) <= len(family) + 1:
            disposition.update({
                "status": "unclassified",
                "mechanism": "M2",
                "evidence": {"reason": "identity family mismatch"},
            })
            return disposition
        stem = lower[:-1]
        stem_tier, _ = self._attest(stem)
        self_tier, self_evidence = self._attest(lower)
        common = {"family": family,
                  "s_stripped_stem": stem,
                  "stem_attested": stem_tier is not None,
                  "note": note}
        disposition["chain"].append("M2")
        if stem_tier is not None:
            # A competing inflectional reading exists — identity is
            # NOT the consistent interpretation; abstain (judgment).
            disposition.update({
                "status": "requires-scholarly-judgment",
                "mechanism": "M7",
                "evidence": dict(common,
                                 reason="s-stripped stem attested — "
                                 "an inflectional reading competes "
                                 "with identity; uniqueness fails"),
            })
            return disposition
        if self_tier is None:
            disposition.update({
                "status": "abstained-no-evidence",
                "mechanism": "M2",
                "evidence": dict(common,
                                 reason="token not attested as "
                                 "itself"),
            })
            return disposition
        disposition.update({
            "status": "resolved",
            "mechanism": "+".join(disposition["chain"]),
            "rule": f"identity-mechanical(-{family})",
            "lemma_surface": lower,
            "lemma_id": morphemes.lemma_id("eng", lower),
            "attestation_tier": self_tier,
            "evidence": dict(common,
                             self_attestation=self_evidence),
        })
        return disposition

    def _resolve_identity_adjudicated(self, working, disposition, note):
        """M2-adjudicated: the census-documented base-form identity
        families; the per-token rationale in the adjudication asset is
        the evidence, with self-attestation as the gate."""
        lower = working.lower()
        tier, evidence = self._attest(lower)
        disposition["chain"].append("M2")
        if tier is None:
            disposition.update({
                "status": "abstained-no-evidence",
                "mechanism": "M2",
                "evidence": {"reason": "token not attested as itself",
                             "note": note},
            })
            return disposition
        disposition.update({
            "status": "resolved",
            "mechanism": "+".join(disposition["chain"]),
            "rule": "identity-adjudicated",
            "lemma_surface": lower,
            "lemma_id": morphemes.lemma_id("eng", lower),
            "attestation_tier": tier,
            "evidence": {"adjudication_note": note,
                         "self_attestation": evidence},
        })
        return disposition

    # -- corpus run -----------------------------------------------------------

    def resolve_decisions(self, decisions):
        """Resolve the extension-unresolved population. Deterministic:
        input order preserved; the summary reconciles exactly (every
        input occurrence carries exactly one disposition)."""
        dispositions = []
        for d in decisions:
            token = d["token"]
            disp = self.resolve_token(
                token, extension_status=d.get("status"))
            record = {
                "book_id": d.get("book_id"),
                "verse_id": d.get("verse_id"),
                "word_position": d.get("word_position"),
                "token_ordinal": d.get("token_ordinal"),
                "token": token,
                "status": disp["status"],
                "mechanism": disp["mechanism"],
                "chain": disp["chain"],
                "adjudication_class": disp["adjudication_class"],
                "normalized": disp["normalized"],
            }
            for k in ("rule", "lemma_surface", "lemma_id",
                      "attestation_tier", "evidence"):
                if k in disp:
                    record[k] = disp[k]
            dispositions.append(record)
        summary = self._summarize(decisions, dispositions)
        return {"dispositions": dispositions, "summary": summary}

    def _summarize(self, decisions, dispositions):
        by_status = {}
        by_mechanism = {}
        by_class = {}
        resolved_occ = 0
        resolved_tokens = set()
        multi_stage = 0
        for inp, out in zip(decisions, dispositions):
            st = out["status"]
            by_status[st] = by_status.get(st, 0) + 1
            mech = out.get("mechanism") or "--"
            by_mechanism[mech] = by_mechanism.get(mech, 0) + 1
            cls = out.get("adjudication_class") or "--"
            by_class.setdefault(cls, {}).setdefault(st, 0)
            by_class[cls][st] += 1
            if len(out.get("chain") or []) > 1:
                multi_stage += 1
            if st == "resolved":
                resolved_occ += 1
                resolved_tokens.add(inp["token"])
        return {
            "population_occurrences": len(decisions),
            "population_distinct_tokens": len(
                {d["token"] for d in decisions}),
            "by_status": dict(sorted(by_status.items())),
            "by_mechanism": dict(sorted(by_mechanism.items())),
            "by_class": {c: dict(sorted(v.items()))
                         for c, v in sorted(by_class.items())},
            "resolved_occurrences": resolved_occ,
            "resolved_distinct_tokens": len(resolved_tokens),
            "multi_stage_occurrences": multi_stage,
            "reconciles": (sum(by_status.values()) == len(decisions)
                           == sum(sum(v.values())
                                  for v in by_class.values())),
        }

# ---------------------------------------------------------------------------
# Emission-side resolution stack (owner-authorized 2026-12-28: bounded
# canonical English lemma emission integration)
# ---------------------------------------------------------------------------

# The extension statuses that form the adjudicated unresolved
# population (census identity: 15,847 occ / 1,998 tokens at
# production scale). The extension's own ``resolved`` decisions are
# the stack's second tier. ``ambiguous`` and ``abstained-no-rule``
# are extension-level abstentions that never receive a mechanism
# disposition: one mechanism must not override a stronger or
# protected abstention from another tier.
RESOLUTION_POPULATION_STATUSES = frozenset({
    "no-evidence", "abstained-apostrophe", "abstained-invalid-unit",
    "excluded-false-friend",
})


def build_resolution_stack(kjv_books, contract, corpus_surfaces,
                           adjudications, lexicon=None):
    """The approved additive resolution stack for canonical emission.

    Explicit, deterministic precedence for one token:

    1. **Frozen Decision-2 contract** (strongest). The caller applies
       ``contract.derive`` per token; the stack never resolves or
       reclassifies a frozen token (frozen decisions arrive as
       ``not-eligible`` and are ignored here).
    2. **Additive deterministic extension** (``resolution.py``): a
       unique attested candidate under the frozen rule mirror.
    3. **Adjudicated mechanism dispositions** (``UnresolvedResolver``,
       class-gated M1–M7) over the extension's abstained/excluded
       population (``RESOLUTION_POPULATION_STATUSES``).

    Protected false-friend exclusions, pending policies, scholarly
    judgment cases, and every abstention produce no entry: emission
    preserves the honest null. A lemma is never manufactured.

    Pure and deterministic: same inputs → identical outputs; no
    clock, no randomness, no I/O. The M2-C note-required safeguard
    runs over the adjudications before any mechanism consumes them.

    Returns a dict:

    - ``by_token``: raw token → {lemma_surface, lemma_id, tier,
      mechanism, chain, adjudication_class} for every token the
      additive stack resolves (tier ``"extension"`` or
      ``"mechanism"``); sorted for stable serialization;
    - ``summary``: corpus/population identity, extension summary,
      mechanism summary, and per-tier/per-mechanism counts;
    - ``decisions``: the extension decisions of the unresolved
      population (per-occurrence context + frozen evidence);
    - ``dispositions``: the mechanism dispositions of the same
      population (per-occurrence audit trail). The
      extension-resolved occurrences are auditable by deterministic
      re-run (their per-occurrence candidates are reproducible from
      the pinned inputs, not restated here).

    Fail-closed: a token the stack resolves to two different lemma
    surfaces (impossible for a pure function) is an error, never a
    last-write-wins.
    """
    validate_adjudication_notes(adjudications)
    extension = resolution.ResolutionExtension(contract, corpus_surfaces)
    report = extension.resolve_corpus(kjv_books)
    resolver = UnresolvedResolver(contract, corpus_surfaces,
                                  adjudications, extension=extension,
                                  lexicon=lexicon)
    population = [d for d in report["decisions"]
                  if d["status"] in RESOLUTION_POPULATION_STATUSES]
    run = resolver.resolve_decisions(population)

    by_token = {}

    def _put(token, entry):
        prev = by_token.get(token)
        if prev is not None and prev != entry:
            raise ValueError(
                f"resolution stack conflict for {token!r}: "
                f"{prev!r} vs {entry!r} — a pure stack must not "
                "produce competing resolutions")
        by_token[token] = entry

    for d in report["decisions"]:
        if d["status"] != "resolved":
            continue
        _put(d["token"], {
            "lemma_surface": d["lemma_surface"],
            "lemma_id": d["lemma_id"],
            "tier": "extension",
            "mechanism": d.get("rule"),
            "chain": ["extension"],
            "adjudication_class": None,
        })
    for disp in run["dispositions"]:
        if disp["status"] != "resolved":
            continue
        _put(disp["token"], {
            "lemma_surface": disp["lemma_surface"],
            "lemma_id": disp["lemma_id"],
            "tier": "mechanism",
            "mechanism": disp.get("mechanism"),
            "chain": list(disp.get("chain") or []),
            "adjudication_class": disp.get("adjudication_class"),
        })

    tier_counts = {"extension": 0, "mechanism": 0}
    mech_counts = {}
    for entry in by_token.values():
        tier_counts[entry["tier"]] += 1
        key = f"{entry['tier']}:{entry['mechanism']}"
        mech_counts[key] = mech_counts.get(key, 0) + 1
    pop_statuses = {}
    for d in population:
        pop_statuses[d["status"]] = pop_statuses.get(d["status"], 0) + 1

    summary = {
        "corpus_occurrences": len(report["decisions"]),
        "extension_summary": report["summary"],
        "population_statuses": dict(sorted(pop_statuses.items())),
        "population_occurrences": len(population),
        "population_distinct_tokens": len(
            {d["token"] for d in population}),
        "mechanism_summary": run["summary"],
        "stack_resolved_tokens": len(by_token),
        "stack_resolved_by_tier": dict(sorted(tier_counts.items())),
        "by_token_mechanism": dict(sorted(mech_counts.items())),
    }
    return {
        "by_token": dict(sorted(by_token.items())),
        "summary": summary,
        "decisions": population,
        "dispositions": run["dispositions"],
    }
