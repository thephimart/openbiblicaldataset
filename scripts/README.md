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

## extract_oshb.sh

Extracts the OSHB source archive into per-book XML files under:

```
source_texts/oshb/xml-extracted/
```

The example build reads `source_texts/oshb/xml-extracted/Gen.xml` directly,
so run this script before `build_example_chapters.py`.

---

## diatheke_strongs.sh

Convenience wrapper for querying the Strong’s Hebrew lexicon module using
the `diatheke` command-line tool.

The script normalizes keys by stripping any leading `H`.

Example:

```
scripts/diatheke_strongs.sh StrongsHebrew H7225
```

The Greek lexicon is not a SWORD module; it is read directly from
`source_texts/strongs-dictionary-xml/strongsgreek.xml` by the example builder.

---

## build_example_chapters.py

Generates the chapter-length example dataset for Genesis 1 and John 1
located under:

```
examples/gen1_jhn1/
```

The script:

- Reads OSHB XML source text (Hebrew)
- Reads MorphGNT (SBLGNT Edition) TSV source text (Greek)
- Reads strongs-dictionary-xml (Greek lexicon)
- Uses `diatheke` to retrieve KJV verse text and Strong’s Hebrew entries
- Produces schema-aligned JSON output

A prepared SWORD workspace is required at:

```
tools/sword_modules/
```

---

## Preparation sequence

To reproduce the example build from the source artifacts:

1. Obtain the source artifacts per the SOURCE.md files under `source_texts/`.
2. Run `scripts/extract_oshb.sh`.
3. Run `scripts/prepare_sword_modules.sh`.
4. Run `scripts/build_example_chapters.py`.

---

## Notes

- Scripts are provided for convenience and reproducibility.
- Outputs may change if upstream sources or tool versions differ.
- These utilities do not define normative dataset requirements.
- The authoritative specification is located under `spec/`.
