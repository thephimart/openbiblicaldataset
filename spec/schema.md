# OpenBiblicalDataset Schema

## Version 0.2.0

## Purpose

This schema defines the **baseline interoperable dataset structure** for an open Biblical linguistic database.

The schema supports:

* Hebrew Bible texts
* Greek New Testament texts
* English translations
* lemma mapping
* Strong's numbers
* cross-language alignment

The specification supports multilingual textual sources, including original-language texts, translations, and parallel editions, enabling alignment across languages, traditions, and revisions.

The goal is to create a **stable foundational dataset** for linguistic analysis, digital humanities research, Bible software, and AI systems.

The schema models textual data rather than theology.
Interpretive layers SHOULD be implemented as
separate datasets built on top of this structure.

While designed for Biblical texts, the schema may be applied to
other verse-structured or canonically segmented corpora.

---

## Intended Audience

This specification is intended for software developers,
data publishers, digital humanities researchers, and
linguists working with structured Biblical corpora.

---

## Non-Goals

This schema does not attempt to encode theological interpretation,
doctrinal positions, or translation philosophy.
This schema is strictly a linguistic and textual data model.
This specification defines data structure only and does not
prescribe user interface behavior, presentation formats,
or application features.

---

## Normative Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT",
"SHOULD", "SHOULD NOT", "RECOMMENDED", "MAY", and "OPTIONAL" in this
document are to be interpreted as described in RFC 2119 and RFC 8174.

RFC 2119: https://www.rfc-editor.org/rfc/rfc2119
RFC 8174: https://www.rfc-editor.org/rfc/rfc8174

These keywords apply only when capitalized as shown.

Unless explicitly stated otherwise, all sections of this
document are normative.
Examples, notes, and sections labeled as informational
are non-normative.

---

## Quick Example Dataset

Example: John 1:1 (partial)

**Language:**
```json
{
  "language_id": "grc",
  "name": "Koine Greek",
  "iso639_3": "grc",
  "text_direction": "ltr"
}
```

**TextTradition:**
```json
{
  "tradition_id": "eclectic",
  "name": "Eclectic Greek New Testament",
  "language_id": "grc",
  "description": "Modern critical Greek New Testament compiled from multiple manuscript traditions"
}
```

**TextSource:**
```json
{
  "text_id": "sblgnt",
  "name": "SBL Greek New Testament",
  "abbreviation": "SBLGNT",
  "language_id": "grc",
  "tradition_id": "eclectic",
  "editor_or_compiler": "SBL",
  "year": 2010,
  "license": "CC-BY-SA"
}
```

License shown is illustrative; actual datasets MUST comply with Open Data Requirement section.

**Verse:**
```json
{
  "verse_id": "JHN.1.1",
  "book_id": "JHN",
  "chapter": 1,
  "verse": 1
}
```

**Lemma:**
```json
{
  "lemma_id": "lemma.grc.logos.G3056",
  "language_id": "grc",
  "surface": "λόγος",
  "transliteration": "logos",
  "gloss": ["word", "speech", "reason", "account", "matter"],
  "strongs_id": "G3056"
}
```

**Word:**
```json
{
  "word_id": "JHN.1.1.sblgnt.w5",
  "verse_id": "JHN.1.1",
  "text_id": "sblgnt",
  "position": 5,
  "surface": "λόγος",
  "normalized": "λογος"
}
```

**Morpheme:**
```json
{
  "morpheme_id": "JHN.1.1.sblgnt.m5",
  "word_id": "JHN.1.1.sblgnt.w5",
  "verse_id": "JHN.1.1",
  "text_id": "sblgnt",
  "position": 5,
  "surface": "λόγος",
  "lemma_id": "lemma.grc.logos.G3056",
  "type": "root"
}
```

**Alignment:**
```json
{
  "alignment_id": "align.JHN.1.1.sblgnt-kjv1769.01",
  "verse_id": "JHN.1.1",
  "source_text_id": "sblgnt",
  "target_text_id": "kjv1769",
  "source_morpheme_id": "JHN.1.1.sblgnt.m5",
  "target_morpheme_id": "JHN.1.1.kjv1769.m6",
  "confidence": 1.0,
  "alignment_type": "translation"
}
```

Meaning: λόγος → Word

---

## Terminology

This section defines key terms used throughout this specification.

**Dataset Instance**: A coherent collection of entities published together under a single schema version and canonical reference system.

Unless otherwise specified, "dataset" in this document refers to a Dataset Instance.

**Canonical Reference Structures**: Text-independent entities (Language, Book, Chapter, Verse, TextTradition, TextSource) that define the reference framework.

**Text-Specific Annotation Data**: Per-text-source entities (Word, Morpheme, Token, Alignment) that contain linguistic annotations.

**Conceptual Hierarchy**: The implied Book → Chapter → Verse structure, regardless of whether Chapter entities are materialized.

**Open Vocabulary**: A field that accepts any string value unless otherwise constrained.

**Future Versions**: Unless otherwise specified, "future versions" refers to any version beyond v0.2.0, including both minor additions and major breaking changes.

---

## Dataset Instance Scope

Unless otherwise specified, all identifiers, uniqueness
requirements, and constraints in this specification apply
within a single dataset instance.

Independent dataset instances MAY reuse identifiers without
conflict.

Cross-dataset interoperability requires external coordination
or mapping mechanisms.

---

## Version

```
schema_name: OpenBiblicalDataset
schema_version: 0.2.0
schema_url: https://github.com/thephimart/openbiblicaldataset/spec/schema.md
```

Version policy:

```
Major version → breaking schema change
Minor version → backward-compatible schema additions
Patch → clarifications, documentation fixes, or non-normative changes
```

A dataset instance corresponds to a specific published
release or build of data, not merely a schema version.

See Terminology section for definition of Dataset Instance.

## Dataset Descriptor (Normative)

Dataset identity fields:
```
dataset_id: UUID (REQUIRED)
dataset_name: string (optional)
dataset_version: string (optional)
parent_dataset_id: UUID (optional)
build_timestamp: ISO 8601 datetime (optional)
dataset_license: string (optional)
dataset_copyright: string (optional)
dataset_publisher: string (optional)
dataset_url: string (optional)
```

The dataset descriptor MUST be stored at the canonical path,
relative to the dataset root:

data/core/dataset.json

This file defines the identity of the dataset instance and is
required for correct interpretation of the corpus.

The dataset root is the top-level directory containing
the data/ directory defined in the Repository Layout section.

dataset_license SHOULD specify the license governing the dataset
as a whole, which may differ from individual TextSource licenses.

dataset_version identifies the version of the dataset instance
according to the publisher’s versioning scheme and is independent
of schema_version.

dataset_version SHOULD follow semantic versioning
(SemVer) where applicable. Alternative versioning
schemes (e.g., date-based releases or institutional
identifiers) are permitted provided versions are
monotonically ordered and stable.

parent_dataset_id identifies the dataset instance from
which this dataset was derived, if applicable.

This field enables provenance tracking across independent
dataset releases and derivative works.

Normative dataset identity fields MUST appear only in this file.
Conforming implementations MUST treat dataset.json
as authoritative when conflicts occur with other metadata.
Implementations MUST NOT override descriptor values using
external configuration.

Additional descriptive metadata MAY be provided in separate files
(e.g., dataset-metadata.json at repository root). Such files are
informational and MUST NOT contradict the descriptor.

