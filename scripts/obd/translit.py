"""SBL transliteration — CANDIDATE implementation (overnight sprint
2026-12-24; not a frozen asset, not production approval).

Implements the transliteration standard declared by
``spec/transliteration.md`` (SBL Greek / SBL Hebrew) as the
deterministic ``transliterator`` callable consumed by
``morphemes.greek_lemma_id`` / ``morphemes.build_family`` (the
fail-closed dependency named in DERIVATION-v1.0 "Known limitations"
and preservation-package unit U2), plus the Hebrew side of the same
declared standard (spec/transliteration.md covers both languages;
the Hebrew-scope question is an owner decision at freeze time —
design §8.2 keeps Hebrew lemma *identity* on the OSHB attribute, so
this module does not rewire any production path).

Authority chain for the mapping tables (each rule is traced to an
admitted source; nothing here is invented from general convention):

- Letter values: SBL transliteration letter values, instantiated as
  plain ASCII lowercase — forced by ``spec/canonical-id-rules.md``
  (IDs MUST be ASCII, ``[a-zA-Z0-9._-]``) and demonstrated by the
  authoritative schema examples ``lemma.grc.logos`` /
  ``lemma.grc.agape`` / ``"transliteration": "logos"``
  (``spec/schema.md`` Lemma ID / Transliteration Standard sections;
  ``spec/canonical-id-rules.md``: the schema is authoritative).
- Rough breathing → ``h`` (vowels: prefix; rho: ``rh``): the
  admitted Strong's XML DTD declares its translit attribute
  "SBL-style transliteration" and carries ``ὁ``→``ho``,
  ``ἵνα``→``hína``, ``αὐτός``→``autós``, ``ῥω``→``rhéō``; the Act B
  fixture transliterator maps ``ᾁ`` (omicron with dasia) → ``ho``.
- Smooth breathing, acute, grave, perispomene, dialytika → dropped:
  ASCII-forced (above) and fixture-confirmed (``ἀρχή``→``arche``,
  ``λύω``→``lyo``, ``εἶμί``-form→``eimi``).
- Iota subscript (U+0345) → ``i``: SBL letter value (candidate —
  no admitted ASCII instance demonstrates it; flagged for freeze
  review; the admitted corpus carries 454 iota-subscript lemma rows
  across 40 distinct lemmas, census 2026-12-24).
- Parentheses in Greek lemma surfaces are transparent grouping:
  delimiters dropped, contents kept. The admitted MorphGNT corpus
  carries exactly five parenthesized lemmas (269 rows; Decision-3
  character audit: "the lemma column carries only parentheses as
  non-Greek characters"); no de-parenthesized full form exists
  anywhere in the corpus, so keeping contents is collision-free.
  (Decision 3's "text before the parenthesis" rule is a Strong's
  join-key fallback, not an identity rule; it is not reused here.)
- Hebrew letter values: SBL, ASCII-lowercase; alef/ayin silent —
  demonstrated by the schema examples ``reshiyth`` (רֵאשִׁית),
  ``dabar`` (דָּבָר, dagesh not marked), ``chesed`` (חֶסֶד).
  Shin and sin both → ``sh`` (schema ``reshiyth`` carries the shin
  dot). Final forms equal their non-final values.
- Hebrew vocalic vav rules are ground-truthed against the admitted
  OSHB v2.2 asset (read-only probe, 2026-12-24): vav+holam
  (U+05B9/U+05BA) → ``o`` (holam male; e.g. אוֹר, עֲוֹן);
  vav+dagesh (U+05BC) → ``u`` (shuruk; e.g. תֹהוּ, וָבֹהוּ — BHS
  never dageshes a consonantal vav); vav+patah → ``v``+``a``
  (vav-consecutive; e.g. וַיְהִי); vav+sheva/meteg/... → ``v``.
- Qamats qatan → ``a`` (SBL does not mark the qatan distinction;
  candidate — flagged for freeze review).
- Sheva → ∅ (candidate; SBL ``ə`` is not representable in the ID
  charset and the schema examples carry no shewa evidence).
- Maqaf → ``-`` (candidate; preserves the word boundary instead of
  silently merging compounds; sanitize_id_component maps it to
  ``.`` for ID use). Paseq, sof pasuq, upper/lower dots, geresh,
  gershayim, masora circle, and all cantillation accents → ∅
  (non-lexical scribal/prosodic marks).
- Unsupported input (any character outside the declared domains:
  yiddish ligatures, yod triangle, latin, digits, whitespace,
  unknown combining marks, cross-language contamination) raises
  ``TransliterationError`` naming the offending codepoint — never a
  silent approximate fallback (derivation-policy: deterministic,
  documented, non-interpretive).

Normalization/transformation order (both languages):
1. reject non-str / empty input;
2. NFD-normalize the input (composed and decomposed Unicode forms
   converge; Greek polytonic precomposed characters decompose to
   base letter + combining marks);
3. single left-to-right pass over codepoints: letter maps (with the
   Greek breathing peek and the Hebrew vocalic-vav lookahead),
   explicit mark maps, documented exceptions; anything unmatched
   raises;
4. empty result raises (parallel to ``greek_lemma_id``'s
   empty-component guard).

Output is pure ASCII (Greek: ``[a-z]+``; Hebrew: ``[a-z-]+``),
deterministic, locale-independent, and stable under repeated runs.

This module is a candidate: freezing it, pinning it in the build
manifest, and wiring it into the S3 caller are separate owner
decisions (preservation-package U2; DERIVATION-v1.0 named
dependency). Nothing here changes ``morphemes.py`` behavior: the
fail-closed ``greek_lemma_id`` guard remains until the asset is
frozen and supplied.
"""

