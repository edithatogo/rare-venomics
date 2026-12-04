# V01 — bounded implementation sequence

One owner per path; retain the existing rare-disease critical path. Do not add runtime dependencies before an actual consumer. Use the existing strict command, installed pre-commit hook or authorised exact-current-base hosted replay, independent review and actual applicable device qualification. Use the existing repository-wide N0–N3 and archive conventions.

| Batch | Input and action | Acceptance / output |
|---|---|---|
| V01.01 source intake | Official original 265 and expanded 1,081 record releases; data dictionary, terms, public analysis code, OBIS representation; check redirects/download paths and reconcile date discrepancies. | Actual byte/hash/format receipts, release mapping, separate rights and institutional status; otherwise recorded access hold and custodian route. No raw narratives in Git. |
| V01.02 record and publication reconciliation | Profile actual CSV, identify event type, duplicate candidates, source literals, date precision, first contact/transfer/outcome, narrative coverage; map Cairns publications and prior ecological analysis to releases. | Source-stratified counts and completeness, overlap uncertainty, comparison feasibility, structured-only baseline and N0 opportunity matrix. No claim of exact linkage if keys absent. |
| V01.03 extraction qualification | If meaningful narrative exists, stratified independent annotation, deterministic baseline, then optional existing NLP/model route only if needed. | Source-span/negation/temporal/subject test fixtures, held-out field/source metrics, review cost, error/abstention report, privacy approval; incremental yield over structured-only. No superiority claim without comparison. |
| V01.04 scientific admission and freeze | Select feasible clinical question, exact data and independent units, method/rights/institution/device gates and frozen N1; plan missingness, ascertainment, duplicate and extraction-error sensitivity. | Frozen analysis contract or hold; no inference beforehand. |
| V01.05 analysis and N2 | Execute only admitted contrasts; reproduce prior benchmarks, quantify incremental results, report complete analysis family, uncertainty and negative results. | Reproducible Gold aggregates and N2 proceed/narrow/combine/stop with journal fit. N3 before submission. |
| V01.06 conditional extensions | Existing public host-response evidence; reference animal and venom evidence owned by [V02](../v02-comparative-venomics/index.md). | Separate N0 and admission for an actual clinical consumer. V01 retains clinical outcomes, V02 retains animal evidence, and T06 owns host susceptibility. Preserve the existing source records rather than repeat acquisition. |

## Force multipliers and reuse

- Reuse current Rust API catalogue and stable metadata/identity/hash contracts; extend source-specific adapters only after actual data inspection. Use source-linked Bronze, versioned Silver mappings and approved Gold aggregate outputs, not a second platform. Raw formats unchanged; Polars/Arrow/Parquet only where an actual consumer benefits. Rust > Julia > Python > R among scientifically appropriate choices; specialist reference engines retained. No new GPU/graph/lakehouse service, automatic ontology collection, or custom statistical engine.
- Reuse Searchright for versioned search/review receipts, Sourceright for citation integrity, CiteWeft for source-span document extraction, CiteLattice for qualified evidence-network analysis if needed, StandardFlow for reporting assurance (CINEX/STROBE/RECORD), and the existing central repository-standards/Conductor. Treat technical-preview tools as candidates; verify actual interface and performance, otherwise use simple established alternatives. Existing limma-rust may be evaluated only for supported expression/proteomic models against appropriate references; methylation-specific acceptance does not transfer automatically.
- Expand ontology references selectively: MONDO/HPO, Uberon/CL, GO/Reactome, OBI/ECO, ExO/ENVO, NCBI Taxonomy/WoRMS, Darwin Core, CDAO and specialist insect anatomy where needed. Tox-Prot/VenomZone, CTD, AOP-Wiki, IPCS INTOX/PSS and licensed clinical vocabularies are candidates, not universal dependencies. Preserve source literals and exact/broader/ambiguous/unknown mappings; no phenotype fabrication. Use versioned mapping tables before considering a graph database.
- Cairns envenomation programme: reuse approved schema definitions and findings to inform registry/biobanking questions; operational patient records and data linkage remain in institution-approved environments. Future Dapane microcosting, Voiage value-of-information, Kairos pathway simulation or process mining only after an actual decision and qualified inputs exist. Do not contact custodians, start new experiments or upload human data without applicable authorisation.

## Receiving and rename

