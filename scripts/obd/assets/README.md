# Decision-2 Frozen Assets

Frozen English lemma contract assets for the production build
(decision-2). Byte-identical copies of the verified proposal
baseline; SHA-256 identity is recorded in
[`docs/DERIVATION-v1.0.md`](/docs/DERIVATION-v1.0.md) (Decision-2
frozen English lemma contract section), which is the authoritative
derivation record for this build.

- `proposed-table.json` — irregular table, 235 entries (loader input)
- `proposed-rules.json` — five guarded suffix rules, 63 guards,
  uniform `min_remainder: 2` (loader input)
- `proposed-table-annotations.json` — entry annotations and disclosed
  merges (evidence; not a loader input)
- `proposed-rules-annotations.json` — rule and guard rationale
  (evidence; not a loader input)
- `proposed-table-owner-decisions.json` — eight unresolved owner
  cases, `status: owner-judgment` (evidence; not a loader input)

These assets are frozen. Do not edit them in place; corrections
proceed only through a documented, owner-approved revision recorded in
the derivation record.