"""Part III regressions: the post-Decision-2 resolution extension.

Pins the additive downstream resolution stage (``resolution.py``):

- eligibility mirrors the frozen contract exactly (a token is
  extension-eligible iff ``EnglishLemmaContract.derive`` returns
  unknown via its step-5 gate failure or its step-1/2 abstentions);
- the six candidate transformation classes resolve only under the
  Decision-2 attestation gate extended by one documented case-fold
  tier, single-candidate policy, exact-tier precedence;
- rule-level false-friend exclusion (the English plural "-es"
  morphological condition) and the corpus-reviewed exclusion list
  (shed/she, Sheth/she, Hareth/hare, Annas/Anna, Judas/Juda, ...);
- reviewed-legitimate archaic forms are NOT excluded (liest, lied,
  gaddest, diddest, eyed, bored, haling, gored, Medes, launched);
- frozen abstention categories (internal apostrophe; invalid units)
  are preserved untouched; frozen resolutions are never
  reclassified;
- ambiguity abstains (competing analyses recorded, never forced);
- determinism and idempotence (pure: same inputs -> byte-identical
  outputs; sorted iteration);
- frozen-asset invariance: the Decision-2 assets, schema, validator,
  and transliterator are byte-identical before and after a run, and
  the contract object is never mutated;
- lemma-reference compatibility: resolved decisions carry
  ``lemma.eng.<base>`` ids identical to ``morphemes.lemma_id`` and
  Decision-2 lowercased-base-form surfaces (NFC, deterministic).

The exclusion list is pinned against the reviewed corpus tokens
themselves (lowercased in-test), so a typo or a silently added entry
fails the suite. Corpus-level quantification lives in the Part VII
report and the conflict-2 census artifact, not here (hermetic tests;
no dependency on temporary build roots).
"""

import hashlib
import json
import unittest
from pathlib import Path

from scripts.obd import morphemes, normalize, q10, resolution
from scripts.obd.morphemes import EnglishLemmaContract

REPO = Path(__file__).resolve().parents[2]
TABLE = REPO / "scripts/obd/assets/proposed-table.json"
RULES = REPO / "scripts/obd/assets/proposed-rules.json"

# Pinned frozen hashes (Part I baseline, 2026-12-25): the extension
# must leave every frozen path byte-identical. 2026-12-29: the rules
# pin reflects the owner-approved `always` guard amendment (asset
# version 39fed9e9... -> a23b21d8...); all other pins unchanged.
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

# The corpus-reviewed false-friend tokens (2026-12-26 review; each
# entry's rationale is documented at its exclusion in resolution.py
# and in the conflict-2 census artifact).
REVIEWED_FALSE_FRIENDS = (
    "shed", "Shed", "Sheth", "Hareth", "Annas", "Jonas", "Joses",
    "Judas", "Baalis", "Cretes", "Zered", "Zereth", "dishonest",
)


def load_contract():
    return EnglishLemmaContract.load(TABLE, RULES)


class ResolutionTestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = load_contract()

    def extension(self, surfaces):
        return resolution.ResolutionExtension(
            self.contract, frozenset(surfaces))


