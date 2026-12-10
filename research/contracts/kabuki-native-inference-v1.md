# Admitted Kabuki native CpG inference v1

This entry consumes the immutable private HM450 candidate bundles received by
`scripts/cohort_m_receive.py`. It does not change their
`private_hm450_candidate_no_inference` scope or their false admission flags.
Separate explicit admission and N1 records authorise the subsequent operation.
Their hashes identify review decisions; file presence is not independent proof
that a scientific or institutional judgment is correct.

The bounded implementation keeps the unchanged numerical body in a lexical
closure shared by the guarded synthetic and explicitly admitted wrappers.
There is no exported bare fitting or private common-region entry. The historical
synthetic wrapper
still rejects private sample axes before fitting. The production entry retains
the real `qc-####` and CpG identities and checks the admitted files directly.
It does not rename clinical inputs as synthetic or use an outcome-selected
feature universe. Existing common-region arithmetic remains synthetic-only and
qualified on invented inputs; this entry does not execute a regional or pathway
analysis.

## Exact machine records

All machine records below are UTF-8 TSV files with exactly the header
`key<TAB>value`. Duplicate keys, empty values, missing/extra keys, relative
evidence paths, symlinks, absent evidence and changed hashes reject. SHA-256
values are lowercase hexadecimal. Do not publish private paths or source-level
information from these records. The executable field inventories are in
`scripts/cohort_inference.py` and `scripts/native_cohort_inference.R`.

### Frozen N1

1. Field: `schema_version`

   Required value or meaning: `1`

2. Field: `contract_id`

   Required value or meaning: `kabuki-native-cpg-v1`

3. Field: `status`

   Required value or meaning: `frozen_before_effects`

4. Field: `analysis_id`

   Required value or meaning: A lower-case analysis identifier, 3–80 characters

5. Field: `frozen_at_utc`

   Required value or meaning: An actual prior timestamp, `YYYY-MM-DDTHH:MM:SSZ`

6. Field: `model`

   Required value or meaning: Exactly one existing `primary`, `array_row` or
   `array_row_column` model, matching its candidate receipt

7. Field: `R_version`, `limma_version`

   Required value or meaning: `4.5.2`, `3.66.0`

8. Field: `jsonlite_version`

   Required value or meaning: `2.0.0`, the already installed parser used for
   independent native candidate-receipt validation

9. Field: `scale`

   Required value or meaning: `M_log2_ratio`

10. Field: `families`

    Required value or meaning: `primary,sensitivity`

11. Field: `primary_rule`

    Required value or meaning: `complete_case_full_rank_df_ge_5`

12. Field: `sensitivity_rule`

    Required value or meaning: `per_arm_valid_ge_0.8_full_rank_df_ge_5`

13. Field: `fit`

    Required value or meaning: `unweighted_lmFit`

14. Field: `moderation`

    Required value or meaning: `eBayes_trend_false_robust_false`

15. Field: `multiplicity`

    Required value or meaning: `BH_complete_family_separately`

16. Field: `discovery_selection`

    Required value or meaning: `BH_le_0.05`

17. Field: `discovery_series`, `replication_series`

    Required value or meaning: `GSE97362`, `GSE116300`

18. Field: `discovery_manifest_sha256`, `replication_manifest_sha256`

    Required value or meaning: Exact respective named-bundle manifest hashes

19. Field: `native_consumer_sha256`

    Required value or meaning: Current qualified `native_named_consumer.R`

20. Field: `native_inference_sha256`

    Required value or meaning: Current qualified `native_cohort_inference.R`

21. Field: `orchestrator_sha256`

    Required value or meaning: Current qualified `cohort_inference.py`

22. Field: `candidate_receiver_sha256`, `qc_receiver_sha256`,
    `design_receiver_sha256`, `archive_preflight_sha256`

    Required value or meaning: Current loaded Python receiving helpers:
    `cohort_m_receive.py`, `cohort_native_qc.py`, `post_qc_design.py`,
    `cohort_archive_preflight.py`

