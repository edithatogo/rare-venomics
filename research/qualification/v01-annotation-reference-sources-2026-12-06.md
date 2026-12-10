# V01.03 — independent annotation and reviewer-workload reference feasibility

Checked 6 December 2026. Bounded source-identity/label-eligibility review under
[V01](../../conductor/tracks/v01-toxinology/spec.md),
[issue #30](https://github.com/edithatogo/rare-venomics/issues/30),
after #111/#112; #113 owns paired evaluation. Not N1, a real benchmark run,
clinical validation, or evidence of model performance. Ordinary non-hazardous
documentation reference only.

## Source qualification

Targeted public search of clinical assertion/negation, temporality/experiencer
annotation, simulated consultation corpora, and reviewer post-edit workload;
publisher abstracts, primary repository READMEs/licence text and exact Git trees
inspected. Not systematic or a complete search. No access to governed notes and
no new data redistribution.

1. Candidate:
   [PriMock57](https://github.com/babylonhealth/primock57/tree/cd2ac707ad03cb4d2531f4ec6b90c659bf4357c5),
   [dataset paper](https://doi.org/10.18653/v1/2022.acl-short.65)

   Exact source/version and observation: Source commit
   `cd2ac707ad03cb4d2531f4ec6b90c659bf4357c5`; licence file
   `0b1c29ed40e85d5fec8219e05d73b6bfef4943b3`, CC BY 4.0. Complete tree: 57 note
   files, 114 transcript files (not 114 consultations). Report describes 57
   enacted consultations with clinician notes.

   Fit and disposition: Prefer as candidate for a small independent
   ordinary-documentation annotation and review-effort study. Original notes are
   not exact span-level adjudicated truth; recorded human voices and evaluations
   require separate appropriate handling. No audio required.

2. Candidate: [PriMock57 human
   evaluation](https://github.com/babylonhealth/primock57/tree/cd2ac707ad03cb4d2531f4ec6b90c659bf4357c5/human_eval_data),
   [Moramarco et al. 2022](https://doi.org/10.18653/v1/2022.acl-long.394)

   Exact source/version and observation: Same source corpus; README declares
   reviewer, consultation, model, edited note, measured post-edit seconds,
   omissions, incorrect statements and criticality. `results.csv`: listed
   7,465,337 bytes, Git blob `30d0e0784f33bf1c0dfcd6f1ceabc0465d1394f2`; not
   retrieved. `metric-scores.json`: listed 12,276,423 bytes, blob
   `dd0954e776894e1c7f27e967882565645e1edac7`; parsed for structure only,
   contains underlying mock note text as well as scores, not a purely aggregate
   file. No source rows copied, committed or analysed.

   Fit and disposition: Relevant empirical workload-method comparator, not
   another independent corpus. Annotation of edited/generated notes is not exact
   evidence about a source span. Do not derive extraction review seconds or
   error rates from it.

3. Candidate:
   [ACI-BENCH](https://github.com/wyim/aci-bench/tree/b909b2bb9cf1d19de08df15cddde7bd0179665e4),
   [paper](https://doi.org/10.1038/s41597-023-02487-3), [versioned
   deposit](https://doi.org/10.6084/m9.figshare.22494601.v1)

   Exact source/version and observation: Author repo
   `b909b2bb9cf1d19de08df15cddde7bd0179665e4`, README blob
   `37af86254beee474283c1a2fc6c3131a3a372622`, declares CC BY 4.0. Simulated
   encounter dialogue/note pairs; 67 training, 20 validation, three 40-encounter
   test splits (207 reported overall). Paper reports unsupported-note-span
   removal and manual corrections, alignment annotation of validation subset;
   README warns of speaker label errors.

   Fit and disposition: Secondary candidate for held-out simulated-source
   diversity. Not independent exact assertion/time/subject reference. Preserve
   encounter grouping across source/transcription versions; public historical
   splits are not evidence of lack of model training overlap.

4. Candidate: [Microsoft clinical visit note
   corpus](https://github.com/microsoft/clinical_visit_note_summarization_corpus/tree/293e454917c562361409232f65e9d870a45af026)

   Exact source/version and observation: Repo
   `293e454917c562361409232f65e9d870a45af026`; CC BY 4.0 licence blob
   `d224bd5153fe97498be0bd210a128bd7853e18ce`. Contains ACI-BENCH and
   MTS-Dialog; latter derives from MTSamples according to README.

   Fit and disposition: Treat mirrored ACI-BENCH as the same source. Hold
   MTS-Dialog pending separate upstream provenance/rights review; not necessary
   for first consumer.

5. Candidate: [2010 i2b2/VA
   concepts/assertions](https://doi.org/10.1136/amiajnl-2011-000203), [n2c2
   access rules](https://n2c2.dbmi.hms.harvard.edu/data-sets)

   Exact source/version and observation: Publisher/portal confirm clinically
   annotated deidentified real records and individual approved access under DUA;
   assertion labels include distinctions such as conditional and hypothetical
   that the present three-state contract does not directly represent.

   Fit and disposition: Closer annotation task but governed, not open
   redistributable corpus. No access request, data download or public hosted
   execution; do not silently collapse labels or substitute mirror loader.

## Actual mirror reconciliation

The two public ACI-BENCH Git trees were complete (not truncated). Join the ten
CSV declarations in author `data/challenge_data/` to Microsoft
`data/aci-bench/challenge_data/` by relative filename and compare Git blob
identities. All 10/10 match; this is repository metadata evidence of identical
declared file objects, not independently downloaded CSV bytes or per-encounter
deduplication. No raw dialogue or metadata CSV content retrieved for this check.

1. File: train.csv

   Shared declared Git blob: `a6263b085ccc50a931dda21f7d1566eb170ba18e`

2. File: train_metadata.csv

   Shared declared Git blob: `ba17ee37a92cb7bfdec793769a5aa6ff2054f14d`

3. File: valid.csv

   Shared declared Git blob: `731aefabee612fbd344511e2fdfd573a5128712d`

4. File: valid_metadata.csv

   Shared declared Git blob: `1dddac766d39c341239e6e28a303a2e206d3a1dc`

5. File: clinicalnlp_taskB_test1.csv

   Shared declared Git blob: `bd467cd52a4da166af65d79651b1f14eca4a78a4`

6. File: clinicalnlp_taskB_test1_metadata.csv

   Shared declared Git blob: `fad825f970112e058c223f11cf39af21fa54a6fb`

7. File: clinicalnlp_taskC_test2.csv

   Shared declared Git blob: `ccbb6876112f84b9447b3d8c03b22ad677193790`

8. File: clinicalnlp_taskC_test2_metadata.csv

   Shared declared Git blob: `58e4691b101001c3bb31bc04cc53754b73258085`

9. File: clef_taskC_test3.csv

   Shared declared Git blob: `073e58c2e6382f54759b7c2b49a365911bd95369`

10. File: clef_taskC_test3_metadata.csv

    Shared declared Git blob: `afd116d9a06dce0ed627fcdb257784dcbdffbec7`

## Reviewer workload: observed prior-study benchmark

[Moramarco et al. 2022](https://aclanthology.org/2022.acl-long.394.pdf), printed
page 5743, Tables 2–3 and section 5.1, verified both text and rendered page
index 4. Five clinicians reviewed 57 simulated encounters; paper reports 285
reviewer-authored notes and 1,425 post-edited notes. Repeated evaluations of the
same consultations and reviewers are dependent, not 1,425 independent
encounters.

| Published aggregate | Human-written notes | Generated notes |
| --- | ---: | ---: |
| Mean post-edit time (seconds) | 96.5 | 136.4 |
| Mean incorrect statements | 1.3 | 3.9 |
| Mean omissions | 3.9 | 6.6 |

Published inter-annotator agreement (Krippendorff alpha): ranked editing times
0.542, incorrect-statement counts 0.541, omission counts 0.374. Word-overlap F1:
incorrect statements 0.431, omissions 0.268. These values are study-specific,
reflect imperfect reviewer agreement, and are not a validation threshold or an
estimate of effort saved by V01's extraction method. No new calculations from
individual reviews and no inference of cost savings.

## Smallest eligible next consumer

- Select one permitted simulated text-only source/version, preferably PriMock57;
  separately inspect source-level rights/consent and permitted execution, actual
  byte identity, text field structure and repeated encounter groups before any
  benchmark use. Exclude audio, staff-identifying material and sensitive or
  hazardous topics. Never treat alternative transcripts, model outputs, mirrors,
  or repeat reviews as independent encounters. No source data download workflow
  or new NLP dependency is justified now.
- Use the existing [locked single-fact
  evaluator](../../scripts/clinical_extraction_eval.py),
  [baseline](../../scripts/clinical_extraction_baselines.py) and [run
  identity](../../scripts/clinical_extraction_run.py). A simulated encounter or
  note is only candidate material until two independent reviewers annotate a
  prespecified benign documentation field with exact offsets and assertion, time
  and subject. Preserve disagreement and ambiguous/multiple facts; adjudicate
  before locking one nominated fact or explicit reference null per unit. Do not
  convert omitted notes or uncertain annotation to clinical absence.
- For any eventual reviewer workload evaluation, prespecify comparable review
  tasks, repeated encounter/reviewer blocking, start/stop timing and
  missing/incomplete reviews; record actual seconds and correction types
  separately from automatic exact agreement. Report paired contrasts on the same
  eligible units with reviewer and encounter dependence handled; no invented
  durations, no import of the published note-generation timings as extraction
  outcomes. If observations do not exist, no workload estimate.
- Freeze eligible source/version, independently justified group and source
  labels, field schema and allowed transformations, independent adjudicated
  labels, development/evaluation split, method inputs and metrics under N0/N1
  before scientific execution. Audit training overlap; if unknown, label that
  limitation. A simulated benchmark is method preparation, not actual clinical
  source admission. #113 owns paired scoring and descriptive group sensitivity;
  no modification of its code, plan or candidate.

**Decision:** identify PriMock57 as the first conditional external
ordinary-documentation/effort reference and ACI-BENCH as a complementary
simulated source; neither admitted. Defer inferential confidence intervals and
source-stratified/reviewer-workload implementation until real justified strata
and observations exist. Retain exact-source and reviewer-provenance findings
rather than build another evaluator. Statewide-only economic scope and T06 hold
unchanged.