Issue #30 tracks V01. The owner completed the GitHub rename; repository ID 1467227964 verified. Preserve the existing Hub identifier and original release bytes. Machine-readable milestones, crosswalk and original metadata release are integrated; draft #28 has been received separately. See [actual acquisition, receiving evidence and release](acquisition.md) and [bounded clinical reconciliation](../../../research/literature/2026-11-26-v01-reconciliation.json). The next ready work is actual authorised source transfer and independent public metadata reconciliation; release publication is externally blocked because the reviewed workflow received no HF_TOKEN; see the [accepted implementation/preflight increment](../../archive/v01_publication_preflight_20261127/index.md) and its exact dry-run receipt. Retry the same activated publication run after secure credential configuration, then require immutable six-object remote verification. No clinical data admission, institutional determination or scientific result implied. Preserve all gates for each new increment. Historical one-time prune workflow remains disabled after the rename; do not reactivate its historical deletion operation. Reconcile central estate and local remotes only against actual current state.

### 4 December — conditional MedGemma and therapeutic evidence comparison

Use the [dated benchmark contract](../../../research/model-portfolio-2026-12-04.md)
under V01.03. Reconcile and finish the original MedGemma 1 implementation and
freeze independently adjudicated reference results before evaluating MedGemma 1.5
and 2 E4B. Consider larger checkpoints, retrieval and lower precision only as
separate incremental comparisons. V01.06 owns the subsequent TxGemma clinical
treatment/safety evidence evaluation; a separate N0/N1 and eligible reference
are required. The new conditional milestones do not gate a defensible structured
or deterministic route. Event access, institutional determination, annotation
reference and trusted-device receipts remain outstanding. No runtime or
scientific results claimed.

### 4 December — bounded V01.03a offline evaluator candidate

This is a technical preparation increment for the V01.model_reference
milestone, not the scientific or model benchmark. A stdlib-only evaluator in
`scripts/clinical_extraction_eval.py` binds the reference units, literal
source text and grouped partitions to one versioned SHA-256 digest. It
rejects unregistered units, partition leakage, invalid offsets and invalid
assertion/time/subject categories. It reports exact-match precision, recall
and F1 by field, false positives/negatives, missing outputs, explicit
abstentions and exact span/attribute errors. Undefined denominators remain
null. A mismatched assertion with a valid span is not a true positive.

Scope is one nominated fact per document-field, with the annotation units
explicitly enumerated in the reference. This is not a multi-mention
annotation engine, proof of semantic entailment, calibrated model evaluation
or clinical validation. Input objects are in-memory and typed; no patient
file loader, model, external service or new dependency is introduced.
Only invented benign clinical fixtures were used. Do not treat self-match
of invented gold labels as model performance.

Focused development-container test: Python 3.13.5, three tests passed
after an initial missing-module failure. Coverage.py 7.13.3 measured 95/95
statements and 44/44 branches on the new module. The first coverage invocation
used an incorrect source selector and collected no data; the corrected
invocation was `PYTHONPATH=scripts python -m coverage run --branch --include='*/clinical_extraction_eval.py' -m unittest discover -s scripts/tests -v`
in an isolated checkout of these two new files. Local-tested SHA-256:
module `536336dbae1d1b546cd1198bab37143fe65aaa9625e7e0717d1343a38b70ec70`,
tests `42c8e8450acdc500cbbf6223c6308e3da9df97aa2be7e96dd4bac9aee81db2ff`.
This is not the pinned full verifier or official device receipt. Exact
GitHub strict/hook, dependency/privacy, coverage-provider and review checks
remain pending. Retain existing scientific/source/device gates and do not
mark V01.model_reference complete.

Next: resolve the original model checkpoint, source and annotation access,
then develop the smallest independently qualified structured/deterministic
comparison before any actual model runtime. A branch-name and PR search on
4 December found no earlier named MedGemma implementation. Do not infer
that one does not exist elsewhere.

### 4 December — V01.03b structured and literal comparator candidate

Receive V01.03a and this tightly dependent V01.03b increment together in
main-targeted PR #90, which was already due for a fresh-base check after #76.
The baseline module projects existing structured observations only over
predeclared evaluation units, retaining missing versus explicit null. The
literal comparator matches prespecified case-sensitive, escaped phrases with
word boundaries; no unique match, repeated or conflicting matches abstain.
Neither accepts the reference labels as prediction input. Use the existing
exact-span scorer, not a new metric framework. The five invented generic
clinical evaluation documents and independent fixed labels test abstention,
negation, uncertainty, repeated phrases, partial-word rejection and scoring.
Three focused tests passed (development-container Python 3.13.5), 27/27
statements and 10/10 branches on the new comparator; initial missing-module
failure preserved. Tested module/test Git blobs `4772dd6765b29d105ac7d70a14df5a09457c32f9`
and `7779b1bba5db9db56b4d750e4ad7687c057737a7`; evaluator blob matches #87.
These are technical fixtures, not clinical performance estimates or an N1
freeze. Real structured source mapping, independent annotation and model
admission remain held. No new model, dependency, external service or source
processing. Pending exact-current-base full strict/hook and independent
review. Next: qualify model identity and an immutable run manifest before
any admitted MedGemma 1 reference execution.
