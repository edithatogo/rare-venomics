# Manifest-bound native cohort QC invocation — 9 December 2026

## Scope

This bounded T07.02/.03 A–B increment connects the existing private
selected-manifest preflight to the already chosen native MethylAid and corrected
SeSAMe assay-QC calls. It prepares an executable production input/output
boundary. It contains no selected human manifest, raw cohort data, covariate
design or disease-effect fit. Actual selected-cohort execution, assay
adjudication, production M-consumer qualification and final N1 remain separate.

The [selected
contract](../../conductor/tracks/t07-backend-qualification/selected-contract.md)
permits this native R fallback while the optional Rust producer remains
unaccepted. The [prospective screening decision](t02-age-qc-panel-2026-12-08.md)
is retained. A–B technical qualification precedes T01.05b; disease-conditioned
D/E and the final N1 boundary follow actual QC/admission. No new scientific gate
or threshold is introduced.

## Existing capabilities and unchanged methods

The [Python entrypoint](../../scripts/cohort_native_qc.py) calls the existing
[archive preflight](../../scripts/cohort_archive_preflight.py). Its authority
remains the received private manifest SHA-256
`c620c6da1ababa074154a38e7a7bef02400aab2e82a9155830d44624f4aca826`, exactly
22+18 selected assays, 80 channels, original TAR pins, complete gzip/CRC and
IDAT-v3 checks, and duplicate review. It materializes only those verified
channels under deterministic opaque QC keys, retaining the source mapping
privately.

The [native per-pair entrypoint](../../scripts/native_cohort_qc.R) receives only
an opaque IDAT prefix and private output directory. It does not receive
case/control, sex, age, chip or study covariates. It reuses the calls in the
[accepted MethylAid comparator](../../scripts/tests/test_native_methylaid_qc.R)
and [corrected native reference](../../scripts/tests/qualify_reference.R).

1. Boundary: MethylAid

   Preserved rule: Native MU/OP/BS/HC/DP metrics and thresholds
   10.50/11.75/12.75/13.25/0.95; equality flags. Detection estimator and
   denominator remain separate from SeSAMe. Any flag requires independent
   assay-only adjudication.

2. Boundary: SeSAMe controls

   Preserved rule: Remove only the deprecated controls attribute while
   preserving signals, masks, platform and order; verify canonical control
   addresses/types and raw joins, with finite negative controls before and after
   QCD.

3. Boundary: Native stages

   Preserved rule: Minimum beads 3, native recommended masks, QCD, pOOBAH with
   combined negative controls, then native noob with combined negative controls.

4. Boundary: Denominator

   Preserved rule: Exact sorted 408,966 eligible IDs, fixed before measurement
   validity; SHA-256
   `1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366`. No
   intersection-based shrinkage.

5. Boundary: Valid M

   Preserved rule: Finite interior beta, finite pOOBAH in [0, 0.05], and false
   nonmissing bead/processing masks. Invalid measurements retain NA M-values.

6. Boundary: Reasons

   Preserved rule: Preserve overlapping marginal reasons and the existing
   ordered exclusive attribution, using unmasked beta; exclusive counts plus
   valid measurements reconcile to the fixed denominator.

7. Boundary: Acceptance

   Preserved rule: Successful execution remains pending adjudication. Sample
   admission, scientific admission, disease effects and N1 remain false. The
   failed 95% combined usable-M rule is not reinstated as an admission rule.

The address and recommended-mask serialized-RDS SHA-256 values remain
`0c8ee2cb6305d5f4c9be1f3e31aeba432153d579cbf2349fba6e13dbe5c2fc71` and
`89e7956fdeaf251bddfd6b6b0d771e5546af0f0173b9d166ef345ca3daf9c8c5`. Native
package versions, reference hashes and R session details are checked or retained
at execution.

## Private execution and evidence

The wrapper requires a new output directory below the repository's ignored
`data/silver`, creates private paths without following symlinks and never
extracts archive-member paths directly. It rejects public hosted and PR
execution. This guard does not itself approve any local or self-hosted route.

Each assay has a command, exit/error status, elapsed time, private log digest,
ordinary output/partial-file hashes and an explicit failed or completed status.
Ordinary failures and timeouts retain later attempt outcomes. Unexpected
exceptions and interrupts retain the current attempt and propagate; the overall
receipt remains failed. Existing output directories are not overwritten. The
wrapper rechecks original TARs, all materialized channels and bound
manifest/source/runtime files after execution.

Only after technical qualification and an applicable qualified private execution
route are observed, replace the example locations below with the actual approved
paths and use a fresh run directory:

