# Native reference route: technical and synthetic qualification candidate

T07 / E2–E3. Bounded execution test, not clinical cohort QC, full cross-version
parity, institutional clearance, N1 freeze or owner-device acceptance. See
[issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15). No
Hugging Face execution.

Candidate: official Bioconductor 3.22 Linux AMD64 image at
sha256:67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f, R 4.5
release, SeSAMe 1.28.1, sesameData 1.28.0, limma 3.66.0, missMethyl 1.44.0.
Initial package installation resolves official release repositories; not yet a
frozen transitive lock. Record actual installed versions and source/resource
identities. Stable release mask names differ from the previous R 1.31.12
source-function oracle; record differences rather than infer parity.

The [workflow](../../.github/workflows/native-reference.yml) retrieves the
existing unrelated HM450 author test pair and previous annotation ordering,
checking length and SHA-256 from the [existing
contract](../contracts/sesame-hm450-raw-q-v1.json). The [R
script](../../scripts/tests/qualify_reference.R) uses actual release package
APIs and selected ExperimentHub resources. It exercises native QCDPB and
detection QC, tests names/order, range, masking, stage/direct consistency and
independently calculated extraction arithmetic, records prior probe universe
differences and explicitly holds beta endpoints instead of clipping. Then it
checks an entirely synthetic M matrix with one missing value against OLS,
moderated uncertainty, confidence interval and BH calculations and uses a
synthetic selected set and explicit background for missMethyl. Only aggregate
results and environment/resource identities are retained.

The owner-directed ontology extension adds the exact [Reactome v98 source
contract](../contracts/reactome-v98.json) to this same workflow and native
enrichment stage. The [ontology-context receipt](ontology-context-2026-11-24.md)
records actual source verification, numeric-ID and duplicate-pair handling, and
the separate native execution status. Existing GO/technical tests and their
immutable historical failures remain; adding a pathway knowledgebase does not
demonstrate scientific benefit or accept a clinical analysis.

Require actual successful execution and ordinary strict CI/native-hook evidence
before receiving this increment. Cross-version preprocessing comparison, exact
platform/annotation acceptance, scientific sample/probe rejection policy, cohort
QC, post-QC design, institutional determination, official device evidence and N1
remain separate. Prior v1 failure and v2 passes remain immutable. No new
numerical port, classifier, or data service. Before outcomes, predeclare native
recommended masks, pOOBAH semantics, bead and sample/probe rejection rules,
reference genome/annotation and finite interior beta-to-M transformation, with
endpoint/missingness treatment and sensitivity rules. Do not treat the unrelated
fixture or any synthetic result as scientific admission.

## 24 November receiving result and bounded memory repair

[Run
45383337736](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45383337736)
at 4ed52c1b934cf6e45302ecb8b8ea612ba6e1a77f installed R 4.5.2 and the selected
packages. Native SeSAMe processed 486427 ordered features, 376342 finite beta/M
values, 110085 missing, zero finite endpoints, zero extraction arithmetic error;
detection QC object computed. Previous ordering not identical (850 probe IDs
unique to each release). Synthetic limma passed 128 named feature rows with one
missing value, OLS and moderated SE/p/CI/BH arithmetic checks. The final
missMethyl invocation was killed with exit 137 under the 6 GiB cgroup; OOM is
suspected, not established. Original failed artifact 14916072294 remains
immutable.

Successor isolates installation, technical, limma and enrichment in fresh R
processes inside one ephemeral container, records stage receipts, available
memory and container state. Only 4000 synthetic-background probe IDs pass
between stages. Native missMethyl accepts the exact tested rows from its
installed annotation through its existing anno argument; the upstream mapper
filters the flattened annotation to all.cpg, so the candidate moves that
restriction before flattening without replacing gene mapping, probability
weights, fractional counts or GO inference. This is a bounded synthetic
background qualification, not a claim of full-annotation equivalence or clinical
cohort acceptance. Preserve failure if this route cannot run. No human-data
processing or HF compute.

## 24 November second native run: probability-bound failure, diagnostic successor

[Run
45387391083](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45387391083)
at 917652f68747a1a88182569f603045721f8cc4c8 reproduced technical and limma
passes in isolated processes. Actual container limit 12441 MiB; state
OOMKilled=false, ExitCode=1. Native gometh completed but failed the existing
strict P.DE range assertion. No enrichment pass, no assumption that this is
floating-point rounding. Artifact
[14918412404](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45387391083/artifacts/14918412404),
SHA256 4f03fa58956e604808e2dce38b1556ac34421f3e6d6cc7f1f3accad82349a31d, retains
technical/limma and state; it did not retain raw GO values, so the size and
cause of the invalid probabilities cannot yet be established. Actual synthetic
limma errors: OLS 0, p 3.33066907387547e-16, BH 4.44089209850063e-16, both
confidence interval limits 0; rank 4/4, 128 features, 12 samples, one missing
value.

