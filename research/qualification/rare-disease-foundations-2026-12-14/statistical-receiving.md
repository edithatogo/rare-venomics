# T02/T03 synthetic foundation receiving

Observed 14 December 2026, Australia/Brisbane. Base:
`cac228deb8557f4e65753d14de4d4e887ace5fbe`.

## Contract and implementation

The new [receiver](../../../scripts/rare_disease_receiving.py) supplies a
bounded executable adapter around existing machinery. It does not fit a new
statistical model. Its [fixed contract](statistical-fixture.json) is an
explicit complete synthetic input, with a retained native summary pin,
ordered region memberships, ordered eligible gene universe, named pathways,
and declared study/sample/person/family/control identities.

This implements the engineering portion of the existing
[T02 plan](../../../conductor/tracks/t02-kabuki/plan.md) and
[T03 plan](../../../conductor/tracks/t03-comparison/plan.md), under the
[current policy](../../../conductor/policy/current.md) and
[capability crosswalk](../../../conductor/capability-crosswalk.md).
The method owners remain:

| Boundary | Reused implementation | Receiving rule |
| --- | --- | --- |
| Native identity and Gold projection | `scripts/named_artifact_receiving.py` | Independently pinned summary; exact inventory and cross-manifests; complete native region family. |
| Brown regional combination | `scripts/t02_dmr_pathway_harness.py` | Ordered p-value and correlation axes match frozen membership; held rows remain null. |
| CAMERA competitive test | `scripts/t02_dmr_pathway_harness.py` | Exact measured synthetic universe; named set membership; missing statistics hold the entire competitive calculation. |
| Multiplicity | Existing T02 Benjamini–Hochberg function | Each whole frozen family, including held records, determines its denominator. |
| FE, DL, PM and leave-one-study-out | `scripts/t03_cross_disease_meta_harness.py` | Ordinary SE only; explicit synthetic separation declarations; no shared-control or covariance-dependent calculation. |

The retained native input is the previously admitted **synthetic engineering
fixture**, not a new scientific input. Its original summary SHA-256 is
`c31c0b0dd87c193b58af009206c7aa43125746cee00e425521944f6235bf3665`.
The CLI requires the independent pin and the contract must name that same
pin. The receiver preserves the source ordinary SE, moderated SE, residual
and moderated degrees of freedom, p, BH and confidence interval separately.
The native inputs, source code of all existing methods, their numerical
tolerances and historical receipts are unchanged.

The additional Brown p values, correlations, gene statistics and pathway
definitions in this fixture are invented constants for the adapter exercise.
They are not re-estimated from the native matrices or presented as native
fit outputs. The receiver checks native sample-table alignment for the two
included study roles. It rejects shared declared controls, samples, people
or families, but these declarations do not establish biological independence
or authenticate a genome build. The output says so explicitly.

## Reproduction and observations

Run from the repository root, selecting a new output path:

```bash
qualification=research/qualification
native="$qualification/t07-synthetic-native-acceptance-2026-12-07"
package=rare-disease-foundations-2026-12-14
pin=c31c0b0dd87c193b58af009206c7aa43125746cee00e425521944f6235bf3665
tools/hf-release/.venv/bin/python scripts/rare_disease_receiving.py \
  --native-root "$native/native-named" --summary-sha256 "$pin" \
  --contract "$qualification/$package/statistical-fixture.json" \
  --output artifacts/rare-disease-foundations/statistical-receipt.json
```

The CLI writes only after complete validation and refuses to overwrite an
existing output. Repeated runs to different destinations produce identical
bytes. The [observed receipt](statistical-receipt.json) contains:

| Family | Frozen total | Tested | Held |
| --- | ---: | ---: | ---: |
| T02 synthetic Brown regions | 5 | 2 | 3 |
| T02 synthetic competitive pathways | 3 | 2 | 1 |
| T03 synthetic meta regions, each of FE/DL/PM | 5 | 2 | 3 |

The native family includes two insufficient-common regions and one
coordinate-conflict region. All retain their audit counts and null estimates.
Their membership in the full BH denominator is preserved. The HKSJ output
is only the existing modified variance and t statistic; it contains no
HKSJ p value, confidence interval or equivalence decision.

[Verification evidence](statistical-verification.json) records commands,
actual exit codes, Python version, file hashes and coverage. Seventeen new
tests passed. The combined receiver, Gold, native verifier, T02 and T03
suites passed all 52 tests. Targeted Ruff lint and format checks passed;
strict Pyright reported zero errors and warnings. Measured receiver
coverage was 233/234 statements and 95/96 branches. The only uncovered
in-process line and branch is CLI process entry, exercised by the separate
subprocess test.

The [tests](../../../scripts/tests/test_rare_disease_receiving.py) use
independently calculated sufficient statistics: effects 1 and 3 with unit
ordinary SE yield FE mean 2, SE `sqrt(1/2)`, Q 2 and DL/PM tau-squared 1.
They also verify a closed-form chi-square tail for independent Brown input,
a closed-form two-degree-of-freedom CAMERA p value, and whole-family BH
denominators. Source moderated SEs deliberately differ to catch accidental
substitution. Adversarial cases include mismatched or duplicate families,
axis permutations, unknown/extra fields, missing data, invalid correlation
matrices, nonfinite/extreme numbers, reused identities, unsupported covariance,
native tampering, stale pins, JSON duplicate keys and receipt overwrites.

## Limits

This is local synthetic engineering evidence. Hosted execution and the
integrated repository checks are separate observations owned by the package
integrator. This receipt does not rerun R/limma, authenticate a new source,
prove outcome-blind freezing, establish independent people or controls,
qualify covariance, or execute a disease-to-disease joint contrast.
Actual shared-control E4 work still requires its qualified joint model and
direct contrast. No N1, scientific milestone, equivalence, clinical,
publication or data-admission status changes.
