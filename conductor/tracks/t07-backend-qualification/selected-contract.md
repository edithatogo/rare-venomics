# Selected method contracts and receiving limits

Updated 10 December 2026 Australia/Brisbane. **The exact main `7007811e`
native first-CpG route is qualified and admitted under protocol `86911df6`.**
The [N1 status index](n1.md) identifies its preserved governing protocol.
Earlier candidate and synthetic contracts below retain their original scopes;
changed sources and broader scientific consumers require separate receiving.

**10 December current receiving:** the [qualified private selected40 QC
execution](../../../research/qualification/t01-selected40-qc-execution-2026-12-10.json),
independent assay adjudication and integrated post-QC design are received.
Merged PR #195 supplies the accepted receipt-bound no-fit cohort M consumer;
[actual primary receiving](../../../research/qualification/selected40-primary-m-independent-review-v2-2026-12-10.json)
has independently checked the complete fixed-family M/NA inputs and native
audits. The `b86587b0` / `0fa72b4d` lineage retains its interrupted primary
attempt, separate array-row exit 137 and never-started row-plus-column run.
The [canonical history][canonical-history] separately receives all three
`2c115de6` / `b58b8eda` candidates, actual selected40 admission and the
three-model protocol freeze at 07:25:28 UTC. Primary discovery under the
qualified old source completed and was independently received. Two array-row
discovery attempts failed with unknown partial-fit state; the global discovery
gate and replication remain incomplete at the receipt cutoff. The original
no-fit receipts keep their false admission/effect flags. Later PR202 guards
require their own exact-source qualification and execution binding.
The original 126-configuration design diagnostic rebuilt factor levels after
each omission. Production keeps full-design columns fixed; the [separate
fixed-column review](../../../research/qualification/selected40-fixed-column-loo-independent-addendum-2026-12-10.json)
receives discovery readiness 21/22, 20/22, 20/22 and replication readiness
18/18, 17/18, 17/18 for primary, row and row-plus-column. Discovery case
estimability remains 22/22 in each model; preserve rank fragility without
rewriting the original diagnostic or assay decisions.

## Native reference candidate

The executable authorities are
[qualify_reference.R](../../../scripts/tests/qualify_reference.R) and the
separate [named-consumer
test](../../../scripts/tests/test_native_named_consumer.R), run by the existing
[native-reference workflow](../../../.github/workflows/native-reference.yml).
The [historical receiving
receipt](../../../research/qualification/t07-native-reference-candidate.md)
preserves earlier revisions and failures; the [PR #55 receiving
receipt](../../../research/qualification/t07-native-named-receiving-2026-11-29.json)
records the accepted full-reference and synthetic named/common-region boundary.
Acceptance never transfers automatically to changed code or assets.

1. Component: Runtime

   Existing selected qualification: Bioconductor 3.22 Linux AMD64 image
   `bioconductor/bioconductor_docker@sha256:67ab741591c5cd068f8993ca5f0371794c300da9cc5e0b3b2c1c90c9058e4c6f`;
   observed R 4.5.2, script permits R 4.5.x. Release repositories resolve
   dependencies; installed versions and resource hashes are recorded, not a
   complete transitive lock.

2. Component: Core packages

   Existing selected qualification: SeSAMe 1.28.1, sesameData 1.28.0, limma
   3.66.0, missMethyl 1.44.0. Enrichment additionally checks BiasedUrn 2.0.12,
   GO.db/org.Hs.eg.db 3.22.0, minfi 1.56.0 and HM450 hg19 annotation 0.6.1.

3. Component: Input identity

   Existing selected qualification: Unrelated author HM450 pair
   `3999492009_R01C01` and previous `HM450.ordering.tsv.gz`; exact original
   URLs, byte counts and SHA-256 in the [existing input
   contract](../../../research/contracts/sesame-hm450-raw-q-v1.json). Its
   historical minimum-beads-zero raw/Q contract is unchanged. Native release
   probe inventory is checked separately; the observed 850 IDs unique to each
   release prohibit an assumed identical universe.

