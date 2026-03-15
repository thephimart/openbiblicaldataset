# Licensing and Source Attribution

This document summarizes licensing expectations from the schema. It does not
add new requirements.

## Open Data Requirement

Official OpenBiblicalDataset distributions MUST contain only public domain or
openly licensed data that is freely redistributable.

## TextSource Licensing

- `TextSource.license` MUST describe the legal status of the source text.
- Different text sources may have different licenses as long as each is open.

## Dataset-Level License

- `dataset_license` in the dataset descriptor describes the license of the
  dataset as a whole.
- Dataset-level licensing may differ from individual text source licenses.

## Attribution Fields

Optional fields such as `dataset_publisher`, `dataset_copyright`,
`dataset_url`, and `source_reference` may be used to record provenance.
