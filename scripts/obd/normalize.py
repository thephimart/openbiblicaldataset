"""DR-2 production normalization contract.

Source of truth: DR-2 (`knowledge/decisions/dr-2-production-normalization-contract.md`,
APPROVED 2026-12-13) as carried by the approved design §3.3 and the
manifest `configuration.normalization_rules`.

Surfaces are NEVER modified by these functions; they derive
comparison keys only (invariant 8: normalization is a comparison-key
derivation, never a surface modification). U+2019 is preserved in all
surfaces (DR-3).
"""

import unicodedata

# Hebrew combining ranges explicitly enumerated by DR-2 (closed set;
# any mark outside them is retained and its appearance is a documented
# event, not a silent change).
_HEBREW_STRIP_RANGES = (
    (0x0591, 0x05BD),
    (0x05BF, 0x05BF),
    (0x05C1, 0x05C2),
    (0x05C4, 0x05C5),
    (0x05C7, 0x05C7),
)


def _in_hebrew_strip_range(ch: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _HEBREW_STRIP_RANGES)


def greek_normalized(surface: str) -> str:
    """Greek (sblgnt) normalized comparison key — DR-2, in order:

    1. NFC normalize.
    2. Canonicalize apostrophes: U+02BC and U+2019 become U+0027
       (normalized comparison key ONLY; never applied to surfaces).
    3. NFD decompose.
    4. Remove all combining characters.
    5. Lowercase (explicitly part of the Greek normalized form —
       the R11 correction).
    """
    value = unicodedata.normalize("NFC", surface)
    value = value.replace("\u02bc", "'").replace("\u2019", "'")
    value = unicodedata.normalize("NFD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return value.lower()


def hebrew_normalized(surface: str) -> str:
    """Hebrew (wlc) normalized comparison key — DR-2:

    Strip the explicitly enumerated combining-mark ranges; retain
    consonants, maqaf (U+05BE), and all other characters; then NFC.
    """
    value = "".join(ch for ch in surface if not _in_hebrew_strip_range(ch))
    return unicodedata.normalize("NFC", value)


def english_normalized(surface: str) -> str:
    """English (kjv1769) normalized comparison key — DR-2:

    Lowercase only. U+2019 preserved. No ASCII folding (deliberate,
    recorded deviation from spec/normalization.md guidance).
    """
    return surface.lower()


def deaccent(value: str) -> str:
    """The decision-3 join key function.

    DR-2 fixes the Greek normalized rule as "exactly as implemented
    in the decision-3-validated pilot function (`obd_common.deaccent`,
    identical to the example builder's function)": NFC; apostrophe
    canonicalized; NFD; combining marks removed; lowercased. This is
    the same transformation as :func:`greek_normalized` and is the
    only join-key derivation decision 3 authorizes.
    """
    return greek_normalized(value)


def nfc(value: str) -> str:
    """Serialization-level NFC (applied at record construction; the
    serializer asserts NFC and never re-normalizes at dump time)."""
    return unicodedata.normalize("NFC", value)