### Descriptor Role

The dataset descriptor defines:

- dataset identity
- version of the dataset instance
- licensing of the dataset as a whole
- publication metadata required for interpretation

Without this file, a dataset instance is non-conformant.

A repository SHOULD contain only one dataset instance.
Repositories containing multiple dataset instances MUST clearly
separate them into distinct dataset roots, each with its own
dataset.json descriptor.

### Dataset Instance Identity

A dataset instance MUST include a globally unique identifier
(e.g., UUID or release tag) to distinguish independent builds.

dataset_id identifies a specific dataset instance and MUST change
whenever a new dataset build is published.
dataset_id values MUST NOT be reused across independent
dataset instances, even if content is identical.

A dataset instance MAY include any subset of books
defined in the canonical Book list.

The schema does not require complete coverage
of any canon or testament.

Partial datasets are valid provided all referenced
entities are internally consistent.

Entity relationships:

```
Language
   ↓
TextTradition
   ↓
TextSource

Book
   ↓
Chapter
   ↓
Verse
   ↓
Word
   ↓
Morpheme
   ↓
Lemma
   ↓
Strong's (optional)

TextSource MAY reference Book via books_included
Text data references Verse via verse_id,
which implicitly determines Chapter and Book.

Alignment entities connect morphemes across text sources.
```

Canonical hierarchy authority:

Book → Chapter → Verse forms the authoritative structural chain.

Verse identifiers encode Book and Chapter for human readability,
but Chapter entities remain the canonical container for verses
when present.

If Chapter entities are omitted, hierarchy is inferred from verse_id.
If present, Chapter entities MUST be internally consistent with verse_id.

Note: Book, Chapter, and Verse entities are canonical reference structures
independent of any specific text source.

## Hierarchy Integrity Rules

Implementations SHOULD enforce the following invariants:

1. Every Chapter MUST belong to exactly one Book.
2. Every Verse MUST belong to exactly one conceptual Chapter,
   whether or not Chapter entities are materialized.
3. Verse.book_id MUST equal Chapter.book_id of the Chapter referenced by chapter_id, when present.
4. No Chapter MAY exist without its parent Book.
5. No Verse MAY exist without its parent Book.

A Chapter MAY exist without Verse entities for structural purposes.
A Verse MUST belong to exactly one Book (either explicitly via book_id
or implicitly via verse_id).

Note: Version 0.2.0 retains Token entities for compatibility
with existing datasets. Future versions will prefer Word and
Morpheme as the canonical representation.

Removal of deprecated entities is not guaranteed and depends on ecosystem adoption.

---

## Canonical ID Rules

All references to "global uniqueness" in this document mean within a dataset instance unless otherwise specified.

All identifiers MUST be:

* stable
* deterministic
* human readable (ASCII-only, without binary or encoded forms)
* never reused
* globally unique within a dataset instance

Each entity type MUST NOT contain duplicate primary identifiers.

Identifiers MUST NOT be reused within a dataset instance,
even if the original entity is removed in a later revision.

Identifiers are unique within their entity type unless otherwise specified.
(See Dataset Instance definition in Version section.)

Identifiers encode structural location only and MUST NOT be
interpreted as semantic information about the text.
Identifier formats are for human readability only and
MUST NOT be parsed to infer hierarchy when explicit fields exist.

Identifiers MUST NOT change once assigned.
If data corrections are required, a new entity MUST be created.

Identifiers are immutable within a dataset instance.
Different dataset instances MAY assign different identifiers to equivalent entities.
Identifiers are not guaranteed to be unique across independent dataset instances.

Corrections require a new dataset instance rather than ID reassignment.

Identifier case policy:
- Alignment identifiers use the lowercase prefix "align".
  Other components retain their native identifier conventions.
- Book IDs use uppercase
- Other entity IDs follow documented conventions

All IDs are case-sensitive. For example, GEN and gen are different identifiers.

Implementations SHOULD avoid relying on case differences
alone to distinguish identifiers in filesystem paths.

Identifiers MUST use only ASCII characters:

```
[a-zA-Z0-9._-]
```

No whitespace, no Unicode characters in identifiers.

Text fields (surface, gloss, name, etc.) MUST use UTF-8 and MAY contain
Unicode characters including Hebrew, Greek, and diacritics.

### Foreign-Key Reference Semantics

For relational database implementations, each entity's *_id field is its primary identifier.
When a *_id field refers to another entity type,
it functions as a foreign key.

- `word_id` references Word entity (primary key)
- `morpheme_id` references Morpheme entity (primary key)
- `lemma_id` references Lemma entity (primary key)
- `text_id` references TextSource entity (primary key)
- `verse_id` references Verse entity (primary key)
- `book_id` references Book entity (primary key)
- `chapter_id` references Chapter entity (primary key)
- `tradition_id` references TextTradition entity (primary key)
- `language_id` references Language entity (primary key)
- `strongs_id` references StrongsEntry entity (primary key, optional)
- `source_morpheme_id` references Morpheme entity (primary key)
- `target_morpheme_id` references Morpheme entity (primary key)
- `source_text_id` references TextSource entity (primary key)
- `target_text_id` references TextSource entity (primary key)
- `source_token_id` references Token entity (primary key, optional)
- `target_token_id` references Token entity (primary key, optional)

Lemma.strongs_id references StrongsEntry.strongs_id when present.

If Lemma.strongs_id is present and a StrongsEntry entity with that identifier exists, it MUST reference the corresponding StrongsEntry.

### Sorting and Serialization

Recommended primary sort order for text data:

```
(text_id, verse_id, position)
```

Because verse_id encodes Book, Chapter, and Verse,
this ordering approximates canonical reading order.
Implementations requiring strict canonical order
SHOULD use (Book.canon_order, Chapter.chapter, Verse.verse).

This ensures deterministic serialization and diff-friendly datasets.

Datasets SHOULD be serialized deterministically to support reproducible builds.

Position values always start at 1.
Position values reflect logical reading order, not visual layout order.

### Canonical Ordering

Canonical ordering of the corpus is defined by:

```
(Book.canon_order, Chapter.chapter, Verse.verse)
```

Implementations SHOULD preserve this ordering when presenting
or serializing canonical text sequences.

Implementations SHOULD NOT rely on lexicographic ordering
of verse_id for canonical sequencing.
Canonical order is defined solely by
(Book.canon_order, Chapter.chapter, Verse.verse).

---

For relational database implementations, these indexes are recommended:

```
Word:         (text_id, verse_id, position)
Morpheme:     (text_id, verse_id, position)
Alignment:    (verse_id)
Lemma:        (language_id, transliteration)
```

### Structural Scalability

Datasets may be partitioned by Book, Chapter, or TextSource
for storage efficiency.

Partitioning MUST NOT break hierarchy integrity:

- A partition containing Verse entities MUST also include
  the corresponding Book and Chapter metadata,
  or reference a shared canonical core dataset.

Partitions MUST preserve referential integrity across entities.
External references MUST resolve to a canonical shared dataset.

Implementations MUST NOT change identifiers when partitioning data.

---

## Book ID

Standard canonical abbreviations.

Book IDs MUST use uppercase ASCII letters [A-Z] and MAY include digits [0-9].

Examples:

```
GEN
EXO
LEV
NUM
DEU
PSA
ISA
MAT
MRK
LUK
JHN
ROM
REV
```

