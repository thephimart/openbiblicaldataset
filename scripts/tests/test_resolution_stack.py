"""Resolution-stack integration tests (owner-authorized 2026-12-28:
bounded canonical English lemma emission integration).

Pins the emission-side stack contract
(``unresolved.build_resolution_stack``):

- precedence: frozen Decision-2 (never overridden; frozen tokens
  never enter the stack) > additive deterministic extension (unique
  attested candidate) > class-gated mechanism dispositions;
- protected false-friend exclusions, deferred en-dash names,
  scholarly judgment, and every abstention produce NO entry —
  emission preserves the honest null; a lemma is never manufactured;
- the population definition: only the four adjudicated extension
  statuses reach the mechanism tier (extension-level ambiguous and
  no-rule abstentions never do — one mechanism must not override a
  stronger abstention from another tier);
- determinism (same inputs → byte-identical output);
- the M2-C note-required safeguard runs before any mechanism
  consumes the adjudications;
- summary reconciliation (every corpus occurrence carries exactly
  one stack outcome).

Hermetic: the real frozen contract assets and the real adjudication
asset (pinned for integrity, as in test_unresolved.py); synthetic
corpus and surfaces. No lexicon is needed for the pinned tokens —
``lexicon=None`` disables the M3 tier exactly as the pre-approval
mechanism stage behaves.
"""

import json
import unittest
from pathlib import Path

from scripts.obd import unresolved
from scripts.obd.morphemes import EnglishLemmaContract, lemma_id

REPO = Path(__file__).resolve().parents[2]
TABLE = REPO / "scripts/obd/assets/proposed-table.json"
RULES = REPO / "scripts/obd/assets/proposed-rules.json"
ADJUDICATIONS = (REPO / "scripts/obd/assets"
                 / "unresolved-adjudications.json")

# Synthetic attestation surfaces. "love" backs the extension's
# e-restoration for "loved" (the frozen remainder "lov" stays
# unattested, so the frozen contract abstains). "holiness"
# self-attests the M2 mechanical identity (the stem "holines" stays
# unattested, so the uniqueness guard holds). "god" attests the
# frozen default for "God".
SURFACES = {"love", "holiness", "god"}


def book(records):
    return {"TSA": records}


def rec(position, surface, verse="TSA.1.1"):
    return {"verse_id": verse, "position": position,
            "surface": surface, "normalized": surface.lower(),
            "empty": False}


