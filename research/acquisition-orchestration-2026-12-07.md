# Acquisition, retention and orchestration decision — 7 December 2026

The observations and failures below describe the 7 December decision point.
The [completed 8 December preservation
increment](../conductor/archive/t09_ready_source_preservation_20261208/index.md)
supersedes its live publication status. The [actual final
receipt](qualification/acquisition-admission-2026-12-08/source-publication-attempt-3.json)
records all 16 registered input releases remotely verified, with none
unavailable
or failed. Beyond the earlier received inputs, 26 source/reference payloads
(32,569,524 bytes) and five December catalogue tables (2,191,208 bytes) are now
preserved. The existing catalogue adapter actually consumed the December
snapshot, while the November snapshot remains immutable. The 20-object output
bundle retains two passed engineering/reference checks and 164 held scientific
cells.

The institutional determination for current use is owner-confirmed. Full T09
still requires the canonical estate correction and observation of the scheduled
trigger. Full original-file acquisition across the 29-accession inventory
remains incomplete; scientific admission remains zero and N1 remains unfrozen.
The full mixed native artifact retains its separate member-specific review
boundary. The dated failures below remain historical evidence.

Status: owner-directed bounded implementation plan; Ponytail full. Baseline main
`11ce72351bfba6db344231129c95a7a182cfd4cc` (PR #145). Existing owners
T00/T01/T08/T09/V01/V02/T06; no new scientific track or change to the 54
existing milestone edges/statuses. Related issues
[#15](https://github.com/edithatogo/rare-venomics/issues/15),
[#30](https://github.com/edithatogo/rare-venomics/issues/30),
[#117](https://github.com/edithatogo/rare-venomics/issues/117). Source rights,
privacy, independent biological units, scientific QC and N0/N1 remain distinct
from code and transfer.

## Observed friction and options

1. Finding: Native run 46244370477 artifact 15303996739 expires
   2026-12-13T09:08:57Z. Two existing replay workflows hard-code it. It is
   39,441,568 bytes; SHA-256
   393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf. Original
   archive downloaded again in this session: exact bytes/hash, 88 unique
   members, CRC all valid. Contains public reference, synthetic and unrelated
   technical fixture outputs; not a uniformly reviewed redistribution release.

   Options: Regenerate (not guaranteed byte-identical), extend ephemeral
   retention (not durable), or preserve exact original in approved storage with
   source notices and independent read-back.

   Decision and acceptance: Preserve the verified original for the owner now,
   not as a new public dataset. T00/T09: determine permitted durable location
   and member-specific rights, reuse existing Hub estate for positively cleared
   objects. Do not change historical receipt or redirect consumers to unverified
   bytes; after durable read-back replace hard-coded expiring locator once at
   the common input boundary. Until then both consumers retain explicit expiry
   hold.

2. Finding: Recent strict CI uv pin mismatch and synthetic fixture
   false-positive already repaired in #143. Root development documentation lists
   historical version pins while actual publisher lock has changed.

   Options: Add orchestrator, central new toolchain configuration, or reconcile
   existing live vs historical documentation and coordinate exact pin updates.

   Decision and acceptance: No new framework. Retain exact verifier and lock
   gates; update live instructions against actual project when next touched;
   independent publication/source workflow pins remain intentionally separate.
   Add a pin-consistency test only if recurring drift justifies it. No scanner
   or coverage relaxation.

3. Finding: Workflow YAML mixes transport, parsing and qualification; CPIC
   workflow already uses existing tested shell/jq/Rust/Python functions but
   contains inline logic.

   Options: Generic plugin registry / ETL framework; move repeated logic to
   existing owner; keep one-off adapters.

   Decision and acceptance: Extract common functions only when two concrete
   consumers have the same validated contract. Keep domain decisions and
   resource-specific access/rights rules in their existing owners. Do not
   refactor the entire workflow tree or broaden specialised triggers.

4. Finding: Rust catalogue already supports explicit registry, fresh API fetch,
   integrity-valid offline cache and per-request receipts; no dedicated
   repeatable hosted catalogue refresh lane in the inspected workflow inventory.

   Options: New scheduler, duplicate API downloader, or native Actions
   invocation of existing CLI.

   Decision and acceptance: Add a bounded metadata-only hosted qualification
   lane for the existing 29-accession register. No raw assay file downloads, no
   uploaded raw API/SOFT cache, no live credentials, no auto-publish. Record
   exact revision, registry and lock hash, aggregate outcome and per-output byte
   identity; fail on failed/missing results. Only a later reviewed release may
   move selected public metadata to Hub.

5. Finding: Canonical Hub dataset still at
   3f1cb8e64d8e31e7e40773441ba6266714569d05, public, 15 files (23 recursive
   entries; complete re-read at the same immutable revision); no raw GEO, V01 or
   CPIC release. V01 reviewed job 45913968090 failed before upload (missing
   HF_TOKEN); CPIC #120 source/receiving passed but transfer denied.

   Options: New repositories/paid compute, connector bypass, or existing scoped
   credential/parent-guarded transfer.

   Decision and acceptance: Keep one existing dataset and official
   publisher/qualified exact-byte transport. Require real rights-cleared
   release, immutable parent/read-back and approved credential. Do not assume
   sign-in implies write permission; no token copied to Git or chat. No
   arbitrary future activation.

## Acquisition coverage and sequence

Every registered source gets a disposition (not all bytes copied
indiscriminately). Reuse the existing source manifests, rights registry,
per-source evidence and workflows; no new second catalogue or scheduler. Track
each required consumer, provider/version, source object identifiers and
location, permitted access/redistribution/hosting, exact original byte
size/hash, format, request/execution receipt, mapping loss and output identity.
Preserve failed/unknown separately; source-linked Bronze is a legitimate outcome
if mirroring is redundant, prohibited or unqualified.

1. Owner and source class: T08/T01 GEO/PRIDE catalogue

   Existing lane / remaining action: Rust `tools/catalogue`, 29 sources, prior
   114 request receipts; bounded hosted refresh candidate.

   Disposition: Public metadata only; fresh candidate vs frozen old snapshot
   separate. Preserve aggregate/hash receipts; release review before Hub
   transfer.

2. Owner and source class: T01/T07 Kabuki GEO arrays, HM450/EPIC reference
   assets and candidate replication

   Existing lane / remaining action: Existing `molecular-source.yml`,
   `historical-platform-reference.yml`, native reference/QC/scale lanes; three
   original archives in T09 manifest.

   Disposition: Prioritise admitted HM450 consumer. Original public GEO mirror
   is separately reviewed; use existing publisher dry-run/fetch on approved
   route. Governed human-level work stays out of public jobs. Do not bulk fetch
   all listed assay files.

3. Owner and source class: T01 lysosomal discovery, Cellosaurus and workbooks

   Existing lane / remaining action: Existing t01-lysosomal-* and
   t01-cellosaurus-reference workflows.

   Disposition: Preserve exact source identity and aggregate metadata, review
   archive rights/host/disclosure per source; no candidate becomes cohort
   admission.

4. Owner and source class: T01/T03/T05 ontology and reference

   Existing lane / remaining action: Reuse pinned
   MONDO/HPO/HPOA/Uberon/CL/Reactome and account's rareburden source snapshots
   after exact rights/version/hash check.

   Disposition: Source-linked where already durably available; add only actual
   missing consumer assets.

5. Owner and source class: V01 public clinical source metadata / AIHW published
   aggregates

   Existing lane / remaining action: Existing v01-public-source and reviewed
   four-object V01 publication workflow.

   Disposition: Metadata-only release; clinical event records and narratives
   held pending approved route, rights and institution.

6. Owner and source class: V02 source feasibility

   Existing lane / remaining action: Existing feasibility/source registry and
   bounded taxon/specimen context receipts.

   Disposition: Public descriptive metadata and clinical relevance only. No new
   toxin molecular, activity or optimisation acquisition. No inferred linked
   exposure or independent specimens.

7. Owner and source class: T06 CPIC/ClinPGx/PharmVar and safety reference

   Existing lane / remaining action: Existing t06-cpic-source job, 15 pinned
   workbooks and two-file CC0 change-history manifest; current write denial.
   Reuse existing global medicines estate for rights-cleared aggregate evidence.

   Disposition: Source-specific reference licence and read-back; no general
   database dump, gated data, personal records, or new clinical/biological
   inference.

8. Owner and source class: T09 publication

   Existing lane / remaining action: Existing publisher and reviewed
   manual/one-shot workflows.

   Disposition: Exactly reviewed objects, notices, clean SHA, no
   overwrite/parent guard, remote immutable read-back and estate row
   reconciliation.

## Abstraction boundary (logical, not another runtime)

The existing medallion separates original bytes, qualified observations and
analysis outputs. Apply the same separation to extraction: **source object**
(Bronze: original bytes/version or locator, rights, hash/size), **observation**
(Silver: source-bound literal value, entity type and source
record/field/locator, units/time/context, missing/ambiguous/unreported, source
provenance), **mapping** (Silver: declared vocabulary/version, mapping
predicate/evidence, loss/unmapped/uncertain), **analysis result** (Gold: only
eligible inputs, frozen method/estimand, effect/uncertainty and output
receipts). Keep original and mapped values, person/specimen/assay or
event/source units distinct, no cross-stream identity inferred. Reuse existing
molecular Silver, clinical OMOP routing, source catalogue and V02 context
contracts; no universal schema, ontology engine or extraction framework before
actual common field semantics. Reuse central experiment-evidence schema and
diagrams for actual runs. Standardize the small manifest/receipt envelope before
writing another generic adapter.

## Orchestrator admission and migration

Retain GitHub Actions + frozen uv + native Rust/Python/established R CLIs, with
Hugging Face storage only. Reassess at T01.analysis_admission +
T07.protocol_freeze before the first actual E2/E3 execution. A freeze alone is
not an adoption criterion. Also reassess earlier if a concrete technical
workload demonstrates the same pain. Proposed measured trigger: at least two
real repeated runs with a shared upstream artifact feeding two or more
independent downstream consumers, and at least one material
stale-input/restart/backfill error or repeated unnecessary recomputation
(e.g. >25% runner wall time or >10 minutes per run), not cleanly solved by
existing native job dependencies, matrix, explicit receipts and targeted reruns.
These thresholds are engineering review prompts, not scientific thresholds.
Record actual measured baseline and incident before adopting.

First pilot **Snakemake** in one isolated optional locked environment on an
existing file-bound, rights-cleared synthetic or public-reference slice, not in
core strict CI. Wrap existing CLI commands; explicit files, content hashes,
negative gate fixtures, no raw/credential uploads, preserve whole-family
statistical boundaries. Compare actual clean run, selective rerun and injected
interrupted/stale/held cases against Actions; exact scientific output semantics,
documented overhead and source receipts required. Reject if it adds maintenance
with no measured benefit. Keep rollback to identical CLI commands. Consider
**Dagster instead** only if persistent partitioned asset state, backfills across
several independently admitted streams and durable run/asset observability are
proven requirements that file-driven execution cannot meet. Then qualify asset
checks as blocking (including missing/held), external command adapter, persisted
state and secure execution/storage. Neither framework grants scientific
permission. No Nextflow/Flyte, daemon, service-backed lakehouse, managed DB, new
extraction framework, language bridge, or speculative dependency now.

`ponytail: defer orchestration until repeated measured
fan-out/restart/stale-input/backfill friction survives native Actions
remediation; pilot Snakemake first, Dagster only for demonstrated persistent
asset-state needs.`

## Acceptance and plan

1. Retain the exact expiring artifact for owner-controlled preservation;
   document rights/retention hold and the two dependent paths. Verify bytes,
   CRC, scope and source notice; never claim durable remote copy unless
   read-back succeeds.
2. Stage a read-only metadata acquisition workflow on the existing catalogue CLI
   with bounded runner time, pinned actions/registry identity, exact
   receipt/hashes and failure propagation. Existing local and hosted strict
   gates, native hook replay and independent review apply. Observe real job; no
   receipt from mere configuration. No change to scientific admission.
3. Reconcile eligible known releases with current HF parent and source/rights
   notices. Attempt only exact reviewed payload with scoped write access; if
   credential still denied, retain observed denial and required operator action.
   Do not run paid HF compute or expose raw data.
4. Prioritise source-specific gaps by the real consumer. Extend existing
   workflows, manifests and tested functions one bounded batch at a time. Track
   source availability, source bytes, rights, actual workload, storage,
   scientific admission and publication as separate outcomes. Keep blocked
   prerequisites visible and continue unrelated work.
5. Before receiving each PR require current base/merge-tree hook, required
   checks, relevant source jobs, independent review and exact main read-back. No
   closure of T00/T09 or science parents from planning/configuration.

Ponytail review: native Actions and existing CLI cover the current execution
demand; stdlib/official clients handle existing file and transfer mechanics. No
evidence of a general scheduler failure. Do not build shared plugin interfaces
or new package until two real consumers require identical behaviour. No measured
dependency or LOC saving claimed. Skipped broad repository rewrite, speculative
tool installation, new scientific analyses and paid compute.

## Actual first acquisition run and concurrent-main reconciliation

The [historical qualification
run](https://github.com/edithatogo/rare-venomics/actions/runs/47834809743)
succeeded on candidate `ff19ed89b07fa700873b9d9b2e66ee89549cc8a1`: 29/29
accessions, 114 request receipts, 2,532 series-assay memberships, 2,465 distinct
assay accessions and 4,514 source-declared file records in 140.817 seconds. The
five generated tables were hashed, not retained or published. Counts do not
establish file transfer, independent cohorts or admission. The [machine-readable
observation](qualification/catalogue-refresh-2026-12-07.json) records the
archive and output identities and distinguishes historical checks from
current-head acceptance.

Strict verification, native-hook replay, privacy, dependency and Codecov patch
checks passed at the earlier base. Main advanced via #146 to
`b666d390ab016c023e1d9fcec8b14d9b07c22c53`; the two overlapping Conductor files
were append-only on both branches. Preserve both entries and #146's [engineering
acceptance record](qualification/engineering-acceptance-2026-12-07.md),
including Apache-2.0 original project code, 28 retained synthetic TSVs and
publisher hardening. The complete mixed native archive still requires approved
durable retention; the small synthetic subset does not establish full archive
retention. Fresh current-base checks and independent review remain required. The
Hub direct-commit and PR transfer attempts for the already-reviewed six-object
V01 release were both denied (`commit: access denied for this token`); immutable
parent and no open PR were re-observed. No upload or scientific acceptance.