class TestEligibilityMirrorsFrozen(ResolutionTestBase):
    """A token is extension-eligible iff the frozen derive() abstains.

    The extension never reclassifies a frozen resolution and never
    touches a frozen abstention category — the eligibility gate calls
    the frozen contract itself.
    """

    TOKENS = [
        # frozen-resolved (table / rule+attestation / default)
        "run", "runs", "lies", "is", "am", "are", "as", "his",
        "this", "seed", "bring", "priest", "God", "Lord", "The",
        "and",
        # frozen-unknown -> extension decisions
        "Jews", "Levites", "died", "having", "believed", "cometh",
        "giveth", "sinned", "beginning", "sitteth", "cities", "cried",
        "branches", "churches", "goes", "whereas", "Elias", "series",
        "ties", "frogs", "uses", "watcheth", "shed", "Judas",
        "gaddest", "liest", "lied", "eyed", "bored", "haling",
        "gored", "Medes", "launched", "diddest", "flies",
        # frozen abstention categories
        "Lord\u2019s", "sons\u2019", "Beth\u2013el",
        "<divineName>Lord</divineName>",
    ]
    SURFACES = {"Jew", "Levite", "die", "have", "believe", "come",
                "give", "sin", "begin", "sit", "city", "cry",
                "branch", "church", "go", "she", "lie", "eye",
                "bore", "hale", "gore", "Mede", "Launch", "did",
                "run", "she"}

    def test_eligibility_iff_frozen_abstains(self):
        ext = self.extension(self.SURFACES)
        for token in self.TOKENS:
            base, mechanism = self.contract.derive(
                token, self.SURFACES)
            decision = ext.resolve_token(token)
            if base is not None:
                self.assertEqual(
                    decision["status"], "not-eligible",
                    f"{token!r}: frozen resolved ({mechanism}) but "
                    "extension reclassified")
                self.assertEqual(decision["frozen_mechanism"],
                                 mechanism)
                self.assertNotIn("candidate", decision)
                self.assertNotIn("lemma_id", decision)
            else:
                self.assertNotEqual(
                    decision["status"], "not-eligible",
                    f"{token!r}: frozen unknown but extension marked "
                    "not-eligible")

    def test_guard_and_min_remainder_tokens_are_not_eligible(self):
        # Guarded base forms (s/ed/ing/est guard lists) and tokens
        # failing min_remainder take the frozen default mechanism;
        # the mirrored rule selection must not generate candidates
        # for them.
        ext = self.extension(self.SURFACES)
        for token in ("as", "his", "this", "seed", "bring", "priest"):
            decision = ext.resolve_token(token)
            self.assertEqual(decision["status"], "not-eligible")
            self.assertIn(decision["frozen_mechanism"],
                          ("default", "table"))

    def test_candidates_never_duplicate_within_a_decision(self):
        ext = self.extension(self.SURFACES)
        for token in self.TOKENS:
            decision = ext.resolve_token(token)
            cands = decision.get("candidates_considered", [])
            values = [c["candidate"] for c in cands]
            self.assertEqual(len(values), len(set(values)),
                             f"{token!r}: duplicate candidate values")