---

## Verse ID

Format:

```
BOOK.CHAPTER.VERSE
```

Examples:

```
GEN.1.1
PSA.23.1
JHN.1.1
ROM.8.28
```

---

## Chapter ID

Format:

```
BOOK.CHAPTER
```

Examples:

```
GEN.1
PSA.23
JHN.1
ROM.8
```

---

## Token ID

Format:

```
VERSE.TEXTID.t#
```

token_id MUST correspond to the verse_id and text_id fields.

Examples:

```
JHN.1.1.sblgnt.t5
JHN.1.1.kjv1769.t6
```

---

## Lemma ID

Format:

```
lemma.<language>.<transliteration>.<strongs_id>
```

Examples:

```
lemma.grc.logos.G3056
lemma.grc.agape.G26
lemma.heb.dabar.H1697
lemma.heb.chesed.H2617
lemma.eng.word
```

If a lemma does not have an associated Strong's number, the ID
may omit the Strong's component.

For languages written in Latin script, transliteration MAY equal the surface form.

Projects MUST ensure that each lemma_id is globally unique within a dataset instance.
Transliteration alone MUST NOT be relied upon to guarantee uniqueness.
Implementations MAY append a numeric disambiguator when necessary.

Note: Transliteration should follow a project-standard transliteration scheme
defined in the repository documentation to ensure deterministic IDs.

---

## Transliteration Standard

This schema uses SBL transliteration as the recommended standard:

- Greek: SBL transliteration standard
- Hebrew: SBL transliteration standard

Alternative standards (BGN/PCGN, ISO) may be used provided
the scheme is documented consistently.

For languages without a single dominant transliteration system,
projects MUST document the chosen standard to ensure
deterministic lemma identifiers.

Within a dataset instance, a single transliteration scheme MUST be used per language.

---

## Word ID

Format:

```
VERSE.TEXTID.w#
```

word_id MUST correspond to the verse_id field.

Examples:

```
GEN.1.1.wlc.w3  (verse_id: GEN.1.1)
JHN.1.1.sblgnt.w5  (verse_id: JHN.1.1)
```

---

## Morpheme ID

Format:

```
VERSE.TEXTID.m#
```

Examples:

```
GEN.1.1.wlc.m12
JHN.1.1.sblgnt.m5
```

---

## Alignment ID

Format:

```
align.<VERSE>.<SOURCE_TEXT_ID>-<TARGET_TEXT_ID>.<NUMBER>
```

NUMBER is a zero-padded integer unique within each
(verse_id, source_text_id, target_text_id) scope.

Examples:

```
align.JHN.1.1.sblgnt-kjv1769.01
align.JHN.1.1.sblgnt-kjv1769.02
align.JHN.1.1.sblgnt-kjv1769.03
align.GEN.1.1.wlc-kjv1769.01
align.GEN.1.1.wlc-kjv1769.02
```

Note: Alignment IDs use lowercase to avoid filesystem issues.
Only the prefix "align" is lowercase; other components follow
their native identifier conventions.
Other canonical identifiers (such as book IDs) follow traditional uppercase abbreviations.

---

## Position Semantics

The `position` field appears in Word, Token, and Morpheme entities.

**Definition:** Integer representing the order of the item within the verse.
Ordering is determined by the original text sequence.

For each entity type that uses a position field,
the tuple (verse_id, text_id, position) MUST be unique.

Position numbering is scoped to the tuple
(verse_id, text_id, entity_type).

Word, Token, and Morpheme positions form independent sequences.

For Morpheme entities, `position` refers to the order within the verse,
not within the word. Use `position_in_word` for intra-word ordering.

Morpheme position MUST follow the order of appearance within the verse, while position_in_word defines the order within the parent word.

Morpheme.position values within a verse MUST reflect the order
in which the parent words appear.

Position values always increase in the logical reading order
of the language, not visual rendering order. For right-to-left
languages (e.g., Hebrew), position 1 represents the rightmost
word in the verse.

Position values MUST be positive integers starting at 1.
Position values MUST NOT skip numbers.
Position sequences MUST be strictly increasing by 1.

Position does not encode time or revision order; it represents
logical reading order within a verse.

---

## Field Conventions

Fields listed without annotation are required.

Fields marked "(optional)" may be null or omitted
depending on the serialization format.

Surface fields represent a single orthographic unit and MUST NOT contain leading or trailing whitespace.

Fields described as "open vocabulary" accept any string value unless otherwise constrained.

Each entity's *_id field is its primary key.

---

## Text Encoding

All text fields MUST use UTF-8 encoding.

All serialized dataset files (JSON, CSV, XML, etc.) MUST use UTF-8 encoding.

Serialized datasets SHOULD be encoded as UTF-8 without BOM.

Serialized files SHOULD use LF (\n) line endings.

Implementations SHOULD use Unicode NFC normalization.

Normalization processes MUST be deterministic
within a dataset instance.

Entity collections SHOULD be serialized as JSON arrays
of objects of a single entity type.

Files SHOULD NOT mix different entity types.

Ordering within files SHOULD follow deterministic
sorting rules defined in this schema.

Surface forms MUST preserve the original orthography
of the source text, including diacritics when available.

Example:

Hebrew: בְּרֵאשִׁית
Greek: λόγος

---

## Optional Metadata Fields

Many datasets include timestamps. These optional fields may be
added to any entity:

```
created_at
updated_at
source_reference
```

Timestamps SHOULD use ISO 8601 format with UTC timezone.

source_reference MAY contain a bibliographic citation,
URI, or identifier describing the origin of the data.
Projects SHOULD document citation formats used.

---

## Entities

Entities are designed to be serializable as JSON objects.
Datasets may represent them as JSON, relational tables, or other
structured formats provided the field semantics remain consistent.

Examples use JSON for illustration. The schema is serialization-agnostic.

---

## Language

Represents a human language.

language_id is the primary key.

### Fields

```
language_id
name
iso639_3
text_direction
```

Language codes follow ISO 639-3 standards.

language_id SHOULD match iso639_3 when applicable.

Values:
- ltr = left-to-right
- rtl = right-to-left

text_direction indicates logical reading order of the script,
not rendering direction in display systems.

### Schema

```json
{
  "language_id": "string",
  "name": "string",
  "iso639_3": "string",
  "text_direction": "ltr|rtl"
}
```

### Example

```json
{
  "language_id": "heb",
  "name": "Biblical Hebrew",
  "iso639_3": "heb",
  "text_direction": "rtl"
}
```

### Language Codes

Currently supported language IDs include (illustrative, not exhaustive):

```
heb  – Biblical Hebrew
grc  – Koine Greek
eng  – English
```

Future languages may include (but are not limited to):

```
lat  – Latin
syr  – Syriac
cop  – Coptic
deu  – German
spa  – Spanish
```

---

## Book

Defines books of the Biblical canon.

book_id is the primary key.

Book, Chapter, and Verse entities are canonical reference structures
independent of any specific text source.

Note: Canon order varies between traditions (Protestant, Catholic,
Orthodox, Hebrew Tanakh). Future versions may introduce
canon_variant or canon_mapping entities to handle these differences.

The dataset MUST define a canonical Book list
covering all books referenced by entities in the dataset.

Every Book.book_id referenced by any entity in the dataset MUST correspond to an existing Book entity.

