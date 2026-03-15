# Scripts

This directory contains auxiliary scripts used for data preparation,
validation, and example dataset generation.

These scripts support reproducible workflows but are not required for
understanding the schema itself. Generated artifacts are typically not
tracked in version control and can be rebuilt from documented sources.

Some scripts depend on external tools (such as the SWORD Project utilities).

---

## prepare_sword_modules.sh

Builds a local SWORD workspace containing the modules required for
text extraction and lexicon access.

The workspace is created under:

```
tools/sword_modules/
```

Upstream module archives are read from:

```
source_texts/
```

The workspace directory is not tracked and can be regenerated at any time.

---

## diatheke_strongs.sh

Convenience wrapper for querying Strong’s lexicon modules using the
`diatheke` command-line tool.

The script normalizes keys by stripping any leading `H` or `G`.

Examples:

```
scripts/diatheke_strongs.sh StrongsGreek G3056
scripts/diatheke_strongs.sh StrongsHebrew H7225
```

---

## build_example_chapters.py

Generates the chapter-length example dataset for Genesis 1 and John 1
located under:

```
examples/gen1_jhn1/
```

The script:

- Reads OSHB and SBLGNT XML source texts
- Uses `diatheke` to retrieve KJV verse text
- Retrieves Strong’s lexicon entries
- Produces schema-aligned JSON output

A prepared SWORD workspace is required at:

```
tools/sword_modules/
```

---

## Notes

- Scripts are provided for convenience and reproducibility.
- Outputs may change if upstream sources or tool versions differ.
- These utilities do not define normative dataset requirements.
- The authoritative specification is located under `spec/`.