class TestResolutionStack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = EnglishLemmaContract.load(TABLE, RULES)
        cls.adj = unresolved.load_adjudications(ADJUDICATIONS)

    def stack(self, records, adjudications=None):
        return unresolved.build_resolution_stack(
            book(records), self.contract, SURFACES,
            adjudications if adjudications is not None else self.adj)

    # -- precedence ---------------------------------------------------

    def test_frozen_tokens_never_enter_the_stack(self):
        # "abode" (irregular table) and "God" (default) are frozen
        # resolutions; the stack must not carry them, and they are
        # not population occurrences.
        s = self.stack([rec(1, "abode"), rec(2, "God")])
        self.assertNotIn("abode", s["by_token"])
        self.assertNotIn("God", s["by_token"])
        self.assertEqual(s["summary"]["corpus_occurrences"], 2)
        self.assertEqual(s["summary"]["population_occurrences"], 0)

    def test_extension_tier_resolves_unique_attested_candidate(self):
        s = self.stack([rec(1, "loved")])
        entry = s["by_token"].get("loved")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["tier"], "extension")
        self.assertEqual(entry["lemma_surface"], "love")
        self.assertEqual(entry["lemma_id"], lemma_id("eng", "love"))
        self.assertEqual(entry["mechanism"], "ed+e-restoration")

    def test_mechanism_tier_identity_disposition(self):
        # "holiness": frozen unknown (s-rule remainder unattested),
        # extension no-evidence, M2 mechanical identity with the
        # uniqueness guard holding (stem "holines" unattested).
        s = self.stack([rec(1, "holiness")])
        entry = s["by_token"].get("holiness")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["tier"], "mechanism")
        self.assertEqual(entry["mechanism"], "M2")
        self.assertEqual(entry["lemma_surface"], "holiness")
        self.assertEqual(entry["lemma_id"],
                         lemma_id("eng", "holiness"))
        self.assertEqual(entry["adjudication_class"], "BASE_FORM_NESS")

    def test_protected_pending_judgment_produce_no_entry(self):
        # "wandereth": a judgment-class token outside the bounded M8
        # inventory (the real asset's judgment residual was fully
        # dispositioned 2026-12-28; this pins the M7 no-entry
        # contract for tokens M8 does not cover).
        adj = dict(self.adj)
        adj["wandereth"] = {"class": "AMBIGUOUS_JUDGMENT",
                            "occurrences": 1, "note": "synthetic"}
        s = self.stack([rec(1, "Annas"),      # protected false friend
                        rec(2, "wandereth"),  # M7 scholarly judgment
                        rec(3, "God-ward")],  # M5b normalization pending
                       adjudications=adj)
        for tok in ("Annas", "wandereth", "God-ward"):
            self.assertNotIn(tok, s["by_token"], tok)
        # Every occurrence was dispositioned exactly once.
        mech = s["summary"]["mechanism_summary"]
        self.assertEqual(mech["population_occurrences"], 3)
        self.assertTrue(mech["reconciles"])
        self.assertEqual(mech["by_status"], {
            "excluded-false-friend": 1,
            "pending-normalization-policy": 1,
            "requires-scholarly-judgment": 1})

    def test_endash_name_produces_mechanism_entry(self):
        # E3 (2026-12-28): en-dash names now resolve through M4e and
        # reach the mechanism tier with the en dash preserved. The
        # gate is the corpus-surface evidence gate, so the surface
        # set must attest the name (as the real corpus does).
        s = unresolved.build_resolution_stack(
            book([rec(1, "Beth–el")]), self.contract,
            SURFACES | {"Beth–el"}, self.adj)
        entry = s["by_token"].get("Beth–el")
        self.assertIsNotNone(entry)
        self.assertEqual(entry["tier"], "mechanism")
        self.assertEqual(entry["mechanism"], "M4e")
        self.assertEqual(entry["lemma_surface"], "beth–el")
        self.assertEqual(entry["lemma_id"], lemma_id("eng", "beth–el"))

    # -- population definition ------------------------------------------

    def test_population_definition(self):
        # Only the four adjudicated statuses reach the mechanism
        # tier; extension-level ambiguous and no-rule abstentions
        # never do.
        self.assertEqual(unresolved.RESOLUTION_POPULATION_STATUSES,
                         frozenset({"no-evidence",
                                    "abstained-apostrophe",
                                    "abstained-invalid-unit",
                                    "excluded-false-friend"}))

    # -- determinism and safeguards --------------------------------------

    def test_determinism(self):
        records = [rec(1, "loved"), rec(2, "holiness"),
                   rec(3, "Annas"), rec(4, "abode"),
                   rec(5, "Beth–el")]
        a = self.stack(records)
        b = self.stack(records)
        self.assertEqual(json.dumps(a, sort_keys=True),
                         json.dumps(b, sort_keys=True))

    def test_note_gate_runs_before_mechanisms(self):
        bad = {"tok": {"class": "BASE_FORM_ED", "occurrences": 1,
                       "note": ""}}
        with self.assertRaises(ValueError):
            self.stack([rec(1, "loved")], adjudications=bad)

    def test_summary_counts_reconcile(self):
        s = self.stack([rec(1, "loved"), rec(2, "holiness"),
                        rec(3, "Annas")])
        summary = s["summary"]
        self.assertEqual(summary["corpus_occurrences"], 3)
        self.assertEqual(summary["population_occurrences"], 2)
        self.assertEqual(len(s["decisions"]), 2)
        self.assertEqual(len(s["dispositions"]), 2)
        self.assertEqual(summary["stack_resolved_tokens"], 2)
        self.assertEqual(summary["stack_resolved_by_tier"],
                         {"extension": 1, "mechanism": 1})
        # The audit records carry the per-occurrence context.
        for d in s["dispositions"]:
            self.assertIn("verse_id", d)
            self.assertIn("mechanism", d)


if __name__ == "__main__":
    unittest.main()