import unicodedata

__all__ = [
    "TransliterationError",
    "GREEK_LETTER_MAP",
    "GREEK_STRIPPED_MARKS",
    "GREEK_IPOGEGAMMENI",
    "GREEK_DASIA",
    "GREEK_PSILI",
    "GREEK_VOWEL_CODEPOINTS",
    "GREEK_RHO_CODEPOINT",
    "HEBREW_LETTER_MAP",
    "HEBREW_MARK_MAP",
    "HEBREW_ACCENT_RANGE",
    "HEBREW_VAV",
    "HEBREW_HOLAM",
    "HEBREW_HOLAM_VAV_VARIANT",
    "HEBREW_DAGESH",
    "greek_transliterate",
    "hebrew_transliterate",
]


class TransliterationError(Exception):
    """Unsupported or malformed transliteration input (hard stop)."""


# -- Greek tables ------------------------------------------------------------

# SBL letter values, ASCII-lowercase instantiation (spec/schema.md
# examples; spec/canonical-id-rules.md charset). Keys are atomic
# codepoints as they appear after NFD normalization.
GREEK_LETTER_MAP = {
    0x0391: "a",   # ALPHA
    0x0392: "b",   # BETA
    0x0393: "g",   # GAMMA
    0x0394: "d",   # DELTA
    0x0395: "e",   # EPSILON
    0x0396: "z",   # ZETA
    0x0397: "e",   # ETA (SBL ē; macron dropped for ASCII)
    0x0398: "th",  # THETA
    0x0399: "i",   # IOTA
    0x039A: "k",   # KAPPA
    0x039B: "l",   # LAMDA
    0x039C: "m",   # MU
    0x039D: "n",   # NU
    0x039E: "x",   # XI
    0x039F: "o",   # OMICRON
    0x03A0: "p",   # PI
    0x03A1: "r",   # RHO
    0x03A3: "s",   # SIGMA
    0x03A4: "t",   # TAU
    0x03A5: "y",   # UPSILON
    0x03A6: "ph",  # PHI
    0x03A7: "ch",  # CHI
    0x03A8: "ps",  # PSI
    0x03A9: "o",   # OMEGA (SBL ō; macron dropped for ASCII)
    0x03AC: "a",   # alpha with tonos
    0x03AD: "e",   # epsilon with tonos
    0x03AE: "e",   # eta with tonos
    0x03AF: "i",   # iota with tonos
    0x03B0: "y",   # upsilon with dialytika and tonos
    0x03B1: "a",
    0x03B2: "b",
    0x03B3: "g",
    0x03B4: "d",
    0x03B5: "e",
    0x03B6: "z",
    0x03B7: "e",   # ETA
    0x03B8: "th",
    0x03B9: "i",
    0x03BA: "k",
    0x03BB: "l",
    0x03BC: "m",
    0x03BD: "n",
    0x03BE: "x",
    0x03BF: "o",
    0x03C0: "p",
    0x03C1: "r",
    0x03C2: "s",   # final sigma
    0x03C3: "s",   # sigma
    0x03C4: "t",
    0x03C5: "y",
    0x03C6: "ph",
    0x03C7: "ch",
    0x03C8: "ps",
    0x03C9: "o",   # OMEGA
    0x03CA: "i",   # iota with dialytika
    0x03CB: "y",   # upsilon with dialytika
    0x03CC: "o",   # omicron with tonos
    0x03CD: "y",   # upsilon with tonos
    0x03CE: "o",   # omega with tonos
    0x0390: "i",   # iota with dialytika and tonos
}

