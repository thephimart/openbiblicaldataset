"""Build-manifest skeleton — the field-by-field contract of design
§3.6 / Appendix M (fully enumerated; no structural elisions).

Global rules: every field required and non-null unless stated. The
skeleton carries the filed baseline values ([E]) where the design
fixes them and the declared ``<RUNTIME-…>`` placeholder convention
for values only a build run can produce. The harness verifies every
filed checksum against the asset store at build start (S0); a
mismatch aborts before parsing (hard stop 4 class).
"""

import copy

RUNTIME = "<RUNTIME>"

# Verification-pin namespaces (final-audit F-3): ``_verification_pins``
# keys are declared-root-relative. Bare keys resolve against the
# asset store (corpus inputs); ``repo:``-prefixed keys resolve against
# the project repo (repo-local build inputs, e.g. the M3 external
# lexicon). The namespace is explicit in the manifest — a pin never
# guesses its root.
REPO_PIN_PREFIX = "repo:"

# Dataset license election (license-model decision 2026-08-07): the
# repository code is MIT; the derived structural dataset is released
# under CC BY-SA 4.0. Declared in BOTH the builder descriptor (this
# manifest) and the emitted dataset descriptor (core/dataset.json, via
# emit.finalize_dataset) so the dataset self-declares its license
# in-band. Single source of truth for the election.
DATASET_LICENSE = "CC BY-SA 4.0"

# Filed baselines (design Appendix M; asset-store pins).
BASELINES = {
    "ir_representation_version": "obd-ir-1",
    "book_registry": {
        "path": "data/core/books.json",
        "sha256": "e2494050c95405f7254789d7acdd586c5614e83f673119ac5a5dff8695f55890",
    },
    "source_pins": {
        "morphgnt_sha256sums_file": "085998e9ffed01ed4b9e33c7de7839ee0cacb9012eacbc383b02f473c3d9d194",
        "kjv_module_zip": "873815aa4b4123025616d1f41eae75f412111275f4c3884e36f92d4f46dcba1d",
        "oshb_zip": "02f8711a4bd6ee322e7009beae158a51a63ca61ec4e90250ae261149c616c399",
        "strongs_greek_xml": "91474213b208a4e487d35f85c10e5c90737acc69082dad15dec5431406003545",
    },
    "corpus_baselines": {
        "morphgnt": {"books": 27, "verses": 7927, "words": 137554},
        "kjv1769": {"books": 66, "verses": 31102, "words": 355426,
                    "empty_words": 6331, "split_words": 7729,
                    "u2019_surfaces": 1986},
        "wlc": {"books": 39, "verses": 23213, "words": 305507,
                "morphemes": 469439, "note_elements_excluded": 4499,
                "note_words_excluded": 1278, "w_with_children": 11},
        "lexical": {"entries": 5624, "no_headword": 101},
    },
}

RECORD_FAMILIES = {
    "sblgnt": {"path_pattern": "sblgnt/<BOOK_ID>.json",
               "origin": "source-derived", "partitioning": "per book"},
    "kjv1769": {"path_pattern": "kjv1769/<BOOK_ID>.json",
                "origin": "source-derived", "partitioning": "per book"},
    "wlc": {"path_pattern": "wlc/<BOOK_ID>.{words,morphemes}.json",
            "origin": "source-derived", "partitioning": "per book"},
    "lexical": {"path_pattern": "lexical/strongs-greek.json",
                "origin": "source-derived", "partitioning": "single set"},
    "alignments": {"path_pattern": "alignments/<family>/<BOOK_ID>.json",
                   "origin": "pipeline-derived",
                   "partitioning": "per family per book"},
}

ALIGNMENT_FAMILIES = ("wlc-kjv1769", "sblgnt-kjv1769")

Q9_FIXING_RECORD_PATH = "state/q9-tier-confidence-fixing-record.md"