The next bounded diagnostic preserves the full synthetic GO IDs/counts/raw
P.DE/FDR to 17 digits before the original gate, reports range and missingness,
and examines at most 20 failing terms against the pinned native sum, direct
inclusive Wallenius tail, and independent sequential weighted-urn recurrence.
This is a diagnostic test only: no clipping, dropped terms, substituted results,
changed probe universe, relaxed bounds, changed GO/BH family, method switch or
human data. If the original probability gate fails, preserve the failure and
only repair a demonstrated cause. The direct-tail comparison uses existing
BiasedUrn, with the simple bounded recurrence serving as an independent check
rather than production code. No scientific QC or device/institutional
acceptance.

## 24 November diagnostic result and exact zero-count receiving correction

[Run
45397082565](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45397082565),
head `6cbc397df45583c67e466e11f08047d4f2c2ab5b`, completed installation, native
HM450 and limma, and reproduced the native GO probability-domain failure.
Downloaded [artifact
14923250793](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45397082565/artifacts/14923250793),
SHA256 a2ddd62a0fc2efcc42e6d3add93a2c2bf141631fa848ae4deacb07e405cf17ed; raw
table SHA256 9166dd31660b1e852276d80bea883d8414afcfd013f37d2c0ec08c6b81718c99.
It contains 13,817 unique GO terms, 4,253 native probabilities above one, none
negative/nonfinite/missing, max 1.0000000000000113. All invalid rows report
integer DE=0; 9,591 zero-count rows range from 0.9999999999999897 to
1.0000000000000113 (4,451 below, 887 equal, 4,253 above one); all 4,226
positive-count rows are within the exact domain. All 20 largest overshoots have
direct inclusive and independent urn probabilities exactly one and native sum
matching within 1e-12. Installed missMethyl 1.44.0, BiasedUrn 2.0.12,
GO.db/org.Hs.eg.db 3.22.0, minfi 1.56.0 and HM450 hg19 annotation 0.6.1. The
original full-precision table and failure are immutable evidence.

Independent Python replay of the complete observed table used the identity
P(X>=0)=1 for every zero integer count and recomputed monotonic BH over the
unchanged full family. 8,704 P.DE values changed, no FDR values or 0.05
decisions changed (both original and corrected minimum FDR 1). Maximum
correction 1.1324274851176597e-14. No inference from unobserved values. This is
an actual artifact replay, not execution of the new R receiver.

The successor uses only the existing native R script: preserve the raw GO table
and native failure diagnostics; corroborate the largest invalid terms and verify
every zero-count term against original fractional counts, gene membership and
valid odds; receive exactly one only at integer DE=0 (BiasedUrn integer
coercion, missMethyl floor(DE) output). Reject materially wrong zero tails using
the existing 1e-12 numerical comparison bound, all invalid positive-count
probabilities, missing/nonfinite fields, inconsistent native BH, or mismatched
mapping. No clipping, tolerance relaxation of the probability domain, changed
tested background, gene weights, fractional counting, GO family, or alternate
backend. Preserve the full corrected table separately, recompute BH over all
terms and verify decisions unchanged. Regression checks include observed
overshoot/undershoot and invalid nonzero/missing/malformed cases. Scope is the
pinned synthetic HM450 GO operation; a wider scientific enrichment contract and
cohort QC are not accepted by this test. Current exact R replay and strict
checks must pass before #17 merges; distinguish native probability-domain
failure from corrected receiver acceptance. No new infrastructure, new
dependency or human data.

## Accepted bounded native reference operation — 24 November 2026

