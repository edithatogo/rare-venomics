# Recover a short interruption before Bronze publication

On 30 December 2026 the [first attempt of publisher run 52715133736](https://github.com/edithatogo/rare-venomics/actions/runs/52715133736/attempts/1)
stopped before any writer ran. The prerequisite recorded a failed command
while Strict CI was pending. The receipt identifies neither its command nor
the service response. All 15 downstream jobs were skipped. Once
[Strict CI 52715133605](https://github.com/edithatogo/rare-venomics/actions/runs/52715133605)
passed on the same protected commit, the [second attempt](https://github.com/edithatogo/rare-venomics/actions/runs/52715133736/attempts/2)
verified it on the first poll. This incident establishes the interruption
and the successful prerequisite recheck. It cannot establish which error
the proposed retry would have seen.

## When the gate may run again

The read-only prerequisite calls the existing Strict CI gate. If its exact
remote main lookup or Strict CI listing times out, or if the matching
client reports one recognised HTTP 500, 502, 503 or 504, the job can start
the full gate again. A successful call checks both the local and remote
source and the exact CI result. If a lookup is interrupted, the evidence
applies to the completed call. It cannot establish uninterrupted branch
stability. Two retries are available across the job, after two and five
seconds. A Linux alarm bounds all attempts to the original 45 minutes. The
final check must finish before the deadline, even if the time displayed in
the receipt rounds up. The poll count belongs to the successful call.
Elapsed time includes earlier interruptions.

Local checkout failures, other commands, conflicting status codes,
unrecognised responses, denial, rate limits, a missing ref, branch drift
or unsuccessful CI cannot authorise publication. The CLI records fixed
reasons for gate failures and the exception class for command failures.
It never prints a client response. The workflow changes only the
read-only prerequisite command. All downstream checks still call
`scripts/publisher_strict_gate.py` directly. That script stays byte
identical so its two frozen software inventories remain valid.
Permissions, triggers, approval rules, data selection and writes are
unchanged.

## Reproduce without a network connection

Run on Linux in the repository verification environment.

```sh
python -B -m unittest scripts.tests.test_publisher_strict_gate scripts.tests.test_publisher_gate_transport
python -B -m unittest discover -s tools/hf-release/tests -p test_gold_workflow.py
```

Invented command results cover the full check after interruption, denied
requests, command identity, deadline boundaries, signal handling, source
changes and both receipt paths. No test approves or fetches a dataset.
The first draft modified a file under two frozen inventories. Review
rejected it. Roll back this change as a unit to restore immediate
failure on interruption of the prerequisite.