# Combining marks dropped after NFD (ASCII-forced; fixture/schema
# confirmed). U+0314 (dasia) and U+0345 (ypogegrammeni) are handled
# separately and are NOT in this set.
GREEK_STRIPPED_MARKS = frozenset({
    0x0300,  # combining grave (varia)
    0x0301,  # combining acute (oxia/tonos)
    0x0308,  # combining diaeresis (dialytika)
    0x0342,  # combining Greek perispomeni (circumflex)
})

GREEK_IPOGEGAMMENI = 0x0345   # iota subscript -> "i" (SBL letter value)
GREEK_DASIA = 0x0314          # rough breathing -> "h"
GREEK_PSILI = 0x0313          # smooth breathing -> dropped

# Letters that may carry a breathing (vowels + rho). Dasia on any
# other letter is malformed input and raises.
GREEK_VOWEL_CODEPOINTS = frozenset({
    0x0391, 0x0395, 0x0397, 0x0399, 0x039F, 0x03A5, 0x03A9,
    0x03AC, 0x03AD, 0x03AE, 0x03AF, 0x03B0,
    0x03B1, 0x03B5, 0x03B7, 0x03B9, 0x03BF, 0x03C5, 0x03C9,
    0x03CA, 0x03CB, 0x03CC, 0x03CD, 0x03CE, 0x0390,
})
GREEK_RHO_CODEPOINT = 0x03C1          # small rho
GREEK_RHO_UPPER_CODEPOINT = 0x03A1    # capital rho

# Transparent grouping (Decision-3 audit: the only non-Greek
# characters in the admitted lemma column).
_GREEK_PARENS = frozenset("()")


def _fail(char, context):
    raise TransliterationError(
        f"unsupported {context} character U+{ord(char):04X} "
        f"({unicodedata.name(char, 'unnamed')}): outside the declared "
        f"transliteration domain")


