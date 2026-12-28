"""External English lexicon attestation (M3, owner-approved 2026-12-27).

The owner approved Wiktionary/Kaikki as the primary external lexicon
source for the M3 population (regular inflections whose bases are
valid English but unsurfaced in the KJV corpus). This module loads a
scoped, pinned, derived lexicon asset and answers one question:

    is ``form`` attested by the lexicon as an inflected form of
    exactly one headword?

Attestation semantics (deliberately strict):

- The asset is a deterministic derivation from a pinned source (the
  raw English Wiktextract JSONL extract, itself traceable to a dated
  English Wiktionary dump). The loader verifies the asset's SHA-256
  against the expected pin and fails closed on mismatch.
- ``attest(form)`` looks the lowercased form up in the derived
  form→headword index:
  - exactly one distinct headword  → ``resolved`` (that headword is
    the evidence-backed base; the inflection tags are retained as
    evidence);
  - more than one distinct headword → ``ambiguous`` (competing
    analyses; the caller must abstain);
  - no entry                        → ``none`` (missing evidence;
    the caller must abstain/hold).
- No spelling plausibility, no hunspell, no network, no unpinned
  lookup — ever. The resolver consumes only this pinned asset.

Licensing: the underlying Wiktionary content is CC BY-SA 4.0 (with
legacy GFDL history); the election for OBD reuse is CC BY-SA 4.0,
recorded in the asset itself. This module contains no lexicon data.
"""
import hashlib
import json
from pathlib import Path


class LexiconAssetError(ValueError):
    """The lexicon asset failed its integrity/pin verification."""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ExternalLexicon:
    """A pinned, derived external lexicon asset (form → headword)."""

    def __init__(self, asset, asset_sha256):
        self.asset = asset
        self.asset_sha256 = asset_sha256
        self.short_id = asset_sha256[:12]
        # form (lowercased) -> sorted list of distinct headwords with
        # the inflection tags observed for that form under it.
        index = {}
        for entry in asset["entries"]:
            word = entry["word"]
            for form in entry.get("forms") or []:
                surface = form["form"]
                if not isinstance(surface, str) or " " in surface:
                    continue  # multi-word forms are out of scope
                key = surface.lower()
                bucket = index.setdefault(key, {})
                slot = bucket.setdefault(word, {"tags": set(),
                                                "pos": set()})
                slot["tags"].update(form.get("tags") or [])
                if entry.get("pos"):
                    slot["pos"].add(entry["pos"])
        self._index = {
            form: {
                word: {"tags": sorted(v["tags"]),
                       "pos": sorted(v["pos"])}
                for word, v in sorted(slots.items())
            }
            for form, slots in sorted(index.items())
        }

    # -- loading ----------------------------------------------------------

    @classmethod
    def load(cls, path, expected_sha256=None):
        """Load and verify the asset. Fail-closed: a missing file, a
        hash mismatch against ``expected_sha256``, or a structurally
        invalid asset is an error — never a silent fallback."""
        path = Path(path)
        if not path.is_file():
            raise LexiconAssetError(f"lexicon asset not found: {path}")
        digest = sha256_file(path)
        if expected_sha256 is not None and digest != expected_sha256:
            raise LexiconAssetError(
                f"lexicon asset hash mismatch for {path}: "
                f"expected {expected_sha256}, got {digest}")
        asset = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(asset, dict) or "entries" not in asset:
            raise LexiconAssetError("lexicon asset structurally "
                                    "invalid (no entries)")
        if asset.get("frozen") is not False:
            raise LexiconAssetError("lexicon asset must mark itself "
                                    "non-frozen")
        return cls(asset, digest)

    # -- attestation --------------------------------------------------------

    @property
    def attestation_tier(self):
        return f"external-lexicon:{self.short_id}"

    def attest(self, form):
        """(status, headword_or_candidates, evidence).

        status: "resolved" | "ambiguous" | "none".
        """
        if not isinstance(form, str):
            return "none", None, {}
        slots = self._index.get(form.lower())
        if not slots:
            return "none", None, {}
        headwords = sorted(slots)
        if len(headwords) == 1:
            word = headwords[0]
            return "resolved", word, {
                "headword": word,
                "inflection_tags": slots[word]["tags"],
                "part_of_speech": slots[word]["pos"],
                "locator": ("https://en.wiktionary.org/wiki/"
                            + word.replace(" ", "_")),
                "asset": self.asset_sha256,
            }
        return "ambiguous", headwords, {
            "competing_headwords": headwords,
            "asset": self.asset_sha256,
        }
