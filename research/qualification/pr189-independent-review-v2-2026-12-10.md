# PR189 independent review — retained v2 record

10 December 2026, Australia/Brisbane. This document records reviews already
performed. It does not add another test run, review loop or approval gate.

**Bounded engineering review accepted; protected merge observed on the exact
reviewed tree. Receiving-main verification remains pending at this record’s
evidence cutoff.** Scientific admission and N1 are unchanged.

## Candidate and actual reviewers

- PR: [189](https://github.com/edithatogo/rare-venomics/pull/189).
- Reviewed successor: `985cd311cbeca72ede592275b3ede97a5ab07803` over
  `bd60dde635b0332a26b45f8c09d43689d4352f67`.
- Reviewed/tested tree and protected-merge tree:
  `78fd99f79a50254cd7fe7261d4a4afe1d811c38c`.
- Protected merge: `1e5a69bf63b6ec3cd36975b0fcd0a9a714f59e65`.
- `/root/design_review`: one actual independent context combining R04
  biostatistics and R05 bioinformatics. These roles were not independent of each
  other. The exposed model was GPT-6 Astra Pro.
- `/root/reconcile_audit`: separate actual R06 reproducibility/governance audit.
  Its own authored report supplies the attribution and publisher inspection
  evidence below; design_review does not claim to have acted as that agent.

The implementation belonged to `/root`. These were independently scoped agent
reviews, not six separate reviewers, different model families, a human expert
panel or journal peer review. Adversarial challenges occurred within the actual
review contexts; no additional dedicated red-team agent is claimed.

## Actual tests and challenges

1. Execution: Original candidate integration, independently run

   Actual result: 12 tests passed in 0.816 s; Python 3.12.16

   Scope and limitation: Complete exact native-QC and archive-preflight modules,
   not helper excerpts. Invented metadata/receipts only.

2. Execution: Independently constructed design comparison

   Actual result: 3,075 cases matched NumPy 2.3.5 SVD rank, estimability and
   readiness

   Scope and limitation: Sample sizes 0–40, 25 draws per size, three models,
   seed 189, tolerance 1e-10. This checks structural rank, not floating-point
   conditioning.

3. Execution: Amended candidate integration, independently run

   Actual result: 13 tests passed in 0.829 s; frozen-project Python 3.15.2

   Scope and limitation: Adds receiver provenance test. Exact blobs remained
   unchanged before/after.

4. Execution: Implementation repair evidence from root

   Actual result: New provenance test failed with missing receiver field, then
   13 tests passed

   Scope and limitation: Root’s run: 0.810 s; 126/127 statements and 45/46
   branch outcomes, 99% rounded. This is attributed to the implementer.

The independent amended command was:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python -m unittest discover -s scripts/tests -p test_post_qc_design.py -v
```

The original twelve and later thirteen tests are successive runs, not 25
distinct tests. The randomized comparisons were not repeated after the amendment
because rank/design/audit code was unchanged.

Attempted falsification covered case/chip confounding, aliased nuisance factors,
absent roles, low residual degrees of freedom, empty and sparse designs,
duplicate/missing/unknown QC keys, incomplete decisions, changed receipt bytes,
public-runner invocation and a held decision silently becoming an exclusion.
None produced a false structural-readiness result in the tested family. Real
producer inspection confirmed the role/sex/chip/array-position fields and
integrity-order QC key mapping.

## Findings and actual repairs

1. ID: PQD-R04-01 / PQD-R05-01

   Observation: No blocking design or producer-contract defect within the
   bounded scope

   Disposition and evidence: Actual twelve/thirteen-test integration and 3,075
   independent comparisons; code and exact producer files inspected.

2. ID: PQD-R05-02

   Observation: Original output omitted receiver code/runtime provenance

   Disposition and evidence: Resolved: private receipt now records script
   SHA-256 and Python version; actual failing-before/passing-after test, then
   independent thirteen-test recheck.

3. ID: PQD-R05-03

   Observation: Initial strict formatting and installed hook failed

   Disposition and evidence: Resolved by formatting repair and actual
   current-base hosted hook/full required checks. Original failure retained.

4. ID: PQD-R06-01

   Observation: Source ledger had 21 registrations versus 22 pipeline inputs;
   twelve original-source descriptions and five additional-source descriptions
   lagged publication

   Disposition and evidence: Resolved against actual publisher evidence;
   original 29-row denominator preserved. This did not repair a missing raw
   transfer: the pipeline already registered all 22 inputs.

5. ID: PQD-R06-02

   Observation: Six Conductor scopes lagged received source/PR181 technical
   evidence and current unfrozen N1 v0.3

   Disposition and evidence: Resolved as scope wording only; all 62 milestone
   statuses and dependencies unchanged.

6. ID: PQD-R06-03

   Observation: Generic replacement text removed GSE120428’s explicit
   controlled-EGA companion exclusion

   Disposition and evidence: Root restored the source-specific exclusion;
   independent final-blob review confirmed it. Public GEO preservation does not
   release controlled companion sequencing.

7. ID: PQD-R06-04

   Observation: Receiving-main outcome pending at cutoff

   Disposition and evidence: Held only at that receiving boundary. This
   retention document does not claim main has passed or introduce another
   approval cycle.

## Actual publication and reconciliation audit

The separate R06 agent reviewed main `bd60dde635b0332a26b45f8c09d43689d4352f67`,
existing instructions/Conductor plans/N1, pipeline, source ledger and
wave1–4/diagnostic manifests. It independently downloaded [publisher run
48307129016](https://github.com/edithatogo/rare-venomics/actions/runs/48307129016)
artifact `16285498908`: **33,939 bytes**, SHA-256
`97e189d4131fa75b854adafe5aedd25a408e69345aa79ef7d1853ba778340c59`, six unique
CRC-valid members.

It reproduced plan SHA-256
`59479272fabbb521a71b5e76532392135d916e7de71f74e221bec3e735a49257` and
diagnostic manifest SHA-256
`4d22fddd313fe21fb07f66dfd3d1a378cc0a0f5515197ae07cb2a34a5c87b7f7`. All 22
release identities/manifest paths/hashes/consumer lists agree with the retained
inventory: 22 remote-verified releases, 18 already-published dispositions and
four reused releases. Existing output was reused at HF
`7e2d3cd8cd7f6cf069b9709a49572b6bb64f6fe7`.

The design reviewer separately cross-checked that artifact, all 22 committed
manifest pins, 176 declared object entries versus 197 remote verification
entries, and all twelve updated original-archive mappings including exact
observed LFS hashes and sizes. Both the 29-row source denominator and 62
milestone statuses/dependencies remain intact. PR185’s 133 changed paths and
PR188’s seven changed paths had no intersection with the six candidate paths at
review.

This is retained-receipt verification, not a new download of 197 Hub objects or
original archives. Historical methods were 130 Git-blob SHA-1 entries, 48 LFS
SHA-256 entries and 19 download SHA-256 entries. PR187’s later small-object
SHA-256 receiving is a separate change; the older receipt is not relabelled.

## Actual hosted evidence and staged native hook

The first [Strict run
48462375965](https://github.com/edithatogo/rare-venomics/actions/runs/48462375965)
remains failed: 43/44 checks passed, only Python formatting failed; 386 harness
tests, 98 publisher tests and 98.4% patch coverage. Artifact `16361587697`:
217,364 bytes, SHA-256
`3e4757ceee42273e8f907b073c29ad354e180e2eec4fba1e6e873bd429f419db`, 62 unique
CRC-valid members. Its failed hook was not accepted.

The successor [Strict run
48464372260](https://github.com/edithatogo/rare-venomics/actions/runs/48464372260)
passed all **44 checks**, with **387 harness tests**, **98 publisher tests** and
**98.4% patch coverage**. Artifact `16363073652`: **293,474 bytes**, SHA-256
`9c8862264840cd319139cf6f30913499a48078df9db6abecf7c1971492915309`, 64 members.
Root observed all four required provider checks passing before protected merge.

This was an actual installed pre-commit hook invoked on six staged paths over
base `bd60dde635b0332a26b45f8c09d43689d4352f67`, **not a clean-checkout
verification receipt**:

- Native candidate: `21f263dd4626f3c0189ccb881fa0e744e574e5a7`.
- Hook replay commit: `e395d387c78ca6ba6db0cf65817d9ea859ffe2de`.
- Hook/candidate/merge Git tree: `78fd99f79a50254cd7fe7261d4a4afe1d811c38c`.
- Strict source-content SHA-256:
  `85aff44aafe6cfe675bce69a897c93db6c1cc9aaa123380763cb58f5c723a16a`.
- Strict receipt source revision and coverage base:
  `bd60dde635b0332a26b45f8c09d43689d4352f67`.

The Git tree and source-content SHA-256 are different identifiers. The strict
receipt records the pre-commit base plus staged content; the native-hook receipt
proves the resulting exact tree. During this serialization the retained metadata
was read, without rerunning verification.

[Receiving-main run
48465386853](https://github.com/edithatogo/rare-venomics/actions/runs/48465386853)
is **pending at the root-reported evidence cutoff**. Root retains its actual
outcome separately.

## Clinical and scientific applicability

R01 new clinical-genetics evaluation, R02 longitudinal/age inference and R03
actual assay adjudication are not applicable as completed checks in this bounded
engineering increment. No new variant classification, private identity
inference, age substitution, participant pairing or real-cohort measurement
validation occurred in these review tests. The existing source-defined candidate
model and unknowns remain intact.

An analysis-specific N0/N1 novelty/journal-fit review is also not performed or
counted as passed here: no disease-effect analysis or submission is conducted by
PR189. The protocol remains **N1 v0.3, NOT FROZEN**. Those reviews remain
attached to the later scientific execution boundary.

The strongest alternative explanation is that a structurally ready design may
coexist with unqualified assay output, only-declared independent adjudication or
an unstable numerical fit. Verified storage may coexist with no scientifically
admitted cohort. The code’s false admission/freeze/effect flags and the
qualification note preserve those distinctions. Actual selected-cohort
QC/adjudication, per-feature M receiving and final scientific admission retain
their own evidence requirements.

## Exact reviewed files

1. File: `conductor/dependencies.json`

   Git blob: `70a49e4a6cc5d0ccbfb86e0c9ebbfa713eea81cb`

2. File: `research/experiments/source-dispositions.json`

   Git blob: `ec0f5e49c90099f33863452436514f8d7e8f9247`

3. File:
   `research/qualification/acquisition-admission-reconciliation-2026-12-10.json`

   Git blob: `698197fa270d04aded02a7e259bedeb3896191fd`

4. File: `research/qualification/t01-post-qc-design-candidate-2026-12-10.md`

   Git blob: `84f7ed52db1f31185eda97f55a2854102c33abdc`

5. File: `scripts/post_qc_design.py`

   Git blob: `c3060fe03102219956388a7f352385e938afd121`

6. File: `scripts/tests/test_post_qc_design.py`

   Git blob: `2398835436f8386b69b738326cc9e0b2ac9f6b72`

The paired [machine-readable v2
record](pr189-independent-review-v2-2026-12-10.json) supplies granular findings,
reviewer attribution, evidence IDs, required trace fields, adversarial
challenges and dispositions. No private participant rows, assay covariates, raw
signals or credentials are included.
