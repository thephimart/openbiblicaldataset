"""The contracted KJV orthographic-word split rule (Q10 / design §9.2).

Owner-selected Q10 disposition (v9 decision 11; design §4.2/§9.2):

- whitespace split;
- strip ``, : ; ? . ! ( )`` from token edges;
- U+2019 verbatim;
- hyphen-minus and en dash retained inside tokens; no internal
  splitting;
- stripping applies only at this S3 derivation (join operates on
  ingestion elements; stripped-edge forms neither create nor destroy
  join candidates).

An orthographic word is not necessarily a morpheme; no claim is made
that every English target unit is a morpheme (decision 1). Empty
elements create no morphemes. Split-marker elements (``split: true``)
are treated uniformly — the marker creates no additional morphemes.
"""

# The contracted edge-strip character set (design §9.2 rule 1).
EDGE_STRIP = ",:;?!.()"


def split_orthographic_words(surface: str):
    """Split an element surface into derived orthographic words.

    Returns a list of ``(word_ordinal, token)`` pairs, ordinals
    1-based ascending. Whitespace-only or empty surfaces yield an
    empty list. Edge stripping never yields an empty token list from
    a non-empty word list unless every token is entirely stripped
    punctuation — in that case the token is dropped and disclosed via
    the caller's counts (a recorded event, never silent invention).
    """
    result = []
    ordinal = 0
    for raw in surface.split():
        token = raw.strip(EDGE_STRIP)
        if not token:
            # A whitespace token composed entirely of edge-strip
            # characters: dropped, not invented. Counted by the
            # caller as a derivation observation.
            continue
        ordinal += 1
        result.append((ordinal, token))
    return result


def is_unit_valid_english(token: str) -> bool:
    """Decision 2 contract step 1: letters with an optional internal
    apostrophe (letters, apostrophe, letters). The source apostrophe
    is U+2019 (DR-3 preserves it verbatim); U+0027 is accepted
    defensively. Digits or any other character fail unit validity
    (defensive rule)."""
    if not token:
        return False
    for apostrophe in ("\u2019", "'"):
        if apostrophe in token:
            parts = token.split(apostrophe)
            # internal apostrophe requires letters on both sides
            if len(parts) != 2 or not parts[0] or not parts[1]:
                return False
            token = parts[0] + parts[1]
            break
    return token.isalpha() and token.isascii()
