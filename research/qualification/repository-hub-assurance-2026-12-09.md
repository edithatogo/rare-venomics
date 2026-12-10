# Repository and Hub assurance baseline — 9 December 2026

Read-only observation; [machine-readable
record](repository-hub-assurance-2026-12-09.json). Code source
[`86a7d71d249248b64411e62ab713aa3b294b4543`](https://github.com/edithatogo/rare-venomics/tree/86a7d71d249248b64411e62ab713aa3b294b4543);
policy source
[`32e2544bd6097713662168dd97ba19c784e5bde0`](https://github.com/edithatogo/repository-standards/tree/32e2544bd6097713662168dd97ba19c784e5bde0).
Existing [Strict CI and native hook](../ci-plan.md) remain authoritative. The
live active [ruleset
28329335](https://github.com/edithatogo/rare-venomics/rules/28329335) targets
main, blocks deletion and non-fast-forward, requires PR/current-base checks with
no bypass actors and zero approving reviews. Required app-bound contexts are
strict-verification, privacy-and-secrets, dependency-review and codecov/patch.
Review-thread resolution is false; setting change unperformed. Actual #168
receiving [Strict run
48094139223](https://github.com/edithatogo/rare-venomics/actions/runs/48094139223)
passed. Publication callback 48095027722 failed at Hub inventory/rate limit;
keep this failure, #167 repair and actual publication separate.

## Applicable code controls

Central high-risk registry classification requires Scorecard, CodeQL
applicability, dependency review, SBOM, provenance, checksums and release
signature evidence. Existing strict Rust/Python tests, 90% patch coverage,
Codecov OIDC, Presidio/Gitleaks history/staged checks, actionlint, dependency
audits, SPDX/CycloneDX and native replay are retained. No dedicated local
Scorecard, Zizmor, SAST, Security Insights, FAIR assessment or alint/RepoHealth
workflow observed in the complete tree; provider-managed CodeQL
settings/analyses inaccessible, unknown rather than absent. Codecov registry
remains public_unverified despite real receipts. Both dependency bot configs
present; central transition remains gated on actual Renovate acceptance.
Inherited community files must be evaluated with central defaults rather than
counted missing blindly.

Reuse [central
Scorecard](https://github.com/edithatogo/repository-standards/blob/32e2544bd6097713662168dd97ba19c784e5bde0/docs/openssf-scorecard-standard.md),
[universal
health](https://github.com/edithatogo/repository-standards/tree/32e2544bd6097713662168dd97ba19c784e5bde0/.github/actions/universal-health),
[OpenGrep
pilot](https://github.com/edithatogo/repository-standards/blob/32e2544bd6097713662168dd97ba19c784e5bde0/docs/opengrep-sast-standard.md),
[assurance
controls](https://github.com/edithatogo/repository-standards/blob/32e2544bd6097713662168dd97ba19c784e5bde0/docs/assurance-scorecards.md)
and [FAIR
opt-in](https://github.com/edithatogo/repository-standards/blob/32e2544bd6097713662168dd97ba19c784e5bde0/docs/fair-research-software-standard.md).
Adopt [OSPS 2026.08.28](https://baseline.openssf.org/versions/2026-08-28),
initially applicable Level 1; don't force a second maintainer.
[alint](https://github.com/asamarts/alint) is a structural/cross-file candidate;
[pyOpenSci](https://www.pyopensci.org/) is guidance/peer review, not an
automatic gate. RepoHealth and numeric scores require applicability/source
selection and longitudinal baseline, not score chasing.

## Hugging Face equivalents

Inspected public Hub metadata and [Atlas card at immutable
revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/blob/515fb18b81f2c73783d6bf4f90108a20c00d1ba5/README.md),
actual root listing (eight entries). Public, ungated, source-specific `license:
other` with notice; code Apache-2.0 does not relicense source data. Estate
registry is public, ungated, CC0 at `2747e50cdb910bd8d4b22e0eaba1426cfd51e0e5`;
that licence does not propagate to linked datasets. The Atlas card lists the
historical 29-accession refreshed catalogue; actual expanded 35-accession
catalogue has been verified at the same immutable revision, so reconcile future
card through existing source-owned release/notice workflow. Viewer is explicitly
disabled and its structure API returned NotSupportedDisabledViewerError; this is
not a failed numerical or quality check.

1. Control: Metadata/card lint

   Reuse and next evidence: [Dataset
   card](https://huggingface.co/docs/hub/datasets-cards) and model-card schema;
   check identity, license link, intended use, exclusions, source references,
   lineage, release-specific counts and citations. Validate safe tabular
   projection against exact catalogue schema.

   Boundary: Do not rewrite historical bytes, activate Viewer over raw data, or
   infer person counts.

2. Control: FAIR data

   Reuse and next evidence:
   [Croissant](https://huggingface.co/docs/dataset-viewer/croissant),
   [MLCommons/BioCroissant](https://mlcommons.org/working-groups/data/croissant/),
   [F-UJI](https://f-uji.net/) and verified DOI/citation if an actual release
   warrants it. Build metadata-only projection of existing cleared catalogue;
   test consumer validation and separate rights.

   Boundary: Croissant automatic conversion needs Viewer-compatible data;
   disabled Viewer is intentional. F-UJI is advisory external assessment; no
   request submitted. No invented DOI or registry.

3. Control: Artifact supply chain

   Reuse and next evidence: Existing manifest/rights/SHA/size, current
   source-bound OIDC publisher, exact immutable readback; adopt verifiable
   attestation for actual artifact and independently verify subject and builder.
   [Hub security](https://huggingface.co/docs/hub/security) and
   [malware](https://huggingface.co/docs/hub/security-malware).

   Boundary: Provider documentation says files smaller than 2 GB scanned;
   several original archives larger. Actual per-file malware status unknown. No
   untrusted extraction/deserialization; bound archive
   nesting/count/decompression and safe formats, review approved data in
   governed route.

4. Control: Model security

   Reuse and next evidence: [Pickle
   scanning](https://huggingface.co/docs/hub/security-pickle), [third-party
   model scans](https://huggingface.co/docs/hub/security-jfrog), safetensors;
   use pinned model/config/code lineage, no trust_remote_code or executable
   checkpoints by default; test independent safe loader and license/actual
   task/leakage/calibration.

   Boundary: Scanner is not model safety or clinical effectiveness; no new model
   download or inference.

5. Control: Operational health

   Reuse and next evidence: Revision, card/schema/rights status, immutable
   release completeness, publication failures, file size and retention,
   read-only bounded sampling. [Rate
   limits](https://huggingface.co/docs/hub/rate-limits).

   Boundary: Reuse current manifest receipts and #167 metadata batching. Do not
   poll or re-download full estate on every commit. Existing publisher owner
   controls changes and only reviewed public objects.

6. Control: Access and lifecycle

   Reuse and next evidence: [Hub audit
   logs](https://huggingface.co/docs/hub/audit-logs), scope-bound OIDC, inspect
   repository visibility, source access and current allowed use.

   Boundary: Entitlement/configuration/individual scan and audit-log access
   unknown. No new token, paid Job/Space, public disclosure or settings changes.

Use existing T08/T09 roles and actual release evidence, not new data service. No
assessment result is a scientific admission. Staged assurance workflow findings
remain unobserved until exact-head CI.