23. Field: `region_inference`

    Required value or meaning: `held_pending_membership_and_discovery_freeze`

24. Field: `pathway_inference`

    Required value or meaning: `not_admitted`

25. Field: `rscript_sha256`

    Required value or meaning: SHA-256 of the resolved launcher executable
    used in the frozen method/environment qualification; checked before
    Python launches native R

Four evidence objects each require both `<name>_path` and `<name>_sha256`:

- `protocol`: the frozen scientific protocol, including all planned model cells,
  effect/interpretation outcomes, source roles and limitations.
- `review`: the actual independent N1 review and its resolution of mandatory
  gates.
- `qualification`: the actual source-bound method/environment qualification
  record. A process double or test configuration is not qualification.
- `candidate`: the complete successful private M receiving `receipt.local.json`
  for this model. It binds both study bundles, their no-fit native audits, and
  the upstream source/QC/adjudication/design evidence.

Each prespecified design model uses its own bound candidate and invocation.
All model cells and both missingness families remain visible in the scientific
protocol; within-family BH cannot be used to select the most favourable model.
The admission wrapper does not select or remove covariates.

### Cohort admission

1. Field: `schema_version`

   Required value or meaning: `1`

2. Field: `contract_id`

   Required value or meaning: `kabuki-native-cpg-v1`

3. Field: `scope`

   Required value or meaning: `selected_hm450_kabuki_research`

4. Field: `status`

   Required value or meaning: `admitted_for_research_inference`

5. Field: `required_gates`

   Required value or meaning: `none_unresolved`, only after the corresponding
   actual decision

6. Field: `candidate_sha256`

   Required value or meaning: Same full M receiving receipt as N1

7. Field: `manifest_sha256`, `source_sha256`, `integrity_sha256`, `qc_sha256`,
   `adjudication_sha256`, `design_receipt_sha256`, `coordinates_sha256`

   Required value or meaning: Exactly the seven `input_sha256` entries of that
   candidate receipt

Five evidence objects each require `<name>_path` and `<name>_sha256`:
`n1`, `review`, `independence`, `institution`, and `environment`.
These are the actual frozen N1, admission review, biological independence
assessment, applicable institutional determination, and qualified private
execution route. Hashes do not supply a missing judgment or extend its scope.

The original candidate receipt remains unchanged. Both receivers reject an
attempt to turn its no-inference flags into admission, to bind a different
study/model, or to substitute a different data manifest after N1.
Native R parses that complete JSON receipt, including both study entries, all
seven upstream pins and their exact bundle/native output inventories. It does
not infer validity merely from a hash of an otherwise unchecked object. The
production feature domain remains exactly 408,966 per study. Small unit
fixtures explicitly override a test-only in-memory constant and are reported
separately from the actual full-width production CLI qualification.

The candidate receipt binds the original qualified M producer, including the
historical `561225ad…` native producer when that was used. Current inference
source pins are separate. This boundary rehashes the sealed M bundles and native
audits and relies on their independently accepted receiving record for upstream
source/QC/adjudication/design provenance; it does not reopen unused upstream
paths or require M reassembly solely because the later consumer changed.

Every inference, transfer and independent export-receiving invocation requires
caller-supplied `admission_sha256` and `n1_sha256` values,
exposed by their Python
CLIs as `--admission-sha256` and `--n1-sha256`. They must come from the
independently
frozen invocation record, not be recomputed from whichever governing files are
present at invocation. Both Python and native R reject absent, malformed or
mismatched expected hashes. The resolved launcher must match the identity in
that expected N1 before native launch, and remains bound through the final
input recheck. Direct R invocation independently checks the expected records
and actual R/package versions; it does not attest its parent launcher.

## Discovery, numerical receiving, then replication

The private discovery command is:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/cohort_inference.py \
  --admission /absolute/private/admission.tsv \
  --admission-sha256 "$FROZEN_ADMISSION_SHA256" \
  --n1-sha256 "$FROZEN_N1_SHA256" \
  --out /absolute/repository/data/silver/first-science-discovery \
  --rscript /absolute/qualified/private/Rscript-launcher