def manifest_skeleton(script_paths=None, morphgnt_files=None):
    """Build the manifest skeleton.

    ``script_paths``: executed-script relative paths (checksums are
    RUNTIME until the committed-code provenance step fills them).
    ``morphgnt_files``: the 27 per-book file names (checksums filled
    from the asset store at build time; RUNTIME here).
    """
    script_paths = script_paths or []
    morphgnt_files = morphgnt_files or []
    return {
        "ir_representation_version": BASELINES["ir_representation_version"],
        "dataset_license": DATASET_LICENSE,
        "generated_by": {
            "project_repo_commit": "<RUNTIME-40hex-of-clean-checkout>",
            "branch": "full-build-v1.0",
            "version_file": "<RUNTIME-VERSION-file-value>",
            "scripts": [
                {"path": p, "sha256": "<RUNTIME-64hex>"} for p in script_paths
            ],
            "python": "<RUNTIME-python-version>",
            "diatheke": "<RUNTIME-diatheke-version>",
            "sword": "<RUNTIME-sword-version>",
        },
        "book_registry": dict(BASELINES["book_registry"],
                              commit="<RUNTIME-40hex>"),
        "sources": {
            "sblgnt": {
                "role": "verse-scoped NT (Greek) source",
                "upstream": "MorphGNT (SBLGNT Edition) v6.12, James "
                            "Tauber, commit "
                            "aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d",
                "bodies": "asset store morphgnt/ (27 per-book files)",
                "file_sha256": {f: "<RUNTIME-64hex>" for f in morphgnt_files},
                "sha256sums_file_sha256":
                    BASELINES["source_pins"]["morphgnt_sha256sums_file"],
                "retrieved": {f: "<RUNTIME-ISO-date>" for f in morphgnt_files},
                "checksum_verification": "<RUNTIME-input-verification>",
            },
            "kjv1769": {
                "role": "verse-scoped English source",
                "upstream": "CrossWire SWORD module KJV v3.1, King James "
                            "Version (1769) with Strong's numbers",
                "module_body": {
                    "path": "asset store kjv1769/KJV.zip",
                    "sha256": BASELINES["source_pins"]["kjv_module_zip"],
                    "retrieved": "<RUNTIME-ISO-date>",
                },
                "acquisition": "book-addressed plain bare-book diatheke "
                               "calls; request-level raw acquisition cache "
                               "under the build directory",
                "acquisition_cache": {
                    "location": "build-cache/acquisition/kjv1769.json",
                    "entry_count": "<RUNTIME-entry-count>",
                },
            },
            "wlc": {
                "role": "verse-scoped OT (Hebrew) source",
                "upstream": "OSHB v2.2, Open Scriptures Project "
                            "(github.com/openscriptures/morphhb, release "
                            "v.2.2); base text WLC",
                "bodies": "asset store oshb/OSHB-v.2.2.zip",
                "sha256": BASELINES["source_pins"]["oshb_zip"],
                "retrieved": "<RUNTIME-ISO-date>",
            },
            "strongs-dictionary-xml": {
                "role": "lexical source (Greek)",
                "upstream": "Strong's Greek Dictionary v1.9, "
                            "github.com/morphgnt/strongs-dictionary-xml, "
                            "commit dd6758b82f46b620804a8ea677d715844679eea1",
                "bodies": "asset store "
                          "strongs-dictionary-xml/strongsgreek.xml",
                "sha256": BASELINES["source_pins"]["strongs_greek_xml"],
                "retrieved": "<RUNTIME-ISO-date>",
            },
            "strongshebrew": {
                "role": "lexical source (Hebrew)",
                "consumed": False,
                "note": "excluded from v1 production consumption per DR-4; "
                        "admission is a named future decision",
            },
        },
        "configuration": {
            "normalization_rules": {
                "sblgnt": "deaccent (decision-3-validated implementation): "
                          "NFC; canonicalize U+02BC and U+2019 to U+0027 "
                          "in the normalized comparison key only (surfaces "
                          "unchanged); NFD; strip all combining characters; "
                          "lowercase. Serialized files are NFC per the "
                          "serialization rule.",
                "wlc": "NFC + strip cantillation/vowel points "
                       "(U+0591-U+05BD, U+05BF, U+05C1-U+05C2, "
                       "U+05C4-U+05C5, U+05C7); retain consonants, maqaf, "
                       "other marks (documented per spec/normalization.md)",
                "kjv1769": "lowercase only; ASCII folding deliberately NOT "
                           "applied (decision-2 U+2019 finding; surfaces "
                           "keep original orthography)",
            },
            "serialization": "UTF-8, LF, NFC, deterministic key order, no "
                             "timestamps (byte-identical reproduction "
                             "required)",
            "retry": {"count": 3, "backoff": "exponential base 2, capped 60s"},
            "lemma_tr_policy": "excluded per design item 8: the module's "
                               "plain output embeds lemma.TR in savlm; it "
                               "is never consumed or stored as IR",
            "alignment": {
                "tier_confidence_mapping":
                    Q9_FIXING_RECORD_PATH + " (owner-approved fixing "
                    "record per design §8.1; required before S2 execution)",
                "candidate_rules": "<RUNTIME-candidate-rule-source@sha256>",
            },
        },
        "record_families": copy.deepcopy(RECORD_FAMILIES),
        "record_counts": {
            "morphgnt": {"books": "<RUNTIME>", "verses": "<RUNTIME>",
                         "words": "<RUNTIME>", "malformed_lines": 0},
            "kjv1769": {"books": "<RUNTIME>", "verses": "<RUNTIME>",
                        "words": "<RUNTIME>", "empty_words": "<RUNTIME>",
                        "split_words": "<RUNTIME>",
                        "u2019_surfaces": "<RUNTIME>",
                        "crosscheck_verse_mismatches": "<RUNTIME>"},
            "wlc": {"books": "<RUNTIME>", "verses": "<RUNTIME>",
                    "words": "<RUNTIME>", "morphemes": "<RUNTIME>",
                    "note_elements_excluded": "<RUNTIME>",
                    "note_words_excluded": "<RUNTIME>",
                    "missing_lemma": "<RUNTIME>",
                    "w_with_children": "<RUNTIME>",
                    "seg_types": {"<seg-type>": "<RUNTIME>"}},
            "lexical": {"entries": "<RUNTIME>",
                        "headword_bearing": "<RUNTIME>",
                        "no_headword": "<RUNTIME>"},
            "alignments": {
                fam: {"records": "<RUNTIME>", "t1": "<RUNTIME>",
                      "t2": "<RUNTIME>", "t2_groups": "<RUNTIME>",
                      "t3": "<RUNTIME>"}
                for fam in ALIGNMENT_FAMILIES
            },
        },
        "absence_statistics": {
            "kind1": {
                src: {"expected_books": "<RUNTIME>",
                      "observed_books": "<RUNTIME>",
                      "expected_verses": "<RUNTIME>",
                      "observed_verses": "<RUNTIME>",
                      "missing": [], "unexpected": [],
                      "versemap_bounded": src == "wlc"}
                for src in ("sblgnt", "kjv1769", "wlc", "lexical")
            },
            "kind2": {
                "sblgnt": {},
                "kjv1769": {"empty_elements": "<RUNTIME>",
                            "untagged_elements": "<RUNTIME>"},
                "wlc": {"null_lemma_elements": "<RUNTIME>"},
                "lexical": {"no_headword_entries": "<RUNTIME>"},
            },
            "kind3": 0,
        },
    }