def greek_transliterate(surface):
    """Greek SBL transliteration (ASCII-lowercase instantiation).

    ``surface``: a Greek lemma surface (the MorphGNT lemma column
    domain: Greek letters, polytonic marks, and — for the five
    attested alternation forms — parentheses). Returns the ASCII
    component (e.g. ``λόγος`` → ``logos``, ``ὁ`` → ``ho``,
    ``οὕτω(ς)`` → ``ohytos``). Raises ``TransliterationError`` on
    empty input, unsupported characters, malformed breathing
    placement, or an empty result.
    """
    if not isinstance(surface, str) or not surface:
        raise TransliterationError(
            f"transliteration input must be a non-empty string, got "
            f"{surface!r}")
    codepoints = list(unicodedata.normalize("NFD", surface))
    out = []
    i = 0
    n = len(codepoints)
    while i < n:
        ch = codepoints[i]
        cp = ord(ch)
        if cp in GREEK_LETTER_MAP:
            letter = GREEK_LETTER_MAP[cp]
            nxt = ord(codepoints[i + 1]) if i + 1 < n else None
            if nxt == GREEK_DASIA:
                # Rough breathing: "h" prefix on vowels, "rh" on rho.
                if cp in GREEK_VOWEL_CODEPOINTS:
                    out.append("h" + letter)
                elif cp in (GREEK_RHO_CODEPOINT,
                            GREEK_RHO_UPPER_CODEPOINT):
                    out.append("rh")
                else:
                    raise TransliterationError(
                        "malformed input: rough breathing (U+0314) on "
                        f"non-vowel letter U+{cp:04X}")
                i += 2
                continue
            if nxt == GREEK_PSILI:
                # Smooth breathing: not transliterated.
                out.append(letter)
                i += 2
                continue
            out.append(letter)
            i += 1
            continue
        if cp == GREEK_IPOGEGAMMENI:
            out.append("i")
            i += 1
            continue
        if cp in GREEK_STRIPPED_MARKS:
            i += 1
            continue
        if ch in _GREEK_PARENS:
            i += 1
            continue
        _fail(ch, "Greek")
    result = "".join(out)
    if not result:
        raise TransliterationError(
            f"transliteration produced no component for {surface!r}")
    return result


# -- Hebrew tables ------------------------------------------------------------

# SBL letter values, ASCII-lowercase instantiation; alef and ayin
# are silent (schema example "reshiyth": רֵאשִׁית carries no alef
# component). Final forms equal their non-final values.
HEBREW_LETTER_MAP = {
    0x05D0: "",     # ALEF (silent)
    0x05D1: "b",    # BET
    0x05D2: "g",    # GIMEL
    0x05D3: "d",    # DALET
    0x05D4: "h",    # HE
    0x05D5: "v",    # VAV (consonantal; vocalic rules below)
    0x05D6: "z",    # ZAYIN
    0x05D7: "ch",   # HET
    0x05D8: "t",    # TET
    0x05D9: "y",    # YOD
    0x05DA: "k",    # FINAL KAF
    0x05DB: "k",    # KAF
    0x05DC: "l",    # LAMED
    0x05DD: "m",    # FINAL MEM
    0x05DE: "m",    # MEM
    0x05DF: "n",    # FINAL NUN
    0x05E0: "n",    # NUN
    0x05E1: "s",    # SAMEKH
    0x05E2: "",     # AYIN (silent; parallel to alef)
    0x05E3: "p",    # FINAL PE
    0x05E4: "p",    # PE
    0x05E5: "ts",   # FINAL TSADI
    0x05E6: "ts",   # TSADI
    0x05E7: "q",    # QOF
    0x05E8: "r",    # RESH
    0x05E9: "sh",   # SHIN (shin/sin dots do not alter the value)
    0x05EA: "th",   # TAV
}

# Points and scribal marks. "" = not transliterated (documented
# candidates where the spec is silent); vowels per SBL letter
# values. The vocalic-vav carriers (holam/shuruk on vav) are
# resolved contextually in hebrew_transliterate and are NOT in this
# map as standalone entries for vav (they are consumed there).
HEBREW_MARK_MAP = {
    0x05B0: "",     # SHEVA (candidate: silent)
    0x05B1: "e",    # HATAF SEGOL
    0x05B2: "a",    # HATAF PATAH
    0x05B3: "o",    # HATAF QAMATS
    0x05B4: "i",    # HIRIQ
    0x05B5: "e",    # TSERE
    0x05B6: "e",    # SEGOL
    0x05B7: "a",    # PATAH
    0x05B8: "a",    # QAMATS
    0x05B9: "o",    # HOLAM (on non-vav letters)
    0x05BA: "o",    # HOLAM HASER FOR VAV (vav-carrier variant;
                    #    consumed with vav contextually; standalone
                    #    fallback "o")
    0x05BB: "u",    # QUBUTS
    0x05BC: "",     # DAGESH OR MAPIQ (not marked; schema "dabar")
    0x05BD: "",     # METEG
    0x05BF: "",     # RAFE
    0x05C1: "",     # SHIN DOT (shin/sin both "sh")
    0x05C2: "",     # SIN DOT
    0x05C7: "a",    # QAMATS QATAN (candidate: SBL does not mark the
                    #    qatan distinction; same value as qamats)
    0x05BE: "-",    # MAQAF (candidate: preserves the word boundary)
    0x05C0: "",     # PASEQ (scribal separator)
    0x05C3: "",     # SOF PASUQ
    0x05C4: "",     # UPPER DOT (masoretic)
    0x05C5: "",     # LOWER DOT (masoretic)
    0x05C6: "",     # NUN HAFUKHA (masoretic)
    0x05F3: "",     # GERESH (abbreviation punctuation)
    0x05F4: "",     # GERSHAYIM
}

