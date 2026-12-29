"""Act C unresolved-lemma mechanism regressions (2026-12-27).

Pins the additive post-extension mechanism stage
(``unresolved.py``):

- M5 markup normalization is strict and source-aware: only a single
  well-formed ``<divineName>`` wrapper around one lexical word is
  normalized; every malformed shape is explicitly rejected; no text
  is ever concatenated across a markup boundary; provenance (the
  original surface) is preserved;
- M6 possessive handling delegates to the existing frozen contract +
  extension (no new attestation tier): the base's own resolution is
  the evidence; an unresolved base keeps the occurrence unresolved;
  a false-friend base stays protected; malformed possessive shapes
  are rejected; the original surface (U+2019 and U+0027) is
  preserved;
- M1 mechanisms are class-gated to the census-adjudicated verb sets
  (a proper name can never reach them): the -eth ladder (i-drop+y,
  bare, silent-e recovery, doubled-consonant strip), the -iest→-y
  rule with the superlative exclusion, the -ves and -ying adjudicated
  maps, and the ordinal→cardinal map with the M1a ordinal exclusion;
  every candidate passes the Decision-2 attestation gate; unattested
  bases stay pending (external lexicon), adjudicated judgment tokens
  route to M7;
- M2 identity: the mechanical derivational families (-ness/-ous/-ss)
  resolve only with the uniqueness guard (an attested s-stripped stem
  means a competing inflectional reading exists → judgment, never
  identity); the adjudicated base-form families carry their census
  rationale; the lemma is the Decision-2 lowercased base form and the
  record preserves the original spelling and case;
- M3 external lexicon (owner-approved 2026-12-27): the pinned,
  hash-verified derived Wiktionary/Kaikki asset is the only lexical
  authority for unsurfaced bases — unique headword evidence resolves,
  competing headwords abstain (ambiguous), missing evidence stays
  pending; no network, no unpinned lookup, no hunspell/plausibility;
- M4 proper-name identity (owner-approved 2026-12-27, Option A):
  the exact adjudicated plain PROPER_NAME inventory resolves to
  identity lemmas under the corpus-surface gate; en-dash names stay
  deferred to the normalization policy, never resolved or normalized;
- documented dispositions: M3 pending, en-dash deferral,
  normalization pending, M7 judgment, protected false-friend
  exclusions;
- determinism and idempotence (pure: same inputs → identical
  outputs); the contract is never mutated; frozen resolutions are
  never reclassified; frozen-asset invariance (schema, validator,
  transliterator, Decision-2 table/rules byte-identical after a run).

The adjudication asset is pinned for integrity (1,998 tokens /
15,847 occurrences, every class governed). Corpus-level quantification
lives in the validation record and the unresolved-lemma census
artifact, not here (hermetic tests; no dependency on temporary build
roots).
"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import derive_external_lexicon
from scripts.obd import (external_lexicon, morphemes, q10, resolution,
                         unresolved)
from scripts.obd.external_lexicon import ExternalLexicon, LexiconAssetError
from scripts.obd.morphemes import EnglishLemmaContract, lemma_id

REPO = Path(__file__).resolve().parents[2]
TABLE = REPO / "scripts/obd/assets/proposed-table.json"
RULES = REPO / "scripts/obd/assets/proposed-rules.json"
ADJUDICATIONS = (REPO / "scripts/obd/assets"
                 / "unresolved-adjudications.json")

# Pinned frozen hashes — restated exactly as in
# test_resolution_extension.py (single source of truth): the mechanism
# stage must leave every frozen path byte-identical. 2026-12-29: the
# rules pin reflects the owner-approved `always` guard amendment
# (asset version 39fed9e9... -> a23b21d8...); all other pins
# unchanged.
FROZEN_HASHES = {
    "spec/schema.md":
        "138d1b973864864622a3112b1e12fea7a9c64f8055e977d60f3f2c5f6b391d43",
    "tools/validate.py":
        "85a3cc06c2c316310da780dba819b0ee15a7f229033bc7e2be7d3315212abb9e",
    "scripts/obd/translit.py":
        "4b60148f12f081fb9b96b15022ceb4f65dc9a98cff6a2b19f86c94879821fbbf",
    "scripts/obd/assets/proposed-table.json":
        "50e86e2476e2f4a06bb9853aa585a6d6280874b202a6c0a943a08640ae168974",
    "scripts/obd/assets/proposed-rules.json":
        "a23b21d85edfc065c98568d185eb419f5f8710d0ab6859da89c38cc24441bd31",
}

# Synthetic attestation surfaces for the mechanism tests.
SURFACES = {
    # M1a ladder bases
    "cry", "carry", "challenge", "plot", "glory", "study",
    # M1b
    "tarry", "satisfy",
    # M1c / M1d
    "loaf", "thief", "sheaf", "wolf", "self", "midwife",
    "lie", "die",
    # M1x ordinals
    "twenty", "thirty", "forty", "fifty", "eighty",
    # M6 delegation bases and rule remainders
    "son", "king",
    # M6 full-stack delegation: bases that are themselves
    # census-adjudicated population tokens
    "goodness",
    # M2 self-attestations (population tokens are corpus surfaces)
    "nakedness", "glorious", "loss", "unleavened", "tidings",
    "manifest",
    # stems that must NOT be attested for the uniqueness guard are
    # simply absent (nakednes, gloriou, ...). "Bus" (capitalized only)
    # backs the case-fold uniqueness-guard test below.
    "Bus",
}


def load_contract():
    return EnglishLemmaContract.load(TABLE, RULES)


def resolver_for(contract=None, surfaces=SURFACES, adjudications=None,
                 lexicon=None):
    contract = contract or load_contract()
    adj = adjudications if adjudications is not None else \
        unresolved.load_adjudications(ADJUDICATIONS)
    return unresolved.UnresolvedResolver(contract, surfaces, adj,
                                         lexicon=lexicon)


def synthetic_lexicon(entries, sha="a" * 64):
    """An in-memory ExternalLexicon for hermetic tests (no files)."""
    asset = {"asset": "test-lexicon", "frozen": False,
             "entries": entries}
    return ExternalLexicon(asset, sha)


class MechanismTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = load_contract()

    def resolver(self, **kw):
        return resolver_for(self.contract, **kw)


# ------------------------------------------------------------------ M5

class TestM5MarkupNormalization(MechanismTestBase):

    ADJ = {"<divineName>Lord</divineName>":
           {"class": "MARKUP_ARTIFACT", "occurrences": 1, "note": ""},
           "<divineName>LORD</divineName>":
               {"class": "MARKUP_ARTIFACT", "occurrences": 1,
                "note": ""},
           "<divineName>Lord’s</divineName>":
               {"class": "MARKUP_ARTIFACT", "occurrences": 1,
                "note": ""},
           "<divineName>Jehovah</divineName>":
               {"class": "MARKUP_ARTIFACT", "occurrences": 1,
                "note": ""},
           "<divineName>Jah</divineName>":
               {"class": "MARKUP_ARTIFACT", "occurrences": 1,
                "note": ""},
           }

    def test_well_formed_wrapper_normalizes_and_resolves(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("<divineName>Lord</divineName>")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "lord")
        self.assertEqual(d["lemma_id"], "lemma.eng.lord")
        self.assertEqual(d["chain"], ["M5"])
        self.assertEqual(d["normalized"], "Lord")
        self.assertEqual(d["token"], "<divineName>Lord</divineName>")

    def test_all_caps_inner_lowercased_lemma(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("<divineName>LORD</divineName>")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "lord")

    def test_jehovah_and_jah(self):
        r = self.resolver(adjudications=self.ADJ)
        for tok, lemma in (("<divineName>Jehovah</divineName>",
                            "jehovah"),
                           ("<divineName>Jah</divineName>", "jah")):
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], lemma)

    def test_markup_plus_possessive_chains_M5_then_M6(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("<divineName>Lord’s</divineName>")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["chain"], ["M5", "M6"])
        self.assertEqual(d["lemma_surface"], "lord")
        self.assertEqual(d["evidence"]["possessive_kind"], "internal")
        self.assertEqual(d["evidence"]["base"], "Lord")

    def test_malformed_shapes_rejected_explicitly(self):
        cases = {
            "<divineName></divineName>": "empty-inner",
            "<divineName>a<divineName>b</divineName></divineName>":
                "nested-markup",
            "<divineName>Lord</divineName": "unsupported-markup",
            "<divineName>two words</divineName>":
                "inner-not-single-word",
            "x<divineName>Lord</divineName>": "unsupported-markup",
            "<unk>Lord</unk>": "unsupported-markup",
            "<divineName>Lord</divineName>tail": "unsupported-markup",
            "<divineName>Lo<rd</divineName>": "inner-not-unit-valid",
        }
        for tok, reason in cases.items():
            inner, why = unresolved.normalize_markup_token(tok)
            self.assertIsNone(inner, tok)
            self.assertEqual(why, reason, tok)

    def test_rejected_markup_keeps_occurrence_unresolved(self):
        adj = {"<divineName>bad</divineName":
               {"class": "MARKUP_ARTIFACT", "occurrences": 1,
                "note": ""}}
        r = self.resolver(adjudications=adj)
        d = r.resolve_token("<divineName>bad</divineName")
        self.assertEqual(d["status"], "rejected-markup")
        self.assertEqual(d["evidence"]["reason"], "unsupported-markup")

    def test_normalization_never_concatenates_across_boundaries(self):
        # A wrapper embedded in surrounding text is rejected, never
        # unwrapped-and-joined.
        inner, why = unresolved.normalize_markup_token(
            "the<divineName>Lord</divineName>wood")
        self.assertIsNone(inner)
        self.assertEqual(why, "unsupported-markup")

    def test_non_markup_tokens_untouched(self):
        inner, why = unresolved.normalize_markup_token("Lord")
        self.assertIsNone(inner)
        self.assertEqual(why, "not-markup")


# ------------------------------------------------------------------ M6

class TestM6PossessiveDelegation(MechanismTestBase):

    ADJ = {
        "king’s": {"class": "POSSESSIVE_INTERNAL", "occurrences": 1,
                   "note": ""},
        "king's": {"class": "POSSESSIVE_INTERNAL", "occurrences": 1,
                   "note": ""},
        "sons’": {"class": "POSSESSIVE_EDGE", "occurrences": 1,
                  "note": ""},
        "blors’": {"class": "POSSESSIVE_EDGE", "occurrences": 1,
                   "note": ""},
        "Felix’": {"class": "POSSESSIVE_EDGE", "occurrences": 1,
                   "note": ""},
        "shed’s": {"class": "POSSESSIVE_INTERNAL", "occurrences": 1,
                   "note": ""},
        "king’s'": {"class": "POSSESSIVE_INTERNAL", "occurrences": 1,
                    "note": ""},
    }

    def test_internal_possessive_delegates_to_frozen_default(self):
        r = self.resolver(adjudications=self.ADJ)
        for tok in ("king’s", "king's"):
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], "king")
            self.assertEqual(d["chain"], ["M6"])
            self.assertEqual(d["evidence"]["base"], "king")
            self.assertEqual(d["token"], tok)  # original preserved

    def test_edge_plural_possessive_sons_resolves_via_s_rule(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("sons’")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "son")
        self.assertEqual(d["evidence"]["possessive_kind"],
                         "edge-plural")
        self.assertEqual(d["evidence"]["base"], "sons")

    def test_edge_with_unresolved_base_stays_unresolved(self):
        # A base that neither the frozen contract nor the extension
        # can resolve keeps the possessive unresolved (the census
        # Moses’ does resolve — "moses" is an s-rule guard and
        # frozen-defaults — so the abstention path is pinned with a
        # synthetic base).
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("blors’")
        self.assertEqual(d["status"], "abstained-base-unresolved")
        self.assertEqual(d["evidence"]["base"], "blors")
        self.assertEqual(d["evidence"]["base_status"], "no-evidence")

    def test_guards_base_possessive_delegates_to_frozen_default(self):
        # Moses’ -> base Moses -> s-rule guard -> frozen default.
        r = self.resolver(adjudications={"Moses’": {
            "class": "POSSESSIVE_EDGE", "occurrences": 1,
            "note": ""}})
        d = r.resolve_token("Moses’")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "moses")
        self.assertIn("frozen:default", d["mechanism"])

    def test_edge_singular_possessive(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("Felix’")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "felix")
        self.assertEqual(d["evidence"]["possessive_kind"],
                         "edge-singular")

    def test_false_friend_base_stays_protected(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("shed’s")
        self.assertEqual(d["status"], "abstained-base-excluded")
        self.assertIn("protected", d["evidence"]["reason"])

    def test_malformed_possessive_rejected(self):
        r = self.resolver(adjudications=self.ADJ)
        d = r.resolve_token("king’s'")
        self.assertEqual(d["status"], "rejected-possessive")
        kind, base, reason = unresolved.analyze_possessive("king’s'")
        self.assertEqual(kind, "none")
        self.assertEqual(
            reason, "apostrophe-not-possessive-morphology")

    def test_endash_possessive_delegates_through_m6(self):
        # I–chabod’s: E3 (2026-12-28) — the en-dash base parses as
        # possessive morphology (the M6 regexes admit U+2013), the
        # base resolves through the E3 preserved-form path, and the
        # possessive inherits the base's fate exactly like any other
        # name's possessive (M4 decision: M6 delegation). Never a
        # possessive rejection.
        adj = {"I–chabod": {"class": "PROPER_NAME_ENDASH",
                            "occurrences": 1,
                            "note": "en-dash compound name"},
               "I–chabod’s": {"class": "PROPER_NAME_ENDASH",
                              "occurrences": 1,
                              "note": "en-dash compound name"}}
        r = self.resolver(surfaces=SURFACES | {"I–chabod"},
                          adjudications=adj)
        d = r.resolve_token("I–chabod’s")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["mechanism"], "M6+M4e")
        self.assertEqual(d["lemma_surface"], "i–chabod")
        self.assertEqual(d["evidence"]["base"], "I–chabod")
        self.assertEqual(d["token"], "I–chabod’s")

    def test_base_in_population_resolves_through_pipeline(self):
        # Full-stack delegation: goodness’ -> base goodness, itself a
        # census-adjudicated token resolved by M2 identity in the same
        # run — the possessive inherits the resolution.
        adj = {
            "goodness’": {"class": "POSSESSIVE_EDGE",
                          "occurrences": 1, "note": ""},
            "goodness": {"class": "BASE_FORM_NESS", "occurrences": 50,
                         "note": "derivational -ness; identity"},
        }
        r = self.resolver(adjudications=adj)
        d = r.resolve_token("goodness’")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "goodness")
        self.assertEqual(d["chain"], ["M6"])
        self.assertEqual(d["mechanism"], "M6+M2")
        self.assertEqual(d["evidence"]["base"], "goodness")
        self.assertEqual(d["evidence"]["base_status"], "resolved")
        self.assertEqual(d["evidence"]["base_mechanism"], "M2")

    def test_base_in_population_pending_inherited(self):
        # changers’ -> base changers (INFLECT_PLURAL) is
        # pending-external-lexicon; the possessive inherits the same
        # fate — one owner decision unblocks both.
        adj = {
            "changers’": {"class": "POSSESSIVE_EDGE",
                          "occurrences": 1, "note": ""},
            "changers": {"class": "INFLECT_PLURAL", "occurrences": 1,
                         "note": ""},
        }
        r = self.resolver(adjudications=adj)
        d = r.resolve_token("changers’")
        self.assertEqual(d["status"], "pending-external-lexicon")
        self.assertEqual(d["evidence"]["base"], "changers")
        self.assertEqual(d["evidence"]["base_status"],
                         "pending-external-lexicon")

    def test_base_judgment_inherited(self):
        adj = {
            "matters’": {"class": "POSSESSIVE_EDGE",
                         "occurrences": 1, "note": ""},
            "matters": {"class": "AMBIGUOUS_JUDGMENT",
                        "occurrences": 1, "note": "ambiguous"},
        }
        r = self.resolver(adjudications=adj)
        d = r.resolve_token("matters’")
        self.assertEqual(d["status"], "requires-scholarly-judgment")
        self.assertEqual(d["evidence"]["base_status"],
                         "requires-scholarly-judgment")

    def test_analyze_possessive_shapes(self):
        self.assertEqual(
            unresolved.analyze_possessive("angel’s"),
            ("internal", "angel", "ok"))
        self.assertEqual(
            unresolved.analyze_possessive("kings’"),
            ("edge-plural", "kings", "ok"))
        self.assertEqual(
            unresolved.analyze_possessive("cockatrice’"),
            ("edge-singular", "cockatrice", "ok"))
        self.assertEqual(unresolved.analyze_possessive("kings")[0],
                         "none")


# ------------------------------------------------------------------ M1

class TestM1ArchaicInflections(MechanismTestBase):

    def adj(self, token, cls):
        return {token: {"class": cls, "occurrences": 1, "note": ""}}

    def test_m1a_i_drop_y(self):
        r = self.resolver(adjudications=self.adj("crieth",
                                                 "ARCH_3SG_IETH"))
        d = r.resolve_token("crieth")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "cry")
        self.assertEqual(d["mechanism"], "M1a")

    def test_m1a_silent_e_recovery(self):
        r = self.resolver(adjudications=self.adj("challengeth",
                                                 "INFLECT_ETH"))
        d = r.resolve_token("challengeth")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "challenge")

    def test_m1a_doubled_consonant_strip(self):
        r = self.resolver(adjudications=self.adj("plotteth",
                                                 "INFLECT_ETH"))
        d = r.resolve_token("plotteth")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "plot")

    def test_m1a_unattested_base_pending_lexicon(self):
        r = self.resolver(adjudications=self.adj("fluttereth",
                                                 "INFLECT_ETH"))
        d = r.resolve_token("fluttereth")
        self.assertEqual(d["status"], "pending-external-lexicon")
        cands = [c["candidate"] for c in
                 d["evidence"]["candidates_considered"]]
        self.assertIn("flutter", cands)

    def test_m1a_ambiguous_ladder_abstains(self):
        # Two distinct attested candidates: never forced. The bare
        # stem must stay unattested (else the frozen contract would
        # resolve the token before the mechanism stage); the synthetic
        # surfaces attest the i-drop+y rung ("cry") and the silent-e
        # rung ("crie") while "cri" itself is absent.
        r = self.resolver(surfaces={"cry", "crie"},
                          adjudications=self.adj("crieth",
                                                 "INFLECT_ETH"))
        d = r.resolve_token("crieth")
        self.assertEqual(d["status"], "abstained-ambiguous")
        self.assertEqual(sorted(d["evidence"]
                                ["competing_candidates"]),
                         ["crie", "cry"])

    def test_m1a_ordinal_exclusion_is_defence_in_depth(self):
        # An ordinal-shaped token routed into the verb classes must
        # never reach the i-drop+y rung.
        r = self.resolver(adjudications=self.adj("twentieth",
                                                 "INFLECT_ETH"))
        d = r.resolve_token("twentieth")
        self.assertEqual(d["status"], "requires-scholarly-judgment")

    def test_m1b_iest(self):
        r = self.resolver(adjudications=self.adj("criest",
                                                 "ARCH_2SG_IEST"))
        d = r.resolve_token("criest")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "cry")

    def test_m1b_superlative_exclusion(self):
        # holiest is adjudicated BASE_FORM_EST (identity), and the
        # rule-level guard refuses the -iest reading even if routed.
        r = self.resolver(adjudications=self.adj("holiest",
                                                 "ARCH_2SG_IEST"))
        d = r.resolve_token("holiest")
        self.assertEqual(d["status"], "requires-scholarly-judgment")
        self.assertIsNone(unresolved.iest_base("holiest"))

    def test_m1b_unattested_base_pending(self):
        r = self.resolver(adjudications=self.adj("repliest",
                                                 "ARCH_2SG_IEST"))
        d = r.resolve_token("repliest")
        self.assertEqual(d["status"], "pending-external-lexicon")
        self.assertEqual(d["evidence"]["candidate"], "reply")

    def test_m1c_ves_map(self):
        for tok, base in (("loaves", "loaf"), ("thieves", "thief"),
                          ("sheaves", "sheaf"), ("wolves", "wolf"),
                          ("selves", "self"), ("midwives", "midwife")):
            r = self.resolver(adjudications=self.adj(tok,
                                                     "IRREGULAR_VES"))
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], base, tok)

    def test_m1c_unattested_base_pending(self):
        r = self.resolver(adjudications=self.adj("slaves",
                                                 "IRREGULAR_VES"))
        d = r.resolve_token("slaves")
        self.assertEqual(d["status"], "pending-external-lexicon")
        self.assertEqual(d["evidence"]["candidate"], "slave")

    def test_m1d_ying_map(self):
        for tok, base in (("lying", "lie"), ("dying", "die"),
                          ("Lying", "lie")):
            r = self.resolver(adjudications=self.adj(tok,
                                                     "INFLECT_YING"))
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], base, tok)
            self.assertEqual(d["token"], tok)  # case preserved

    def test_m1d_unattested_base_pending(self):
        r = self.resolver(adjudications=self.adj("miscarrying",
                                                 "INFLECT_YING"))
        d = r.resolve_token("miscarrying")
        self.assertEqual(d["status"], "pending-external-lexicon")

    def test_m1x_ordinal_map(self):
        for tok, base in (("twentieth", "twenty"),
                          ("thirtieth", "thirty"),
                          ("fortieth", "forty"),
                          ("fiftieth", "fifty"),
                          ("eightieth", "eighty")):
            r = self.resolver(adjudications=self.adj(tok, "ORDINAL"))
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], base, tok)
            self.assertEqual(d["mechanism"], "M1x")

    def test_dureth_resolves_via_m8(self):
        # M8 (owner assignment 2026-12-28): the preserved-source
        # evidence for 'dure' (archaic 'to last, continue, endure')
        # supersedes the M1_JUDGMENT carve-out.
        r = self.resolver(adjudications=self.adj("dureth",
                                                 "INFLECT_ETH"))
        d = r.resolve_token("dureth")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["mechanism"], "M8")
        self.assertEqual(d["lemma_surface"], "dure")
        self.assertEqual(d["rule"], "m8-adjudicated(inflectional-3sg-eth)")
        self.assertIn("dure", d["evidence"]["analysis"])

    def test_proper_name_never_reaches_m1(self):
        # Class gating: a proper name adjudicated PROPER_NAME cannot
        # be resolved by a lexical mechanism even if ladder-shaped —
        # it takes the M4 identity path (or abstains at its gate).
        r = self.resolver(adjudications=self.adj("Japheth",
                                                 "PROPER_NAME"))
        d = r.resolve_token("Japheth")
        self.assertNotIn("M1a", d["mechanism"] or "")
        self.assertEqual(d["mechanism"], "M4")


# ------------------------------------------------------------------ M2

class TestM2Identity(MechanismTestBase):

    def test_mechanical_ness_identity(self):
        r = self.resolver(adjudications={"nakedness": {
            "class": "BASE_FORM_NESS", "occurrences": 1, "note": ""}})
        d = r.resolve_token("nakedness")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "nakedness")
        self.assertEqual(d["lemma_id"], "lemma.eng.nakedness")
        self.assertEqual(d["mechanism"], "M2")
        self.assertFalse(d["evidence"]["stem_attested"])

    def test_mechanical_ous_identity(self):
        r = self.resolver(adjudications={"glorious": {
            "class": "BASE_FORM_OUS", "occurrences": 1, "note": ""}})
        d = r.resolve_token("glorious")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "glorious")

    def test_mechanical_ss_identity(self):
        r = self.resolver(adjudications={"loss": {
            "class": "BASE_FORM_SS", "occurrences": 1, "note": ""}})
        d = r.resolve_token("loss")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "loss")

    def test_uniqueness_guard_judgment_not_identity(self):
        # "buss": the s-stripped stem "bus" IS attested (case-fold —
        # the exact form would have been frozen-resolved earlier, so
        # the guard's live scenario is the case-fold tier) — a
        # competing inflectional reading exists; identity must not
        # fire.
        r = self.resolver(adjudications={"buss": {
            "class": "BASE_FORM_SS", "occurrences": 1, "note": ""}})
        d = r.resolve_token("buss")
        self.assertEqual(d["status"], "requires-scholarly-judgment")
        self.assertTrue(d["evidence"]["stem_attested"])

    def test_case_and_spelling_preserved_in_record(self):
        r = self.resolver(
            surfaces=set(SURFACES) | {"HOLINESS"},
            adjudications={"HOLINESS": {
                "class": "BASE_FORM_NESS", "occurrences": 1,
                "note": "reverential capitalization"}})
        d = r.resolve_token("HOLINESS")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["token"], "HOLINESS")
        self.assertEqual(d["lemma_surface"], "holiness")

    def test_adjudicated_identity_ed(self):
        r = self.resolver(adjudications={"unleavened": {
            "class": "BASE_FORM_ED", "occurrences": 1,
            "note": "participial adjective base"}})
        d = r.resolve_token("unleavened")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "unleavened")
        self.assertEqual(d["rule"], "identity-adjudicated")
        self.assertEqual(d["evidence"]["adjudication_note"],
                         "participial adjective base")

    def test_adjudicated_identity_plurale_tantum(self):
        r = self.resolver(adjudications={"tidings": {
            "class": "PLURALE_TANTUM", "occurrences": 1,
            "note": "pluralia tantum"}})
        d = r.resolve_token("tidings")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "tidings")

    def test_identity_requires_self_attestation(self):
        r = self.resolver(surfaces=set(),
                          adjudications={"nakedness": {
                              "class": "BASE_FORM_NESS",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("nakedness")
        self.assertEqual(d["status"], "abstained-no-evidence")


# ------------------------------------------------- dispositions / protection

class TestDocumentedDispositions(MechanismTestBase):

    def test_m3_pending_classes(self):
        for tok, cls in (("suburbs", "INFLECT_PLURAL"),
                         ("astonished", "INFLECT_ED"),
                         ("prating", "INFLECT_ING_UNATTESTED")):
            r = self.resolver(adjudications={tok: {
                "class": cls, "occurrences": 1, "note": ""}})
            d = r.resolve_token(tok)
            self.assertEqual(d["status"],
                             "pending-external-lexicon", tok)
            self.assertEqual(d["mechanism"], "M3")

    def test_m4_endash_deferral_superseded_by_e3(self):
        # The M4 deferral (2026-12-27) is closed by the E3 policy
        # (owner assignment 2026-12-28): en-dash names take the M4e
        # preserved-form identity path, never the pending status.
        r = self.resolver(surfaces=SURFACES | {"Beth–el"},
                          adjudications={"Beth–el": {
                              "class": "PROPER_NAME_ENDASH",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("Beth–el")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["mechanism"], "M4e")
        self.assertEqual(d["lemma_surface"], "Beth–el".lower())
        self.assertNotIn("invalid_unit", d["evidence"])

    def test_m4_plain_name_identity(self):
        # Owner-approved Option A: adjudicated plain proper names
        # resolve to identity lemmas under the corpus-surface gate.
        r = self.resolver(
            surfaces=set(SURFACES) | {"Damascus"},
            adjudications={"Damascus": {
                "class": "PROPER_NAME", "occurrences": 60,
                "note": ""}})
        d = r.resolve_token("Damascus")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "damascus")
        self.assertEqual(d["lemma_id"], "lemma.eng.damascus")
        self.assertEqual(d["mechanism"], "M4")
        self.assertEqual(d["rule"], "identity-proper-name")
        self.assertEqual(d["token"], "Damascus")  # original kept

    def test_m4_plain_name_fails_gate_abstains(self):
        # The corpus-surface gate is required: an adjudicated name
        # that is not attested abstains; it is never force-resolved.
        r = self.resolver(surfaces=set(),
                          adjudications={"Damascus": {
                              "class": "PROPER_NAME",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("Damascus")
        self.assertEqual(d["status"], "abstained-no-evidence")
        self.assertEqual(d["mechanism"], "M4")

    def test_normalization_pending_punct_artifacts(self):
        r = self.resolver(adjudications={"you-ward": {
            "class": "PUNCT_ARTIFACT", "occurrences": 1,
            "note": ""}})
        d = r.resolve_token("you-ward")
        self.assertEqual(d["status"], "pending-normalization-policy")

    def test_m7_judgment_classes(self):
        # Tokens outside the M8 adjudicated inventory keep the M7
        # honest null (the map is bounded, never a general rule).
        for tok, cls in (("wandereth", "AMBIGUOUS_JUDGMENT"),
                         ("gadded", "ARCHAIC_FORMS")):
            r = self.resolver(adjudications={tok: {
                "class": cls, "occurrences": 1, "note": "rationale"}})
            d = r.resolve_token(tok)
            self.assertEqual(d["status"],
                             "requires-scholarly-judgment", tok)
            self.assertEqual(d["mechanism"], "M7")

    def test_false_friend_exclusions_protected(self):
        for tok in ("shed", "Sheth", "Hareth", "Judas", "dishonest"):
            r = self.resolver(adjudications={tok: {
                "class": "EXCLUDED_FALSE_FRIEND", "occurrences": 1,
                "note": ""}})
            d = r.resolve_token(tok)
            self.assertEqual(d["status"],
                             "excluded-false-friend", tok)

    def test_unclassified_is_loud(self):
        r = self.resolver(adjudications={})
        d = r.resolve_token("nakedness")
        self.assertEqual(d["status"], "unclassified")


# ------------------------------------------------- M3 external lexicon

class TestExternalLexiconTier(MechanismTestBase):
    """M3 (owner-approved 2026-12-27): the pinned external lexicon
    is the only lexical authority for unsurfaced bases."""

    ENTRIES = [
        {"word": "stone", "pos": "noun",
         "forms": [{"form": "stoned", "tags": ["past", "tense"]},
                   {"form": "stones", "tags": ["plural"]}]},
        {"word": "band", "pos": "noun",
         "forms": [{"form": "bands", "tags": ["plural"]}]},
        {"word": "bande", "pos": "noun",
         "forms": [{"form": "bands", "tags": ["plural"]}]},
    ]

    def lex(self):
        return synthetic_lexicon(self.ENTRIES)

    def test_unique_headword_resolves(self):
        r = self.resolver(lexicon=self.lex(),
                          adjudications={"stoned": {
                              "class": "INFLECT_ED",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("stoned")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "stone")
        self.assertEqual(d["lemma_id"], "lemma.eng.stone")
        self.assertEqual(d["rule"], "external-lexicon(stone)")
        self.assertEqual(d["attestation_tier"],
                         "external-lexicon:" + "a" * 12)
        self.assertIn("M3", d["mechanism"])
        ev = d["evidence"]["lexicon_evidence"]
        self.assertEqual(ev["inflection_tags"], ["past", "tense"])
        self.assertIn("en.wiktionary.org", ev["locator"])
        self.assertEqual(ev["asset"], "a" * 64)

    def test_competing_headwords_abstain(self):
        # "bands" is attested under two distinct headwords (band /
        # bande) and the frozen contract cannot resolve it (its stem
        # is unattested): competing analyses must abstain, never
        # pick a winner. ("lies" would be frozen-resolved first —
        # "lie" is a corpus surface — and correctly never reaches
        # the lexicon.)
        r = self.resolver(lexicon=self.lex(),
                          adjudications={"bands": {
                              "class": "INFLECT_PLURAL",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("bands")
        self.assertEqual(d["status"], "abstained-ambiguous")
        self.assertEqual(d["evidence"]["competing_candidates"],
                         ["band", "bande"])

    def test_missing_evidence_stays_pending(self):
        r = self.resolver(lexicon=self.lex(),
                          adjudications={"blorping": {
                              "class": "INFLECT_ING_UNATTESTED",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("blorping")
        self.assertEqual(d["status"], "pending-external-lexicon")

    def test_no_lexicon_keeps_pre_approval_behavior(self):
        r = self.resolver(adjudications={"stoned": {
            "class": "INFLECT_ED", "occurrences": 1, "note": ""}})
        d = r.resolve_token("stoned")
        self.assertEqual(d["status"], "pending-external-lexicon")

    def test_corpus_attestation_takes_precedence(self):
        # The lexicon is only consulted where the corpus gate and
        # the Decision-2 tables are silent: a corpus-attested ladder
        # base resolves without the lexicon, even if the lexicon
        # carries a competing entry for the same token.
        lex = synthetic_lexicon([
            {"word": "zzz", "pos": "verb",
             "forms": [{"form": "crieth", "tags": ["third-person"]}]}])
        r = self.resolver(lexicon=lex,
                          adjudications={"crieth": {
                              "class": "ARCH_3SG_IETH",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("crieth")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "cry")  # corpus ladder
        self.assertNotIn("external-lexicon",
                         d.get("attestation_tier", ""))

    def test_lexicon_never_fires_on_protected_or_judgment(self):
        # Class gating: protected exclusions and judgment tokens
        # never consult the lexicon, whatever it attests.
        lex = self.lex()
        r = self.resolver(lexicon=lex, adjudications={
            "shed": {"class": "EXCLUDED_FALSE_FRIEND",
                     "occurrences": 1, "note": ""},
            "wandereth": {"class": "ARCHAIC_FORMS", "occurrences": 1,
                          "note": "archaic 3sg"}})
        d = r.resolve_token("shed")
        self.assertEqual(d["status"], "excluded-false-friend")
        d = r.resolve_token("wandereth")
        self.assertEqual(d["status"], "requires-scholarly-judgment")

    def test_lexicon_never_fires_on_proper_name(self):
        # PROPER_NAME is M4's inventory; the lexicon must not touch
        # it even when it attests the token as a form.
        lex = synthetic_lexicon([
            {"word": "damascus", "pos": "noun",
             "forms": [{"form": "Damascus", "tags": []}]}])
        r = self.resolver(surfaces=set(SURFACES) | {"Damascus"},
                          lexicon=lex,
                          adjudications={"Damascus": {
                              "class": "PROPER_NAME",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("Damascus")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["mechanism"], "M4")
        self.assertEqual(d["lemma_surface"], "damascus")

    def test_possessive_inherits_lexicon_resolved_base(self):
        # The nine proper-name / pending-base possessives inherit
        # through the established delegation — no independent rule.
        adj = {
            "stones’": {"class": "POSSESSIVE_EDGE",
                        "occurrences": 1, "note": ""},
            "stones": {"class": "INFLECT_PLURAL", "occurrences": 1,
                       "note": ""},
        }
        r = self.resolver(lexicon=self.lex(), adjudications=adj)
        d = r.resolve_token("stones’")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "stone")
        self.assertEqual(d["evidence"]["base_status"], "resolved")

    def test_possessive_inherits_ambiguous_base(self):
        # A base whose lexicon analysis is ambiguous keeps the
        # possessive abstained through the same delegation.
        adj = {
            "bands’": {"class": "POSSESSIVE_EDGE",
                       "occurrences": 1, "note": ""},
            "bands": {"class": "INFLECT_PLURAL", "occurrences": 1,
                      "note": ""},
        }
        r = self.resolver(lexicon=self.lex(), adjudications=adj)
        d = r.resolve_token("bands’")
        self.assertEqual(d["status"], "abstained-base-ambiguous")
        self.assertEqual(d["evidence"]["base_status"],
                         "abstained-ambiguous")


class TestExternalLexiconAssetIntegrity(unittest.TestCase):
    """Pinned-source loading, checksum failure, and provenance."""

    def _write_asset(self, tmpdir, entries=None, frozen=False):
        asset = {"asset": "test", "frozen": frozen,
                 "entries": entries if entries is not None else []}
        blob = json.dumps(asset, sort_keys=True)
        path = Path(tmpdir) / "lex.json"
        path.write_text(blob, encoding="utf-8")
        return path, hashlib.sha256(blob.encode()).hexdigest()

    def test_load_with_correct_pin(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path, digest = self._write_asset(tmp)
            lex = ExternalLexicon.load(path, expected_sha256=digest)
            self.assertEqual(lex.asset_sha256, digest)

    def test_checksum_mismatch_fails_closed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = self._write_asset(tmp)
            with self.assertRaises(LexiconAssetError):
                ExternalLexicon.load(path,
                                     expected_sha256="b" * 64)

    def test_missing_file_fails_closed(self):
        with self.assertRaises(LexiconAssetError):
            ExternalLexicon.load("/nonexistent/lexicon.json",
                                 expected_sha256="a" * 64)

    def test_frozen_flag_must_be_false(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path, digest = self._write_asset(tmp, frozen=True)
            with self.assertRaises(LexiconAssetError):
                ExternalLexicon.load(path, expected_sha256=digest)

    def test_multiword_forms_are_never_indexed(self):
        lex = synthetic_lexicon([
            {"word": "free", "pos": "adj",
             "forms": [{"form": "more free",
                        "tags": ["comparative"]}]}])
        status, _, _ = lex.attest("more free")
        self.assertEqual(status, "none")


class TestExternalLexiconDerivation(unittest.TestCase):
    """Deterministic scoped derivation (hermetic; the full-source
    run is recorded in the derivation log and the asset provenance)."""

    def test_candidate_tokens_are_class_gated_sorted(self):
        adj = {"Stones": {"class": "INFLECT_PLURAL",
                          "occurrences": 1, "note": ""},
               "stoned": {"class": "INFLECT_ED", "occurrences": 1,
                          "note": ""},
               "Damascus": {"class": "PROPER_NAME", "occurrences": 1,
                            "note": ""},
               "shed": {"class": "EXCLUDED_FALSE_FRIEND",
                        "occurrences": 1, "note": ""}}
        cands = derive_external_lexicon.candidate_tokens(adj)
        self.assertEqual(cands, ["stoned", "stones"])

    def test_parse_and_scope_is_deterministic_and_scoped(self):
        lines = [
            # kept: en entry, headword is a candidate
            json.dumps({"lang_code": "en", "word": "stone",
                        "pos": "noun",
                        "forms": [{"form": "stones",
                                   "tags": ["plural"]},
                                  {"form": "more stones",
                                   "tags": ["plural"]}]}),
            # kept: en entry, a form is a candidate
            json.dumps({"lang_code": "en", "word": "lye",
                        "pos": "noun",
                        "forms": [{"form": "lies",
                                   "tags": ["plural"]}]}),
            # dropped: non-English
            json.dumps({"lang_code": "fr", "word": "stone",
                        "pos": "noun", "forms": []}),
            # dropped: no candidate hit
            json.dumps({"lang_code": "en", "word": "quaggle",
                        "pos": "verb",
                        "forms": [{"form": "quaggled", "tags": []}]}),
        ] * 2  # duplicates must merge deterministically
        cands = {"stone", "stones", "lies"}
        a = derive_external_lexicon.parse_and_scope(lines, cands)
        b = derive_external_lexicon.parse_and_scope(lines, cands)
        self.assertEqual(a, b)
        words = [(e["word"], e["pos"]) for e in a]
        self.assertEqual(words, sorted(words))
        self.assertEqual(words, [("lye", "noun"), ("stone", "noun")])
        stone = next(e for e in a if e["word"] == "stone")
        # multi-word forms excluded; single-word forms kept, sorted
        self.assertEqual([f["form"] for f in stone["forms"]],
                         ["stones"])

    def test_source_pin_record_is_complete(self):
        src = derive_external_lexicon.SOURCE
        for key in ("url", "wiktionary_dump_date",
                    "kaikki_extraction_date", "extractor",
                    "wikitext_processor_commit", "retrieved_utc",
                    "compressed_bytes", "sha256", "upstream_dump",
                    "pinning_note"):
            self.assertIn(key, src)
        self.assertEqual(len(src["sha256"]), 64)
        lic = derive_external_lexicon.LICENSE
        self.assertEqual(lic["election"], "CC BY-SA 4.0")
        self.assertTrue(lic["attribution"])
        self.assertTrue(lic["exclusions"])


# ------------------------------------------------------------------ run / integrity

class TestRunIntegrity(MechanismTestBase):

    DECISIONS = [
        {"token": "<divineName>Lord</divineName>",
         "status": "abstained-invalid-unit", "book_id": "GEN",
         "verse_id": "GEN.1.1", "word_position": 1,
         "token_ordinal": 2},
        {"token": "king’s", "status": "abstained-apostrophe",
         "book_id": "GEN", "verse_id": "GEN.1.2", "word_position": 3,
         "token_ordinal": 1},
        {"token": "crieth", "status": "no-evidence",
         "book_id": "PSA", "verse_id": "PSA.1.1", "word_position": 1,
         "token_ordinal": 1},
        {"token": "shed", "status": "excluded-false-friend",
         "book_id": "GEN", "verse_id": "GEN.1.3", "word_position": 1,
         "token_ordinal": 1},
    ]
    ADJ = {
        "<divineName>Lord</divineName>":
            {"class": "MARKUP_ARTIFACT", "occurrences": 1,
             "note": ""},
        "king’s": {"class": "POSSESSIVE_INTERNAL", "occurrences": 1,
                   "note": ""},
        "crieth": {"class": "ARCH_3SG_IETH", "occurrences": 1,
                   "note": ""},
        "shed": {"class": "EXCLUDED_FALSE_FRIEND", "occurrences": 1,
                 "note": ""},
    }

    def test_run_reconciles_and_preserves_provenance(self):
        r = self.resolver(adjudications=self.ADJ)
        run = r.resolve_decisions(self.DECISIONS)
        self.assertTrue(run["summary"]["reconciles"])
        self.assertEqual(run["summary"]["population_occurrences"], 4)
        self.assertEqual(run["summary"]["resolved_occurrences"], 3)
        self.assertEqual(run["summary"]["multi_stage_occurrences"], 0)
        by_token = {d["token"]: d for d in run["dispositions"]}
        lord = by_token["<divineName>Lord</divineName>"]
        self.assertEqual(lord["book_id"], "GEN")
        self.assertEqual(lord["verse_id"], "GEN.1.1")
        self.assertEqual(lord["word_position"], 1)
        self.assertEqual(lord["token_ordinal"], 2)
        self.assertEqual(lord["lemma_id"], "lemma.eng.lord")
        self.assertEqual(by_token["shed"]["status"],
                         "excluded-false-friend")

    def test_determinism_byte_identical(self):
        r = self.resolver(adjudications=self.ADJ)
        a = json.dumps(r.resolve_decisions(self.DECISIONS),
                       sort_keys=True, ensure_ascii=False)
        b = json.dumps(r.resolve_decisions(self.DECISIONS),
                       sort_keys=True, ensure_ascii=False)
        self.assertEqual(a, b)

    def test_contract_never_mutated(self):
        before_table = dict(self.contract.table)
        before_rules = json.loads(json.dumps(self.contract.rules))
        r = self.resolver(adjudications=self.ADJ)
        r.resolve_decisions(self.DECISIONS)
        self.assertEqual(dict(self.contract.table), before_table)
        self.assertEqual(json.loads(json.dumps(self.contract.rules)),
                         before_rules)

    def test_frozen_assets_byte_identical_after_run(self):
        def digest(p):
            return hashlib.sha256(p.read_bytes()).hexdigest()
        before = {rel: digest(REPO / rel) for rel in FROZEN_HASHES}
        r = self.resolver(adjudications=self.ADJ)
        r.resolve_decisions(self.DECISIONS)
        after = {rel: digest(REPO / rel) for rel in FROZEN_HASHES}
        self.assertEqual(before, after)
        for rel, want in FROZEN_HASHES.items():
            self.assertEqual(before[rel], want, rel)

    def test_lemma_ids_match_contract_representation(self):
        r = self.resolver(adjudications=self.ADJ)
        run = r.resolve_decisions(self.DECISIONS)
        for d in run["dispositions"]:
            if d["status"] == "resolved":
                self.assertEqual(
                    d["lemma_id"],
                    morphemes.lemma_id("eng", d["lemma_surface"]))
                self.assertEqual(d["lemma_surface"],
                                 d["lemma_surface"].lower())


class TestAdjudicationAssetIntegrity(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.asset = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
        cls.tokens = cls.asset["tokens"]

    def test_reconciliation(self):
        self.assertEqual(self.asset["reconciliation"],
                         {"tokens": 1998, "occurrences": 15847})
        self.assertEqual(len(self.tokens), 1998)
        self.assertEqual(sum(e["occurrences"]
                             for e in self.tokens.values()), 15847)

    def test_every_class_is_governed(self):
        known = (set(unresolved.IDENTITY_FAMILIES.values())
                 | unresolved.ADJUDICATED_IDENTITY_CLASSES
                 | unresolved.M1_CLASSES
                 | unresolved.PENDING_LEXICON_CLASSES
                 | unresolved.PROPER_NAME_IDENTITY_CLASSES
                 | unresolved.ENDASH_NAME_IDENTITY_CLASSES
                 | unresolved.PENDING_PROPER_NOUN_CLASSES
                 | unresolved.JUDGMENT_CLASSES
                 | unresolved.PROTECTED_CLASSES
                 | unresolved.NORMALIZATION_PENDING_CLASSES
                 | {"MARKUP_ARTIFACT", "POSSESSIVE_INTERNAL",
                    "POSSESSIVE_EDGE"})
        seen = {e["class"] for e in self.tokens.values()}
        self.assertEqual(seen, known,
                         f"ungoverned classes: {seen - known}")

    def test_asset_marks_itself_non_frozen(self):
        self.assertFalse(self.asset["frozen"])
        self.assertIn("input_sha256", self.asset["provenance"])

    def test_map_tokens_are_adjudicated(self):
        # Every explicit map key must be a census-adjudicated token
        # of the matching class (typo protection).
        expect = {
            **{t: "ORDINAL" for t in unresolved.ORDINAL_MAP},
            **{t: "IRREGULAR_VES" for t in unresolved.VES_MAP},
            **{t: "INFLECT_YING" for t in unresolved.YING_MAP},
        }
        for tok, cls in expect.items():
            entry = self.tokens.get(tok)
            self.assertIsNotNone(entry, tok)
            self.assertEqual(entry["class"], cls, tok)
        for tok in unresolved.ORDINAL_EXCLUSIONS:
            self.assertIn(tok, self.tokens)
            self.assertEqual(self.tokens[tok]["class"], "ORDINAL")
        for tok in unresolved.IEST_SUPERLATIVE_EXCLUSIONS:
            self.assertIn(tok, self.tokens)
            self.assertEqual(self.tokens[tok]["class"],
                             "BASE_FORM_EST")

    def test_loader_rejects_foreign_asset(self):
        with self.assertRaises(ValueError):
            unresolved.load_adjudications(TABLE)


class TestM2CorrectionAndNoteGate(unittest.TestCase):
    """Owner decisions M2-A/B/C (2026-12-28).

    M2-B: the three defective census adjudications (partakest,
    scarest, trimmest — archaic 2sg verbs misfiled as BASE_FORM_EST
    with empty notes) are corrected to ARCHAIC_FORMS with full
    historical-morphological, corpus-evidence, and provenance notes.
    As of the M8 mechanism (owner assignment 2026-12-28) the
    corrected tokens resolve through the bounded adjudicated
    archaic-2sg map; before M8 they routed to M7 scholarly judgment
    (the dureth precedent, itself superseded by M8).
    M2-C: the note-required safeguard makes an empty or meaningless
    adjudicated-identity note a fail-closed load error (defense in
    depth; deliberately narrow — only ADJUDICATED_IDENTITY_CLASSES).
    """

    CORRECTED = {"partakest": "partake", "scarest": "scare",
                 "trimmest": "trim"}

    @classmethod
    def setUpClass(cls):
        cls.contract = load_contract()
        cls.asset = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
        cls.adj = unresolved.load_adjudications(ADJUDICATIONS)

    # -- M2-B: the corrected records ----------------------------------

    def test_corrected_records_are_archaic_forms_with_notes(self):
        for tok, base in self.CORRECTED.items():
            entry = self.adj[tok]
            self.assertEqual(entry["class"], "ARCHAIC_FORMS", tok)
            self.assertTrue(entry["note"].strip(), tok)
            self.assertIn(base, entry["note"], tok)
            self.assertIn("M2-B", entry["note"], tok)

    def test_asset_version_and_correction_provenance(self):
        self.assertEqual(self.asset["version"], "1.1.0")
        corrections = self.asset["provenance"]["corrections"]
        self.assertEqual(len(corrections), 1)
        self.assertEqual(sorted(corrections[0]["tokens"]),
                         sorted(self.CORRECTED))
        self.assertEqual(self.asset["provenance"]["corrected"],
                         "2026-12-28")
        # The original census provenance is preserved (history).
        self.assertEqual(self.asset["provenance"]["generated"],
                         "2026-12-27")
        self.assertIn("input_sha256", self.asset["provenance"])

    def test_corrected_tokens_resolve_via_m8(self):
        # M8 (owner assignment 2026-12-28): the three corrected M2-B
        # tokens resolve through the bounded adjudicated archaic-2sg
        # map to the bases the M2-B notes recorded.
        r = resolver_for(self.contract, adjudications=self.adj)
        for tok, base in self.CORRECTED.items():
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["mechanism"], "M8", tok)
            self.assertEqual(d["lemma_surface"], base, tok)
            self.assertEqual(d["rule"],
                             "m8-adjudicated(inflectional-2sg-est)",
                             tok)
            self.assertTrue(d["attestation_tier"], tok)
            self.assertEqual(d["evidence"]["note"],
                             self.adj[tok]["note"], tok)

    def test_correction_does_not_touch_other_est_tokens(self):
        # The superlative false friends remain adjudicated identity
        # and still resolve; only the three verbs moved.
        r = resolver_for(self.contract,
                         surfaces=SURFACES | set(
                             unresolved.IEST_SUPERLATIVE_EXCLUSIONS),
                         adjudications=self.adj)
        for tok in unresolved.IEST_SUPERLATIVE_EXCLUSIONS:
            self.assertEqual(self.adj[tok]["class"], "BASE_FORM_EST",
                             tok)
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], tok.lower(), tok)

    def test_dureth_superseded_by_m8(self):
        # The dureth carve-out precedent is superseded 2026-12-28:
        # the preserved Wiktionary source attests the base 'dure'.
        d = resolver_for(self.contract,
                         adjudications=self.adj).resolve_token("dureth")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "dure")

    # -- M2-C: the note-required safeguard ------------------------------

    def test_gate_passes_the_real_asset(self):
        unresolved.validate_adjudication_notes(self.adj)  # no raise
        gated = {t for t, e in self.adj.items()
                 if e["class"] in unresolved.ADJUDICATED_IDENTITY_CLASSES}
        self.assertEqual(len(gated), 126)

    def test_gate_rejects_empty_missing_placeholder_and_junk(self):
        cases = {
            "empty": "",
            "whitespace": "   ",
            "missing": None,
            "placeholder": "todo",
            "short": "base",
            "no-alpha": "1234567890",
        }
        for label, note in cases.items():
            with self.subTest(label):
                with self.assertRaises(ValueError):
                    unresolved.validate_adjudication_notes(
                        {"tok": {"class": "BASE_FORM_EST",
                                 "occurrences": 1, "note": note}})

    def test_gate_rejects_token_repetition(self):
        with self.assertRaises(ValueError):
            unresolved.validate_adjudication_notes(
                {"abcdefghij": {"class": "BASE_FORM_EST",
                                "occurrences": 1,
                                "note": "abcdefghij"}})

    def test_gate_accepts_meaningful_note(self):
        unresolved.validate_adjudication_notes(
            {"tok": {"class": "PLURALE_TANTUM", "occurrences": 1,
                     "note": "pluralia tantum in KJV use"}})

    def test_gate_scope_is_narrow(self):
        # Non-adjudicated classes are not gated: empty notes remain
        # valid there (mechanical families, pending and judgment
        # classes are gated by their own mechanisms).
        for cls in ("BASE_FORM_NESS", "BASE_FORM_OUS", "BASE_FORM_SS",
                    "INFLECT_PLURAL", "INFLECT_ED", "PROPER_NAME",
                    "ARCHAIC_FORMS", "AMBIGUOUS_JUDGMENT"):
            with self.subTest(cls):
                unresolved.validate_adjudication_notes(
                    {"tok": {"class": cls, "occurrences": 1,
                             "note": ""}})

    def test_loader_enforces_the_gate(self):
        asset = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
        victim = next(t for t, e in asset["tokens"].items()
                      if e["class"] in unresolved.ADJUDICATED_IDENTITY_CLASSES)
        asset["tokens"][victim]["note"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adj.json"
            path.write_text(json.dumps(asset), encoding="utf-8")
            with self.assertRaises(ValueError):
                unresolved.load_adjudications(path)


# ------------------------------------------------------------------ M8

class TestM8ArchaicRecovery(MechanismTestBase):
    """M8 — adjudicated archaic/variant base recovery (owner
    assignment 2026-12-28).

    An explicit bounded per-token inventory (ARCH_RECOVERY_MAP), the
    ORDINAL_MAP / VES_MAP pattern — never a general suffix rule.
    Class-gated at the judgment fall-through and the -eth ladder's
    M1_JUDGMENT carve-out; shape-guarded fail-closed to M7; honest
    attestation tiers recorded verbatim, never manufactured.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.adj = unresolved.load_adjudications(ADJUDICATIONS)

    # -- the real asset sweep ------------------------------------------

    EXPECTED_M8 = {
        "astonied": "astonish", "beeves": "beef", "bolled": "boll",
        "broided": "braid", "cieled": "ceil", "Chemarims": "chemarim",
        "downsitting": "downsitting", "dureth": "dure", "dyed": "dye",
        "grisled": "grizzled", "hoised": "hoise", "hungred": "hungry",
        "leasing": "leasing", "liers": "lier", "ourselves":
        "ourselves", "partakest": "partake", "pilled": "pill",
        "pransing": "prance", "prised": "prize", "scarest": "scare",
        "sodering": "solder", "strowed": "strew", "tabering": "tabor",
        "trimmest": "trim",
    }

    def test_real_asset_sweep(self):
        r = resolver_for(self.contract, adjudications=self.adj)
        resolved = {}
        for tok in self.EXPECTED_M8:
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["mechanism"], "M8", tok)
            self.assertEqual(d["lemma_surface"],
                             self.EXPECTED_M8[tok], tok)
            self.assertEqual(d["lemma_id"],
                             lemma_id("eng", self.EXPECTED_M8[tok]),
                             tok)
            self.assertTrue(d["attestation_tier"], tok)
            resolved[tok] = d
        self.assertEqual(sorted(resolved),
                         sorted(self.EXPECTED_M8))
        # Every M8-resolved entry carries the full adjudication
        # evidence: analysis, alternatives, attestation note.
        for tok, d in resolved.items():
            entry = unresolved.ARCH_RECOVERY_MAP[tok.lower()]
            self.assertEqual(d["evidence"]["analysis"],
                             entry["analysis"], tok)
            self.assertEqual(d["evidence"]["alternatives"],
                             entry["alternatives"], tok)
            self.assertEqual(d["attestation_tier"],
                             entry["attestation"], tok)

    def test_judgment_residual_fully_dispositioned(self):
        # The 2026-12-28 residual-closure assignment resolved the
        # last two honest nulls (liers, Chemarims) into M8; every
        # judgment-class token in the real asset now resolves and
        # the honest-null register stands empty.
        self.assertEqual(unresolved.JUDGMENT_DISPOSITIONS, {})
        r = resolver_for(self.contract, adjudications=self.adj)
        judgment = [t for t, e in self.adj.items()
                    if e["class"] in
                    ("ARCHAIC_FORMS", "AMBIGUOUS_JUDGMENT")]
        self.assertEqual(len(judgment), 23)  # + dureth (INFLECT_ETH)
        for tok in judgment + ["dureth"]:
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["mechanism"], "M8", tok)

    def test_liers_false_alternatives_excluded(self):
        r = resolver_for(self.contract, adjudications=self.adj)
        d = r.resolve_token("liers")
        self.assertEqual(d["lemma_surface"], "lier")
        alts = d["evidence"]["alternatives"]
        for rejected in ("liar", "lie", "lay"):
            self.assertIn(rejected, alts)
        # The lemma is the orthographic singular base, never the
        # distinct lexeme 'liar' nor a part-of-speech normalization.
        self.assertNotEqual(d["lemma_surface"], "liar")
        self.assertNotEqual(d["lemma_surface"], "lie")
        self.assertNotEqual(d["lemma_surface"], "lay")
        # Surface spelling and case are preserved verbatim.
        self.assertEqual(d["token"], "liers")

    def test_chemarims_not_proper_name_not_fabricated_singular(self):
        # Capitalization is not proper-name evidence: the token's
        # adjudicated class is AMBIGUOUS_JUDGMENT and it resolves to
        # the transliterated plural headword base, lowercased.
        self.assertEqual(self.adj["Chemarims"]["class"],
                         "AMBIGUOUS_JUDGMENT")
        r = resolver_for(self.contract, adjudications=self.adj)
        d = r.resolve_token("Chemarims")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "chemarim")
        self.assertEqual(d["lemma_id"], lemma_id("eng", "chemarim"))
        self.assertEqual(d["token"], "Chemarims")  # verbatim surface
        self.assertEqual(d["attestation_tier"],
                         "hebrew-lexicon-reference")
        # No fabricated English singular: the Hebrew lexical
        # singular is explicitly considered and rejected on
        # convention grounds in the recorded alternatives.
        alts = d["evidence"]["alternatives"]
        self.assertIn("komer", alts)
        self.assertIn("chemarims", alts)
        # Class gating: a proper-name adjudication would take the
        # M4 path, never M8 — the map cannot promote it.
        r2 = self.resolver(adjudications={"Chemarims": {
            "class": "PROPER_NAME", "occurrences": 1, "note": ""}})
        d2 = r2.resolve_token("Chemarims")
        self.assertNotEqual(d2.get("mechanism"), "M8")

    def test_map_covers_exactly_the_adjudicated_residuals(self):
        # The map's tokens are all judgment-routed classes in the
        # real asset, and every residual the investigation resolved
        # is in the map or in the honest-null register.
        registered = (set(unresolved.ARCH_RECOVERY_MAP)
                      | set(unresolved.JUDGMENT_DISPOSITIONS))
        for tok in registered:
            entry = self.adj.get(tok) or self.adj.get(tok.capitalize())
            self.assertIsNotNone(entry, tok)
            self.assertIn(entry["class"],
                          ("ARCHAIC_FORMS", "AMBIGUOUS_JUDGMENT",
                           "INFLECT_ETH"), tok)

    # -- class gating and fail-closed guards -----------------------------

    def test_class_gating_non_judgment_never_resolves(self):
        # A protected false friend that happens to be in the map
        # stays excluded: the class gate precedes the map.
        tok = "ourselves"
        r = self.resolver(adjudications={
            tok: {"class": "EXCLUDED_FALSE_FRIEND",
                  "occurrences": 1, "note": ""}})
        d = r.resolve_token(tok)
        self.assertEqual(d["status"], "excluded-false-friend")
        self.assertNotIn("lemma_surface", d)

    def test_guard_fail_closed_to_m7(self):
        # A tampered or malformed entry (base that does not match
        # the token's shape) never resolves — M7 keeps the null.
        original = unresolved.ARCH_RECOVERY_MAP["scarest"]
        try:
            unresolved.ARCH_RECOVERY_MAP["scarest"] = {
                "base": "unrelated-word", "rule": "adjudicated",
                "analysis": "tampered", "attestation": "none",
                "attestation_note": "", "alternatives": ""}
            r = resolver_for(self.contract, adjudications=self.adj)
            d = r.resolve_token("scarest")
            self.assertEqual(d["status"],
                             "requires-scholarly-judgment")
            self.assertNotIn("lemma_surface", d)
        finally:
            unresolved.ARCH_RECOVERY_MAP["scarest"] = original

    def test_two_sg_guard_checks_the_stem_shape(self):
        entry = {"base": "partake", "rule": "inflectional-2sg-est",
                 "analysis": "", "attestation": "",
                 "attestation_note": "", "alternatives": ""}
        self.assertTrue(unresolved._m8_guard(entry, "partakest"))
        self.assertTrue(unresolved._m8_guard(
            dict(entry, base="trim"), "trimmest"))
        # Wrong stem, superlative false friend, wrong suffix: all
        # refused.
        self.assertFalse(unresolved._m8_guard(
            dict(entry, base="take"), "partakest"))
        for tok in unresolved.IEST_SUPERLATIVE_EXCLUSIONS:
            self.assertFalse(
                unresolved._m8_guard(entry, tok), tok)
        self.assertFalse(unresolved._m8_guard(
            dict(entry, rule="inflectional-3sg-eth"), "partakest"))

    def test_superlative_false_friends_never_in_the_map(self):
        for tok in unresolved.IEST_SUPERLATIVE_EXCLUSIONS:
            self.assertNotIn(tok, unresolved.ARCH_RECOVERY_MAP)

    # -- attestation honesty ----------------------------------------------

    def test_corpus_attestation_flag_is_recorded_not_manufactured(self):
        r = resolver_for(self.contract,
                         surfaces=SURFACES | {"hungry", "prize"},
                         adjudications=self.adj)
        d = r.resolve_token("hungred")
        self.assertTrue(d["evidence"]["base_corpus_attested"])
        self.assertEqual(d["attestation_tier"], "corpus-surface")
        r2 = resolver_for(self.contract, adjudications=self.adj)
        d2 = r2.resolve_token("hungred")
        self.assertFalse(d2["evidence"]["base_corpus_attested"])
        # The lemma is still recorded — the adjudication is the
        # authority — but the evidence shows the base is
        # corpus-unattested under this surface set.
        self.assertEqual(d2["lemma_surface"], "hungry")

    def test_determinism(self):
        r1 = resolver_for(self.contract, adjudications=self.adj)
        r2 = resolver_for(self.contract, adjudications=self.adj)
        for tok in sorted(self.EXPECTED_M8):
            self.assertEqual(
                json.dumps(r1.resolve_token(tok), sort_keys=True),
                json.dumps(r2.resolve_token(tok), sort_keys=True),
                tok)

    # -- regressions --------------------------------------------------------

    def test_terrifiest_m1b_regression(self):
        # The M1b-resolved 2sg positive control is untouched by M8:
        # same verse evidence (Job 7:14), same mechanism, exact tier.
        r = self.resolver(surfaces=SURFACES | {"terrify"},
                          adjudications={"terrifiest": {
                              "class": "ARCH_2SG_IEST",
                              "occurrences": 1, "note": ""}})
        d = r.resolve_token("terrifiest")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["lemma_surface"], "terrify")
        self.assertEqual(d["attestation_tier"], "exact")
        self.assertNotIn("M8", d["mechanism"])