testament values are conventional labels for compatibility
and do not imply theological positions.

testament is an open vocabulary field.

Book.canon_order MUST be unique within the dataset.
Book.canon_order SHOULD form a contiguous sequence starting at 1.

### Fields

```
book_id
name
abbreviation (optional)
canonical_name (optional)
canon_order
testament
```

### Schema

```json
{
  "book_id": "string",
  "name": "string",
  "abbreviation": "string|null",
  "canonical_name": "string|null",
  "canon_order": "integer",
  "testament": "string"
}
```

Recommended values: OT, NT. Additional values MAY be used for datasets that include deuterocanonical or other corpora.

### Example

```json
{
  "book_id": "GEN",
  "name": "Genesis",
  "abbreviation": "Gen",
  "canonical_name": "The First Book of Moses",
  "canon_order": 1,
  "testament": "OT"
}
```

---

## Verse

Defines verse locations independent of text edition.

verse_id is the primary key.

Verse entities are language-neutral reference locations
and MUST NOT encode language-specific information.

Verse numbering follows a canonical numbering scheme selected
by the dataset.

For Hebrew Bible texts, Masoretic numbering is recommended.
Other traditions (LXX, Vulgate, modern translations) may differ.

Version 0.2.0 supports exactly one canonical verse numbering scheme
per dataset instance.

Datasets combining multiple traditions MUST normalize all Verse
entities to a single chosen numbering system.

Alternate numbering systems SHOULD be represented using external
mapping datasets until VerseMapping entities are introduced.

Verse entities represent reference locations only and MUST NOT contain
textual content.

Multiple TextSource entities may provide text for the same Verse.

Verse entities need not form a contiguous sequence within a chapter.

A Verse entity MAY exist even if no TextSource
provides text for that verse.

### Fields

```
verse_id
book_id
chapter_id (optional, derived from verse_id as BOOK.CHAPTER)
chapter
verse
```

The chapter field is redundant and MUST equal the chapter component of verse_id.

Verse identifiers are globally unique within a dataset instance
(see Canonical ID Rules).

Verse ID is case-sensitive.

Implementations MUST preserve identifier case during serialization and storage.

Verse identifiers are language-independent canonical references.

chapter_id MAY be null for minimal datasets.

Datasets omitting Chapter entities MUST ensure that
all hierarchy information is derivable from verse_id.

verse_id is the canonical primary identifier for Verse entities.
Implementations SHOULD NOT introduce alternative surrogate keys
for canonical reference purposes.

Constraints:

- Verse.book_id MUST equal BOOK portion of verse_id
- Verse.book_id MUST reference an existing Book.book_id
- Verse.chapter MUST equal CHAPTER portion of verse_id
- Verse.verse MUST equal VERSE portion of verse_id

Verse numbers MUST be positive integers starting at 1.

book_id duplicates information encoded in verse_id
to simplify querying and indexing.
Implementations MUST ensure consistency between fields.

Structural constraint:

If Chapter entities exist in the dataset,
every Verse MUST reference a valid Chapter
either explicitly via chapter_id or implicitly
derivable from verse_id.

A Verse MUST belong to exactly one conceptual Chapter,
whether or not Chapter entities are materialized.

Implementations SHOULD treat verse_id as an opaque identifier and SHOULD NOT rely solely on string parsing for hierarchy reconstruction.
Implementations MUST NOT rely solely on string parsing of verse_id
to reconstruct hierarchy when explicit fields are present.

If chapter_id is present:

- chapter_id MUST equal BOOK.CHAPTER
- Verse.book_id MUST equal Chapter.book_id
- Verse.chapter MUST equal Chapter.chapter
- Chapter.chapter_id MUST equal Verse.chapter_id
- The referenced Chapter MUST belong to the same Book

Derived identifiers MUST NOT contradict explicit values.

Implementations SHOULD treat verse_id as the canonical identifier
for the verse.

When explicit fields (book_id, chapter, chapter_id) are present,
they MUST be consistent with verse_id.

Datasets containing contradictory values are non-conformant.
Implementations MUST report such inconsistencies as validation errors.

### Schema

```json
{
  "verse_id": "string",
  "book_id": "string",
  "chapter_id": "string|null",
  "chapter": "integer",
  "verse": "integer"
}
```

### Example

```json
{
  "verse_id": "GEN.1.1",
  "book_id": "GEN",
  "chapter_id": "GEN.1",
  "chapter": 1,
  "verse": 1
}
```

---

## Chapter

Represents chapter-level metadata within a book.

chapter_id is the primary key.

Chapter is a core structural entity in the canonical hierarchy.

Chapter is always part of the conceptual hierarchy even when not materialized as an entity.

When Chapter entities are omitted, the conceptual chapter structure is represented solely by verse_id and chapter fields.

Minimal datasets MAY omit Chapter entities for lightweight use,
but production datasets SHOULD include them to ensure structural
consistency, metadata support, and interoperability.

When Chapter entities are present, they provide the explicit authoritative
container for Verse entities.

Useful for chapter-level headings, titles, per-chapter alignment,
alternate numbering schemes, and rich metadata.

### Fields

```
chapter_id
book_id
chapter
title (optional)
```

Chapter.book_id references Book.book_id

Chapter identifiers are globally unique within a dataset instance.
A Chapter MUST exist for a given BOOK.CHAPTER pair at most once.

Constraints:
- Chapter.chapter_id MUST equal BOOK.CHAPTER
- Chapter.book_id MUST equal BOOK portion of chapter_id
- Chapter.book_id MUST reference an existing Book.book_id
- Chapter.chapter MUST equal CHAPTER portion of chapter_id

Chapter numbers MUST be positive integers starting at 1.

A Chapter MAY exist without Verse entities for structural purposes,
but production datasets SHOULD avoid empty chapters.

If Chapter entities are omitted, all chapter-level constraints
MUST be derivable from Verse entities.

### Schema

```json
{
  "chapter_id": "string",
  "book_id": "string",
  "chapter": "integer",
  "title": "string|null"
}
```

### Example

```json
{
  "chapter_id": "GEN.1",
  "book_id": "GEN",
  "chapter": 1,
  "title": "The Beginning"
}
```

---

## TextTradition

Represents textual families or traditions (hereafter "tradition").

tradition_id is the primary key.

Examples:

* Masoretic Text
* Alexandrian Greek
* Byzantine Greek
* King James tradition

### Fields

```
tradition_id
name
language_id
description
```

TextTradition.language_id MUST reference an existing Language.language_id.

### Schema

```json
{
  "tradition_id": "string",
  "name": "string",
  "language_id": "string",
  "description": "string"
}
```

### Example

```json
{
  "tradition_id": "masoretic",
  "name": "Masoretic Text",
  "language_id": "heb",
  "description": "Traditional Hebrew Bible textual tradition"
}
```

---

## TextSource

Represents a specific edition of a text.

text_id is the primary key.

Examples:

* Westminster Leningrad Codex
* SBL Greek New Testament
* Cambridge KJV 1888

### Fields

```
text_id
name
abbreviation (optional)
language_id
tradition_id
editor_or_compiler (optional)
year (integer|null)
license
books_included (optional)
```

books_included MAY specify which books this text source covers
(e.g., for partial New Testament manuscripts).
It contains Book.book_id values.

TextSource.text_id MUST be unique within the dataset.

