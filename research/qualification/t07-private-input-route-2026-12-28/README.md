# Private Kabuki enrichment input route

This route retrieves the accepted primary-model discovery exports for a future
T07 enrichment comparison. It verifies and projects existing outputs. It does
not refit the CpG models, recompute their statistics, execute enrichment or
change their existing admission.

## Implementation

The [manual workflow][workflow] runs only on trusted main in the named protected
environment, after explicit repository opt-in. The receiver reuses the existing
private execution and private-path checks and bounded acquisition downloader.
Its production command accepts only an output directory. The source URL comes
from the environment secret; it is never a command argument or receipt field.

The [input contract][contract] binds the recorded archive size, SHA-256, member
count and uncompressed size, seven exact member sizes and hashes, the accepted
source revision, frozen protocol, N1 and admission. Those identities were read
from the owner's retained delivery metadata. They become fresh byte evidence
only when the receiver successfully checks the actual archive.

The receiver checks the ZIP inventory and CRCs, copies only the required members
to fixed private filenames, and preserves the complete ordered families:

| Family | Tested CpGs | Frozen selected CpGs |
| --- | ---: | ---: |
| Primary | 385,605 | 283 |
| Sensitivity | 401,271 | 272 |

The five private projections are the two ordered universes, two frozen
foregrounds and the eligibility table. Exact member checks, schema and order
checks, the native receipt and selection-freeze relationships, and final input
and source rechecks bind them to the accepted exports. Historical absolute paths
in native receipts are not followed. No replication intersection, significance
recalculation or new subset is substituted.

## Configure the existing private execution route

On 28 December 2026, the repository's live GitHub settings showed no
self-hosted runners and no environments. An authorized operator must establish
the following settings before dispatch. Source review does not approve a host.

| Setting | Required value or property |
| --- | --- |
| Runner | Approved official self-hosted Linux X64 runner |
| Runner labels | self-hosted, Linux, X64, rare-omics-local |
| Runner prerequisites | Private account, Python 3, private temporary storage |
| Environment | rare-omics-private, restricted to trusted main |
| Repository variable | KABUKI_PRIVATE_INPUTS_ENABLED=true |
| Environment secret | KABUKI_CPG_ARCHIVE_URL |
| Secret destination | Read-only direct HTTPS; exact contracted archive |
| Dispatch | Kabuki private enrichment inputs, main |

Use a dedicated private execution account with adequate temporary storage.
Enable the repository variable only after the route and host are approved.

Use the already governed private archive or an approved private mirror. Do not
place an expiring source URL in a PR, workflow input, repository file or public
artifact. The downloader does not accept a redirect. An unavailable or expired
source fails the attempt; the contract must not be changed to accept whatever
bytes happen to be available.

The labels and environment name describe configuration. Actual registration,
institutional suitability, private access and receiving execution require their
own evidence. This route creates no runner, storage service or publisher.

## Private lifecycle and retained evidence

Each run and attempt reserves a fresh private checkout and fails if its path
already exists. Private files are created under a restrictive umask. The
archive, members, projections and captured process logs stay within that
checkout.

The receiving process has a 540-second bound within a ten-minute step and a
twenty-minute job. Preparation, checkout, runtime setup, cleanup and upload have
separate deadlines whose total leaves job headroom. Cleanup runs after success
or failure and removes
only that attempt's fresh checkout. It records cleanup failure and fails the
job if removal did not complete. An interrupted runner or terminated job may
prevent cleanup; a pending receipt is not proof of removal, and the operator
must inspect the private host before considering the attempt received.

Only two fixed public artifact names are permitted:

- receiver-receipt.json: schema-validated identities, aggregate family counts,
  output sizes and hashes, and explicit acceptance limits.
- route-execution.json: bounded process, receipt-validation and cleanup states,
  with the actual source revision, run and attempt.

The receiver receipt is unavailable if startup or validation fails before a
valid aggregate can be produced. The execution receipt retains that distinction.
No archive, log, CpG row, original private path or source URL is uploaded.
Artifact retention is fourteen days. The operator must preserve an accepted
aggregate receipt through the established evidence process when longer
retention is required.

A successful receiver receipt means the ephemeral input projection was
validated. The files are removed at the end of this workflow. A future approved
empirical consumer must use them within the same private job before cleanup;
this implementation does not create a public raw-data handoff.

## Qualification and remaining scope

The ordinary repository Strict workflow discovers the synthetic receiver tests.
A separate public qualification workflow executes those same invented-input
controls and the actual Conductor package and changed-path ownership checks.
Private data is never used by PR qualification. The fixed private runner label
is declared in the shared actionlint configuration under its existing T08/root
ownership. Its original bytes are preserved in the prior-source directory; the
Assurance evidence locator points there with its original digest unchanged.
Qualification checks those two exact contributed paths against T08 and every
other actual changed path against T07, with complete and disjoint coverage and
both global conflict checks. T08's package record and separate PR remain
unchanged. Full existing CI, native-hook replay and receiving-main verification
remain required.

Two independent read-only agent contexts reviewed the contract, original native
exporter, receiver, tests and workflow. The [source review][review] records the
bounded-read and cleanup-budget repairs and the subsequent fixture improvements
for held audit rows, inclusive selection and foreground order. These are actual
separate contexts using the same exposed model, not human peer review or model
diversity. Their acceptance covers the inspected engineering source only.

The preceding [EN07 receiving record][en07] preserves the completed numerical
attribution and its inconclusive scientific endpoint. The [consumer
decision][consumer] retains the distinct enrichment-protocol, annotation,
method, empirical comparison and production-adoption requirements. No new
scientific admission, replacement or publication is granted by input transport.

Private execution remains unobserved until a configured approved runner
completes an actual dispatched attempt and its aggregate receipt is received.
Synthetic CI success is engineering evidence for the receiver, not evidence
that the private archive was downloaded.

[workflow]: ../../../.github/workflows/kabuki-private-inputs.yml
[contract]: ../../contracts/kabuki-enrichment-inputs-v1.json
[en07]: ../t07-supported-domain-2026-12-28/receiving.json
[consumer]: ../t07-supported-domain-2026-12-28/consumer-decision.md
[review]: review.json