class TestCandidateRules(ResolutionTestBase):
    """One test per transformation class: resolution, rule label,
    candidate, attestation tier, evidence, lemma reference."""

    def _assert_resolved(self, decision, *, token, rule, candidate,
                         tier):
        self.assertEqual(decision["status"], "resolved",
                         json.dumps(decision, ensure_ascii=False))
        self.assertEqual(decision["token"], token)
        self.assertEqual(decision["rule"], rule)
        self.assertEqual(decision["transform"], rule.split("+", 1)[1])
        self.assertEqual(decision["candidate"], candidate)
        self.assertEqual(decision["lemma_surface"], candidate)
        self.assertEqual(decision["attestation_tier"], tier)
        self.assertEqual(decision["lemma_id"],
                         morphemes.lemma_id("eng", candidate))
        evidence = decision["evidence"]
        self.assertIn("corpus_forms", evidence)
        self.assertIn("table_base_forms", evidence)

    def test_case_fold_remainder(self):
        # "Jews": the frozen gate compares case-sensitively and
        # abstains although "Jew" is attested; the case-fold tier
        # attests remainder "jew" via corpus form "Jew".
        ext = self.extension({"Jew"})
        decision = ext.resolve_token("Jews")
        self._assert_resolved(decision, token="Jews",
                              rule="s+case-fold remainder",
                              candidate="jew", tier="case-fold")
        self.assertEqual(decision["evidence"]["corpus_forms"], ["Jew"])

    def test_case_fold_remainder_demonym(self):
        ext = self.extension({"Levite"})
        decision = ext.resolve_token("Levites")
        self._assert_resolved(decision, token="Levites",
                              rule="s+case-fold remainder",
                              candidate="levite", tier="case-fold")

    def test_e_restoration(self):
        ext = self.extension({"die", "have", "believe"})
        for token, candidate in (("died", "die"),
                                 ("having", "have"),
                                 ("believed", "believe")):
            decision = ext.resolve_token(token)
            self._assert_resolved(
                decision, token=token,
                rule=("ed" if token.endswith("ed") else "ing")
                + "+e-restoration",
                candidate=candidate, tier="exact")

    def test_th_split(self):
        # cometh = come + th: the frozen "eth" rule mis-splits
        # e-final stems; th-split restores the true base.
        ext = self.extension({"come", "give"})
        for token, candidate in (("cometh", "come"),
                                 ("giveth", "give")):
            decision = ext.resolve_token(token)
            self._assert_resolved(decision, token=token,
                                  rule="eth+th-split",
                                  candidate=candidate, tier="exact")

    def test_gemination(self):
        ext = self.extension({"sin", "begin", "sit"})
        for token, rule, candidate in (
                ("sinned", "ed+gemination", "sin"),
                ("beginning", "ing+gemination", "begin"),
                ("sitteth", "eth+gemination", "sit")):
            decision = ext.resolve_token(token)
            self._assert_resolved(decision, token=token, rule=rule,
                                  candidate=candidate, tier="exact")

    def test_ies_y(self):
        ext = self.extension({"city", "cry"})
        for token, rule, candidate in (
                ("cities", "s+ies/y", "city"),
                ("cried", "ed+ies/y", "cry")):
            decision = ext.resolve_token(token)
            self._assert_resolved(decision, token=token, rule=rule,
                                  candidate=candidate, tier="exact")

    def test_es_guarded_plural(self):
        # The English plural "-es" condition: the pre-"-es" stem
        # must end in s/x/z/ch/sh/o (branches, churches, bushes,
        # goes-class).
        ext = self.extension({"branch", "church", "bush", "go"})
        for token, candidate in (("branches", "branch"),
                                 ("churches", "church"),
                                 ("bushes", "bush"),
                                 ("goes", "go")):
            decision = ext.resolve_token(token)
            self._assert_resolved(decision, token=token, rule="s+es",
                                  candidate=candidate, tier="exact")

    def test_exact_tier_precedence(self):
        # A candidate attested case-sensitively is "exact" even when
        # a case variant also exists.
        ext = self.extension({"lie", "Lie"})
        decision = ext.resolve_token("liest")
        self._assert_resolved(decision, token="liest",
                              rule="est+e-restoration",
                              candidate="lie", tier="exact")
        self.assertIn("Lie", decision["evidence"]["corpus_forms"])
        self.assertIn("lie", decision["evidence"]["corpus_forms"])

    def test_unattested_candidate_is_no_evidence(self):
        ext = self.extension(set())
        decision = ext.resolve_token("frogs")
        self.assertEqual(decision["status"], "no-evidence")
        self.assertNotIn("candidate", decision)
        self.assertNotIn("lemma_id", decision)
        considered = decision["candidates_considered"]
        self.assertTrue(considered)
        self.assertTrue(all(c["attestation"] is None
                            for c in considered))