# ----------------------------------------------------------------- E3/M4e

class TestE3EndashNamePolicy(MechanismTestBase):
    """E3 en-dash name policy (owner assignment 2026-12-28).

    The M4 deferral is closed by preserved-form identity (M4e): the
    lemma is the token's own lowercased surface with the en dash
    preserved verbatim, under the M4 corpus-surface evidence gate
    and the existing deterministic ID sanitizer. Derived entirely
    from standing authorities: Q10 en-dash retention, the M4
    deferral's own no-strip/no-replace/no-split/no-normalize
    boundary, and the M4 Option A convention.
    """

    ADJ = {
        # two-element compounds (representatives)
        "Beth–el": {"class": "PROPER_NAME_ENDASH", "occurrences": 5,
                    "note": "en-dash compound name"},
        "Baal–gad": {"class": "PROPER_NAME_ENDASH", "occurrences": 2,
                     "note": "en-dash compound name"},
        # three-element compound
        "Bashan–havoth–jair": {
            "class": "PROPER_NAME_ENDASH", "occurrences": 1,
            "note": "en-dash compound name"},
        # four-element compound (three dashes)
        "Abel–beth–maachah": {
            "class": "PROPER_NAME_ENDASH", "occurrences": 1,
            "note": "en-dash compound name"},
        # possessive of an en-dash name (base adjudicated, as in the
        # real asset: I–chabod and I–chabod’s are both tokens)
        "I–chabod": {"class": "PROPER_NAME_ENDASH", "occurrences": 1,
                     "note": "en-dash compound name"},
        "I–chabod’s": {"class": "PROPER_NAME_ENDASH",
                       "occurrences": 1,
                       "note": "en-dash compound name"},
        # boundaries that must NOT be absorbed by E3
        "God-ward": {"class": "PUNCT_ARTIFACT", "occurrences": 3,
                     "note": "hyphen compound"},
        "Damascus": {"class": "PROPER_NAME", "occurrences": 60,
                     "note": ""},
        "wandereth": {"class": "AMBIGUOUS_JUDGMENT", "occurrences": 1,
                      "note": "synthetic"},
    }
    SURFS = SURFACES | {"Beth–el", "Baal–gad", "Bashan–havoth–jair",
                        "Abel–beth–maachah", "I–chabod", "Damascus"}

    def resolver(self, **kw):
        kw.setdefault("surfaces", self.SURFS)
        kw.setdefault("adjudications", self.ADJ)
        return super().resolver(**kw)

    # -- resolution and source-form preservation ------------------------

    def test_two_element_compound_identity(self):
        r = self.resolver()
        for tok, base in (("Beth–el", "beth–el"),
                          ("Baal–gad", "baal–gad")):
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["mechanism"], "M4e", tok)
            self.assertEqual(d["rule"], "identity-proper-name-endash")
            self.assertEqual(d["lemma_surface"], base, tok)
            self.assertEqual(d["lemma_id"], lemma_id("eng", base))
            self.assertTrue(d["evidence"]["source_form_preserved"])
            self.assertEqual(d["token"], tok)  # verbatim surface

    def test_multi_element_compounds_preserved_whole(self):
        r = self.resolver()
        for tok in ("Bashan–havoth–jair", "Abel–beth–maachah"):
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["lemma_surface"], tok.lower(), tok)
            # No splitting: the compound name is the lexical unit;
            # components are never minted as separate lemmas here.
            for component in tok.lower().split("–"):
                self.assertNotEqual(d["lemma_surface"], component,
                                    tok)

    def test_components_are_not_collaterally_resolved(self):
        # An element surface that is NOT independently attested in
        # the surface set gains no lemma from a compound resolution:
        # E3 never splits, so no component identity is created.
        r = self.resolver()
        d = r.resolve_token("Beth–el")
        self.assertEqual(d["lemma_surface"], "beth–el")
        # "el"/"beth" are not in this test's surface set and no
        # mechanism ran for them; the resolver is token-scoped.

    def test_possessive_delegates_and_inherits(self):
        r = self.resolver()
        d = r.resolve_token("I–chabod’s")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["mechanism"], "M6+M4e")
        self.assertEqual(d["lemma_surface"], "i–chabod")
        self.assertEqual(d["lemma_id"], lemma_id("eng", "i–chabod"))
        self.assertEqual(d["evidence"]["base"], "I–chabod")
        self.assertEqual(d["token"], "I–chabod’s")

    # -- attestation gate (fail-closed) ----------------------------------

    def test_gate_failure_abstains_never_force_resolves(self):
        r = self.resolver(surfaces=SURFACES)  # name unattested
        d = r.resolve_token("Beth–el")
        self.assertEqual(d["status"], "abstained-no-evidence")
        self.assertEqual(d["mechanism"], "M4e")
        self.assertNotIn("lemma_surface", d)

    def test_case_fold_attestation(self):
        r = self.resolver(surfaces=SURFACES | {"BETH–EL"})
        d = r.resolve_token("Beth–el")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["attestation_tier"], "case-fold")

    # -- boundaries: what E3 must not absorb -----------------------------

    def test_hyphen_punctuation_artifacts_stay_pending(self):
        # Lexical-vs-editorial: the hyphen compounds are the separate
        # M5b normalization deferral (PUNCT_ARTIFACT); E3 covers the
        # en-dash name inventory only.
        r = self.resolver()
        d = r.resolve_token("God-ward")
        self.assertEqual(d["status"], "pending-normalization-policy")
        self.assertEqual(d["mechanism"], "M5b")

    def test_plain_proper_names_unaffected(self):
        r = self.resolver()
        d = r.resolve_token("Damascus")
        self.assertEqual(d["status"], "resolved")
        self.assertEqual(d["mechanism"], "M4")
        self.assertEqual(d["lemma_surface"], "damascus")

    def test_unadjudicated_endash_token_is_unclassified(self):
        # Proper-name status comes only from the census adjudication
        # asset — never from the en dash itself.
        r = self.resolver(surfaces=self.SURFS | {"Zed–schek"})
        adj = dict(self.ADJ)
        r.adjudications.pop("Zed–schek", None)
        d = r.resolve_token("Zed–schek")
        # No adjudication for the token: unclassified, loudly.
        self.assertEqual(d["status"], "unclassified")
        self.assertEqual(d["mechanism"], None)

    def test_judgment_tokens_still_route_to_m7(self):
        r = self.resolver()
        d = r.resolve_token("wandereth")
        self.assertEqual(d["status"], "requires-scholarly-judgment")
        self.assertEqual(d["mechanism"], "M7")

    # -- identifier contract ----------------------------------------------

    def test_lemma_ids_are_ascii_dot_encoded_and_unique(self):
        r = self.resolver()
        ids = set()
        for tok in ("Beth–el", "Baal–gad", "Bashan–havoth–jair",
                    "Abel–beth–maachah", "I–chabod"):
            d = r.resolve_token(tok)
            lid = d["lemma_id"]
            self.assertTrue(lid.isascii(), lid)
            self.assertRegex(lid, r"^lemma\.eng\.[a-z0-9.]+$")
            ids.add(lid)
        self.assertEqual(len(ids), 5)  # no collisions in the sample

    def test_en_dash_preserved_in_lemma_surface_encoding(self):
        # The sanitizer is the existing deterministic contract
        # (non-alphanumeric -> '.'); the lemma surface keeps U+2013.
        from scripts.obd import ids as ids_mod
        d = self.resolver().resolve_token("Beth–el")
        self.assertEqual(ids_mod.sanitize_id_component("beth–el"),
                         "beth.el")
        self.assertIn("–", d["lemma_surface"])

    # -- regressions and determinism ---------------------------------------

    def test_m8_entries_unaffected(self):
        r = self.resolver(
            adjudications=unresolved.load_adjudications(ADJUDICATIONS))
        for tok, base in (("partakest", "partake"),
                          ("trimmest", "trim"), ("beeves", "beef")):
            d = r.resolve_token(tok)
            self.assertEqual(d["status"], "resolved", tok)
            self.assertEqual(d["mechanism"], "M8", tok)
            self.assertEqual(d["lemma_surface"], base, tok)

    def test_determinism(self):
        r1, r2 = self.resolver(), self.resolver()
        for tok in sorted(self.ADJ):
            self.assertEqual(
                json.dumps(r1.resolve_token(tok), sort_keys=True),
                json.dumps(r2.resolve_token(tok), sort_keys=True),
                tok)

    def test_repeated_occurrences_identical(self):
        # The same token across occurrences is one adjudicated
        # identity; the resolver is deterministic per token.
        r = self.resolver()
        first = r.resolve_token("Beth–el")
        for _ in range(3):
            self.assertEqual(r.resolve_token("Beth–el"), first)


if __name__ == "__main__":
    unittest.main()