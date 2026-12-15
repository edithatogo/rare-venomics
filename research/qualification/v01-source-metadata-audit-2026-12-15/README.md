# V01 Source Metadata Audit Qualification

Scope: offline read-only V01.source_metadata bibliographic identifier,
provenance, deduplication, and rights-boundary audit plus deterministic
synthetic verification controls.

## Qualification summary

- Work package: `WP-V01-SOURCE-METADATA-AUDIT-01`.
- Base revision: `acff81187f583a468b25f25f383148b44ec2cdd0`.
- All checks passed: True.
- Promotes V01.source_metadata: False.
- Promotes V01.event_source_bytes: False.
- Admits event rows: False.
- Admits clinical inference: False.

## Repository read-only audit

| Metric | Value |
| --- | --- |
| Audit passed | True |
| Scanned JSON files | 317 |
| Duplicate-key or parse errors | 0 |
| DOI occurrences / unique / invalid | 553 / 399 / 0 |
| PMID occurrences / unique / invalid | 201 / 160 / 0 |
| PMCID occurrences / unique / invalid | 178 / 160 / 0 |
| SHA-256 occurrences / unique / invalid | 6686 / 2168 / 0 |
| Cross-file bibliographic conflicts | 0 |
| Boundary flags checked / violations | 47 / 0 |
| Total findings | 0 |

## Synthetic verification controls

- Controls evaluated: 8.
- Controls passed: 8.
- All controls passed: True.

|| Control | Expected | Findings | Passed ||
|| --- | --- | --- | --- ||
|| `positive_valid_normalized_records` | `qualified_v01_source_metadata` | 0 | True ||
|| `negative_malformed_identifiers` | `held_invalid_id_or_schema` | 4 | True ||
|| `negative_duplicate_id_conflict` | `held_identifier_conflict` | 2 | True ||
|| `negative_retracted_record_promotion` | `held_retraction_boundary` | 2 | True ||
|| `negative_private_logo_rights_violation` | `held_rights_boundary` | 1 | True ||
|| `negative_missing_provenance_and_digest` | `held_invalid_id_or_schema` | 4 | True ||
|| `negative_duplicate_json_key_rejection` | `held_duplicate_json_key` | 1 | True ||
|| `negative_non_promotion_boundary_violation` | `held_non_promotion` | 4 | True ||

*Disposition abbreviations:*
- `qualified_v01_source_metadata` = qualified V01 source metadata
- `held_invalid_id_or_schema` = held invalid identifier or schema
- `held_retraction_boundary` = held retraction boundary violation
- `held_rights_boundary` = held rights boundary violation
- `held_non_promotion` = held non-promotion violation

## Governance boundary

This auditor executes offline over tracked JSON metadata artifacts and
synthetic controls only. It does not modify existing files, adjudicate person
or event identities, admit event rows or clinical inference, or promote
V01.source_metadata or V01.event_source_bytes.