class TestFalseFriendPolicy(ResolutionTestBase):
    """Rule-level exclusion and the corpus-reviewed exclusion list."""

    def test_whereas_never_generates_an_es_candidate(self):
        # "whereas" does not end in "-es" at all: the es guard
        # excludes it at the rule level (the triage classifier's
        # whereas->where false friend cannot recur).
        ext = self.extension({"where"})
        decision = ext.resolve_token("whereas")
        self.assertEqual(decision["status"], "no-evidence")
        values = [c["candidate"]
                  for c in decision["candidates_considered"]]
        self.assertNotIn("where", values)
        self.assertNotIn("whereas", values)

    def test_es_stem_guard_blocks_vowel_stems(self):
        ext = self.extension(set())
        for token in ("series", "ties"):
            decision = ext.resolve_token(token)
            self.assertEqual(decision["status"], "no-evidence",
                             token)
            for c in decision["candidates_considered"]:
                self.assertNotEqual(c["transform"], "es", token)

    def test_ies_y_length_guard(self):
        # Four-letter tokens ("lies", "dies") never generate the
        # ies/y candidate (would mint "ly"/"dy").
        ext = self.extension(set())
        decision = ext.resolve_token("lies")
        transforms = [c["transform"]
                      for c in decision["candidates_considered"]]
        self.assertNotIn("ies/y", transforms)
        # Five-letter "flies" does generate it (fly attested).
        ext2 = self.extension({"fly"})
        self.assertEqual(ext2.resolve_token("flies")["status"],
                         "resolved")

    def test_exclusion_list_is_pinned(self):
        # Completeness + typo protection: the set is exactly the
        # lowercased reviewed corpus tokens.
        self.assertEqual(
            resolution.FALSE_FRIEND_EXCLUSIONS,
            frozenset(t.lower() for t in REVIEWED_FALSE_FRIENDS))

    def test_excluded_tokens_abstain(self):
        # Empty attestation set: every reviewed token is
        # extension-eligible (no frozen remainder attested, none in
        # the table), so the exclusion fires before candidate
        # generation for all of them.
        ext = self.extension(set())
        for token in REVIEWED_FALSE_FRIENDS:
            decision = ext.resolve_token(token)
            self.assertEqual(
                decision["status"], "excluded-false-friend", token)
            self.assertNotIn("candidate", decision)
            self.assertIn("frozen_mechanism", decision)

    def test_exclusion_never_overrides_frozen_resolution(self):
        # Eligibility precedes exclusion: a frozen-resolved token
        # stays not-eligible even when its lowercase form is on the
        # exclusion list ("shed" with "sh" attested resolves
        # frozen).
        ext = self.extension({"sh"})
        decision = ext.resolve_token("shed")
        self.assertEqual(decision["status"], "not-eligible")

    def test_reviewed_legitimate_forms_are_not_excluded(self):
        # The review KEPT these: archaic inflections and demonym
        # plurals whose analysis the transformations get right.
        ext = self.extension({"lie", "gad", "did", "eye", "bore",
                              "hale", "gore", "Mede", "Launch"})
        kept = {
            "liest": ("est+e-restoration", "lie"),
            "lied": ("ed+e-restoration", "lie"),
            "gaddest": ("est+gemination", "gad"),
            "diddest": ("est+gemination", "did"),
            "eyed": ("ed+e-restoration", "eye"),
            "bored": ("ed+e-restoration", "bore"),
            "haling": ("ing+e-restoration", "hale"),
            "gored": ("ed+e-restoration", "gore"),
            "Medes": ("s+case-fold remainder", "mede"),
            "launched": ("ed+case-fold remainder", "launch"),
        }
        for token, (rule, candidate) in kept.items():
            decision = ext.resolve_token(token)
            self.assertEqual(decision["status"], "resolved", token)
            self.assertEqual(decision["rule"], rule, token)
            self.assertEqual(decision["candidate"], candidate,
                             token)


class TestAbstentionPreservation(ResolutionTestBase):
    """Frozen abstention categories are never touched."""

    def test_trailing_apostrophe_is_invalid_unit(self):
        # Step 1 precedes step 2: "sons\u2019" fails unit validity
        # (empty part after the apostrophe) before the apostrophe
        # check — the extension mirrors the frozen order.
        ext = self.extension({"son", "sons"})
        decision = ext.resolve_token("sons\u2019")
        self.assertEqual(decision["status"], "abstained-invalid-unit")
        self.assertNotIn("candidates_considered", decision)

    def test_internal_apostrophe_abstains(self):
        ext = self.extension({"lord"})
        decision = ext.resolve_token("Lord\u2019s")
        self.assertEqual(decision["status"], "abstained-apostrophe")
        self.assertNotIn("candidates_considered", decision)

    def test_invalid_units_abstain(self):
        ext = self.extension({"beth", "el"})
        for token in ("Beth\u2013el", "<divineName>Lord</divineName>",
                      "123", ""):
            decision = ext.resolve_token(token)
            self.assertEqual(decision["status"],
                             "abstained-invalid-unit", repr(token))

    def test_abstention_survives_attested_candidates(self):
        # Even with every conceivable candidate attested, a frozen
        # abstention category is never resolved by the extension.
        ext = self.extension({"son", "lord", "beth", "el", "she"})
        for token in ("sons\u2019", "Lord\u2019s", "Beth\u2013el"):
            self.assertNotEqual(
                ext.resolve_token(token)["status"], "resolved",
                token)


class TestAmbiguityPolicy(ResolutionTestBase):
    """Competing analyses abstain; none is forced."""

    def test_two_attested_candidates_abstain(self):
        # "cried": e-restoration "crie" AND ies/y "cry" are both
        # attested; the remainder "cri" is not. Ambiguity, recorded.
        ext = self.extension({"cry", "crie"})
        decision = ext.resolve_token("cried")
        self.assertEqual(decision["status"], "ambiguous")
        self.assertEqual(decision["competing_candidates"],
                         ["crie", "cry"])
        self.assertNotIn("candidate", decision)
        self.assertNotIn("lemma_id", decision)
        considered = {c["candidate"]: c["attestation"]
                      for c in decision["candidates_considered"]}
        self.assertEqual(considered["crie"], "exact")
        self.assertEqual(considered["cry"], "exact")
        self.assertIsNone(considered["cri"])

    def test_ambiguity_is_deterministic(self):
        ext = self.extension({"cry", "crie"})
        first = ext.resolve_token("cried")
        second = ext.resolve_token("cried")
        self.assertEqual(json.dumps(first, sort_keys=True),
                         json.dumps(second, sort_keys=True))


