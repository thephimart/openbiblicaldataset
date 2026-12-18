"""Synthetic fixture data — Act B tests only.

Every fixture is invented for the test; none is corpus content.
The shapes follow the documented format evidence:

- KJV Raw: decision-3 "Module structure observed" (savlm with
  space-separated strong:/lemma.TR: pairs; src with letter-suffixed
  tokens; self-closing <w .../> = empty slot; type="x-split-####"
  markers; "Book C:V:" verse headers).
- MorphGNT: seven whitespace-separated fields, six-digit
  SBLGNT-edition reference (book/chapter/verse, 2 digits each).
- OSHB: direct <w> children of <verse>; "/"-delimited multi-segment
  surfaces; lemma/morph/id/n attributes; <seg> and <note> siblings.
- Lexical: <entry strongs="N"> with <greek unicode> headword forms
  in the headword region before strongs_def.
"""

from scripts.obd import books as books_mod

# Synthetic registry: TSA = OT book (canon_order 1),
# TSB = NT book (canon_order 2 → SBLGNT edition code "01").
BOOKS = [
    {"book_id": "TSA", "name": "Test Alpha", "abbreviation": "Tsa",
     "canonical_name": None, "canon_order": 1, "testament": "OT"},
    {"book_id": "TSB", "name": "Test Beta", "abbreviation": "Tsb",
     "canonical_name": None, "canon_order": 2, "testament": "NT"},
]


def registry():
    return books_mod.BookRegistry(BOOKS)


# -- KJV Raw fixture ---------------------------------------------------------
# One verse with: a tagged word, a multi-tag word, an empty
# self-closing slot, a split-marker element, a U+2019 surface, and
# lemma.TR values present in savlm (never consumed).
KJV_RAW_TSA = """\
(Tsa)
Tsa 1:1: <w savlm="strong:G1 lemma.TR:1" src="1">In</w> <w savlm="strong:G2 lemma.TR:2 3n" src="2 3n">the beginning</w> <w savlm="strong:G3"/> <w type="x-split-0001" savlm="strong:G4">God</w> <w>said</w>
Tsa 1:2: <w savlm="strong:G5 lemma.TR:5">don\u2019t</w>
This Is Not Tsa 2:1: <w savlm="strong:G9">foreign</w>
"""

# -- MorphGNT fixture ----------------------------------------------------------
# TSB = edition book 01. Two verses; one lemma with a parenthesis
# (step-4 alternation); one lemma shared by two positions
# (multiplicity); deaccent-colliding headwords for ambiguity tests.
MORPHGNT_TSB = "\n".join([
    "010101 P-  -------- \u1f10\u1fd6\u03bd \u1f10\u1fd6\u03bd \u1f10\u1fd6\u03bd \u03b5\u1f36\u03bc\u03af",
    "010101 N-NSF-NOM ---- \u1f00\u03c1\u03c7\u03ae \u1f00\u03c1\u03c7\u03ae \u1f00\u03c1\u03c7\u03ae \u1f00\u03c1\u03c7\u03ae",
    "010102 D-NSF-SG ---- \u1f41 \u1f41 \u1f41 \u1f41",
    "010102 V-  -------- \u03bb\u03cd\u03b5 \u03bb\u03cd\u03b5 \u03bb\u03cd\u03b5 \u03bb\u03cd\u03c9",
])

# -- OSHB fixture ---------------------------------------------------------------
OSHB_TSA = """<?xml version="1.0" encoding="UTF-8"?>
<osis text="BHS" version="2.2"
      xmlns:osis="http://www.bibletechnologies.net/2003/OSIS/namespace">
  <osis:chapter osisID="Tsa.1">
    <osis:verse osisID="Tsa.1.1" n="1">
      <osis:w osisID="Tsa.1.1.w1" lemma="b/1" morph="HB" n="1.0">\u05d1\u05b0\u05bc</osis:w>
      <osis:w osisID="Tsa.1.1.w2" lemma="2" morph="HNcmpa">\u05d0\u05b0\u05dc\u05b8\u05d4\u05b4\u05d9\u05dd</osis:w>
      <osis:seg type="x-maqqef" n="2">-</osis:seg>
      <osis:w osisID="Tsa.1.1.w3" lemma="c/4" morph="HNcmpa">\u05d1\u05b5\u05bc/\u05d9\u05b8\u05ea</osis:w>
      <osis:note v="1">a note word <osis:w lemma="9">ignored</osis:w></osis:note>
    </osis:verse>
    <osis:verse osisID="Tsa.1.2" n="2">
      <osis:w osisID="Tsa.1.2.w1" lemma="3">\u05d2\u05b7\u05bc/\u05d3\u05b6/</osis:w>
    </osis:verse>
  </osis:chapter>
</osis>
"""
# Note: Tsa.1.2.w1 fixture is deliberately malformed for the
# zero-length-segment test below; the valid variant:
OSHB_TSA_VALID = OSHB_TSA.replace(
    "<osis:w osisID=\"Tsa.1.2.w1\" lemma=\"3\">\u05d2\u05b7\u05bc/\u05d3\u05b6/</osis:w>",
    "<osis:w osisID=\"Tsa.1.2.w1\" lemma=\"3\">\u05d2\u05b7\u05bc/\u05d3\u05b6\u05bc</osis:w>")

# -- Lexical fixture ---------------------------------------------------------------
LEXICON_XML = """<?xml version="1.0" encoding="UTF-8"?>
<strongsdictionary><entries>
  <entry strongs="1">
    <greek unicode="\u03b5\u1f36\u03bc\u03af" translit="eimi"/>
    <pronunciation strongs="1"/>
    <strongs_def>1. I am.</strongs_def>
  </entry>
  <entry strongs="2">
    <greek unicode="\u1f00\u03c1\u03c7\u03ae" translit="arche"/>
    <greek unicode="\u03b1\u03c1\u03c7\u03b7" translit="arche"/>
    <strongs_derivation>from 756</strongs_derivation>
    <strongs_def>1. beginning.</strongs_def>
  </entry>
  <entry strongs="3">
    <strongs_def>1. (no headword form)</strongs_def>
  </entry>
</entries></strongsdictionary>
"""
# Headword forms for the join tests (distinct deaccent behavior).
JOIN_LEXICON = [
    {"source_id": "strongs-dictionary-xml", "strongs": 1,
     "headword": "eimi", "headword_forms": ["εἰμί", "eimi"]},
    {"source_id": "strongs-dictionary-xml", "strongs": 2,
     "headword": "arche", "headword_forms": ["ἀρχή", "ἀρχῇ"]},
    {"source_id": "strongs-dictionary-xml", "strongs": 7,
     "headword": "lego", "headword_forms": ["λέγω"]},
    {"source_id": "strongs-dictionary-xml", "strongs": 8,
     "headword": "lego2", "headword_forms": ["λέγω"]}
]