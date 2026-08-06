# Tools

Support tools and utilities live here.

## validate.py

Schema-aligned validator for datasets following the recommended layout.

Example:

```
python3 tools/validate.py examples/gen1_jhn1
```

For partial/example datasets (e.g., a single book), suppress canon-order
contiguity warnings:

```
python3 tools/validate.py --partial examples/gen1_jhn1
```

`--partial` indicates that the dataset does not represent a complete canon or
corpus. Checks that assume completeness (e.g., contiguous `canon_order`) are
suppressed.

## Known Gaps

The validator does not attempt to verify constraints that require historical
context or cross-version comparisons, such as ID stability across dataset
instances. It also does not attempt to validate morpheme reading order beyond
per-verse position rules.

## Local SWORD Workspace (Not Tracked)

To use diatheke against local CrossWire modules, build a SWORD workspace at:

```
tools/sword_modules/
```

Populate it from upstream zips using:

```
scripts/prepare_sword_modules.sh
```

Then run:

```
SWORD_PATH=tools/sword_modules diatheke -b system -k modulelist

Source artifacts remain in source_texts/ as zip files. Extracted module
contents are staged only in tools/sword_modules/ and may be deleted and
rebuilt at any time.

## Strong's Key Normalization

Diatheke expects numeric keys for the Strong's Hebrew lexicon. Use the helper
script below to normalize H-prefixed keys:

```
scripts/diatheke_strongs.sh StrongsHebrew H7225
```

The Greek Strong's lexicon is read directly from
`source_texts/strongs-dictionary-xml/strongsgreek.xml` and does not use
diatheke.
```
