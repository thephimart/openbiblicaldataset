"""Morpheme-entity layer: WLC 1:1 + C3 anchors + P1 extension,
SBLGNT 1:1, KJV derived morphemes, decision-2 lemma contract."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.obd import ids, ingest_kjv, ingest_morphgnt, \
    ingest_oshb, morphemes, translit
from scripts.tests import fixtures

REG = fixtures.registry()


def wlc_inputs():
    words, morphs, _stats = ingest_oshb.parse_book(
        fixtures.OSHB_TSA_VALID, REG, "TSA")
    return words, morphs


class TestWlcMorphemes(unittest.TestCase):
    def setUp(self):
        self.words, self.morphs = wlc_inputs()
        # No alignments -> no join-bearing words.
        self.w, self.m, self.l, self.obs = morphemes.build_family(
            "wlc", self.words, self.morphs, {})

    def test_one_entity_per_word(self):
        # Primary output morpheme population: one entity per word.
        self.assertEqual(len(self.m), len(self.words))
        self.assertEqual(len(self.w), 4)

    def test_single_segment_no_extension(self):
        singles = [m for m in self.m
                   if m["morpheme_id"] == "TSA.1.1.wlc.m1"]
        self.assertEqual(len(singles), 1)
        self.assertNotIn("x_obd_provenance", singles[0])

    def test_multi_segment_anchor_shape(self):
        # TSA.1.1 word 3 (בֵּ/ית) is multi-segment -> C3 anchor.
        anchor = [m for m in self.m
                  if m["morpheme_id"] == "TSA.1.1.wlc.m3"][0]
        ext = anchor["x_obd_provenance"]
        self.assertEqual(ext["derivation"],
                         "word-level-alignment-anchor")
        self.assertEqual(ext["summary"], morphemes.ANCHOR_SUMMARY)
        self.assertEqual(ext["word"], {
            "text_id": "wlc", "verse_id": "TSA.1.1",
            "word_position": 3, "surface": self.words[2]["surface"]})
        self.assertEqual(ext["native_segment_count"],
                         len(ext["native_segments"]))
        self.assertEqual([seg["morpheme_index"]
                          for seg in ext["native_segments"]], [1, 2])
        # Concatenation check (delegated spec §1.5 item 2).
        rejoined = "/".join(seg["surface"]
                            for seg in ext["native_segments"])
        self.assertEqual(rejoined, ext["word"]["surface"])
        # Surface is the verbatim whole word, not a segment.
        self.assertEqual(anchor["surface"], self.words[2]["surface"])
        self.assertEqual(ext["build_reference"], {
            "ir_family": "wlc-morphemes", "verse_id": "TSA.1.1",
            "word_position": 3})

    def test_anchor_count_observation(self):
        self.assertEqual(self.obs["c3_anchors"], 2)  # w3 + verse-1.2 w1

    def test_lemma_id_from_oshb_attribute(self):
        m1 = [m for m in self.m if m["morpheme_id"] == "TSA.1.1.wlc.m1"][0]
        self.assertEqual(m1["lemma_id"], "lemma.heb.b.1")
        ids_out = {l["lemma_id"] for l in self.l}
        # OSHB attribute class: b/1, 2, c/4, 3 -> deterministic IDs.
        self.assertEqual(ids_out, {"lemma.heb.b.1", "lemma.heb.2",
                                   "lemma.heb.c.4", "lemma.heb.3"})
        # Lemma entity shape: source-provided, gloss empty, no
        # strongs (never fabricated).
        ent = [l for l in self.l if l["lemma_id"] == "lemma.heb.b.1"][0]
        self.assertEqual(ent["language_id"], "heb")
        self.assertEqual(ent["gloss"], [])
        self.assertIsNone(ent["gloss_detail"])
        self.assertNotIn("strongs_id", ent)

    def test_join_bearing_null_lemma_hard_stop(self):
        # A T2-referenced multi-segment word without a lemma attribute
        # is a hard stop (delegated spec §1.6).
        words, morphs = wlc_inputs()
        for w in words:
            if w["position"] == 3 and w["verse_id"] == "TSA.1.1":
                w["lemma"] = None
        alignments = {"TSA.1.1": [{
            "tier": "T2",
            "source_refs": [{"source_id": "wlc", "position": 3}],
        }]}
        with self.assertRaises(morphemes.MorphemeError):
            morphemes.build_family("wlc", words, morphs, alignments)


class TestSblgntMorphemes(unittest.TestCase):
    def test_one_to_one_from_word_records(self):
        records, _stats = ingest_morphgnt.parse_file(
            fixtures.MORPHGNT_TSB, REG)
        # No frozen SBL transliterator -> fail-closed named dependency.
        with self.assertRaises(morphemes.MorphemeError):
            morphemes.build_family("sblgnt", records)

    def test_with_transliterator(self):
        records, _stats = ingest_morphgnt.parse_file(
            fixtures.MORPHGNT_TSB, REG)
        # Synthetic fixture transliterator (tests only — production
        # requires the frozen SBL asset).
        table = {
            "\u03b5\u1f36\u03bc\u03af": "eimi",
            "\u1f00\u03c1\u03c7\u03ae": "arche",
            "\u1f41": "ho",
            "\u03bb\u03cd\u03c9": "lyo",
        }
        w, m, l, obs = morphemes.build_family(
            "sblgnt", records, transliterator=table.get)
        self.assertEqual(len(w), len(records))
        self.assertEqual(len(m), len(records))
        self.assertEqual(m[0]["morpheme_id"], "TSB.1.1.sblgnt.m1")
        self.assertEqual(m[0]["position"], 1)
        self.assertEqual(m[0]["lemma_id"], "lemma.grc.eimi")
        by_id = {x["lemma_id"]: x for x in l}
        self.assertEqual(by_id["lemma.grc.eimi"]["surface"],
                         "\u03b5\u1f36\u03bc\u03af")
        self.assertNotIn("x_obd_provenance", m[0])


class TestEnglishLemmaContract(unittest.TestCase):
    def setUp(self):
        self.contract = morphemes.EnglishLemmaContract(
            table={"was": "was", "were": "were", "am": "be"},
            rules=[{"suffix": "s", "guards": ["his", "is", "this"],
                    "min_remainder": 2}])

    def test_table_mechanism(self):
        self.assertEqual(self.contract.derive("was", set()),
                         ("was", "table"))
        self.assertEqual(self.contract.derive("WAS", set()),
                         ("was", "table"))  # step 3 case

    def test_rule_plus_attestation(self):
        attested = {"god"}
        self.assertEqual(self.contract.derive("gods", attested),
                         ("god", "rule+attestation"))

    def test_attestation_gate_failure_is_unknown(self):
        # Not attested, not a table base: unknown, never forced.
        self.assertEqual(self.contract.derive("gods", set()),
                         (None, "unknown"))

    def test_guard_prevents_rule_then_default(self):
        # "his" is guarded: the rule does not apply; the token
        # proceeds to the default rule (guard != unknown).
        self.assertEqual(self.contract.derive("his", set()),
                         ("his", "default"))
        # Minimum-remainder block likewise proceeds to default.
        self.assertEqual(self.contract.derive("as", set()),
                         ("as", "default"))

    def test_default_rule(self):
        self.assertEqual(self.contract.derive("God", set()),
                         ("god", "default"))

    def test_unknown_conditions(self):
        # Step 1: unit validity (digits).
        self.assertEqual(self.contract.derive("abc123", set()),
                         (None, "unknown"))
        # Step 2: internal apostrophe (U+2019 and U+0027).
        self.assertEqual(self.contract.derive("don\u2019t", set()),
                         (None, "unknown"))
        self.assertEqual(self.contract.derive("god's", set()),
                         (None, "unknown"))

    def test_missing_frozen_asset_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(
                    morphemes.EnglishLemmaContractError):
                morphemes.EnglishLemmaContract.load(
                    str(Path(tmp) / "missing-table.json"),
                    str(Path(tmp) / "missing-rules.json"))


class TestKjvDerivedMorphemes(unittest.TestCase):
    def setUp(self):
        self.kjv = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA,
                                             "Tsa", "TSA")
        self.contract = morphemes.EnglishLemmaContract(
            table={"don": "do"}, rules=[])
        self.surfaces = {"In", "the", "beginning", "God", "said",
                         "don\u2019t"}

    def test_derivation_and_positions(self):
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        # Word entities mirror source elements (6).
        self.assertEqual(len(w), 6)
        # Derived morphemes: verse 1.1 -> In(1), the(2), beginning(3),
        # God(4); empty element -> none; said(5); verse 1.2 -> don't(1).
        self.assertEqual(len(m), 6)
        self.assertEqual([x["position"] for x in m
                          if x["verse_id"] == "TSA.1.1"], [1, 2, 3, 4, 5])
        self.assertEqual([x["position"] for x in m
                          if x["verse_id"] == "TSA.1.2"], [1])

    def test_empty_element_creates_nothing(self):
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        self.assertEqual(obs["empty_elements"], 1)
        # No morpheme references the empty element's word.
        empty_word = "TSA.1.1.kjv1769.w3"
        self.assertFalse(any(x["word_id"] == empty_word for x in m))

    def test_split_marker_uniform(self):
        # The x-split element derives exactly its orthographic words;
        # the marker creates no additional morphemes.
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        god = [x for x in m if x["surface"] == "God"]
        self.assertEqual(len(god), 1)
        self.assertEqual(god[0]["position_in_word"], 1)
        self.assertEqual(god[0]["word_id"], "TSA.1.1.kjv1769.w4")

    def test_u2019_surface_verbatim(self):
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        dont = [x for x in m if x["verse_id"] == "TSA.1.2"][0]
        self.assertEqual(dont["surface"], "don\u2019t")
        # Internal apostrophe -> unknown -> null lemma_id (evidence
        # statement, never a defect).
        self.assertIsNone(dont["lemma_id"])

    def test_lemma_mechanisms_reported(self):
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        # Fixture tokens: plain forms -> default; "don't" -> unknown
        # (internal apostrophe). No fixture token hits the table.
        self.assertIn("default", obs["lemma_mechanisms"])
        self.assertIn("unknown", obs["lemma_mechanisms"])
        self.assertNotIn("table", obs["lemma_mechanisms"])
        # Unknown lemma_id is null on the morpheme; no Lemma entity.
        dont = [x for x in m if x["verse_id"] == "TSA.1.2"][0]
        self.assertIsNone(dont["lemma_id"])
        self.assertFalse(any(x["surface"] == "don\u2019t" for x in l))

    def test_requires_contract(self):
        with self.assertRaises(morphemes.MorphemeError):
            morphemes.build_family("kjv1769", self.kjv)

    def test_no_extension_on_kjv_morphemes(self):
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        self.assertFalse(any("x_obd_provenance" in x for x in m))


class TestKjvAdditiveStack(unittest.TestCase):
    """The approved additive emission stack (owner-authorized
    2026-12-28) consulted when the frozen contract leaves a token
    unknown. The stack's by_token shape is exactly what
    ``unresolved.build_resolution_stack`` returns; here a synthetic
    stack pins the emission-side contract: additive resolutions get
    Lemma entities (so morpheme lemma_id references stay valid),
    frozen results are never overridden, and an absent/empty stack is
    byte-identical to the frozen-only behavior."""

    def setUp(self):
        self.kjv = ingest_kjv.parse_raw_book(fixtures.KJV_RAW_TSA,
                                             "Tsa", "TSA")
        self.contract = morphemes.EnglishLemmaContract(
            table={"don": "do"}, rules=[])
        self.surfaces = {"In", "the", "beginning", "God", "said",
                         "don\u2019t"}

    def _stack(self, entries):
        return {"by_token": entries, "summary": {}, "decisions": [],
                "dispositions": []}

    def _entry(self, surface, tier="mechanism", mechanism="M2",
               chain=None):
        return {"lemma_surface": surface,
                "lemma_id": morphemes.lemma_id("eng", surface),
                "tier": tier, "mechanism": mechanism,
                "chain": chain or [tier], "adjudication_class": None}

    def test_additive_entry_resolves_frozen_unknown(self):
        # "don’t" is the fixture's frozen-unknown token (internal
        # apostrophe). With the stack it derives additively; the
        # additive counts land in their own observation key and the
        # frozen-only mechanism counts stay untouched.
        stack = self._stack({"don’t": self._entry("do")})
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces, additive_stack=stack)
        dont = [x for x in m if x["verse_id"] == "TSA.1.2"][0]
        self.assertEqual(dont["lemma_id"],
                         morphemes.lemma_id("eng", "do"))
        self.assertIn("mechanism:M2", obs["additive_mechanisms"])
        self.assertEqual(obs["lemma_mechanisms"].get("unknown", 0), 1)
        # The additive base gets a Lemma entity: every emitted
        # morpheme lemma_id reference must resolve (validator rule).
        self.assertTrue(any(x["lemma_id"] == dont["lemma_id"]
                            for x in l))

    def test_additive_entry_never_overrides_frozen(self):
        # "God" is frozen-resolved (default -> "god"). A stack entry
        # for the same token must be ignored.
        stack = self._stack({"God": self._entry("deity")})
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces, additive_stack=stack)
        god = [x for x in m if x["surface"] == "God"][0]
        self.assertEqual(god["lemma_id"],
                         morphemes.lemma_id("eng", "god"))
        self.assertEqual(obs["additive_mechanisms"], {})

    def test_absent_or_empty_stack_is_frozen_only(self):
        base = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces)
        empty = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces,
            additive_stack={"by_token": {}})
        self.assertEqual(base[0], empty[0])
        self.assertEqual(base[1], empty[1])
        self.assertEqual(base[2], empty[2])
        self.assertEqual(empty[3]["lemma_mechanisms"],
                         base[3]["lemma_mechanisms"])

    def test_unknown_token_outside_stack_keeps_null(self):
        # A stack that does not cover a frozen-unknown token leaves
        # the honest null (protected/pending/judgment/abstained
        # tokens get no entry by design).
        stack = self._stack({})
        w, m, l, obs = morphemes.build_family(
            "kjv1769", self.kjv, english_contract=self.contract,
            corpus_surfaces=self.surfaces, additive_stack=stack)
        dont = [x for x in m if x["verse_id"] == "TSA.1.2"][0]
        self.assertIsNone(dont["lemma_id"])


class TestAlwaysGuardAmendment(unittest.TestCase):
    """Owner decision (always lemma): 'always' is guarded in the -s
    rule, so the dominant KJV adverb keeps its lexical form via the
    U1 default instead of merging into the archaic variant 'alway'
    (approved 2026-12-29; asset version 39fed9e9... -> a23b21d8...).
    Neighboring derivations are pinned unchanged."""

    @classmethod
    def setUpClass(cls):
        repo = Path(__file__).resolve().parents[2]
        cls.contract = morphemes.EnglishLemmaContract.load(
            repo / "scripts/obd/assets/proposed-table.json",
            repo / "scripts/obd/assets/proposed-rules.json")

    def test_always_retains_lexical_form(self):
        # The exact failure this amendment corrects: before the
        # guard, always -> ('alway', 'rule+attestation'). After:
        # guard hit -> default (U1 option i: lowercased surface).
        # 'alway' stays attested by its own 23 corpus occurrences.
        attested = {"alway"}
        self.assertEqual(
            self.contract.derive("always", attested),
            ("always", "default"))
        self.assertEqual(
            self.contract.derive("Always", attested),
            ("always", "default"))  # step 3 case folding

    def test_alway_unchanged(self):
        # The archaic variant keeps its own default derivation.
        self.assertEqual(
            self.contract.derive("alway", {"alway"}),
            ("alway", "default"))
        self.assertEqual(
            self.contract.derive("Alway", {"alway"}),
            ("alway", "default"))

    def test_neighboring_guarded_forms_unchanged(self):
        # Existing guards keep realizing the U1 default.
        for token in ("thus", "yes", "news", "themselves",
                      "according", "righteousness", "witness"):
            self.assertEqual(self.contract.derive(token, set()),
                             (token, "default"), token)

    def test_s_rule_still_derives_inflected_tokens(self):
        # Guard membership is per-token: adding 'always' must not
        # affect the rule's behavior on other tokens (verified
        # 2026-12-29 over the full corpus: exactly the 61
        # always/Always tokens change, nothing else).
        self.assertEqual(
            self.contract.derive("hymns", {"hymn"}),
            ("hymn", "rule+attestation"))
        self.assertEqual(
            self.contract.derive("psalms", {"psalm"}),
            ("psalm", "rule+attestation"))
        # Attestation-gate failure remains unknown, never forced.
        self.assertEqual(
            self.contract.derive("hymns", set()),
            (None, "unknown"))


class TestHebrewLemmaTypeEncoding(unittest.TestCase):
    """Owner-approved 2026-12-29 (decision ``heb-lemma-type-encoding``):
    OSHB lemma-type markers — the source's trailing '+' convention and
    the letter suffixes — are source-retained distinctions (upstream
    morphhb classifies both as strippable lemma types). Hebrew lemma
    ids apply the documented charset rule (non-alphanumeric runs -> a
    single '.') without the leading/trailing-dot trim, so '6914+' and
    '6914' stay distinct. The Act C build-A S3 hard stop (188
    colliding ids) is thereby resolved. Every other identity path —
    Greek, English (including the E3 preserved-form identity), the
    shared sanitizer default, the transliteration field — is pinned
    unchanged."""

    # -- the corrected behavior -------------------------------------------

    def test_plus_suffixed_lemma_is_distinct(self):
        # The exact Act C build-A failure: both attributes encoded to
        # lemma.heb.6914 and the S3 lemma merge hard-stopped.
        self.assertEqual(morphemes.lemma_id("heb", "6914"),
                         "lemma.heb.6914")
        self.assertEqual(morphemes.lemma_id("heb", "6914+"),
                         "lemma.heb.6914.")
        self.assertNotEqual(morphemes.lemma_id("heb", "6914"),
                            morphemes.lemma_id("heb", "6914+"))

    def test_plus_suffixed_prefixed_lemma_is_distinct(self):
        # Prefixed forms (conjunction/preverb composition) keep the
        # same distinction (measured collisions: c/6214, l/4648,
        # m/6307).
        self.assertEqual(morphemes.lemma_id("heb", "c/b/6914+"),
                         "lemma.heb.c.b.6914.")
        self.assertNotEqual(morphemes.lemma_id("heb", "c/b/6914"),
                            morphemes.lemma_id("heb", "c/b/6914+"))

    # -- unchanged behavior (pinned) --------------------------------------

    def test_letter_type_interior_dot_unchanged(self):
        # The source's letter-type convention already received an
        # interior dot; it must not change.
        self.assertEqual(morphemes.lemma_id("heb", "1254 a"),
                         "lemma.heb.1254.a")
        self.assertEqual(morphemes.lemma_id("heb", "3588 a"),
                         "lemma.heb.3588.a")

    def test_plain_and_prefixed_unchanged(self):
        self.assertEqual(morphemes.lemma_id("heb", "430"),
                         "lemma.heb.430")
        self.assertEqual(morphemes.lemma_id("heb", "b/7225"),
                         "lemma.heb.b.7225")

    def test_english_path_unchanged(self):
        # Decision-2 lowercased base form; the E3 preserved-form
        # identity (en dash retained verbatim in the lemma identity)
        # relies on the existing sanitizer and must not change.
        self.assertEqual(morphemes.lemma_id("eng", "always"),
                         "lemma.eng.always")
        self.assertEqual(morphemes.lemma_id("eng", "beth\u2013el"),
                         "lemma.eng.beth.el")

    def test_shared_sanitizer_default_unchanged(self):
        # trim stays the default for every existing caller.
        self.assertEqual(ids.sanitize_id_component("6914+"), "6914")
        self.assertEqual(ids.sanitize_id_component("  x  y "), "x.y")
        self.assertEqual(ids.sanitize_id_component("a..b"), "a.b")

    def test_greek_path_unchanged(self):
        # The frozen transliterator's outputs encode as before.
        lid = morphemes.greek_lemma_id("λόγος",
                                       translit.greek_transliterate)
        self.assertEqual(lid, "lemma.grc.logos")


if __name__ == "__main__":
    unittest.main()