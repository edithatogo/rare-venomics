# Private execution readiness

Observation date: 30 December 2026, Australia/Brisbane. The read-only
`/root/operational_reconciliation` agent inspected the repository
settings while the source baseline was
`8bd359707be951416840888db37f2359d639400b`. The observations below describe that
inspection, not permanent repository state.

| Component | Observed state | Remaining action |
| --- | --- | --- |
| Self-hosted runners | No runners configured | Select and approve the actual execution host before registration |
| Environments | No environments configured | Establish the approved private environment and branch restrictions |
| Environment/repository secrets | No secrets configured | Custodian supplies governed read-only archive access through secret management |
| Repository variables | Only `COLAB_PREFLIGHT_ENABLED=true` | Keep both private-input and empirical opt-ins absent or false until their prerequisites are verified |
| Actual private receiving | No private dispatch observed in the inspected workflow history | Execute the reviewed route only after the operational prerequisites are met |

Settings inspected: [runners][runners], [environments][environments],
[Actions secrets][secrets] and [Actions variables][variables]. No settings were
changed and no secret value or restricted research input was accessed by this
inspection.

## Existing authority and the unresolved decision

[Source policy][authority] records the owner's 8 December confirmation of an
institutional determination for current use. That determination remains valid
within its recorded scope. Do not reopen the accepted cohort admission or ask
for a blanket research approval again.

The outstanding fact is the approved processing/storage arrangement for these
restricted outputs. Repository ownership, machine availability and a runner
label do not establish that approval. `pleiadesnas` is a possible technical
candidate only; no approval of that machine for these data has been verified.

An authorized investigator or institutional operator must identify the approved
host or service, responsible custodian, permitted access and output/retention
conditions. Keep any credentials, signed URLs and private data out of chat,
repository files, workflow inputs and public logs. Supply the exact contracted
archive through the approved secret-management mechanism.

## Execution architecture proposal

Do not attach a persistent NAS runner to the public repository on the basis of
the source implementation alone. GitHub's [secure-use guidance][github-security]
warns against self-hosted runners for public repositories and explains that
environment protection does not isolate the runner.

The proposed arrangement is a private companion execution repository using a
dedicated ephemeral Linux X64 instance in an approved environment, a restricted
execution identity, explicit trusted-source binding, governed read-only
archive access and verified destruction of temporary state. A private
repository alone is insufficient: runner isolation, access, source control,
retention and institution-specific hosting conditions still require evidence.
Confirm that the account plan supports the required private-environment
features before choosing that route.

This is a proposal requiring owner approval for the material architecture and
access-control change, followed by the actual institutional host decision.
No companion repository, environment, secret, runner or schedule is created
by this package. The existing workflow remains dormant. If an already approved
equivalent architecture is available, prefer it after its scope and isolation
are established.

## Activation remains held

The source addition does not authorize a private run. The concrete host,
architecture and access arrangement remain unresolved. Before activation,
record their approval, confirm the trusted-main restriction and exact reviewed
source, and verify governed access to the exact archive. The existing route
names `rare-omics-private`, Linux X64 and `rare-omics-local`; those names are
required configuration for that route, not proof of approval. A changed private
architecture requires corresponding reviewed source/identity guards.

The following prerequisites remain explicit holds:

| Prerequisite | Evidence required before activation |
| --- | --- |
| Approved execution and access | Actual host or service, approved architecture, custodian, execution identity, archive access, and output/retention conditions within the recorded institutional scope |
| Detailed private evidence | An approved same-boundary arrangement to retain and independently review native exchanges, comparisons, commands, outcomes, timing, and failed attempts before temporary cleanup; then verified disposal according to those conditions |
| Compiled native runtime closure | Reviewed binary/build or immutable-image provenance covering the native libraries and their dependencies, including the compiled BiasedUrn implementation; the current DESCRIPTION/data pins, deparsed R functions, session record and executable digests do not close every compiled library |
| Preinstalled offline runtime | The contracted R 4.5.x packages and pinned reference payload, Rust 1.95.0 and a complete locked Cargo dependency cache; the helper uses `cargo --locked --offline` and does not install R packages or provision a host |
| Separate empirical configuration | A verified local Reactome payload selected by `KABUKI_ENRICHMENT_REACTOME_FILE`, and an explicit `KABUKI_EMPIRICAL_ENRICHMENT_ENABLED=true` only after empirical prerequisites are met |
| Hosted qualification | Meaningful invented-input checks of source/input binding, process termination, failure propagation and receipt validation, followed by independent review of the exact receiving revision |

The observed settings did not contain `KABUKI_PRIVATE_INPUTS_ENABLED`,
`KABUKI_EMPIRICAL_ENRICHMENT_ENABLED` or
`KABUKI_ENRICHMENT_REACTOME_FILE`. No setting was enabled by this package.
The outer workflow gate requires `KABUKI_PRIVATE_INPUTS_ENABLED=true`; that
does not itself enable empirical comparison. The empirical step additionally
requires successful input receiving and its own explicit opt-in. Actual input
receiving and empirical comparison must execute in the same approved job.

The current [workflow source][private-workflow] declares a 65-minute job and a
42-minute empirical step. Its seven declared step limits total 61 minutes.
The empirical wrapper bounds the helper to 2,400 seconds with a 15-second
termination grace per signal phase; the helper's individual private commands
use a 5-second grace per phase. These are source-level limits, not observed
runtime or evidence that interruption cleanup succeeds on an approved host.
Keep both opt-ins off while lifecycle qualification and operational holds are
outstanding.

The current cleanup removes the attempt's entire private checkout, including
detailed exchanges, stderr/stdout and command receipts. Only validated aggregate
receipts are selected for public artifact retention (14 days). Consequently,
the current source does not yet provide the governed detailed-evidence retention
needed for later independent scientific discrepancy review. Establish and review
that arrangement before activation; do not export private evidence to public
artifacts to fill this gap. Cleanup success must be checked independently from
numerical success, and host interruption can prevent the cleanup step. An
approved host destruction/reconciliation process remains necessary.

Ranking assessment, resource profiling and a paired performance comparison
remain unavailable in this increment. A successful native receiver or diagnostic
comparison does not establish any of those assessments, scientific admission or
native replacement qualification.

## Public publication history

The historical medallion run
[52230350412](https://github.com/edithatogo/rare-venomics/actions/runs/52230350412)
was observed completed with conclusion `cancelled`, with no jobs returned.
It is no longer queued and establishes no publication of this private material.
The public medallion remains outside the restricted-data route.

The later public publisher
[52730488637](https://github.com/edithatogo/rare-venomics/actions/runs/52730488637)
was independently observed completed successfully on attempt 1 at
`8bd359707be951416840888db37f2359d639400b`, with its final update at
`2026-12-30T10:57:26Z` (20:57:26 Australia/Brisbane). This resolves the
in-progress publisher snapshot in `baseline.json`; it is not evidence of a
private dispatch, private input receiving or empirical scientific execution.

[runners]: https://github.com/edithatogo/rare-venomics/settings/actions/runners
[environments]: https://github.com/edithatogo/rare-venomics/settings/environments
[secrets]: https://github.com/edithatogo/rare-venomics/settings/secrets/actions
[variables]: https://github.com/edithatogo/rare-venomics/settings/variables/actions
[authority]: ../../source-access-ethics.md#8-december--owner-confirmation-for-current-use
[github-security]: https://docs.github.com/en/actions/reference/security/secure-use
[private-workflow]: ../../../.github/workflows/kabuki-private-inputs.yml