# The complete top-level and nested contract field paths (structural
# completeness check — Appendix M: "Every field of the §3.5 contract
# is present and structurally complete").
_REQUIRED_PATHS = [
    "ir_representation_version",
    "dataset_license",
    "generated_by.project_repo_commit", "generated_by.branch",
    "generated_by.version_file", "generated_by.scripts",
    "generated_by.python", "generated_by.diatheke", "generated_by.sword",
    "book_registry.path", "book_registry.commit", "book_registry.sha256",
    "sources.sblgnt.role", "sources.sblgnt.upstream",
    "sources.sblgnt.bodies", "sources.sblgnt.file_sha256",
    "sources.sblgnt.sha256sums_file_sha256", "sources.sblgnt.retrieved",
    "sources.sblgnt.checksum_verification",
    "sources.kjv1769.role", "sources.kjv1769.upstream",
    "sources.kjv1769.module_body.path", "sources.kjv1769.module_body.sha256",
    "sources.kjv1769.module_body.retrieved", "sources.kjv1769.acquisition",
    "sources.kjv1769.acquisition_cache.location",
    "sources.kjv1769.acquisition_cache.entry_count",
    "sources.wlc.role", "sources.wlc.upstream", "sources.wlc.bodies",
    "sources.wlc.sha256", "sources.wlc.retrieved",
    "sources.strongs-dictionary-xml.role",
    "sources.strongs-dictionary-xml.upstream",
    "sources.strongs-dictionary-xml.bodies",
    "sources.strongs-dictionary-xml.sha256",
    "sources.strongs-dictionary-xml.retrieved",
    "sources.strongshebrew.role", "sources.strongshebrew.consumed",
    "sources.strongshebrew.note",
    "configuration.normalization_rules.sblgnt",
    "configuration.normalization_rules.wlc",
    "configuration.normalization_rules.kjv1769",
    "configuration.serialization", "configuration.retry.count",
    "configuration.retry.backoff", "configuration.lemma_tr_policy",
    "configuration.alignment.tier_confidence_mapping",
    "configuration.alignment.candidate_rules",
    "record_counts.morphgnt.books", "record_counts.morphgnt.verses",
    "record_counts.morphgnt.words", "record_counts.morphgnt.malformed_lines",
    "record_counts.kjv1769.books", "record_counts.kjv1769.verses",
    "record_counts.kjv1769.words", "record_counts.kjv1769.empty_words",
    "record_counts.kjv1769.split_words",
    "record_counts.kjv1769.u2019_surfaces",
    "record_counts.kjv1769.crosscheck_verse_mismatches",
    "record_counts.wlc.books", "record_counts.wlc.verses",
    "record_counts.wlc.words", "record_counts.wlc.morphemes",
    "record_counts.wlc.note_elements_excluded",
    "record_counts.wlc.note_words_excluded", "record_counts.wlc.missing_lemma",
    "record_counts.wlc.w_with_children", "record_counts.wlc.seg_types",
    "record_counts.lexical.entries", "record_counts.lexical.headword_bearing",
    "record_counts.lexical.no_headword",
    "absence_statistics.kind1.sblgnt.expected_books",
    "absence_statistics.kind1.sblgnt.observed_books",
    "absence_statistics.kind1.sblgnt.expected_verses",
    "absence_statistics.kind1.sblgnt.observed_verses",
    "absence_statistics.kind1.sblgnt.missing",
    "absence_statistics.kind1.sblgnt.unexpected",
    "absence_statistics.kind1.sblgnt.versemap_bounded",
    "absence_statistics.kind1.kjv1769.expected_books",
    "absence_statistics.kind2.kjv1769.empty_elements",
    "absence_statistics.kind2.kjv1769.untagged_elements",
    "absence_statistics.kind2.wlc.null_lemma_elements",
    "absence_statistics.kind2.lexical.no_headword_entries",
    "absence_statistics.kind3",
]

for _fam in RECORD_FAMILIES:
    _REQUIRED_PATHS.append(f"record_families.{_fam}.path_pattern")
    _REQUIRED_PATHS.append(f"record_families.{_fam}.origin")
    _REQUIRED_PATHS.append(f"record_families.{_fam}.partitioning")
for _af in ALIGNMENT_FAMILIES:
    for _k in ("records", "t1", "t2", "t2_groups", "t3"):
        _REQUIRED_PATHS.append(f"record_counts.alignments.{_af}.{_k}")


def _resolve(root, path):
    node = root
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None, False
        node = node[part]
    return node, True


def validate_skeleton(manifest):
    """Assert structural completeness: every contract field present and
    non-null. Returns the list of missing paths (empty = valid)."""
    missing = []
    for path in _REQUIRED_PATHS:
        value, ok = _resolve(manifest, path)
        if not ok or value is None:
            missing.append(path)
    return missing