class TestDeterminismIdempotence(ResolutionTestBase):
    """Pure stage: same inputs -> byte-identical outputs."""

    BOOKS = {
        "BBB": [
            {"verse_id": "BBB.1.2", "position": 2,
             "surface": "The cities"},
            {"verse_id": "BBB.1.1", "position": 1,
             "surface": "city and sinned."},
            {"verse_id": "BBB.1.3", "position": 1, "surface": "",
             "empty": True},
        ],
        "AAA": [
            {"verse_id": "AAA.1.1", "position": 1,
             "surface": "shed Jews"},
        ],
    }
    SURFACES = {"city", "sin", "Jew", "she"}

    def test_resolve_token_is_stable(self):
        ext = self.extension(self.SURFACES)
        for token in ("Jews", "died", "sinned", "shed", "cities"):
            a = ext.resolve_token(token)
            b = ext.resolve_token(token)
            self.assertEqual(json.dumps(a, sort_keys=True),
                             json.dumps(b, sort_keys=True), token)

    def test_resolve_corpus_is_idempotent(self):
        ext = self.extension(self.SURFACES)
        first = ext.resolve_corpus(self.BOOKS)
        second = ext.resolve_corpus(self.BOOKS)
        self.assertEqual(json.dumps(first, sort_keys=True),
                         json.dumps(second, sort_keys=True))

    def test_iteration_order_is_sorted_and_empty_records_skipped(self):
        ext = self.extension(self.SURFACES)
        report = ext.resolve_corpus(self.BOOKS)
        provenance = [(d["book_id"], d["verse_id"],
                       d["word_position"], d["token_ordinal"])
                      for d in report["decisions"]]
        self.assertEqual(provenance, sorted(provenance))
        # AAA before BBB; BBB.1.1 before BBB.1.2; empty record
        # (BBB.1.3) contributes nothing.
        self.assertEqual(provenance[0], ("AAA", "AAA.1.1", 1, 1))
        self.assertEqual(provenance[-2], ("BBB", "BBB.1.2", 2, 1))
        self.assertEqual(provenance[-1], ("BBB", "BBB.1.2", 2, 2))
        self.assertNotIn("BBB.1.3",
                         [d["verse_id"] for d in report["decisions"]])

    def test_report_shape_has_no_volatile_fields(self):
        ext = self.extension(self.SURFACES)
        report = ext.resolve_corpus(self.BOOKS)
        self.assertEqual(set(report),
                         {"extension_id", "version", "summary",
                          "decisions"})
        self.assertEqual(report["extension_id"],
                         resolution.EXTENSION_ID)
        self.assertEqual(set(report["summary"]), {
            "tokens_evaluated", "frozen_mechanisms", "by_status",
            "resolved_occurrences", "distinct_resolved_tokens",
            "resolved_by_rule", "resolved_by_attestation_tier",
            "remaining_null_occurrences", "reconciles"})

    def test_synthetic_corpus_counts_and_reconciliation(self):
        ext = self.extension(self.SURFACES)
        report = ext.resolve_corpus(self.BOOKS)
        summary = report["summary"]
        self.assertTrue(summary["reconciles"])
        self.assertEqual(summary["tokens_evaluated"], 7)
        self.assertEqual(set(summary["by_status"]), {
            "excluded-false-friend", "not-eligible", "resolved"})
        self.assertEqual(summary["by_status"]["resolved"], 3)
        self.assertEqual(summary["by_status"]["not-eligible"], 3)
        self.assertEqual(summary["by_status"]["excluded-false-friend"], 1)
        self.assertEqual(summary["resolved_occurrences"], 3)
        self.assertEqual(summary["distinct_resolved_tokens"], 3)
        self.assertEqual(summary["frozen_mechanisms"],
                         {"default": 3, "unknown": 4})
        self.assertEqual(summary["remaining_null_occurrences"], 1)
        statuses = {(d["book_id"], d["token"]): d["status"]
                    for d in report["decisions"]}
        self.assertEqual(statuses[("AAA", "shed")],
                         "excluded-false-friend")
        self.assertEqual(statuses[("AAA", "Jews")], "resolved")
        self.assertEqual(statuses[("BBB", "cities")], "resolved")
        self.assertEqual(statuses[("BBB", "sinned")], "resolved")
        self.assertEqual(statuses[("BBB", "The")], "not-eligible")

    def test_corpus_surfaces_from_ir(self):
        surfaces = resolution.corpus_surfaces_from_ir(self.BOOKS)
        self.assertEqual(surfaces, {"The", "cities", "city", "and",
                                    "sinned", "shed", "Jews"})

    def test_build_extension_convenience(self):
        report = resolution.build_extension(self.BOOKS, self.contract)
        self.assertEqual(report["extension_id"],
                         resolution.EXTENSION_ID)
        self.assertEqual(report["summary"]["tokens_evaluated"], 7)

    def test_decision_audit_fields(self):
        ext = self.extension(self.SURFACES)
        report = ext.resolve_corpus(self.BOOKS)
        for d in report["decisions"]:
            for key in ("book_id", "verse_id", "word_position",
                        "token_ordinal", "token", "status",
                        "frozen_mechanism"):
                self.assertIn(key, d)
        resolved = [d for d in report["decisions"]
                    if d["status"] == "resolved"]
        for d in resolved:
            for key in ("rule", "transform", "candidate",
                        "lemma_surface", "lemma_id",
                        "attestation_tier", "evidence",
                        "candidates_considered", "frozen_suffix",
                        "frozen_remainder"):
                self.assertIn(key, d)


