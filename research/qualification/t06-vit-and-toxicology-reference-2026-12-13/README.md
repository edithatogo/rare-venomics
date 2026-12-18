# T06 VIT Day7 benchmark and toxicology reference audit

Retrieval times are recorded per response in provenance.json.
Scope: synthetic-only Day7 arithmetic and CSV-contract controls plus
reference snapshots for Reactome, UniProtKB, ClinVar counts, ChEMBL,
and openFDA label counts. No biological efficacy or clinical
actionability is claimed.

## Verification and reference summary

- VIT equal-visits zero control: True.
- VIT visit-swap sign reversal control: True.
- VIT column-permutation invariance control: True.
- Toxicology/PGx gene queries inspected: 12.
- Reactome pathway groups queried: 3.
- openFDA epinephrine label records indexed: 192.
- HTTP responses logged with observed SHA-256 digests: 29.
- Gene synonyms are separate from primary-gene matches; missing
  identity metadata remains unresolved.
- Pathway and compound results are bounded search candidates,
  not validated biological assignments.
- Counts describe the exact provider query and do not
  establish clinical actionability.

## 16 December successor

The [refreshed reference audit and synthetic controls][successor]
are stored separately. This historical receipt and its three JSON files
retain the original accepted identities; the successor does not amend
their review.

[successor]: ../t06-vit-and-toxicology-reference-2026-12-16/README.md
