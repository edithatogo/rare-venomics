# A01–A08 execution plan

Status: initial implementation in progress. Each bounded milestone has an
exact-source receipt, actual checks and independent review before closure. The
baseline is historical evidence at its stated source revision, not the
candidate's pass.

| ID | Work / existing owner | Acceptance and next step | State |
| --- | --- | --- | --- |
| A01 | Central registry and ruleset (T00/central) | Reconcile canonical ID, data-pipeline profile, high-risk status, actual Codecov upload, explicit FAIR request; independently read back settings. Establish owner recovery and stable checks; review-thread resolution remains a separate settings operation requiring authorised access. | In progress |
| A02 | Supply-chain (T00/central) | Adopt central Scorecard, pin Zizmor, qualify existing Python OpenGrep pilot. Receive actual scan coverage/finding receipts. Map current OSPS v2026.08.28 Level 1 to evidence (higher levels only applicable); resolve CodeQL default setup capability, Security Insights schema, Grype and dependency policies. Do not mark unexecuted scanner as pass or require numeric Scorecard score. | Initial workflows staged |
| A03 | Universal health (T00/central) | Execute pinned shared six-tool action; inspect each failing category (including ShellCheck on workflow scripts), prefer common config. Evaluate alint exact upstream, ruleset scopes (oss-baseline/toolchain-pins/CI), licence, checksum and negative fixture before adopting central shared control. Avoid running duplicated checks twice in strict. | Initial workflow staged |
| A04 | FAIR research software (T00/central) | Explicit central registry opt-in requested; once received run pinned howfairis advisory; assess ARDC and pyOpenSci packaging/docs/tests against actual components, project-specific CITATION.cff and CodeMeta, verifiable citations and registry; no invented DOI or claim of acceptance. | Pending |
| A05 | Advanced verification (existing test owners) | Inventory existing tests; select archive/path/manifest/duplicate/transport invariants and numerical metamorphic controls. Qualify Hypothesis or Rust proptest only if needed; mutation tools targeted to high-value logic; seed, example count, survivor/error and full test evidence. | Pending |
| A06 | Release assurance (T09 publisher + central) | Preserve #167 repair and 429 evidence first. Qualify genuine release artifact subject, central attestation/Grype routes, independent verification of source URI, builder, digest and revision, rollback/recovery without rewriting immutable objects. | Pending |
| A07 | Operational health (T00/central) | Reconcile Renovate first successful effective inheritance; remove competing Dependabot only after proof. RepoHealth/central conformance read-only longitudinal metrics, workflow freshness, queue/duration/MTTR, rate-limit classification, storage/expiry and sampled resource budgets. No more overlapping schedulers or autonomous merge writer. | Pending |
| A08 | Hub assurance (T08/T09; model/method owners) | Receive [baseline](../../../research/qualification/repository-hub-assurance-2026-12-09.md). Reconcile card release inventory from actual manifest/readback, retain mixed source-specific rights and disabled Viewer; qualify metadata-only Croissant/BioCroissant projection and optional F-UJI assessment; validate cards, pinned lineages and safe model loading. Compare native provider scan coverage, bounded archive scan for oversized objects, actual release object and provenance checks. Preserve reviewed receipts in existing trusted release pipeline, no new write path. | Baseline observed; implementation pending |

## First increment

- [x] Read live repository tree, exact four-context ruleset, central registry
  and central assurance/health definitions; inspect Hub public metadata, exact
  card and root inventory.
- [x] Prepare shared programme/graph and candidate workflows using central
  sources and upstream pinned action inputs.
- [ ] Actual current-base installed hook and full
  Strict/privacy/dependency/Codecov; independent final-head review.
- [ ] Review first actual Zizmor, OpenGrep and universal-health findings and
  evidence coverage; remediate genuine defects in bounded owner paths. New
  contexts are not yet server-required.
- [ ] Receive Scorecard on exact public main; evidence-only numeric score.
  Verify actual central registry PR before claiming FAIR opted in or publishing
  badges.
- [ ] Reconcile receiving main and preserve failed attempts. Keep #167,
  #163/#166, #165 and #161 ownership and publication sequence intact.

Current external capability limits: code-scanning default setup/analysis APIs
and ruleset updates are unavailable in the current connector; no GitHub setting
change is claimed. Do not infer absence of provider-configured CodeQL. Do not
interpret unavailable Hub Dataset Viewer as failed data quality or turn it on
for heterogeneous raw archives. No paid compute, permission expansion or
third-party assessment submission in the initial increment.

## Observed first qualification failures — 9 December

[Strict CI 48102397007](https://github.com/edithatogo/rare-venomics/actions/runs/48102397007)
succeeded on initial candidate 3b6991b8b96b83345a7125ff41fa95736b40883f.
[Assurance 48102398024](https://github.com/edithatogo/rare-venomics/actions/runs/48102398024)
failed all three new pilot jobs, for distinct reasons. Zizmor job 147604942594:
old action pin only contains versions through 1.28.0 and rejects 1.33.1 before a
scan. Replace with upstream v0.9.2 immutable action
1b4550e929643b8b26a62303c6bd64814271a4f1 whose inspected wheel lock explicitly
pins 1.33.1 (blob 124e267a374b44be77224a590e82d826a6c304e3); retain read-only
offline scan and enable strict collection. Health job 147604942436: all six
tools installed, check deliberately refuses the tracked
.agents/plugins/conductor gitlink at 6e8f9a860bcdd6a2c423473c12e745200688c633.
Qualify exact path-and-object exclusion at the central owner; do not remove the
submodule, recurse or silently skip arbitrary directories. OpenGrep job
147604942458: two files scanned, two findings, zero analysis errors. Actual
finding identities are withheld by the central gate; no claim of false positives
or permission to suppress. Require independently grounded review and coordinate
publisher paths with #167/#163. Original failed run retained; fresh CI and
exact-head review required.

Owner additionally requested evidence-triggered local agents for document
freshness and cross-provider alignment. Reuse central F01/F03/F04/F06/F07 and
the existing local-only shadow contract; deterministic claims first, exact
Git/Hub identities, isolated proposer and independent adversarial/simulated peer
review, existing writer only after qualification. No new scheduler, local runner
registration, model activation, authority, live Hub write or scientific
admission. The initial live discrepancy is missing card release
2026-12-08-catalogue-35 despite exact matching GitHub and Hub manifest blob
e17e9e8bf80e4bca39ac1d7a4b465a089ce27c13. Preserve valid historical 29-accession
documentation. A08 remains the consumer owner; central F03/F06 owns the reusable
trigger contract.
