# Alignment Grouping

This document clarifies alignment grouping for phrase-level or discontinuous
alignments using `alignment_group_id`, as defined in the schema.

## When to Use Groups

Use `alignment_group_id` when:

- A single translation relationship is represented by multiple alignment
  records.
- The correspondence is discontinuous or spans multiple morphemes.

## Group Semantics

From the schema:

- `alignment_group_id` values MAY repeat within
  `(verse_id, source_text_id, target_text_id)`.
- All records in a group SHOULD use consistent `alignment_type` and `confidence`.
- Null `alignment_group_id` indicates the record is not grouped.

## Example Pattern

```
align.GEN.1.1.wlc-kjv1769.01  group: G1
align.GEN.1.1.wlc-kjv1769.02  group: G1
```

Group identifiers are scoped and have no meaning outside the
`(verse_id, source_text_id, target_text_id)` scope.
Implementations SHOULD generate deterministic group identifiers.