```bash
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/cohort_native_qc.py \
  --manifest /approved/private/selected-hm450-manifest.json \
  --archive-dir /approved/private/geo-originals \
  --out "$PWD/data/silver/hm450-qc-new-run" \
  --rscript /qualified/runtime/bin/Rscript
```

Exit zero means `qc_execution_completed_pending_adjudication`. It does not
select samples, fit effects or freeze N1. The private output retains the exact
source mapping, channel hashes, five screening metrics, every eligible probe's
beta/p/M and masks, exclusions, environment/reference identities and all failed
attempts. No selected-40 invocation was executed during this preparation.

## Observed preparation and review

The [preparation receipt](t07-cohort-qc-preparation-2026-12-09.json) records the
five exact implementation/test/workflow file identities. Eleven existing source
blobs were checked at the original source snapshot and remained unchanged
through receiving main `87b91911958a786c49e220156046eacd79121b6b`.

Actual Python 3.15.2 verification passed 20 targeted preflight/binding tests in
6.694 seconds; the new wrapper has 95% branch-enabled coverage in that targeted
run. Ruff and formatting passed, and strict Pyright reported no errors or
warnings. The tests use invented tiny archive inputs and an explicitly declared
native-process double; they test private binding and failure handling, not
numerical QC. They cover all 40 dispatches, duplicate holds, malformed/false
acceptance output, source/input/archive changes, nonzero exits, timeouts and
interruption retention.

An independently scoped reviewer ran five focused boundary tests under Python
3.12.16, verified the five stable candidate hashes and eleven baseline blobs,
checked the outer/embedded shell syntax and inspected method/identity/NA/reason
semantics. Two initial failure-retention gaps were repaired: partial files were
originally left unbound after nonzero/timeout exits, and interrupted attempts
originally skipped per-attempt finalization. The final tests exercise both
repairs; no unresolved implementation findings remained.

The full verifier attempt on the partial local source snapshot could not start
because `bootstrap.py` was absent. It is recorded as a failed attempt, not a
full repository pass. No R, Rscript, Docker or Podman was available locally, so
R execution was not claimed. Current-base full Strict/native-hook, independent
exact-head review and actual native hosted qualification remain required.

## Native hosted qualification and receiving criteria

The existing [native reference
workflow](../../.github/workflows/native-reference.yml) retains its pinned
unrelated technical pair, Bioconductor 3.22 image digest, original stages and
evidence route. Its new stage calls the [native
regression](../../scripts/tests/test_native_cohort_qc.R); it does not run the
private selected-40 wrapper or obtain the private manifest.

The regression requires byte-identical fixture channels under the opaque
production basename, all 408,966 ordered IDs, corrected p/beta/M values and NA
states, processing/bead masks, unmasked beta and reason accounting. It compares
the corrected 17-digit native reference under the inherited `1e-12` comparison
bound, checks masks and denominator identity exactly, and requires the existing
366,397-valid technical result. Counts alone cannot pass the test. All five
MethylAid values are compared through the original comparator serializer, with
exact threshold/flag agreement. Native modules, reference identities, R
sessions, resources and exits are retained.

Observe the actual run and artifact on the exact candidate, then the protected
receiving tree and applicable main Strict/native runs before closing this
bounded implementation. A successful unrelated-fixture run qualifies this
technical entrypoint; actual selected-cohort QC, independent flag adjudication,
complete exclusions/post-QC design, production M exchange and final N1 remain
open.

The current-use institutional determination and source joins remain received.
The connector's inability to inspect current Actions runner inventory is an
observation limit, not evidence of runner absence or a new generic owner-device
prerequisite.

## First native attempt and evidence-preservation correction

