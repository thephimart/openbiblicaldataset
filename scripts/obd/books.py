"""books.json access — the sole book authority (design §5.5; IA-1).

`data/core/books.json` is a **maintained** file under the approved Q8
classification: read-only at build time, checksum-gated at S0, never
repaired inside stage execution.
"""

import json
from pathlib import Path


class BookRegistry:
    """Loaded books.json registry with canonical ordering helpers."""

    def __init__(self, books):
        self._books = list(books)
        self._by_id = {b["book_id"]: b for b in self._books}
        if len(self._by_id) != len(self._books):
            raise ValueError("duplicate book_id in books.json")
        orders = sorted(b["canon_order"] for b in self._books)
        if orders != list(range(1, len(self._books) + 1)):
            raise ValueError("canon_order is not a 1..N permutation")

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh))

    @property
    def books(self):
        """All books in canon_order 1..N."""
        return sorted(self._books, key=lambda b: b["canon_order"])

    def get(self, book_id):
        return self._by_id[book_id]

    def canon_order(self, book_id):
        return self._by_id[book_id]["canon_order"]

    def verse_sort_key(self, verse_id):
        """Canonical verse key: (canon_order, chapter, verse)."""
        book_id, chapter, verse = verse_id.split(".")
        return (self._by_id[book_id]["canon_order"], int(chapter), int(verse))

    def ot_books(self):
        return [b for b in self.books if b["testament"] == "OT"]

    def nt_books(self):
        """NT books in canon order — index+1 is the SBLGNT-edition
        book number used by MorphGNT references (verified: John,
        canon_order 43, is NT index 4, edition book code ``04``)."""
        return [b for b in self.books if b["testament"] == "NT"]

    def sblgnt_book_code(self, book_id):
        """Two-digit SBLGNT-edition book code for an NT book_id."""
        for idx, book in enumerate(self.nt_books(), start=1):
            if book["book_id"] == book_id:
                return f"{idx:02d}"
        raise KeyError(book_id)


def default_registry_path(repo_root):
    return Path(repo_root) / "data" / "core" / "books.json"
