# A05 — bounded advanced verification

The new properties exercise existing production functions on invented data.
They add no dependency, production method, numerical tolerance, scientific
admission or release writer. This is one contribution to WP-ASSURANCE-01;
the integrated candidate still requires its full current-base hosted checks,
installed-hook replay and independent receiving review.

## Risk selection and actual execution

Existing tests already cover archive headers, CRC, selected-member identity,
path aliases, symlinks, duplicate keys/destinations, immutable Hub read-back,
publication parent guards, retained failures, frozen discovery selection and
transfer denominators. Additional general-purpose property-test or mutation
packages are not needed for these bounded contracts.

The test-only driver uses seed **20261211**, ten property methods and eleven
explicit faults. Each fault changes one uniquely matched source expression in
an isolated child process's memory. No production file is rewritten. A fresh
unchanged-source baseline must pass before any fault is run. A timeout,
import/runtime error, skipped test, incomplete test count or surviving fault
fails qualification; these outcomes cannot count as a killed fault.

- Canonical paths: 128 examples. Identity plus nine rejected forms per
  example.
- Manifest identity: 64 examples. Ordering accepted; duplicate
  destinations/keys rejected.
- Transport bytes: 64 examples. SHA-256 independent of read chunk; changed
  bytes rejected.
- Archive ordering: 24 examples. All permutations preserve selected channel
  digests.
- Duplicate flags: 128 examples. Direct list counts; row/channel permutation
  invariance.
- Complete-family BH: 128 examples. Exact rational oracle, permutation and
  duplication.
- Selected-family transfer: 64 examples. Replication order and joint effect
  scaling invariance.

Additional fixed examples exercise archive expansion bounds, duplicate selected
members, zero-effect denominators, the inclusive computed BH threshold and
post-commit recovery. The BH oracle compares results to 14 decimal places; it
does not replace the existing frozen numerical-reference contract.

[Actual execution](a05-mutation-execution.json) records Python 3.15.2, the source
hashes before and after, all test outcomes and elapsed times. The unchanged
baseline ran **10 tests, zero failures, errors or skips**. All **11 selected
faults were killed**, with **zero survivors and zero execution errors**. Fault
execution took 5.469291 seconds in total. Source bytes remained unchanged.
The receipt is 67,151 bytes with SHA-256
`9fea10949850ba7c73314b9f45837ff525f318941ed50e65ce2f374d0378b02e`.

The 14 new property and runner-accounting tests passed together in 1.458
seconds. Existing archive tests passed 7/7 in 0.022 seconds and existing transfer
tests passed 14/14 in 4.248 seconds. These are actual local component results,
not a claim that the integrated strict suite or a provider operation passed.

## Retained initial fixture failure

The first property run passed nine methods and failed one expectation: three
replication probabilities of literal `0.05` were expected to yield three
adjusted values at or below that threshold, but the unchanged implementation
computed `0.05 * 3 / 3` above the literal threshold in binary floating-point,
so the observed count was zero. The fixture conflated a mathematical boundary
with its computed representation. The corrected denominator case uses `0.01`;
a separate singleton family explicitly verifies a computed adjusted value
equal to `0.05` and the inclusive comparison. Production arithmetic, thresholds,
R references and earlier scientific results are unchanged. This property work
does not provide a new floating-point error bound or a different oracle.

Initial Ruff checking also reported three E402 import-order errors. The imports
were moved to the established test-module form, without a rule exemption. The
three new Python files subsequently passed Ruff checking and formatting.

## Recovery boundary

The offline recovery test models a successful parent-guarded commit followed by
a failed content read-back. The failed attempt retains the observed commit;
retrying the exact same payload verifies that immutable revision and performs
no second commit. A changed payload is rejected without altering the existing
object. The actual in-memory fault removing no-overwrite protection is killed
by this sequence.

This is a real execution of the publisher's recovery logic against an invented
transport double. It does not claim a real provider outage or a forced live
rollback. Keep the received HTTP 429 repair and historical failed receipts
separate from this qualification.

## Reproduce

Use the repository's frozen Python environment. The output path must not exist.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest discover -s scripts/tests -p 'test_assurance*.py' -v
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/tests/qualify_assurance_mutations.py \
  --out artifacts/assurance/a05-mutations.json
```

The bounded fault set demonstrates sensitivity to those eleven defects. It is
not an exhaustive mutation score, proof of absence of defects, independent
scientific replication, or permission to relax existing gates.