Actual [native run
48292724059](https://github.com/edithatogo/rare-venomics/actions/runs/48292724059),
job 148264102648, used candidate `2c3249be457571817d8eab9c67678567909ace5f` on
tree `78351658672dcb538fc45282da5d07311ed32481`. The run log and job metadata
show successful fixture verification and native execution. All seven phases
reported completion: installation, technical processing, limma, enrichment,
annotation, named consumer and the new cohort-QC adapter regression. The new
phase completed at 21:57:20 AEST (11:57:20 UTC) on 9 December 2026.

The overall job **failed** during artifact upload: the host uploader could not
traverse `cohort-native/native`, which the container created with private
permissions under its root ownership. The actual artifact list is empty. The
retained log is 543624 bytes, SHA-256
`493ad38c884d9cc5dd6289feb26e7da433b8bea4228a1812b6723db50b9d9a45`. Successful
computation messages do not replace independent output inspection or a retained
native qualification artifact.

The workflow correction transfers ownership of the existing technical output
tree to the host runner before the always-run evidence upload. It retains
private directory/file modes and does not follow symlinks outside that tree.
Native R, Python binding, numerical tests, reference hashes, thresholds and
tolerance are unchanged. The correction applies only to this unrelated-fixture
evidence route; selected-cohort outputs remain private. Fresh current-base
Strict/native-hook, required provider checks, independent exact-head review and
a successfully retained native artifact remain required before protected
integration, followed by actual main Strict/native receiving.

## Serialized-output receiving correction

The [independent receiving
finding](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7550018339)
identified that the initial Python receiver checked file hashes, receipt fields
and sample-screen rows but did not validate the other serialized file contents.
Its declared process double used placeholder payloads. Root [accepted the
finding](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7550513654)
as a blocking receiving-correctness issue; the ownership-only successor did not
fix it. Earlier scoped reviews and passing code checks do not supersede this
finding.

The corrected receiver validates the actual canonical denominator digest, both
existing reference pins and eligible-ID identity; consumes the complete gzip
stream including its CRC/trailer; checks every ordered probe row, exact schema,
domains, mask/NA/validity relationships and finite-M-versus-NA state; and
reconciles marginal and ordered exclusive reasons with the actual rows and
native receipt. Session evidence must be nonempty, and all output hashes are
rechecked after parsing. Strict CSV, gzip, truncated-stream, text-decoding and
DEFLATE failures retain the failed assay and its partial hashes while later
attempts continue. No new scientific threshold or M-value comparison tolerance
is introduced.

The frozen correction contains three implementation/test/workflow files:

1. File: `scripts/cohort_native_qc.py`

   Bytes: 20274

   SHA-256: `7ef70bf2bba3c5bb367e2906a80c37fab080fb9843fd3d850d3cf55556920815`

2. File: `scripts/tests/test_cohort_native_qc.py`

   Bytes: 31338

   SHA-256: `b4fbe4dcc5eb6e03bc4a0eb6476d0a6249f57c5394757a340d3e5daeb33bef5a`

3. File: `.github/workflows/native-reference.yml`

   Bytes: 10677

   SHA-256: `3bfb53af758b73c39aa876eb16dddfeec297b5593ad4bb4961053d8f2f8d52f4`

The process double now emits a coherent, explicitly invented eight-probe
contract. Test-only count/digest substitutions remain isolated from production
pins. Against the original unchanged receiver function, one bounded regression
test has 12 failed rejection assertions; the corrected suite passes all 26
focused cohort tests under Python 3.15.2 in 7.848 seconds under coverage.
Receiver coverage is 274/282 statements and 120/128 branch outcomes, 96.10%
combined branch-enabled coverage. Ruff, formatting and strict Pyright pass;
workflow shell blocks and inline Python parse/compile. Independent
numerical/schema and failure/privacy reviews found no unresolved correction
issue. The original preparation JSON remains historical evidence.

The existing native workflow now applies this receiver to the already computed
unrelated-fixture output. It reuses the current CI setup-uv action/version and
locked Python 3.15.2 project. It calls only `native_outputs`, writes its
source/lock/runtime-bound receipt outside the seven-file native directory, and
retains false sample/scientific/production/N1/effect flags. Failed computation
or receiving still leaves evidence for the always-run upload. No private wrapper
invocation, selected manifest, new dependency or additional R computation is
introduced.

### Actual native output read-back before corrected-head staging

The ownership successor's [native run
48297771287](https://github.com/edithatogo/rare-venomics/actions/runs/48297771287)
succeeded on test merge `3593aeb8da05ad43daaca56cad5764c3c57130dd`, tree
`a8755ef94133c4b7c166a03d9cbc1639992e3256`, with head
`63a690124947f315649c9b0d015dd8fee96680f8` and base
`87b91911958a786c49e220156046eacd79121b6b`. Artifact 16284045151 was transferred
once: 53088845 bytes, SHA-256
`b9f89f3aec89ad23da2bd59a4f69bd35baf8ffaa1391ac68a13047b03efebb38`, 101 unique
CRC-valid members. No raw IDAT member is in this artifact.

The frozen corrected Python receiver above was then executed locally under
locked Python 3.15.2 against the actual seven native output files. It passed
with 366397 valid and 42569 invalid measurements and three flagged screening
metrics. This binds a local corrected receiver to the prior successor's real R
output; it is not a corrected-head hosted run. The native R source remains
unchanged at SHA-256
`5763599870037ef98146a552efc4132ae3e4fe2a961f4b4b9bbbc574aaeb07c4`.

The full 408966-row artifact comparison found zero observed p/beta/M numerical
differences, with exact ordered IDs, NA/mask/reason/count/reference agreement
under the unchanged qualification definitions and bound. All five MethylAid rows
agree through the original serializer. MU, BS and HC remain flagged on this
unrelated fixture; the comparison does not turn those flags into sample
admission. The initial upload failure remains failed. Fresh corrected-head full
Strict/native-hook/provider checks, exact-head independent review, native
receiving and protected main receiving remain mandatory before closure.
Selected-cohort execution and every scientific/N1 gate remain open.

## #181 protected receiving and private-execution handoff

**Receiving disposition: completed for the bounded technical implementation and
serialized-output receiving.** The protected merge, actual main receiving and
callback results are verified in this section.

The [exact-head qualification
receipt](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7551617878)
binds head `6098a9287e277362efd615889f86c067bbd10351`, base
`87b91911958a786c49e220156046eacd79121b6b`, tested merge
`404603541516179772dde9a00a9973e09f93f308` and tree
`e04f8149159099b403c6f785ecf8775b70b9add5`. Protected main
[`dbb85da7dc597812ff1b22da594122394c9297d5`](https://github.com/edithatogo/rare-venomics/commit/dbb85da7dc597812ff1b22da594122394c9297d5)
preserves that tree and ordered parents
`87b91911958a786c49e220156046eacd79121b6b` /
`6098a9287e277362efd615889f86c067bbd10351`. The merge was observed at 22:52:51
AEST (12:52:51 UTC) on 9 December 2026.

Premerge [Strict
48302494218](https://github.com/edithatogo/rare-venomics/actions/runs/48302494218)
passed 44 full checks, 357 harness tests and 90 publisher tests. Its actual
installed-hook replay is `1d08c56f0233099ece02a4e8f400b0cea64b44bf`;
source-content SHA-256 is
`4eff186c0062ecfeabc642c23f229d9ab036d88771ed05c776a5e89fa4c07e7d`. Artifact
16285371906 contains 291743 bytes and 64 unique CRC-valid members, SHA-256
`751b962e9f0322350f63cedbc4d01d2da26c3e35c03de02716df5634f707ccbc`. All four
unchanged required provider checks passed before protected integration.

The final [native/receiving run
48302494429](https://github.com/edithatogo/rare-venomics/actions/runs/48302494429)
passed all native phases, scoped ownership handoff, locked Python receiving and
artifact upload on the tested merge. Its artifact 16285502003 has 53089903
bytes, 102 unique safe CRC-valid members and SHA-256
`90e1e6aec5408a2884f02e1bb064a6519e04e1186d385d6bf73038b8f517ed6a`. The hosted
receiver receipt has 1642 bytes and SHA-256
`bbd20ade501b06259db731d268497620fdf7381005e8372ebd6f3c2a31edd5c4`. It binds the
exact receiver, unchanged native R, locked project, Python 3.15.2 and all seven
actual native file hashes. An independent reviewer verified that those seven
files and the full numerical comparator tables, original MethylAid diagnostic
and reserialized tables, and `qualification.txt` are byte-identical to the fully
compared prior artifact. The 408966-row numerical result and MU/BS/HC flags
therefore retain their observed meanings.

### Actual main receiving and callbacks

1. Scope: Main full Strict

   Actual run and disposition:
   [48306234809](https://github.com/edithatogo/rare-venomics/actions/runs/48306234809);
   passed on clean exact main

   Retained evidence: 16286302874; 289720 bytes;
   `f16e8e2546ee5d4a150626300f186aebe253c618e91387e4a589acac45c9118c`; 62 unique
   CRC-valid members

2. Scope: Main native and Python receiving

   Actual run and disposition:
   [48306234909](https://github.com/edithatogo/rare-venomics/actions/runs/48306234909);
   passed all native phases, ownership handoff, hosted Python receiving and
   upload

   Retained evidence: 16289190101; 53089906 bytes;
   `ab4869476267c102f278465d58c02759590edf5d89e6b43ea191f066c79e0936`; 102
   unique CRC-valid members

3. Scope: Existing publisher callback

   Actual run and disposition:
   [48307129016](https://github.com/edithatogo/rare-venomics/actions/runs/48307129016);
   passed; existing inputs/output reused

   Retained evidence: 16285498908; 33939 bytes;
   `97e189d4131fa75b854adafe5aedd25a408e69345aa79ef7d1853ba778340c59`; 6 unique
   CRC-valid members

4. Scope: Existing V01 callback

   Actual run and disposition:
   [48307128708](https://github.com/edithatogo/rare-venomics/actions/runs/48307128708);
   successful activation check; no publication

   Retained evidence: [job
   148314351560](https://github.com/edithatogo/rare-venomics/actions/runs/48307128708/job/148314351560):
   source-bound log records "No reviewed activation change; no publication."

Main Strict's observed check/test counts are 44 full checks, 357 harness tests
(19.478 seconds) and 90 publisher tests (2.848 seconds), with no failed or
not-applicable checks and source-content SHA-256
`4eff186c0062ecfeabc642c23f229d9ab036d88771ed05c776a5e89fa4c07e7d`. Root
inspected the single actual main Strict ZIP; the full run elapsed 255.828
seconds under Python 3.15.2 and uv 0.13.13. Its source-content digest matches
the qualified premerge receipt. The main native artifact's source revision is
`dbb85da7dc597812ff1b22da594122394c9297d5` and hosted receiver receipt SHA-256
is `5f251edb16af3c7dcce382678dd441ae657538af2762cc9d38b0178b46f258f1`.
Independent comparison confirms that the seven native outputs and full numerical
comparator tables are byte-identical to the independently reviewed PR artifact,
preserving all 408966 ordered-probe conclusions and MU/BS/HC flags; the separate
original-MethylAid execution receipt changes only elapsed time from 15.566 to
17.342 seconds, alongside the expected run-identity and resource records. Across
the complete archive, 97 of 102 members are byte-identical; the five changed
members contain execution metadata. These observations bind actual main
execution separately from the premerge run.

The [combined independent
review](t07-cohort-native-qc-independent-review-2026-12-09.json), SHA-256
`cb0f64bf174939f116fd39eabc11745c4ca03120de7b6a06b2f8698057a75aee`, retains
final-head and main artifact/member identities, complete numerical comparison or
exact identity reuse, explicit failed attempts and remaining admission limits.
Completion is recorded in [the final receiving
receipt](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7552349917).
The actual publisher inventory binds source
`dbb85da7dc597812ff1b22da594122394c9297d5` and unchanged plan SHA-256
`59479272fabbb521a71b5e76532392135d916e7de71f74e221bec3e735a49257`. All 22
registered inputs are `remote_verified`; publication dispositions are 18
`already_published_verified` and four `remote_verified`. Independent inspection
of the shared ZIP confirms every manifest/consumer identity, all four immutable
reuse pins and all 197 remote-object identities against the previously
verified #180 inventory. The skip receipt reuses existing analysis
`119ae10751427e1372105e9fec0fe2c92ccbc77c5efa84d1ab950f5d584e6048` at immutable
HF `7e2d3cd8cd7f6cf069b9709a49572b6bb64f6fe7`, originally produced from source
`87b91911958a786c49e220156046eacd79121b6b`. Its manifest SHA-256
`b7aca11c978fcac98042f3931c097867c2a664a897379c93b585ad7d17b9bf14` matches the
actual #180 output-manifest bytes. No new engineering computation or output
publication occurred; the existing output retains two passed, 164 held and zero
failed engineering results with scientific admission false.

The initial EACCES upload failure, accepted serialized-output finding, original
12 failing rejection subcases and earlier local limitations remain recorded
above. Actual independently scoped agent reviews supplied the correction review.
[Codex's failed review
state](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7549650087),
[usage-limit
response](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7549651007)
and [Qodo's subscription
pause](https://github.com/edithatogo/rare-venomics/pull/181#issuecomment-7549649551)
retain their observed provider outcomes.

### Next task: actual selected-40 private QC

Execute the existing private selection through the received adapter on its
applicable qualified private route. Bind manifest SHA-256
`c620c6da1ababa074154a38e7a7bef02400aab2e82a9155830d44624f4aca826`, the original
archive pins, all 40 assays (22 + 18 by source series) and 80 channels; use a
fresh ignored private output directory and the existing qualified native
runtime. Preserve every attempt, input/output identity, screening flag,
eligible-probe mask/NA state, marginal/exclusive reason and failure log.

A completed invocation remains `qc_execution_completed_pending_adjudication`.
Independent assay-only flag adjudication, complete exclusions and the post-QC
design receipt precede T01.05b and the existing production
M-consumer/selected-method boundary. Disease-conditioned D/E and final
analysis-specific N1 retain their later order. The current-use institutional
determination and source joins remain received. This technical receiving
increment does not execute the selected cohort, admit samples, fit disease
effects or close T01/T02/T07 scientific parents.