class TestFrozenInvariance(ResolutionTestBase):
    """The extension is additive: frozen paths stay byte-identical."""

    def _hashes(self):
        return {rel: hashlib.sha256((REPO / rel).read_bytes())
                .hexdigest() for rel in FROZEN_HASHES}

    def test_frozen_hashes_pinned_before_and_after(self):
        before = self._hashes()
        self.assertEqual(before, FROZEN_HASHES)
        ext = self.extension({"Jew", "die", "sin"})
        ext.resolve_token("Jews")
        ext.resolve_corpus({"A": [{"verse_id": "A.1.1", "position": 1,
                                   "surface": "Jews died sinned"}]})
        self.assertEqual(self._hashes(), FROZEN_HASHES)

    def test_contract_is_never_mutated(self):
        surfaces = {"Jew", "die", "sin", "cry"}
        contract = load_contract()
        tokens = ("Jews", "died", "sinned", "cried", "runs", "am",
                  "sons\u2019", "shed")
        before = [contract.derive(t, surfaces) for t in tokens]
        before_table = dict(contract.table)
        before_rules = json.dumps(contract.rules, sort_keys=True)
        ext = resolution.ResolutionExtension(contract, surfaces)
        for token in tokens:
            ext.resolve_token(token)
        ext.resolve_corpus({"A": [{"verse_id": "A.1.1", "position": 1,
                                   "surface": " ".join(tokens)}]})
        after = [contract.derive(t, surfaces) for t in tokens]
        self.assertEqual(before, after)
        self.assertEqual(contract.table, before_table)
        self.assertEqual(json.dumps(contract.rules, sort_keys=True),
                         before_rules)


class TestLemmaCompatibility(ResolutionTestBase):
    """Resolved decisions carry schema-compatible lemma references."""

    def test_lemma_reference_shape(self):
        ext = self.extension({"Jew", "die", "sin", "city", "branch"})
        for token in ("Jews", "died", "sinned", "cities", "branches"):
            decision = ext.resolve_token(token)
            self.assertEqual(decision["status"], "resolved", token)
            candidate = decision["candidate"]
            # Decision-2 representation: the lowercased base form.
            self.assertEqual(candidate, candidate.lower(), token)
            # NFC at construction (never re-normalized downstream).
            self.assertEqual(normalize.nfc(candidate), candidate,
                             token)
            self.assertTrue(
                decision["lemma_id"].startswith("lemma.eng."), token)
            self.assertEqual(
                decision["lemma_id"],
                morphemes.lemma_id("eng", candidate), token)


if __name__ == "__main__":
    unittest.main()