TextSource.text_id values SHOULD use lowercase ASCII
to avoid filesystem portability issues.

TextSource.text_id is case-sensitive.

TextSource.language_id SHOULD equal the language_id
of the referenced TextTradition.

TextTraditions normally correspond to a primary language, but multilingual
or derived sources are permitted (e.g., diglot editions, interlinear texts,
parallel publications, modern translations derived from another tradition).

TextSource.language_id SHOULD normally match the primary language of the
referenced TextTradition unless the source is multilingual, derivative, or comparative.

If books_included is null, coverage is unspecified and
implementations MUST infer coverage from the verses present.

Constraint:
If books_included is present, each value MUST reference
an existing Book.book_id in the dataset.

books_included does not guarantee that all verses in those books are present.

books_included does not restrict the creation of Alignment entities,
which are governed solely by Verse references.

If books_included is an empty array, the TextSource
is considered to contain no books and SHOULD NOT be
used to provide text data.

TextSource entities MAY omit verses even within included books.
Absence of text does not imply absence of the canonical verse.

TextSource entities MAY contain incomplete coverage
within included books, including isolated verses
or fragments.

TextSource entities are independent textual witnesses.
Differences between sources are expected and do not
indicate inconsistency.

### Schema

```json
{
  "text_id": "string",
  "name": "string",
  "abbreviation": "string|null",
  "language_id": "string",
  "tradition_id": "string",
  "editor_or_compiler": "string|null",
  "year": "integer|null",
  "license": "string",
  "books_included": "string[]|null"
}
```

license SHOULD identify the governing license of the text content.

Year SHOULD use proleptic Gregorian year numbering (ISO 8601).

### Example

```json
{
  "text_id": "wlc",
  "name": "Westminster Leningrad Codex",
  "abbreviation": "WLC",
  "language_id": "heb",
  "tradition_id": "masoretic",
  "editor_or_compiler": null,
  "year": null,
  "license": "Public Domain"
}
```

---

## Word

Represents a surface word exactly as written in the text edition.
Word entities always represent lexical words, never punctuation.
Punctuation is handled via Token entities.

word_id is the primary key.

Word.surface MUST NOT contain punctuation characters.

Language-specific orthographic marks intrinsic to the script
(e.g., Hebrew cantillation marks, Arabic diacritics, or other
combining marks integral to the writing system) are not considered
punctuation for this rule.

The classification of punctuation versus orthographic marks is
language-specific and MUST be documented by the dataset.

If Token entities are omitted, punctuation is not represented in the dataset.

Word segmentation follows the conventions of the specific text source.

For languages that do not use whitespace to delimit words
(e.g., Chinese, Thai, Japanese), word segmentation is
editorial and may vary between TextSource entities.

Different segmentations are permitted provided positions
reflect the chosen segmentation consistently.

Normalization rules are language-specific and MAY include
case folding, diacritic removal, or orthographic normalization.
For scripts without case distinctions, normalization may be
identical to the surface form.
Normalization rules MUST be documented by the dataset and are not defined by this schema.

Position sequences for Word, Token, and Morpheme entities
are independent and MUST NOT be assumed to align numerically.

Words MAY exist without Morpheme entities.

### Fields

```
word_id
verse_id
text_id
position
surface
normalized (optional)
```

normalized: canonical form used for search and comparison
(e.g., removal of accents or diacritics).

If normalized is present, it MUST be derived from surface following
normalization rules (e.g., removing accents).
Normalization rules MUST be deterministic within a dataset.

The normalized field is language-specific and not guaranteed to be
comparable across different languages or scripts.

normalized values are not required to be unique.

normalized MAY equal surface when no normalization is applied.

### Schema

```json
{
  "word_id": "string",
  "verse_id": "string",
  "text_id": "string",
  "position": "integer",
  "surface": "string",
  "normalized": "string|null"
}
```

### Example

```json
{
  "word_id": "GEN.1.1.wlc.w1",
  "verse_id": "GEN.1.1",
  "text_id": "wlc",
  "position": 1,
  "surface": "בראשית",
  "normalized": "בראשית"
}
```

Constraints:
- Word.text_id MUST reference an existing TextSource
- Word.text_id MUST reference a TextSource whose language_id
  defines the language of the word surface.
- Word.verse_id MUST reference an existing Verse

If TextSource.books_included is present,
the referenced Verse MUST belong to one of those books.

Word.position values within a verse MUST form a contiguous sequence starting at 1.

All Word, Token, and Morpheme entities referencing a TextSource
MUST use the same language as TextSource.language_id.

Lemma references occur only through Morpheme or Token entities in Version 0.2.0.

Note: Greek clitics (καί, τε, δέ) may be split or retained
as single tokens depending on the tokenization convention.
This decision is deferred to tokenization.md.

---

## Token

Status: Deprecated compatibility entity.

Represents a legacy word-level annotation unit used in existing datasets.
New datasets should prefer Word and Morpheme entities.

token_id is the primary key.

Token exists for compatibility with historical corpora such as
Strong's-based tagging datasets.

Datasets not using Token entities will not represent
punctuation explicitly unless a future entity is introduced.

Implementations requiring punctuation-level data MUST include Token entities.

New datasets SHOULD use Word and Morpheme entities.
Token is a legacy compatibility entity and SHOULD NOT be used in new datasets.
Future major versions may remove Token after sufficient migration.

New datasets SHOULD omit Token entities unless punctuation-level or legacy compatibility data is required.

Future versions may provide automated migration
guidelines from Token-based datasets.

### Punctuation Handling

Punctuation marks MUST be represented as separate tokens
and MUST NOT be attached to word surfaces.

Examples:

```
λόγος,
→ λόγος
→ ,
```

Modern Greek punctuation marks:

- `.` period
- `,` comma
- `·` Greek middle dot (semicolon)
- `;` Greek question mark

Hebrew punctuation (e.g., ׃ sof pasuq) should also be
treated as separate tokens.

### Fields

```
token_id
verse_id
text_id
position
surface
token_type (optional)
lemma_id (optional)
word_id (optional)
morpheme_id (optional)
```

Token entities are independent legacy units.
Implementations SHOULD NOT assume a one-to-one mapping between Token and Word.

A dataset MAY include both Word and Token entities for the same TextSource.

Constraints:
- If token_type = punctuation → both word_id and morpheme_id MUST be null
- If token_type = word → at least one of word_id or morpheme_id MUST be non-null
- Token.text_id MUST reference an existing TextSource
- Token.verse_id MUST reference an existing Verse
- For Token entities, the tuple (verse_id, text_id, position) MUST be unique.
- Token.position values within a verse SHOULD form a contiguous sequence starting at 1.

If word_id is present, the referenced Word MUST have
the same verse_id and text_id as the Token.

If morpheme_id is present, the referenced Morpheme MUST
have the same verse_id and text_id as the Token.

token_type values:

```
word
punctuation
number
marker
```

token_type is an open vocabulary.

If token_type is null, it MUST be interpreted as "word".
This maintains compatibility with legacy corpora.

Implementations SHOULD materialize the effective value during ingestion.

Token.morpheme_id allows direct linkage to morphological annotations
in legacy datasets and does not imply that Tokens are the canonical
containers of morphemes.

### Schema

