# T06 VIT Day7 benchmark and toxicology reference audit

## Successor scope

This 16 December snapshot is a separate successor to the
[13 December historical receipt](../t06-vit-and-toxicology-reference-2026-12-13/README.md).
The original JSON blobs and independent review remain unchanged.
The [source-contract review](../venom-source-contracts-2026-12-13/t06-independent-review.json)
qualifies the historical source-integrity scope only; it does not review this
snapshot. The [synthetic helper receipt](../venom-helper-contract-repair-2026-12-13/t06-synthetic-v2.json)
remains separately versioned. No scientific admission or milestone promotion
is claimed.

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
