# V01: patient ascertainment and Australian aggregate benchmark

The two analyses have separate units, questions and denominators. The Chinese
cohort supplies repeated laboratory observations from 116 source-reported
patients. The Australian material supplies published hospitalisation aggregates.
They are never combined into one cohort.

## Frozen candidate question

[n1.json](n1.json) records the prospective analytical contract. Its owning
immutable commit, independent method review and hosted execution are recorded
by the package integrator. The contract itself retains its historical
pre-execution status. No real patient flag transitions were calculated during
this preparation. Prior source summaries and the already-published inpatient
category totals are explicitly disclosed in N1.

For the patient analysis, the complete family comprises the three marker
states and the number of operational positive flags in the first 24 admission
hours versus any recorded inpatient observation. Results include every category
transition, missing or indeterminate state and denominator. A positive state
means a source-defined FIB, INR or D-dimer threshold was observed. It does not
establish independently adjudicated VICC. Longer observation can increase
ascertainment without demonstrating biological deterioration.

For Australia, the full selected family comprises AIHW Table 6 age, sex and
remoteness margins; the mutually exclusive parent categories and separate
bee-allergy row in Table 7; and Table 9's displayed injury types and totals.
Published numeric literals, blanks and suppression markers retain their source
coordinates. Published crude and age-standardised rates remain separate. The
AVIP tables remain a historical denominator audit.

## Source and method reuse

The consumer is [venomics_v01_results.py](../../../../scripts/venomics_v01_results.py).
It reuses the exact received V01 source qualifier and bounded workbook reader,
verifies the complete original-source manifest and AIHW projection, and exports
aggregate results only. It does not execute the downloaded R script or write
patient/sample tables. It needs the existing Python standard library and
publisher cache; no additional runtime dependency is introduced.

The synthetic qualification tests use invented people and measurements with
hand-calculated results. They challenge strict threshold equality, closed
censoring bounds, missing numeric values, same-time disagreement, duplicated
keys, observation ordering and repeated-sample weighting. The endpoint fixture
distinguishes exactly 24 hours, exactly discharge and follow-up after discharge.
An invented aggregate fixture includes both a parent and a child count to test
that the child is not counted twice, plus suppression and blank values.

[method-qualification.json](method-qualification.json) binds the actual code,
tests, source helpers and protocol to the measured checks. This is authored
method evidence; the separate independent review supplies the review decision.

## Novelty and interpretation

[n1-searches.json](n1-searches.json) preserves actual targeted searches, exact
Europe PMC result counts and indexing limitations. The closest original
[Chinese data descriptor](https://doi.org/10.1038/s41597-026-08250-8) already
proposed longitudinal reuse. The new calculation is a reproducible patient-level
ascertainment benchmark under the expanded version's corrected definitions.

A recent [West Bank study](https://doi.org/10.1371/journal.pntd.0014897) makes
administrative counting and record linkage explicit. It overlaps our general
unit-audit motivation, not our cohort. Its restricted patient data were not
acquired. The study reinforces the need to avoid treating hospital records as
confirmed population bite events.

The Australian source values are already published by
[AIHW](https://www.aihw.gov.au/reports/injury/contact-with-animals/contents/about)
and [AVIP](https://doi.org/10.1371/journal.pntd.0013763). This work supplies a
reproducible definition and denominator benchmark within the wider toxinology
programme. N2 must evaluate actual results before any manuscript priority is
claimed. Clinical Toxicology is a provisional subject fit, with no submission
or standalone novelty claim.

## Execute after the recorded freeze and admission

The package's main-only hosted consumer supplies the immutable protocol hash:

```sh
python scripts/venomics_v01_results.py \
  --cache /path/to/manifest-cache \
  --out /path/to/new-aggregate-results.json \
  --frozen-protocol-sha256 <recorded-N1-sha256>
```

An existing result path is rejected, preserving prior attempts. The aggregate
JSON records source, helper, consumer and protocol hashes, complete finite
families, source-QC replay and the separate Australian output. No population
tests, confidence intervals, treatment model or species assignment is performed.