```json
{
  "token_id": "string",
  "verse_id": "string",
  "text_id": "string",
  "position": "integer",
  "surface": "string",
  "token_type": "string|null",
  "lemma_id": "string|null",
  "word_id": "string|null",
  "morpheme_id": "string|null"
}
```

### Example

```json
{
  "token_id": "JHN.1.1.sblgnt.t7",
  "verse_id": "JHN.1.1",
  "text_id": "sblgnt",
  "position": 7,
  "surface": ",",
  "token_type": "punctuation",
  "lemma_id": null,
  "word_id": null,
  "morpheme_id": null
}
```

### Example

```json
{
  "token_id": "JHN.1.1.sblgnt.t5",
  "verse_id": "JHN.1.1",
  "text_id": "sblgnt",
  "position": 5,
  "surface": "λόγος",
  "lemma_id": "lemma.grc.logos.G3056",
  "word_id": null,
  "morpheme_id": null
}
```
(token_type defaults to "word" when null.)

---

## Morpheme

Represents the smallest meaningful linguistic unit within a word.

morpheme_id is the primary key.

Used for Hebrew prefixes and suffixes, and Greek compound structures.

For isolating languages with minimal morphology,
a Word MAY correspond to a single Morpheme.

Morpheme entities are optional for text sources that do not
provide morphological annotation.

Datasets MAY include Word-level data only.

### Fields

```
morpheme_id
word_id
verse_id
text_id
position
position_in_word (optional)
surface
lemma_id
type (optional)
pos (optional)
```

If position_in_word is null, intra-word ordering is undefined.

If position_in_word is present, morphemes belonging to the same word SHOULD have contiguous position_in_word values starting at 1.
Within a given word_id, position_in_word values MUST be unique.

pos (part-of-speech) is an open vocabulary field.
Implementations SHOULD document any POS tagset used.

Constraints:
- Morpheme.word_id MUST reference a Word
- Morpheme.verse_id MUST equal Word.verse_id
- Morpheme.text_id MUST equal Word.text_id
- Morpheme.text_id MUST reference an existing TextSource
- Morpheme.surface MUST be in the language of the parent TextSource
- Morpheme.lemma_id MUST reference a Lemma whose language_id
  matches the language of the parent TextSource
- Morpheme.position values within a verse MUST be unique and reflect reading order.
  They SHOULD form a contiguous sequence starting at 1 when morphemes are provided for all words in the verse.

A Word MAY contain zero or more Morpheme entities.
Each Morpheme MUST belong to exactly one Word.

The type field is an open vocabulary. Recommended values include:

```
prefix
root
suffix
article
preposition
conjunction
particle
pronoun
verb
noun
adjective
```

The list above is recommended but not exhaustive. Additional values may be introduced
as needed for specific linguistic traditions.

Future versions may add additional morphological categories as needed.

### Schema

```json
{
  "morpheme_id": "string",
  "word_id": "string",
  "verse_id": "string",
  "text_id": "string",
  "position": "integer",
  "position_in_word": "integer|null",
  "surface": "string",
  "lemma_id": "string",
  "type": "string|null",
  "pos": "string|null"
}
```

### Example

```json
{
  "morpheme_id": "GEN.1.1.wlc.m12",
  "word_id": "GEN.1.1.wlc.w3",
  "verse_id": "GEN.1.1",
  "text_id": "wlc",
  "position": 12,
  "surface": "ו",
  "lemma_id": "lemma.heb.ve.H2053",
  "type": "prefix"
}
```

---

## Lemma

Represents the dictionary form of a word.

lemma_id is the primary key.

Lemma entities are language-level lexical entries
and MAY be referenced by multiple TextSource entities.

Lemma entities are dataset-local identifiers and do not imply
global lexical identity across independent datasets.

### Fields

```
lemma_id
language_id
surface
transliteration
gloss
strongs_id (optional)
```

Version 0.2.0: gloss is an array of strings representing semantic senses.
The gloss_detail field provides optional provenance.

**Primary gloss field:**
```json
"gloss": ["create", "make", "choose", "cut"]
```

**Optional provenance (gloss_detail):**
```json
"gloss_detail": {
  "source": "strongs",
  "raw": ["beginning", "chief(-est)", "first(-fruits, part, time)", "principal thing"],
  "expanded": ["beginning", "chief", "chief-est", "first", "first-fruits", "first-part", "first-time", "principal thing"]
}
```

The raw array preserves the exact source text split at top-level delimiters.
The expanded array provides algorithmically expanded forms (e.g., BASE(-A, B) → BASE, BASE-A, BASE-B).

Implementations SHOULD treat gloss as a simple search aid,
not a full lexical definition.

Gloss represents normalized semantic keywords extracted from source glosses.
It is not guaranteed to be exhaustive or perfectly aligned with gloss_detail.expanded.
The gloss field SHOULD be suitable for indexing, search, or quick semantic filtering.
Gloss values SHOULD be unique within the array.
Ordering of gloss entries is not semantically significant.
Entries MAY be single words or multi-word phrases.
Gloss values MUST preserve source capitalization. Implementations MAY normalize case for search or comparison purposes.

Example good: ["God", "god", "Lord", "Spirit"]
Example bad: "The spoken word or the concept of divine reason..."

Lemma.language_id MUST reference an existing Language.language_id.

Lemma identifiers MUST be unique within the dataset instance.

### Schema

```json
{
  "lemma_id": "string",
  "language_id": "string",
  "surface": "string",
  "transliteration": "string",
  "gloss": "string[]",
  "gloss_detail": {
    "source": "string",
    "raw": "string[]",
    "expanded": "string[]"
  } | null
}
```

### Simple Example

```json
{
  "lemma_id": "lemma.grc.logos.G3056",
  "language_id": "grc",
  "surface": "λόγος",
  "transliteration": "logos",
  "gloss": ["word", "speech", "reason", "account", "matter"],
  "strongs_id": "G3056"
}
```

### Lossless Example (Strong's derived)

```json
{
  "lemma_id": "lemma.heb.reshiyth.H7225",
  "language_id": "heb",
  "surface": "רֵאשִׁית",
  "transliteration": "reshiyth",
  "gloss": ["beginning", "chief", "first", "principal thing"],
  "gloss_detail": {
    "source": "strongs",
    "raw": ["beginning", "chief(-est)", "first(-fruits, part, time)", "principal thing"],
    "expanded": ["beginning", "chief", "chief-est", "first", "first-fruits", "first-part", "first-time", "principal thing"]
  },
  "strongs_id": "H7225"
}
```

Hebrew example:

```json
{
  "lemma_id": "lemma.heb.dabar.H1697",
  "language_id": "heb",
  "surface": "דבר",
  "transliteration": "dabar",
  "gloss": ["word", "speech", "thing", "matter"],
  "strongs_id": "H1697"
}
```

---

## StrongsEntry

Represents entries from Strong's Concordance.

strongs_id is the primary key.