# Cantillation accents and the masora circle: non-lexical, not
# transliterated.
HEBREW_ACCENT_RANGE = (0x0591, 0x05AF)

HEBREW_VAV = 0x05D5
HEBREW_HOLAM = 0x05B9
HEBREW_HOLAM_VAV_VARIANT = 0x05BA
HEBREW_DAGESH = 0x05BC


def hebrew_transliterate(surface):
    """Hebrew SBL transliteration (ASCII-lowercase instantiation).

    ``surface``: a pointed Hebrew surface in the admitted-domain
    encoding (OSHB v2.2 / BHS Unicode: letters U+05D0–U+05EA,
    points, cantillation, documented punctuation). Returns the
    ASCII component (e.g. ``רֵאשִׁית`` → ``reshiyth``,
    ``דָּבָר`` → ``dabar``, ``תֹהוּ`` → ``thohu``,
    ``וַיְהִי`` → ``vayhiy``). Raises ``TransliterationError`` on
    empty input, unsupported characters (yiddish ligatures, yod
    triangle, latin, digits, whitespace, cross-language
    contamination), or an empty result.
    """
    if not isinstance(surface, str) or not surface:
        raise TransliterationError(
            f"transliteration input must be a non-empty string, got "
            f"{surface!r}")
    codepoints = list(unicodedata.normalize("NFD", surface))
    out = []
    i = 0
    n = len(codepoints)
    while i < n:
        ch = codepoints[i]
        cp = ord(ch)
        if cp in HEBREW_LETTER_MAP:
            if cp == HEBREW_VAV and i + 1 < n:
                nxt = ord(codepoints[i + 1])
                if nxt in (HEBREW_HOLAM, HEBREW_HOLAM_VAV_VARIANT):
                    # Holam male: vav is the vowel carrier (OSHB
                    # ground truth: אוֹר, עֲוֹן).
                    out.append("o")
                    i += 2
                    continue
                if nxt == HEBREW_DAGESH:
                    # Shuruk: vav carries the u vowel (OSHB ground
                    # truth: תֹהוּ, וָבֹהוּ; BHS never dageshes a
                    # consonantal vav).
                    out.append("u")
                    i += 2
                    continue
                # Otherwise consonantal vav (vav-consecutive
                # וַיְהִי, simple וְ, vav + qamats/patah/...).
                out.append(HEBREW_LETTER_MAP[cp])
                i += 1
                continue
            out.append(HEBREW_LETTER_MAP[cp])
            i += 1
            continue
        if cp in HEBREW_MARK_MAP:
            out.append(HEBREW_MARK_MAP[cp])
            i += 1
            continue
        if HEBREW_ACCENT_RANGE[0] <= cp <= HEBREW_ACCENT_RANGE[1]:
            # Cantillation / masora circle: not transliterated.
            i += 1
            continue
        _fail(ch, "Hebrew")
    result = "".join(out)
    if not result:
        raise TransliterationError(
            f"transliteration produced no component for {surface!r}")
    return result