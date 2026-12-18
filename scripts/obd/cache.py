"""D-17 acquisition-cache contract (design §11.3; APPROVED owner
disposition 2026-12-16 — all four proposals as one contract).

- Permitted ``status`` values: ``acquired | verified | superseded``;
  an entry reaches ``verified`` only after response checksum
  verification.
- The acquisition cache remains **outside the disposable IR** —
  evidence and provenance infrastructure, never production IR input.
- ``reference`` syntax: ``<module>#<BOOK_ID>`` (e.g., ``KJV#GEN``),
  denoting the exact bare-book request; no normalization beyond the
  book code.
- Request-uniqueness rule: one cache entry per distinct
  (module_identity, reference) pair; duplicates are **disclosed**,
  never silent overwrites.
- The manifest references the cache by location with ``entry_count``
  asserted equal.

This module implements cache *management* only. Creating entries
requires an actual acquisition response and therefore executes only
under Act C authorization; nothing here populates a cache by itself.
"""

import json
import re
from pathlib import Path

STATUS_VOCABULARY = ("acquired", "verified", "superseded")
_REFERENCE_RE = re.compile(r"^[A-Za-z0-9]+#[A-Z0-9]+$")


class CacheError(Exception):
    """Contract violation in cache operations."""


class AcquisitionCache:
    """Request-level raw acquisition cache (JSON container).

    Container shape (documented for the manifest):

    {
      "module_identity": "<module string, e.g. KJV>",
      "location": "<path relative to the build root>",
      "entries": [
        {
          "module_identity": str,
          "reference": "<MODULE>#<BOOK_ID>",
          "status": "acquired"|"verified"|"superseded",
          "response_sha256": str,          # of the raw response body
          "acquired_at": str,              # ISO-8601 UTC, recorded
          "body_path": str                 # raw body location
        }, ...
      ],
      "disclosed_duplicates": [ {reference, first_sha256,
                                  duplicate_sha256}, ... ]
    }
    """

    def __init__(self, module_identity, path):
        self.module_identity = module_identity
        self.path = Path(path)
        self.entries = []
        self.disclosed_duplicates = []
        self._index = {}

    # -- contract helpers ------------------------------------------------

    @staticmethod
    def make_reference(module_identity, book_id):
        ref = f"{module_identity}#{book_id}"
        if not _REFERENCE_RE.match(ref):
            raise CacheError(f"invalid reference syntax: {ref!r}")
        return ref

    # -- persistence -----------------------------------------------------

    def load(self):
        if self.path.exists():
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
            if data.get("module_identity") != self.module_identity:
                raise CacheError("cache module identity mismatch")
            self.entries = data.get("entries", [])
            self.disclosed_duplicates = data.get("disclosed_duplicates", [])
            self._index = {e["reference"]: e for e in self.entries}
        return self

    def save(self):
        """Deterministic serialization (sorted keys inside entries is
        NOT applied here — the cache is evidence, not IR; but the
        container is written deterministically for reproducibility of
        the manifest's entry_count assertion)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "module_identity": self.module_identity,
            "location": str(self.path),
            "entries": sorted(self.entries, key=lambda e: e["reference"]),
            "disclosed_duplicates": sorted(
                self.disclosed_duplicates, key=lambda d: d["reference"]
            ),
        }
        with open(self.path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2,
                      sort_keys=True)
            fh.write("\n")

    # -- entry contract --------------------------------------------------

    def add_or_disclose(self, reference, response_sha256, acquired_at,
                        body_path, status="acquired"):
        """Register one acquisition response.

        One entry per distinct (module_identity, reference) pair. A
        repeat request for an existing reference is a **disclosed
        duplicate**, never a silent overwrite: the existing entry is
        untouched and the duplicate is recorded in
        ``disclosed_duplicates``.
        """
        if status not in STATUS_VOCABULARY:
            raise CacheError(f"status {status!r} outside vocabulary")
        if not _REFERENCE_RE.match(reference):
            raise CacheError(f"invalid reference syntax: {reference!r}")
        existing = self._index.get(reference)
        if existing is not None:
            if existing["response_sha256"] != response_sha256:
                self.disclosed_duplicates.append({
                    "reference": reference,
                    "first_sha256": existing["response_sha256"],
                    "duplicate_sha256": response_sha256,
                })
            else:
                self.disclosed_duplicates.append({
                    "reference": reference,
                    "first_sha256": response_sha256,
                    "duplicate_sha256": response_sha256,
                })
            return existing
        entry = {
            "module_identity": self.module_identity,
            "reference": reference,
            "status": status,
            "response_sha256": response_sha256,
            "acquired_at": acquired_at,
            "body_path": body_path,
        }
        self.entries.append(entry)
        self._index[reference] = entry
        return entry

    def mark_verified(self, reference, verified_sha256):
        """An entry reaches ``verified`` only after response checksum
        verification: the supplied checksum must equal the recorded
        response checksum."""
        entry = self._index.get(reference)
        if entry is None:
            raise CacheError(f"no cache entry for {reference!r}")
        if entry["response_sha256"] != verified_sha256:
            raise CacheError(
                f"verification failed for {reference!r}: recorded "
                f"{entry['response_sha256']} != {verified_sha256}"
            )
        entry["status"] = "verified"
        return entry

    def entry_count(self):
        return len(self.entries)

    def manifest_block(self, location):
        """The manifest `acquisition_cache` block: location + entry_count."""
        return {"location": location, "entry_count": self.entry_count()}