Note: Strong's numbers may vary slightly between editions
(e.g., Revised Strong's vs. Original). Future versions may
include edition identifiers for clarity.

Multiple Lemma entities MAY reference the same StrongsEntry.

StrongsEntry provides legacy lexical indexing and does not replace Lemma entities.

### Fields

```
strongs_id
language_id
lemma
gloss (optional)
```

StrongsEntry.language_id MUST reference an existing Language.language_id.

Strong's identifiers SHOULD follow the pattern:
G[0-9]+ for Greek
H[0-9]+ for Hebrew

StrongsEntry.strongs_id MUST be unique within the dataset.

### Schema

```json
{
  "strongs_id": "string",
  "language_id": "string",
  "lemma": "string",
  "gloss": "string[]|null"
}
```

### Example

```json
{
  "strongs_id": "G3056",
  "language_id": "grc",
  "lemma": "λόγος",
  "gloss": ["word", "speech", "reason", "account", "matter"]
}
```

Note: Strong's numbers are lexical references and do not
guarantee semantic equivalence across languages.

---

## SemanticDomain (Future Extension)

Represents semantic domains for organizing lemmas by meaning categories.

domain_id is the primary key.

This entity enables queries such as:
- all words related to "emotion"
- all words related to "authority"
- all words related to "movement"

Similar to the Louw-Nida semantic domain system.

### Fields

```
domain_id
name
description
parent_domain_id (optional)
```

### Schema

```json
{
  "domain_id": "string",
  "name": "string",
  "description": "string|null",
  "parent_domain_id": "string|null"
}
```

### Example

```json
{
  "domain_id": "communication",
  "name": "Communication",
  "description": "Words related to speaking and conveying information",
  "parent_domain_id": null
}
```

Note: This entity is reserved for future minor or major versions beyond v0.2.0.
Lemmas may be linked to semantic domains via a junction table.

---

## Alignment

Links morphemes across languages.

alignment_id is the primary key.

Alignments operate strictly between Morpheme entities in Version 0.2.0.
Word-level or token-level alignments are not defined as primary relations.
Morpheme-level alignment provides the smallest meaningful cross-language unit for translation comparison.

Alignments represent translation correspondence,
not lexical identity or semantic equivalence.

Constraint: source_text_id MUST NOT equal target_text_id.

Alignments are directional from source_text_id to target_text_id.
Reverse-direction alignments MAY be recorded as separate entities.
Bidirectional equivalence MUST NOT be inferred automatically or from a single alignment record.

Alignments always occur within the same verse_id.
Cross-verse alignments are not supported in Version 0.2.0.

Alignments operate at the Verse scope because verse boundaries
are the smallest cross-tradition reference units guaranteed
to be shared across text sources in Version 0.2.0.

Alignment entities require Morpheme entities in both source
and target text sources.

A dataset instance containing Alignment entities MUST include Morpheme entities for all referenced TextSources.

Alignments cannot be created for TextSources lacking Morpheme entities.

Datasets lacking morphological annotation cannot provide
morpheme-level alignments under Version 0.2.0.

Constraint: source_morpheme.verse_id MUST equal target_morpheme.verse_id
and MUST equal alignment.verse_id.

The verse_id of the source and target morphemes MUST match the
verse_id of the alignment entity.

alignment.source_morpheme_id MUST reference an existing morpheme.
alignment.target_morpheme_id MUST reference an existing morpheme.

source_text_id and target_text_id MUST reference
existing TextSource.text_id values.

source_morpheme_id MUST reference a Morpheme whose
text_id equals source_text_id.

target_morpheme_id MUST reference a Morpheme whose
text_id equals target_text_id.

Multi-target alignments are supported by creating multiple alignment
records. For example, one Greek morpheme aligning to two English words:

```
ἐν → in
ἐν → the
```

This preserves the many-to-many nature of translation relationships.

source_token_id and target_token_id are optional enhancements for
legacy alignment workflows and are not required for standard alignments.

### Fields

```
alignment_id
alignment_group_id (optional)
verse_id
source_text_id
target_text_id
source_morpheme_id
target_morpheme_id
source_token_id (optional)
target_token_id (optional)
confidence (0.0 - 1.0)
alignment_type
```

Token references are optional and may be omitted if the dataset does not include Token entities.

alignment_group_id enables grouped alignments for phrases and
discontinuous mappings. Multiple alignment records sharing the same
alignment_group_id represent a single translation relationship.

alignment_group_id SHOULD be a stable identifier within its scope.
alignment_group_id values have no meaning outside their
(verse_id, source_text_id, target_text_id) scope.
Implementations MUST NOT assume group identifiers are globally unique.
Implementations SHOULD generate deterministic group identifiers
to ensure reproducible datasets.

Alignment records sharing the same alignment_group_id SHOULD represent a single translation relationship and SHOULD use consistent alignment_type and confidence values.

Additional constraints:
- If source_token_id is present, it MUST reference a Token whose text_id equals source_text_id
- If source_token_id is present, the referenced Token MUST have verse_id equal to alignment.verse_id.
- If target_token_id is present, it MUST reference a Token whose text_id equals target_text_id
- If target_token_id is present, the referenced Token MUST have verse_id equal to alignment.verse_id.
- alignment_group_id values MAY repeat within the tuple
  (verse_id, source_text_id, target_text_id).
  Group identifiers have no meaning outside this scope.
  Only non-null alignment_group_id values identify a group;
  multiple records may omit this field.

A null alignment_group_id indicates that the alignment record is not part of any group.

source_text_id and target_text_id SHOULD refer to different languages.
Implementations MAY allow same-language alignment for comparing editions or textual variants.

confidence MUST be a numeric value in the closed interval [0.0, 1.0].
It represents annotator confidence in the alignment.
It MUST NOT be serialized as a string.
It represents subjective certainty, not statistical probability.
Confidence values MUST be finite numbers.
NaN and infinite values are invalid.

Confidence values MAY be stored with higher internal precision,
but SHOULD be serialized with at most two decimal places
using standard half-up rounding.
Trailing zeros MAY be omitted.
Binary floating-point artifacts MUST NOT be exposed in serialized output.

Implementations SHOULD normalize confidence values to a fixed decimal
precision during serialization to ensure deterministic output.

Confidence values are ordinal indicators of annotator certainty and SHOULD NOT be treated as probabilistic measures.

Confidence scale:

```
1.0  = certain alignment
0.75 = high confidence
0.5  = probable
0.25 = uncertain
```

The scale provides reference points; intermediate values are permitted.

alignment_type values (open vocabulary):

```
translation
semantic
note
paraphrase
functional
grammatical
none
```

none alignment_type indicates that the referenced morphemes
were evaluated and determined to have no direct translational
or lexical correspondence.

The alignment expresses an explicit absence of alignment,
not missing or unknown data.

Alignment records SHOULD be created when morphemes have been
evaluated but found to have no corresponding element in the
target text. This enables coverage analysis and prevents
ambiguity between "not aligned" and "not evaluated".

Even when alignment_type is "none", both source_morpheme_id and
target_morpheme_id MUST reference valid morphemes.

The referenced morphemes SHOULD represent the closest structural
correspondence within the verse when no lexical equivalent exists.

### Schema

```json
{
  "alignment_id": "string",
  "alignment_group_id": "string|null",
  "verse_id": "string",
  "source_text_id": "string",
  "target_text_id": "string",
  "source_morpheme_id": "string",
  "target_morpheme_id": "string",
  "source_token_id": "string|null",
  "target_token_id": "string|null",
  "confidence": "number",
  "alignment_type": "string"
}
```

Version 0.2.0 represents alignments as individual records,
which allows many-to-many relationships by using multiple rows.

Implementations should not assume alignments are strictly one-to-one.

### Example

```json
{
  "alignment_id": "align.JHN.1.1.sblgnt-kjv1769.01",
  "verse_id": "JHN.1.1",
  "source_text_id": "sblgnt",
  "target_text_id": "kjv1769",
  "source_morpheme_id": "JHN.1.1.sblgnt.m5",
  "target_morpheme_id": "JHN.1.1.kjv1769.m6",
  "confidence": 1.0,
  "alignment_type": "translation"
}
```

Meaning:

```
λόγος → Word
```

---

## Repository Layout

This layout is recommended for interoperability and tooling,
but conforming datasets MAY use alternative structures
provided all schema requirements are satisfied.

The schema defines two fundamental classes of data:

1. **Canonical Reference Structures** (text-independent, global)
   - Language, Book, Chapter, Verse, StrongsEntry, TextTradition, TextSource

2. **Text-Specific Annotation Data** (per text source)
   - Word, Morpheme, Token, Alignment

```
data/
  core/                      # Canonical reference entities (text-independent)
       languages.json
       books.json
       chapters.json          # optional
       verses.json
       traditions.json
       sources.json
       strongs.json          # optional
       dataset.json          # normative dataset descriptor

  texts/                     # TextSource-specific linguistic data
       <language_id>/
          <text_id>/
              words.json
              morphemes.json
              tokens.json          # optional (legacy)
              verse_text.json     # optional helper

  lemmas/
       lemmas_<language_id>.json

  alignments/               # Cross-text alignment data
       <source_text_id>-<target_text_id>.json
```

Lemma files are partitioned by language to avoid cross-language collisions.
Paths shown use forward slashes regardless of host operating system.
File names SHOULD use lowercase ASCII for portability.
Paths are case-sensitive regardless of host filesystem.

Repository-level descriptive metadata MAY be stored outside
data/core (e.g., dataset-metadata.json at repository root).
Such files are informational and not part of the normative schema.

Directory names use language_id values (e.g., heb, grc, eng) to guarantee machine compatibility.

Alignment files are named by text source pairs (e.g., sblgnt-kjv1769.json) rather than language pairs, supporting same-language alignments.

For scalability, data may be partitioned by text source within each language directory.

Core metadata (languages, books, chapters, verses, traditions, sources) should be separate from text data to ensure canonical reference.

Datasets distributed as archives MUST preserve
relative paths defined in this layout.

---

## Intentional Limitations (v0.2.0)

This schema intentionally excludes:

```
syntax trees
phrase structure
manuscript variants
semantic concept graphs
commentaries
cross references
```

Version 0.2.0 retains Token for backwards compatibility. Future versions SHOULD use Word and Morpheme entities.

These may be added in later versions.

Verse numbering MUST follow the dataset's canonical scheme even when traditions differ. For example, Psalm superscriptions may be counted as verse 0 in some traditions.

Verse numbering in the dataset MUST use positive integers starting at 1,
even when source traditions include verse 0 or alternate schemes.

The schema may be applied to other verse-structured corpora
provided canonical reference entities are defined.

---

## Future Extensions

Future extensions described in this document are informational and do not constitute a commitment to implement.

Future versions may introduce TextClassification to categorize texts
by manuscript family, edition type, or scholarly tradition.

Example classifications:
- Septuagint (LXX)
- Latin Vulgate
- Textus Receptus
- Masoretic Text

This may be implemented as a junction table between TextSource
and classification categories.

---

### VerseText Helper (Optional)

Many systems want the full verse string as a single field.
Future versions may add:

```json
{
  "verse_id": "GEN.1.1",
  "text_id": "wlc",
  "text": "בְּרֵאשִׁית בָּרָא אֱלֹהִים..."
}
```

This avoids reconstructing verse text from words.

VerseText is a convenience representation and MUST NOT be treated as authoritative segmentation.

---

### Language Extensions

Future versions may add:

- `language_family`: e.g., "semitic", "indo-european"
- `script`: e.g., "Hebrew", "Greek", "Latin"

Note: A `script` field is useful for multilingual datasets where a single language
may be written in multiple scripts (e.g., Serbian in Cyrillic vs. Latin).

These support research queries across language families.

---

### Manuscript Entity (Future)

Future versions may introduce Manuscript entities for handling
ancient manuscript witnesses.

```json
{
  "manuscript_id": "string",
  "name": "string",
  "siglum": "string",
  "date": "string",
  "text_id": "string"
}
```

Example manuscripts:
- P52 (Rylands Library Papyrus)
- Codex Sinaiticus (א)
- Codex Vaticanus (B)
- Codex Alexandrinus (A)

---

### Morphological Features (Future)

Critical for serious linguistic work.

```
MorphFeature
  feature_id
  name

MorphFeatureValue
  value_id
  feature_id
  value

MorphemeFeature (junction table)
  morpheme_id
  feature_id
  value_id
```

Example features: tense, voice, mood, case, gender, number, person, state (Hebrew), aspect.

---

### Proper Name Entity (Future)

Allows linking all occurrences of persons, places, and nations without theological interpretation.

```
ProperName
  name_id
  name
  name_type  // person, place, nation
```

---

### Intertextual Links (Future)

Links OT quotations in NT, parallel passages, and other textual relationships.

```
IntertextualLink
  link_id
  source_verse_id
  target_verse_id
  link_type  // quotation, allusion, echo
```

---

## Extension Policy

Implementations MAY include additional fields or entities not defined
in this specification provided that:

- All required fields defined by this schema are present and valid
- Additional fields do not alter the semantics of required fields
- Unknown fields MUST be ignored by conforming implementations

Extensions SHOULD use namespaced identifiers or clearly documented
conventions to avoid collisions with future schema versions.

---

## Validation and Error Handling

Data that violates REQUIRED or MUST-level constraints is non-conformant.

Conforming implementations:

- MUST NOT treat non-conformant data as valid
- MAY reject invalid datasets or report validation errors
- MAY support partial ingestion provided invalid entities are excluded

---

## Compliance

A dataset instance claiming compliance with this schema
MUST satisfy all REQUIRED and MUST-level constraints.

---

## Conformance Targets

This specification defines requirements for dataset instances.
It does not mandate specific behaviors for software implementations.

An implementation MAY claim support for this schema if it:

- Correctly parses and validates dataset instances
- Preserves all required fields and relationships
- Does not alter the semantics of normative data

Implementations MAY provide partial support for subsets of entities,
provided limitations are clearly documented.

Conformance of software does not imply endorsement of any dataset.

---

## Open Data Requirement

Official OpenBiblicalDataset distributions
MUST contain only public domain data or data released
under an OSI-approved or Creative Commons open license.
Datasets MUST NOT include proprietary or restricted content.

TextSource.license MUST accurately describe the legal
status of the source text.

Different TextSource entities within the same dataset instance MAY have different licenses provided all are redistributable.

Datasets MUST be freely redistributable in their entirety.

Derivative data produced from public domain or open
sources MAY be included provided the resulting dataset
remains freely redistributable.

---

## Design Principles

This schema prioritizes:

```
stability
clarity
open data compatibility
extensibility
linguistic accuracy
```

The schema encodes structure and annotation only
and does not privilege any textual tradition.

The schema is language-agnostic and supports any human language
regardless of script, morphology, or word-segmentation conventions.

The dataset built on this schema should function as a **foundational open infrastructure layer for Biblical computing**.

---

## Schema Stability Commitment

Version 0.2.0 defines the current stable production baseline.
Future breaking changes will be introduced only through
major version increments.