```

The native R process rechecks admission, N1, source and runtime versions before
reading M. It verifies exact bundle axes and hashes, replays the complete
feature eligibility audit, and requires agreement with the original no-fit
audit. It fits each complete family once with the established unweighted limma
method. It exports all valid rows with 17-digit precision and ordinary/moderated
SE, residual/total df, confidence intervals, p-values and whole-family BH.

The wrapper independently checks the serialized result family, numeric domains
and complete-family BH. It then freezes both discovery-selected CpG lists and
their hashes, including explicitly empty selections. Its successful status is
`completed_pending_independent_export_receiving`. It stops before replication.
The actual discovery-export numerical receiving and scientific interpretation
remain distinct from these internal checks.

The independent numerical reviewer supplies a separate TSV with exactly these
keys after the actual discovery comparison has passed:

1. Field: `contract_id`

   Required value: `kabuki-native-cpg-v1`

2. Field: `status`

   Required value: `independent_discovery_export_accepted`

3. Field: `n1_sha256`, `admission_sha256`

   Required value: Exact frozen governing records

4. Field: `discovery_receipt_sha256`

   Required value: Exact native discovery `receipt.tsv`

5. Field: `selection_sha256`

   Required value: Exact `discovery-selection.tsv`

6. Field: `review_path`, `review_sha256`

   Required value: Actual independent exported numerical comparison and decision

The explicit replication invocation uses a new output directory:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/cohort_inference.py \
  --admission /absolute/private/admission.tsv \
  --admission-sha256 "$FROZEN_ADMISSION_SHA256" \
  --n1-sha256 "$FROZEN_N1_SHA256" \
  --out /absolute/repository/data/silver/first-science-replication \
  --rscript /absolute/qualified/private/Rscript-launcher \
  --role replication \
  --discovery-freeze \
    /absolute/repository/data/silver/first-science-discovery/\
discovery-selection.tsv \
  --independent-receiving /absolute/private/discovery-export-receiving.tsv
```

Both Python and R verify this additional receiving decision and the exact
discovery output/selection hashes. They also recheck the complete discovery
output inventory and every file referenced by its native receipt; a changed,
missing or added output holds replication. Python repeats its full serialized
family/domain/BH receiving, and both processes retain the file pins through
execution. Replication still estimates complete
predeclared families independently; no discovery result changes its covariates
or measurement filtering. This entry does not perform a subsequent selected-set
E3 multiplicity analysis or claim successful biological replication. Its
replication outputs also require their independent receiving and N2 review.

The separate `cohort_transfer.py` entry requires the same two expected governing
hashes and compares the two full `features.tsv` digests after both tables have
been rehashed against the accepted candidate receipt. Any difference holds
transfer before output creation. It does not drop conflicting rows, revise
nominal selected/testable sets or compute selected-family BH on a remainder.

## Execution and retained limits

All outputs are private, created exclusively, and never overwrite an earlier
attempt. Inputs and qualified sources are rehashed after execution. A failed
subprocess retains its log and failure receipt with an unknown partial-fit
state, rather than reporting that no fit occurred. Public hosted/PR execution
of the production CLI is rejected using the established private-route rule.
Public hosted qualification uses only invented inputs in the native test.

`resources.tsv` records the native R process's Linux `VmHWM` peak RSS in KiB and
elapsed time from native entry. An unavailable observation is `unknown`, not
zero. This is not whole-workload memory, launcher memory, wall-clock process
startup time or owner-device acceptance. Package versions and full session
information are retained independently.

Regional inference awaits the separate prospective membership and discovery
freeze boundary. Pathway inference awaits its actual mapping/test-family
qualification. The optional Rust numerical reference challenge remains separate
from this established native R route. No tolerance, empirical-Bayes algorithm,
sample threshold or original failed reference result is changed here.