[Native run
45400840780](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45400840780)
passed install, native HM450 preprocessing/detection QC, synthetic limma and the
exact zero-count enrichment receiving regression, including rejection of invalid
positive-count probabilities and materially wrong or missing inputs. Current
tested PR head eaa0c496eeb2b51f6611990f031cbc6a3ed8c4a3, candidate merge
08247c044843acd560beeb3783f4ba07340db75c, tree
f02e26d52951aeb0089ae8ee58c1601ffcdab0f7. [Strict run
45400841118](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45400841118)
passed the installed native-hook replay on that exact tree, strict verification,
privacy, dependency and Codecov patch checks. PR
[#17](https://github.com/edithatogo/rare-omics-atlas/pull/17) merged as
`1d9b2c79f69f0d56e85fade24e92bec8bd85e39b`, whose actual tree and two parents
match the tested candidate. [Receiving-main run
45404134527](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45404134527)
was in progress at this receipt; require observed green main before further
merge.

Actual [artifact
14922914414](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45400840780/artifacts/14922914414),
SHA256 8f423a554e2af0c374fbac7dd62ef9cb032159c484db758a37ad81376be0ab10, was
downloaded and independently verified. Raw table SHA256
9166dd31660b1e852276d80bea883d8414afcfd013f37d2c0ec08c6b81718c99 is unchanged
from the diagnostic run; received table SHA256
8a3adbe6437980a24d360351aee214ffa9b970e49fb744276b166b492e73c3df. Verified all
13,817 unique GO IDs and N/DE fields exactly unchanged, all positive-count
probabilities exactly unchanged, 9,591 zero-count terms set to mathematical one
(8,704 numeric corrections), 4,253 raw invalid and zero invalid received
probabilities. Max correction 1.1324274851176597e-14. Independently recomputed
BH for both complete families; exact equality to exported FDR and no changes in
significance or FDR. Container exit 0, OOMKilled=false; native raw-domain
failure explicitly remains false for the uncorrected package. This is a received
bounded synthetic operation on 4,000 tested/200 selected HM450 probes; not
arbitrary genome-wide enrichment or scientific acceptance. Technical rerun:
486,427 ordered probes, 376,342 finite beta/M, 110,085 missing, beta arithmetic
error zero; 850 prior-only and 850 current-release-only probes. Synthetic limma:
128 features, rank 4, 12 samples, one missing, OLS/CI errors zero, max p error
3.33066907387547e-16 and BH error 4.9960036108132e-16.

Next: qualify the prospective HM450 scientific sample/probe QC rule on the
unrelated technical input using exact fixed-mask autosomal denominator,
min-beads=3, pOOBAH and finite-interior semantics; record each exclusion reason
and control statistics, and explicit annotation-present/absent and native
gene-mapped/unmapped tested/selected counts. Verify relevant annotation and
selected enrichment universe; do not infer gene coverage from annotation
presence. Preserve original fixed denominator across assays and all intended
tested features; do not tune based on disease results. Finalize candidate
scientific thresholds before cohort processing. See issue
[#15](https://github.com/edithatogo/rare-omics-atlas/issues/15). Actual approved
environment, institutional determination, official target device, biological
independence, post-QC rank and N1 remain open. No raw human cohort processing,
HF compute or new backend.

## Fixed-denominator candidate failure and reviewed successor

PR [#21](https://github.com/edithatogo/rare-omics-atlas/pull/21), head
`b75bd21b115ac5642ee6091d115c4ad14e376182`, added the candidate QC exercise.
[Native run
45404677003](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45404677003),
tested merge `b5a94e90344402ae5599cb5a467a88c821947b05`, failed in the technical
stage: `minfi::getAnnotation` required the annotation package on R's search
list. Namespaced access to its object alone did not satisfy that API.
Installation and the preceding min-beads-null HM450 checks passed; the new
denominator, min-beads-three panel, limma and enrichment stages did not complete
in this run. Downloaded [artifact
14926711167](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45404677003/artifacts/14926711167),
SHA-256 `9f1e2bcc6cdc6f5c2c1dcdec2d7b8de15f22e5e38dee5bcf27c7a86eae399c15`,
verifies nine files and container ExitCode=1, OOMKilled=false. This is an
annotation-loading failure, not a cohort QC result.

The successor uses the already cached native `HM450.address` hg38 coordinates
through
[sesameData_getManifestGRanges](https://github.com/bioc/sesameData/blob/RELEASE_3_22/R/sesameData_getManifestGRanges.R)
(source blob `3fd6bef42f841e0c8016c00a27ed11f662c5a2ca`), coherent with the
native hg38 recommended masks. It requires unique named mapped probes and the
recommended mapping/copy masks, selects autosomal CpGs before sample-dependent
processing, and retains the exact sorted eligible IDs, coordinate-object hash
and mask names. It does not equate the unexecuted earlier hg19 candidate with
this hg38 denominator. The separate native missMethyl gene annotation remains
hg19, joined by exact probe IDs, with its tested/selected mapping coverage
explicitly reported.

Minimum beads three, native pOOBAH p<=0.05, masking and finite interior
beta-to-M semantics are unchanged. The new audit exports marginal and disjoint
exclusions in the fixed order bead/missing address, missing detection, detection
above threshold, processing mask, underlying missing beta, endpoint beta, then
valid. It verifies that this partition sums to the fixed denominator and matches
the native valid-observation rule. Mask-imposed NA values are not reported as
underlying missing beta. Native control signals accompany the QC/GCT panel. The
95% sample criterion remains a prospective candidate, and control acceptance
ranges remain unvalidated; one unrelated fixture cannot establish either
clinical policy.

Independent review covered native package interfaces and coordinate/mask builds,
the validity partition and the unchanged gene-mapping/zero-count enrichment
boundary. Actual successor execution and its exact current-base hook/strict
checks remain required. The [selected
contract](../../conductor/tracks/t07-backend-qualification/selected-contract.md)
now distinguishes both executable technical routes from unimplemented production
cohort ingestion. The [N1
draft](../../conductor/tracks/t07-backend-qualification/n1.md) records
unresolved decisions and receipts and is explicitly **not frozen**.

### Receiving history reconciliation

PRs #20, #21 and #19 merged before every planned acceptance step had
completed. #20's
expected tree was received; its native reference run
[45404379981](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45404379981)
subsequently passed. #21 merged before its hook/strict completion, and its hook
replay used the pre-#20 base. #19 retained its earlier-base check.
Receiving-main runs for #20/#21 were cancelled by subsequent pushes. These are
historical ordering gaps, not retrospective passes. Combined main
`dc2433ddb9d5778ce2a1df37b1d001068209d19a` subsequently passed [strict run
45406048312](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45406048312);
artifact `14925503422`, digest
`6a83626c4b82eb8c497409afe7b9ef374ccfc64085502bbac6d6344103ba01c7`. #17's
receiving-main run also passed. The bounded successor must receive a fresh
exact-current-base installed-hook replay and all applicable checks before merge.
No missing scientific or device receipt is supplied by these code checks.

## 25 November — accepted bounded ontology run and diagnosed control semantics

[PR #23](https://github.com/edithatogo/rare-omics-atlas/pull/23) was merged by
the owner account at 14:46:28 UTC on 24 November as
`92639afe9b219e2814bbedf4faffa9e2b3bb882f`; actual tree
8c9feacf04c3277338dea7835a6f6d70dfd76f27 matches the candidate. [Strict
45413616626](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45413616626)
and [native
45413616413](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45413616413)
succeeded for head be9aaaac189a21c87b8ec646b1b308c558b9f2da. The receiving main
check
[45417852753](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45417852753)
was pending when this successor was prepared. Do not infer a completed
current-head review before the recorded merge; review was triggered just after
merge. The prior #22 receiving main and native checks passed after its early
merge, and the branch was actually deleted. Existing failure/order receipts
remain unchanged.

Downloaded [artifact
14933475463](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45413616413/artifacts/14933475463),
checksum 25d363ddf2f4dac17bf306d5d0d46f1fc8bb5d7f044d13b8179e4ae63a08638a,
independently verified against complete raw and received tables. Reactome: 2,861
source pathways, 683 with no native eligible gene, 2,178 tested; every pathway
ID, N and DE unchanged, 692 raw invalid probabilities all at integer DE zero,
1,394 boundary corrections, maximum 4.218847493575595e-15, zero invalid
received, independent BH reproduces both exports with no adjusted-value or
significance changes. Raw/received SHA-256
402befe6afdf44a4d52218434f888c83aa53ec8f2584f1909e28516e343e8d9c and
3c99410fb208c08cc3eeb85fbd37b1385042518cfbf1b399121ab35fe5e88dd5. GO repeats
13,817 terms, 4,253 raw invalid, 8,704 exact zero corrections, no BH or
significance changes. No claim about human disease pathways.

Control export still contains 848 numeric Type values rather than control
labels. The pinned native [SeSAMe
source](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/R/sesame.R)
binds G/R/GN/RN plus Color_Channel/Type but renames the first four columns to
the obsolete two-signal schema. [Native
controls](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/R/SigDFMethods.R)
returns red bead count as Type through that deprecated attribute;
[negative-control
selection](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/R/detection.R)
gets no negative rows, and both pOOBAH and
[noob](https://github.com/bioc/sesame/blob/3fa12279a56279c9edf3a82fa9b646fb0e3abaef/R/background.R)
default to combining them with out-of-band signals. Green workflow and reported
366,308/408,966 (89.5693%) were not scientific preprocessing acceptance. Actual
malformed table SHA-256
86b22d86cfc0adb5f660c0034d1ae28374b1d43f21819b3a6e99555aa6d7c33a.

The successor preserves the legacy no-bead and synthetic enrichment benchmark
inputs, reproduces the actual malformed control boundary in the selected
min-beads-three route, and compares the old outputs with the existing native
manifest-based controls branch after removing only the deprecated attribute on
the copy. It independently verifies canonical unique addresses, labels, raw
red/green signal and the displaced bead field using the installed IDAT reader.
Retain all missing control pairs as explicit dispositions. Check nonempty native
negative-control signals after QCD and detection, independent exact ECDF of the
combined native background, staged/direct native noob equality, unchanged fixed
hg38 denominator, disjoint rejection reasons and complete per-probe
old/corrected p/beta/mask comparison. Compare native combine.neg TRUE/FALSE
separately at the detection and noob stages; retain the raw 95% rule,
min-beads-three and pOOBAH 0.05. No substitute statistical algorithm or new
dependency. The following subsequent execution is the actual prior-base
correction; current-base checks are still required. No cohort, clinical
threshold, institution, device, or N1 acceptance. See
[issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7134602470).

## 25 November — observed prior-base native control correction and receiving reconciliation

Prior-base PR #24 native run 45418562201 and strict/hook run 45418562021 passed
for the exact candidate tested against 92639afe9b219e2814bbedf4faffa9e2b3bb882f.
The later PR #25 receipt-only merge at bcccd781fea89895c0ca1e4af1ea43f8d45e1073
passed main strict run 45424094141. This candidate retains those receipt changes
and the unchanged tested R blob. Fresh exact-current-base native, strict/hook,
privacy, dependency, coverage and review are still required before integration;
the prior pass is not a current-base pass.

The prior-base native correction reproduced zero legacy negative controls and
restored 614 finite negative-control pairs from 850 manifest controls (848
available pairs, two explicitly unavailable). The fixed hg38 denominator remains
408,966; 366,397 valid (89.59106625%), versus 366,308 legacy, 89 gained and zero
lost. Disjoint exclusions: 292 bead/address and 42,277 subsequent detection
failures. Across all 486,427 probes, 436,288 detection p-values, 94 masks and
376,178 beta values changed; maximum p-value and beta differences
0.00288613970205076 and 0.00284753124099446; independent ECDF error zero and
direct/staged native noob comparison passed. The same fixture still fails the
prospective 95% rule. The technical exercise is not clinical cohort QC.

Downloaded artifact
[14934525838](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45418562201/artifacts/14934525838),
SHA-256 `377148da67e157e87168a7868bede7f648faa9d3f4a7547f552f638f39d25232`;
container exit 0, OOMKilled false. Exact tested merge
`e3ea1b9c2493d092b3e9a718f331c1ef71facf75`, tree
`fe90a753fe15a35f1d1ea972062b1f59ce45c887`. Downloaded strict artifact
[14932434578](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45418562021/artifacts/14932434578),
SHA-256 `1691f3f347000360e185f541a5994b93b889e77d87bc284a10cb2ad7908b61c2`;
actual installed-hook receipt matches base, candidate, tree and hooked commit
`57c5ba4b961274599de6d9db945e2be1c5af709c`. All five prior-head checks passed.

Independent Python output review read every paired probe, verified unique probe
identities and denominator membership, recomputed both valid counts, gain/loss
and all change counts, verified all 850 unique canonical addresses, 848
available raw/native signal matches and 614 negative pairs. Denominator file
SHA-256 `1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366`;
control join SHA-256
`fce09ac0a33a7beb3fdb206808134be55f90b49e9ebaf342931a92f72ddc5ffb`; paired gzip
SHA-256 `44d41359cfe6fceecb017348938e9e184987ace798b8dd9b59a2756d5aa5b728`.
Recomputed complete GO/Reactome BH with zero error, unchanged IDs and counts and
corrections only at native integer zero; raw/received GO and Reactome SHA-256
digests match the earlier receipt. No new enrichment benchmark inputs, disease
arrays, or sample threshold tuning. The raw native failures are retained. No
scientific admission, N1 freeze or institutional/device acceptance.

## 25 November — final PR #24 receiving and next bounded synthetic qualification

PR #24 merged at `2887190af4e36344035976874a3a861b18a844a0`, exact tree
`075eb254c5497a1982a62cb630db32394e983bdb`, after strict/hook 45439556375,
privacy, dependency, Codecov, native 45439555949, independent artifact replay
and completed exact-head code review. [Receiving-main strict
45470728322](https://github.com/edithatogo/rare-omics-atlas/actions/runs/45470728322)
passed 24 November 19:37:25 UTC. Strict artifact 14956688047, published SHA-256
`8b63325975e248966265f03c6964958b5a2d4b5d8a3454b2284e685e429ac802`; log confirms
exact revision and strict success, locked inventory, coverage publication and
privacy. PR-only dependency/hook steps correctly skipped on push. Full
independent premerge artifacts and review are linked in
[issue #15](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7140536830)
and [merge
receipt](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7142176195).
Bounded canonical negative-control route accepted on the unrelated fixture: 614
finite negative pairs restored; 366,397/408,966 valid, 89 gained/0 lost,
independent ECDF exact, direct/staged noob agreement; prospective 95% criterion
still rejects the fixture. No scientific cohort, clinical threshold,
institution, device or N1 acceptance.

Next bounded synthetic N1 v0.2 receiver (T07.03g, pending native execution and
review): extend only the existing limma stage. Use 19 synthetic features and 12
synthetic samples, rank-six case/age/sex/chip design. Independent NumPy replay
confirms 13 complete-case primary features, 15 sensitivity features (at least
80% valid per arm, full rank, at least five residual df), 3 disjoint zero-based
half-open 1 kb regional scores from exact complete-case member CpGs and 2
undersized bins excluded. Explicitly test inadequate coverage, low df, rank loss
and nonautosomal exclusion. Expected regional effects and ordinary SE are pinned
from independent arithmetic in
[preflight](https://github.com/edithatogo/rare-omics-atlas/issues/15#issuecomment-7142234743).
Each complete family uses native limma unweighted lmFit and eBayes,
nontrend/nonrobust, separately; compare exact identities, OLS, native/reference
ordinary SE, residual df, posterior variance, moderated SE, intervals,
probabilities and full-family BH. Export the design, missingness and exclusion
audit, exact region membership and score matrices and all fit rows for
independent replay. No change to prior native preprocessing/enrichment or sample
acceptance. Pending actual current-base hook,
strict/privacy/dependency/provider, native artifact replay and review. This is
synthetic only; production ingestion, replication-region common-probe rules,
cohort-scale qualification and N1 freeze remain held.

## 27 November — PR #27 receiving reconciliation and full eligible-reference candidate

Repository ID 1467227964 now resolves to `edithatogo/rare-venomics`; Rare
Disease scope, source pins and existing Hub ID are unchanged.
[PR #27](https://github.com/edithatogo/rare-venomics/pull/27)
merged as `f571020da0ad43574b900fc80fa76811c354e025`, tree
`1c8cf7e15a86f32180041a34160ff2e45a921e2b`, identical to tested merge
`9f40ff06b00acfc71d00c5a7366f29cdd3cf2a37`. Actual strict/hook 45473804184 and
native 45473804234 passed. Independently verified artifact 14959726445 SHA256
`c5e910f8053d41cc19a6c42d6abe86a6df840bf56796db70294b5ebf5da0c37d`, 13 primary,
15 sensitivity and three regional rows; two undersized bins rejected; all 31
rows and full testing families independently replayed (max effect error
5.551115123125783e-15, BH error 1.4988010832439613e-15), given native fitted
prior, not independent prior estimation. Historical numeric outputs unchanged.
[Receiving-main
45491124254](https://github.com/edithatogo/rare-venomics/actions/runs/45491124254)
completed success. Preserve the recorded premerge exact-head automated review
ordering gap in
[#15](https://github.com/edithatogo/rare-venomics/issues/15#issuecomment-7145010242).
T07.03g is complete only for this bounded synthetic operation; clinical QC, full
scientific contract and N1 remain held.

The next smallest actual consumer is the P1 fixed 1kb hg38 region definition and
native gene-background mapping (T01.09b/T07), not a new ontology or transcript
service. No current V01 consumer needs this array-specific operation. Extend the
existing read-only native workflow with a final reference-only annotation stage
after all unchanged accepted stages. Verify the exact 408966-probe denominator
and native annotation serialized hashes already received; obtain the old
checksum-pinned HM450 ordering and hg38 coordinate file as companion assets,
align within that release then compare by exact CpG ID only. The [native
builder](https://github.com/bioc/sesame/blob/RELEASE_3_22/R/sesameAnno.R)
constructs inclusive GRanges using CpG_beg+1 and CpG_end;
[sesameData](https://github.com/bioc/sesameData/blob/RELEASE_3_22/R/sesameData_getManifestGRanges.R)
selects the hg38 member of HM450.address. The chosen start anchor is the
leftmost CpG interval start independent of strand. Export all eligible
coordinates, fixed bins, widths and duplicate-anchor flags, and a comparison
disposition for each historical counterpart. Unexpected range widths fail
closed; retain the width audit. Report duplicates and differences, not a
replacement release or a new denominator. The >=3 reference-probe bin census is
**not** cohort region eligibility. Actual cohort complete-probe membership and
common-probe replication remain separate. A local independent Python boundary
preflight used 1-based inclusive ranges (1,2), (1000,1001), (1001,1002),
(2000,2000), (2001,2002); corresponding zero-based starts 0,999,1000,1999,2000
and bins 0,0,1000,1000,2000. Verified the archived 408966 IDs and SHA256
`1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366`; no native
coordinates were exported in #27. Local R and full Git checkout unavailable, so
no native execution or local red/green/hook claim for this new candidate.

For the full reference universe use exact CpG-ID join to pinned minfi 1.56.0 and
IlluminaHumanMethylation450kanno.ilmn12.hg19 0.6.1 (hg19 gene annotation, not
hg38 coordinates). Reuse missMethyl 1.44.0 native .getFlatAnnotation in disjoint
20000-CpG chunks to bound memory; verify every pair belongs to the assigned
input IDs, no duplicate pair, exact full coverage partition including absent and
unmapped IDs, and identical all-column results for monolithic versus chunked
mapping on the prior 4000 synthetic probe set intersected with eligible IDs.
Preserve native source symbol, group and selected alias/Entrez; first-match
native alias resolution is not HGNC adjudication or a unique transcript. No
enrichment or moderation is split into chunks. Record actual source hashes,
package notices, versions and resource state. The official [sesameData package
DESCRIPTION](https://github.com/bioc/sesameData/blob/RELEASE_3_22/DESCRIPTION),
[HM450 hg19 annotation
package](https://bioconductor.org/packages/3.22/data/annotation/html/IlluminaHumanMethylation450kanno.ilmn12.hg19.html)
and [org.Hs.eg.db
3.22](https://bioconductor.posit.co/packages/3.22/data/annotation/html/org.Hs.eg.db.html)
specify Artistic-2.0; derived technical reference evidence only, preserve
attribution and do not redistribute source archive or patient data. Historical C
asset remains exact existing input pin; no raw source copy into Git or HF. Full
mapping does not qualify cohort-scale probability computation or cross-build
coordinate equivalence. Ensembl/GENCODE transcript and regulatory joins are
deferred until a real transcript-level consumer needs them, not required for
fixed bins or native CpG-to-Entrez enrichment.

Current exact main at staging `b178fc753d5ff1f662662ba6541ff88fad88d2a7`, tree
`7aeb635598015026725665fe914edf059c888adb`, matches #41 tested merge
`d9261cd6f51527d74d9e802a39b5bebaf9c01a46`; actual strict/hook 45891388559
passed on that tree. Receiving-main 45896927445 was in_progress (no conclusion)
at staging. Keep candidate draft; require fresh current-base native execution,
independent complete artifact review, strict/hook/privacy/dependency/Codecov and
exact-head code review, and do not merge during active #42 V01 metadata
publication repair/receiving publication. No edits to its owned paths including
shared dependencies.json. After it completes, reconcile the minimal rare-disease
dependency scope and current base; no duplicate workflows or main push that
interrupts that receiving sequence. Scientific cohort processing, biological
independence, applicable institutional and actual-device evidence, actual
clinical QC, N1 and E2/E3 remain held.

## 27 November — actual full-reference qualification and independent receiving review

PR #43 head `77f136600e3287ca77acab9507ce485649fe8d04`, base
`b178fc753d5ff1f662662ba6541ff88fad88d2a7`, tested merge
`24cad1c342a5b0fda1b97dd8c0df7bc037d5fd6b`, tree
`5d3685350d069adbd92e591b570d6b5621b61450`. All five applicable checks green,
native [45898056691/job
140176757073](https://github.com/edithatogo/rare-venomics/actions/runs/45898056691/job/140176757073)
passed install, technical, limma, enrichment and annotation, container exit 0
and OOMKilled=false. Strict
[45898056606](https://github.com/edithatogo/rare-venomics/actions/runs/45898056606)
actual installed hook replay `defe89277cd7e63ee4f44758ccc9c3bfc582c0fd`, 34/34
passed. Downloaded strict artifact 15153929334 SHA256
`efbfec312f7a9830e03bc6457f29c74086daea03489e7391188bd247644ef964`, native
[15155841068](https://github.com/edithatogo/rare-venomics/actions/runs/45898056691/artifacts/15155841068)
33,097,544 bytes SHA256
`9bfd518d25cd5b9cdb9af0033a2a2cf63ba14a5abed933767f6e93209f2adc3f`; both ZIP
CRC/digests verified. Of the 48 prior #27 artifact files 45 byte-identical; only
source revision, resource limit and container state differ. All historical
technical/limma/GO/Reactome data unchanged.

Independent Python replay verified every named row against exact 408,966 unique
sorted denominator, start/end conversions, width, bins, duplicate anchors,
complete region partition, gene-pair identity/uniqueness, per-probe mapping
count, every summary and output SHA. Actual all 408,966 intervals width 2,
204,103 plus / 204,863 minus strand / zero unknown; 408,965 distinct anchors,
404 intervals cross a bin boundary (use leftmost start, not split intervals).
197,039 distinct bins, 46,274 with >=3 reference probes (233,315 probes),
150,765 undersized (175,651 probes). One duplicate anchor chr8:144277828
(zero-based): cg04746089 minus strand, cg26712673 plus strand, both native BOP1
Entrez 23246 Body. Its bin has only those two probes. Prospectively excluding
the pair from regional scores only, to avoid double weighting one locus, removes
one already undersized bin and leaves all 46,274 sufficient bins unchanged.
Retain both original probe IDs and mapping records and do not call them two
independent loci; no change to fixed sample-QC denominator or per-probe
inference/background. This is a draft regional rule, not disease-selected
exclusion, protocol freeze or actual cohort region membership.

All 408,966 IDs present in native hg19 annotation; 312,815 mapped (76.4892%),
96,151 unmapped, 286,637 exactly one native gene, 26,178 multiple genes. 344,498
distinct CpG–Entrez pairs / 18,962 distinct Entrez genes. Native whole vs
chunked parity 3,923 audit probes, 3,385 pairs (bounded native comparison, not
independent complete pathway qualification). 40,888 pairs have source symbol !=
native chosen alias; 303,610 equal. Do not equate alias differences with actual
ambiguity or authoritative HGNC identity. Exact coordinate TSV hash
`e467bbbcd75aed82a41a1de47a8e41f443f8d58ea7ff311b6244bc532faf556f`; mapping
pairs hash `53f7f2715bbb34b6dee461c704b51b6e6654454513d5fe6121c37a7383323ac0`;
coverage hash
`88d89e8003887d622fb5752d4f8aa316e01c15570cc4b38822b2422a3d06aabf`. Native
source notices Artistic-2.0 for all three pinned data packages. No transcript
mapping, cohort-scale enrichment, clinical QC or admission.

Historical comparison reported 408,966 same-anchor, zero missing, unavailable or
different. Native run logs verify actual historical order file 4,583,258 bytes
SHA256 `e659fe9983df66a20eacff97b98dd08e225963cead5d512d11d6c38a7e9136f6` and
coordinate file 3,064,215 bytes SHA256
`bedd968a41a2f287e18d94c86f34d46fd640086bd3c43639bd0a878ea64f3a40`. Independent
attempts to retrieve both original gzip files via web and local DNS were
unsuccessful; classification counts can be verified but source comparison cannot
be independently replayed from the original artifact because it omits compared
historical fields. A focused receipt-completeness regression failed on the
original artifact (both historical join and source receipt absent). The
successor adds those two outputs only, preserving old source literals, original
row index and old probe identity with exact source/input/output hashes; read
back emitted row identity and disposition. No change to anchor, bins, existing
mapping or method. Require fresh exact-head/base native and strict/hook/provider
checks, independent reconstruction of all historical dispositions from these
exported fields, and prior output preservation before acceptance. Original run
remains a bounded passing technical receipt, not the successor's acceptance.
Current local R/full trusted checkout unavailable.

Receive #44's separate source-only handoff without editing its paths: published
historical metadata bridge supports nine Brazilian pathogenic case source
matches, not individual admission; workbook age is diagnosis age; historical
GSE97362 units years but sampling semantics/source coding discrepancy still
unresolved. Prospective row and row+column sensitivity and common-member region
policy updated in N1; retain prior results and all holds. #42 stays separately
owned; current main strict 45896927445 passed, V01 publication 45898336751
success with actual publisher steps skipped, **not upload**. Do not merge #43
ahead of that lane's verified receiving sequence. No clinical results, new
dependencies, HF compute, N1 freeze, institutional or device acceptance.

## 29 November — native named-file and common-region receiving

The original unpublished candidate described in
[issue #15](https://github.com/edithatogo/rare-venomics/issues/15#issuecomment-7204427496)
was recovered: `rare-venomics-native-consumer-candidate.zip`, 19,287 bytes,
SHA-256 `0b67dcd954bf6f4a110b02cd50b71e6d54f420194e8c32fcce482a593f32a8e6`.
All 14 ZIP CRCs and 13 internal SHA-256 entries passed, with no unsafe paths or
symlinks. The original remains preserved. Its previous absence from a workspace
was an artifact-recovery limitation, now resolved, not a missing implementation.

An independent fresh download of #27 native artifact 14959726445 yielded
15,629,451 bytes, SHA-256
`c5e910f8053d41cc19a6c42d6abe86a6df840bf56796db70294b5ebf5da0c37d`,
with all 48 ZIP CRCs passing. All seven recovered synthetic TSVs match that
artifact byte-for-byte. The new consumer test numerically uses four of them:
design, probe audit, primary fit and sensitivity fit. The original regional
tables remain qualified by the existing reference generator; they are not
claimed as new consumer replays. Reuse that generator's outputs in the native
workflow instead of committing another copy of all seven tables.

The independent four-row [common-region OLS
table](../../scripts/tests/fixtures/native_named/expected-common-ols.tsv)
has SHA-256 `027c4c98e33f00c1aa190702cf9935486f3e210ddd9e1f920014b488c9b04abb`.
The original Python oracle actually reran with NumPy 2.3.5 and passed all four
effect/ordinary-SE/df rows. It reproduces common counts 3, 3, 2, 2, 2 across
five
frozen bins: two tested, two insufficient-common holds and one coordinate
conflict. This is independent ordinary least-squares evidence, not a native R
pass or an independent empirical-Bayes estimator.

Independent source review found the original output cleanup removed the proof
tables, and its existence check preceded a potentially overwriting write.
The received candidate preserves reviewable synthetic evidence and publishes
completed result files exclusively; it retains the original numerical method
and tolerances. Additional targeted checks cover stale file hashes, unchanged
existing output, and exact common member and score conservation. No new
runtime, numerical backend, package dependency or workflow is introduced.

The existing native workflow mounts the new source, test and independent table
read-only, invokes the test after the established reference stages, and records
resource use and synthetic evidence in its existing artifact. It also executes
on receiving-main changes to the native paths. This closes the previous manual
dispatch dependency for actual native changes; it does not activate a personal
runner or expand the authorised input scope.

The combined #43/#44 main initially failed strict checks. Existing
[#52](https://github.com/edithatogo/rare-venomics/pull/52) repaired that
baseline;
its first head fixed typing but failed formatting. Corrected head
`03c2cbc86aa7f9307a6c9f91174905a160263bf6` passed actual installed-hook replay,
all 34 strict checks, source replay, privacy, dependency and Codecov patch, then
merged as `30c89af204c06a2f0b4543fbb5854673eb4e3ddd`, with the exact tested tree
`c61a0c7f594e8f0a84974affdeff42ff57cea3c1`. Receiving-main
[46238666091](https://github.com/edithatogo/rare-venomics/actions/runs/46238666091)
passed all 34 strict checks with a clean working tree. Its actual artifact
15301231136 is 249,123 bytes, SHA-256
`a6f9bdab9ab549329a595d44a5157f4f7dc9a11d1aaedd432c1e7395ac8cd5b3`;
all 50 ZIP CRCs passed independent review. SBOM and coverage upload succeeded;
no separate project-regression result is inferred. Full receipts remain in #52.
Preserve all earlier failures and review-order limitations.

**Acceptance record:** the owning consumer PR records the exact source/base,
merge tree, actual native/strict/hook/privacy/dependency/provider results,
downloaded artifact hashes, independent output replay and receiving-main
outcome. Until those results are observed, this is a prepared receiving
candidate. No human cohort was processed; 257 held, 84 scope-excluded and zero
admitted declarations remain the scientific disposition. Production-size input,
governed preprocessing, participant/specimen independence, institution, official
device, scientific QC and N1/E2/E3 remain separately held.