4. Component: Preprocessing

   Existing selected qualification: Historical legacy route: native
   `readIDATpair`, `prepSesame(...,"QCDPB")`, `pOOBAH`, `getBetas` and signal
   extraction; its legacy exports do not qualify the intended negative-control
   backgrounds. PR #24 receives the corrected canonical control route for the
   unrelated technical fixture. That successor QC exercise uses `min_beads=3`,
   native recommended masks and native hg38 probe ranges for a fixed autosomal
   CpG denominator, independently of each sample's detection, beads or beta.
   Detection must be finite and within [0,0.05]; only finite interior beta
   yields `M=log2(beta/(1-beta))`. No clipping or denominator shrinkage after
   sample failure.

5. Component: QC receiving limit

   Existing selected qualification: Retain eligible IDs,
   coordinate/source-object identities and hashes, disaggregated rejection
   reasons and correctly labelled control measurements. [PR #23's historical
   run](../../../research/qualification/ontology-context-2026-11-24.md) records
   legacy-route execution and a fixed-denominator audit: 366,308/408,966
   observations labelled valid (89.5693%), with the exclusion partition
   retained. All 848 exported control `Type` values are malformed and numeric;
   they do not validate control identities or intended pOOBAH/noob
   negative-control backgrounds. The artifacts do not separately export the
   `negControls(raw3)` row count. The exact-source corrected-route replay in
   [PR #24](https://github.com/edithatogo/rare-omics-atlas/pull/24)
   is received for the unrelated technical fixture, not clinical use. The
   prospective >=0.95 criterion was not met; that clinical threshold and control
   ranges remain unvalidated. The predecessor minfi-lookup failure remains
   historical.

6. Component: Inference

   Existing selected qualification: Synthetic named 128-feature/12-sample M
   matrix, rank-four design and one missing observation. Native `lmFit` and
   `eBayes(trend=FALSE,robust=FALSE)` are checked against OLS, scaled moderated
   SE, two-sided p-values, 95% intervals and complete-family BH. This does not
   qualify arbitrary missingness, rank deficiency, weights, blocks or
   inferential cohort use.

7. Component: Reference annotation

   Existing selected qualification: PR #55 receives all 408,966 eligible native
   HM450 hg38 coordinate rows and their original historical-source field joins,
   plus the separate native hg19 CpG-to-Entrez mapping by CpG ID. The
   full-reference boundary does not qualify another platform, a cross-build
   region join or post-QC cohort eligibility. Exact source/export identities are
   in the PR #55 receiving receipt.

8. Component: Named files and common regions

   Existing selected qualification: PR #27 receives the bounded synthetic
   missingness and fixed-region extension; PR #55 receives manifest-pinned
   `synthetic_only` processed-M files and frozen discovery/common-region
   membership, with identical complete probes and at least three distinct
   anchors in both studies. The existing native test and independent output
   replay pass at that bounded scope. That historical synthetic receipt does
   not qualify actual cohort regions, wider workloads or cross-platform
   consumers. The separately received primary no-fit input boundary is noted
   above.

9. Component: Enrichment

   Existing selected qualification: Native `gometh(collection="GO")` and
   `gsameth` with the pinned [Reactome v98
   collection](../../../research/contracts/reactome-v98.json), using
   `array.type="450K"`, `prior.prob=TRUE`, `equiv.cpg=TRUE`, `fract.counts=TRUE`
   and the same 4,000 tested/200 selected synthetic CpGs. Actual accepted
   families contain 13,817 GO terms and 2,178 eligible Reactome pathways.
   [Independent receiving
   checks](../../../research/qualification/ontology-context-2026-11-24.md)
   retain raw/received values, native integer versus fractional counts, coverage
   and full-family BH. Both raw native probability-domain results remain false;
   only the bounded corrected receivers pass. These are technical consumer
   qualifications, not a selected clinical pathway family or pathway activity.
   The installed annotation is restricted to intended tested rows before native
   flattening to bound memory; original `all.cpg` and selected inputs remain
   unchanged. Annotation presence and native gene mapping are reported
   separately. The hg19 gene annotation is used by CpG ID, separately from
   native hg38 QC coordinates; no cross-build region join is qualified.

The workflow invokes `Rscript --vanilla /qualification.R /input /output STAGE
/tmp/atlas-reference` for `install`, `technical`, `limma`, `enrichment`, then
`annotation`, each in a fresh R process in the same container. It then
separately runs the accepted named-consumer test:

```sh
Rscript --vanilla /test_native_named_consumer.R \
  /native_named_consumer.R /output /expected-common-ols.tsv /output/native-named
```

Those paths are the workflow's real mounts. The reference stages use the
authorised unrelated technical fixture, synthetic inputs and public reference
metadata; the named-consumer test uses synthetic processed-M files. This
historical recipe implements bounded reference qualification; the later merged
PR #195 no-fit cohort consumer is linked above. Preserve source revision,
input hashes, installed-package/session records, selected
resource identities, numerical tables, resource measurements and container
outcome. HF supplies eligible storage only.

[PR #17](https://github.com/edithatogo/rare-omics-atlas/pull/17) received the
bounded installed native operation. Its raw missMethyl probability-domain
failure remains recorded: receive exactly one only for the proven integer-zero
count boundary after native membership/fractional-count/odds checks; preserve
raw and corrected tables, every GO ID/count, unchanged positive-count values and
full-family BH. Invalid positive-count, missing/nonfinite or materially wrong
zero-tail values still reject. This is not a general genome-wide enrichment
acceptance or a replacement statistical method.

PR #23 records the historical legacy-route execution and fixed-denominator
audit. Its later control-label defect is preserved; PR #24's corrected route
passed its own exact-source native replay, independent review and receiving-main
strict checks for the bounded technical fixture. The independently accepted
ontology and unchanged synthetic limma/enrichment operations retain their
bounded scope. Additional cohort uses must retain outcome-independent
sample/probe/control policies and exact qualified ingestion/output commands.
The selected40 run already has its current-use institutional basis and actual
qualified private-route evidence; official-device acceptance applies only when
the selected workload requires that route. T01 separately assesses scientific
admission from source eligibility, received cohort QC and post-QC design. Freeze
N1 before disease-conditioned qualification or
inference, with real production design/output commands and supported cases. A
generic local strict run does not by itself exercise this installed native
route. The fixed 1 kb hg38 score implementation is received for PR #27's
synthetic inputs; PR #55 additionally receives full HM450 reference/historical
fields and synthetic named/common-member execution. Actual cohort region
eligibility, wider workload qualification, scientific acceptance and EPIC
consumers remain outstanding; the bounded selected40 private QC and primary
no-fit M ingestion are received as described above. Add no dependency
without the chosen consumer and reference. The following synthetic contract
stays independently available.

## Existing synthetic Rust inference contract

The selected contract is `limma-named-contrasts-v1` from the existing
MassDynamics-derived owner fork. Its authoritative specification is
`docs/named-consumer-v1.md` at the exact commit recorded in [the atlas
pin](../../../research/contracts/limma-named-v1.json). [Repository
integration](../../../research/repository-integration.md) defines ownership,
update order, actual commands and receiving evidence.

### Selected operation and reference

Select the existing unweighted least-squares, contrast and default
nonrobust/nontrend eBayes operations through the new named boundary. Preserve
the whole feature universe for moderation and each complete contrast family for
BH. The producer supplies ordinary and moderated uncertainty, total/residual df,
raw/adjusted p-values, 95% intervals and explicit non-estimability.

The committed public synthetic `complete` and `missing` references come from the
previously independently reproduced R 4.5.0 / limma 3.68.5 / statmod 1.5.2
recipe. Receiving qualification reads those unchanged outputs. This increment
does not regenerate them or count agreement between Rust implementations as
independent reference evidence.

The producer's canonical document freezes axes, column-major float64 inputs,
supported missingness, rejection of unsupported rank/df/shape domains, output
ordering and unchanged field-specific tolerances. The atlas receiver validates
actual CSV/JSON bytes. A second scale declaration exercises transport only.

### Executable receiver

Run from the atlas root with the pinned development tools:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/qualify_limma.py \
  --output artifacts/verification/limma-receiving
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/verify.py --deep
```

The first command obtains the exact pinned producer and runs `cargo +1.95.0 run
--locked --example export_named -- FIXTURE NEW_OUTPUT SCALE` for each declared
synthetic case. Its receipt records actual paths, file hashes, commands and
outcomes. The second makes that receiving operation a mandatory gate alongside
the rest of the local/hosted checks. Nonzero commands, unavailable source or
malformed/incorrect output fail.

### Historical selection work — 29 November cutoff

The [HM450 raw/Q contract](../../../research/preprocessing-qualification.md)
now specifies one bounded SeSAMe2 technical fixture, exact array assets,
independent reference and actual export checks. T07.02 still needs the complete
selected preprocessing/QC route, scientific precision budget and any additional
platform/annotation consumers. The numerical core does not supply preprocessing.
Production matrix ingestion is outside the synthetic example's contract.

T01's exact 11-case discovery source-molecular joins are received; participant
independence, control provenance, post-QC estimability and applicable
institutional determination remain unresolved. No disease-conditioned comparison
has run. T07.02b [N1](n1.md) must freeze the scientific estimand, features,
covariates, missingness, discovery/replication roles and acceptance bounds
before such work. The official actual-device receipt remains external.

The bounded synthetic path can complete without those independent prerequisites;
it must not be renamed scientific backend acceptance. Parent T07.02–.06 retain
their unmet criteria.

### 25 November — prior-base correction evidence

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
prospective 95% rule. The technical exercise is not clinical cohort QC. The
selected min-beads-three candidate uses the existing native manifest controls
branch, not a relabelled legacy export. Keep the earlier no-bead synthetic
benchmarks unchanged. N1 v0.2 remains unfrozen; production QC ingestion,
scientific precision and source/governance/device acceptance still require
separate receipts.

### 25 November — current-base receiving and synthetic candidate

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

### 27 November — bounded regional acceptance and full-reference candidate

T07.03g is received in #27 with native, independent and merged-main checks
passed; see the [receiving
record](../../../research/qualification/t07-native-reference-candidate.md#27-november--pr-27-receiving-reconciliation-and-full-eligible-reference-candidate).
The current reference-only candidate appends `annotation` to the existing four
installed stages, after enrichment. It preserves all previous numeric inputs and
tests, adds the already pinned historical hg38 coordinate asset and verifies the
full 408,966-probe native hg38 coordinate/region mapping and the separate native
hg19 CpG-to-Entrez background by ID. No current execution/acceptance claimed for
the new stage. Regional scores on actual cohort features and replication
common-membership, production ingestion, larger enrichment testing,
institutional/device and N1 remain held.

Actual bounded T07.03h reference results and independent receiving evidence are
recorded in [the native
receipt](../../../research/qualification/t07-native-reference-candidate.md#27-november--actual-full-reference-qualification-and-independent-receiving-review).
Native all-eligible coordinate and mapping stages passed; historical-source
export successor enables independent replay of the compared fields without a
second network transfer. Production matrix exchange, cohort-scale pathway
inference and exact cross-platform common membership remain separate. No change
to previous selected native preprocessing, sample threshold or scientific
admission.

## Native named-file and common-region boundary — 29 November

The [native consumer](../../../scripts/native_named_consumer.R) is restricted to
synthetic processed-M inputs. Its [native
test](../../../scripts/tests/test_native_named_consumer.R)
runs in the same pinned container after the existing reference stages. The
[historical receiving
record](../../../research/qualification/t07-native-reference-candidate.md#29-november--native-named-file-and-common-region-receiving)
preserves the original candidate; the [durable PR #55
receipt](../../../research/qualification/t07-native-named-receiving-2026-11-29.json)
records the actual bounded acceptance described below.

Each study supplies `features.tsv`, `samples.tsv`, `design.tsv` and `M.tsv`
through
a SHA-256-pinned manifest. The scope is exactly `synthetic_only`, the declared
scale is `M_log2_ratio`, and IDs must use the synthetic prefix. The receiver
checks
file hashes before and after parsing, rejects malformed numeric/NA fields and
duplicate or missing identities, and aligns matrix/design axes by exact IDs.
Coordinates are hg38 autosomal/sex-chromosome CpG intervals; primary and
sensitivity inference use the existing autosomal, rank and residual-df rules.
The full family is passed once to native unweighted limma and nonrobust,
nontrend eBayes, followed by complete-family BH. No chunk changes the family.

Regional replication consumes a separately pinned frozen discovery membership.
Each frozen bin retains its full eligible discovery membership. Both study
scores use the identical common complete probes, with at least three distinct
anchors. Duplicate anchors cannot supply extra support; absent/incomplete probes
cannot be replaced by replication-only probes. A same-ID coordinate conflict
holds the region, and fewer than three common probes produces an explicit
coverage hold. Each study is fitted separately. These rules qualify a synthetic
exchange, not biological independence or an inferential replication claim.

Results use 17-digit numeric serialization and explicit identity columns.
Publication is exclusive and atomic on filesystems supporting same-filesystem
hard links; failure
cleans only its temporary staging content. No fallback may overwrite an
existing output. The native test retains synthetic source bundles, complete
fits, region audits/members/scores, input/output hashes and a success receipt
only after all assertions pass. Numerical comparisons retain the existing
`1e-10` fit and `1e-12` identity/arithmetic tolerances. The four independent
ordinary regional effect/SE/df rows are pinned separately; they do not
independently estimate the empirical-Bayes prior.

This boundary does not implement governed IDAT ingestion, admit real records,
establish production-scale memory or cross-platform support, freeze N1 or close
scientific, institutional or official-device gates. The actual accepted PR #55
native and hosted execution is recorded below; changed code or assets require
their own applicable qualification and receiving evidence.

### 29 November 2026 — observed bounded acceptance

The [durable PR #55 receiving
receipt](../../../research/qualification/t07-native-named-receiving-2026-11-29.json)
and [bounded
archive](../../archive/t07_native_reference_consumer_20261129/index.md)
record the actual native, independent, strict/hook/provider and receiving-main
evidence at `1a91b6568cdc63edfc27141c61b5e72d21571413`. The
named-file/common-region contract
above and T07.03h's full HM450 reference/historical-field boundary are received
at that exact scope. Source and output identities are retained separately from
package-inventory or dependency-metadata differences; this is not a fully
locked transitive runtime or arbitrary-input qualification.

The consumer still requires `synthetic_only` inputs. Governed IDAT/cohort
processing, production-scale memory/time, cross-platform operation, broader
scientific method acceptance, institutional/device evidence and N1/E2/E3 remain
outside this bounded acceptance. Earlier dated pending and failed records are
preserved; the linked receiving receipt is the current execution authority.

### 30 November — synthetic feature-family boundary guard (candidate)

The existing `atlas_feature_families` consumer now rechecks exact feature and
sample axes, case roles against design, the intercept and finite/NA domains
before calculating per-arm coverage and rank. The original reader's output is a
mutable R list, so agreement between only the matrix and design was insufficient
if the sample table changed after parsing. The existing native harness adds ten
mutated-study rejection cases and an explicit valid-NA recheck. No accepted
statistical rule, fit tolerance, moderation/FDR family, membership contract or
synthetic-only scope changed. This is a staged implementation, not a passing
native qualification. Local Rscript is unavailable; the existing pinned hosted
native test, strict/hook/provider checks, independent review and receiving-main
artifacts must actually pass. Do not claim local red/green execution. All
governed human-data, production-scale, institution, device and N1 gates remain
open.

### 5 December — independent technical export receiver candidate

The [bounded receiver](../../../scripts/native_qc_receive.py) and
[actual replay
receipt](../../../research/qualification/t07-native-qc-receiving-2026-12-05.md)
check the existing named full-size native correction export, fixed
denominator, stable file pins, numeric and mask syntax and exact
independent aggregate counts. They do not implement a new raw
normalization algorithm. Actual local counts equal the original
native export; the original candidate 95% threshold still fails.
No separate sample-level source or cohort output is published.
The [free hosted replay](../../../.github/workflows/native-qc-export-replay.yml)
is scoped to the temporary retained artifact, pending actual
candidate and receiving verification. Production raw/QC, named
multi-sample exchange, justified sample/feature policies and
scientific acceptance stay open.

[canonical-history]: ../../../research/qualification/canonical-kabuki-admission-discovery-history-receiving-2026-12-10.json
