# Technical replay from a reviewed GitHub archive

On 27 December the producer lists for original artifact 15303996739 and
previous transport 16289190101 were empty. The independent archive from
[run 50624402656](https://github.com/edithatogo/rare-venomics/actions/runs/50624402656)
was still available. Its reported expiry is 3 January 2027 at 13:38:07 UTC.
These workflows must stop if the named archive expires or changes.
There is no automatic substitution or new storage approval.

## Receiving check

The [comparison](qualification.json) records the producer, the ZIP digest,
the 173-entry index, the four original member hashes and the local results.
Two local CLI attempts produced no ZIP. We verified the 88,441,473 bytes
from the GitHub artifact connector separately and checked provider metadata.
Only the required member pairs are used for each replay. Temporary inputs
were removed. Neither the original ZIP nor private retention was verified.

The QC export contained 486,427 probes. Of 408,966 in the fixed denominator,
366,397 passed the corrected technical check, up 89 with no losses.
That is 89.59%, below the proposed 95% gate. The vocabulary comparison found
43,663 exact matches among 49,156 entries. The coverage counts do not measure
sample eligibility or model performance. The comparison grants no sample,
method, clinical, scientific, model or publication clearance.

## Hosted checks

The [review](review.json) covers the shared receiver and its three consumers.
Local checks passed all 58 tests with 93 of 93 changed executable lines
covered. Actionlint passed for all three workflows. Injected failures checked
early receipts, rejected downloads and cleanup. These are local observations.
Verify the actual run, attempt, checked-out revision, carrier check and
each consumer receipt separately on the hosted runner.

The matched-mask job compares both detection and validity disagreements.
A completed run must account for all 20 subcommands and both scenarios.
Only the carrier check, aggregate comparison and aggregate oracle receipt
are eligible for that job's upload. Keep the per-probe files, logs and
archive in temporary runner storage. A technical failure stays visible
even when the provider lookup or byte comparison succeeded.
