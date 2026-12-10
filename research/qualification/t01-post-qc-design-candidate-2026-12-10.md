# T01/T07 post-QC design review candidate — 10 December 2026

Bounded implementation under issue #15; no selected-cohort processing,
scientific
admission, or N1 freeze. Base: bd60dde635b0332a26b45f8c09d43689d4352f67. The
existing [native QC
handoff](t07-cohort-native-qc-2026-12-09.md) remains the upstream consumer.
Do not modify the concurrent assurance or numerical qualification drafts.

## Candidate

Use [post_qc_design.py](../../scripts/post_qc_design.py) after actual private
selected-40 QC and declared independent assay-only adjudication. It receives
the pinned source manifest, exact private integrity and QC receipts, and a
private JSON adjudication document. The latter contains manifest_sha256,
qc_receipt_sha256 and decisions (one row per deterministic qc_key, with
decision retain/exclude/hold, assay_only true and nonempty evidence). Resolving
a flag requires a declaration of independent_review true; the program does
not verify reviewer independence or adjudicate the flag. Retain the complete
adjudication source privately; the output binds its exact bytes.

Both studies remain separate. Primary sex/chip and fixed categorical row and
row/column sensitivity models use observed factor levels, exact rational
rank, case estimability against the nuisance-only design, residual df >= 5
and both case/control roles. Leave-one-out rank readiness and estimability
are reported without changing the primary gate. Held decisions are not silently
excluded; nonestimable sensitivities remain visible. No age, biological outcomes
or per-probe values are read. No public data release is added.

After a qualified private QC run and adjudication, invoke the script with
--manifest, --qc-dir, --decisions and --out (a new file below ignored
data/silver). It uses the existing private execution guard and exclusive
0600 output writer. Exit 0 is design_ready_for_review, not cohort admission;
exit 2 retains a held design result. Later named M receiving must independently
revalidate all relevant native output bytes and per-feature design contracts.

## Local evidence and limitations

The following is the original preparation record, retained as history.

Initial test-first run failed with ModuleNotFoundError; final 12
invented-fixture
tests passed in 1.908 s on Python 3.13.5, coverage 7.13.3: 124/125 statements
and 45/46 branch outcomes (99% combined). Focused command: PYTHONPATH=scripts
python -m coverage run --branch --source=post_qc_design -m unittest discover
-s scripts/tests -p test_post_qc_design.py -q. Local receiving tests used an
exact excerpt of the existing execution_route and private_json helpers because
the repository could not be cloned; the real module integration must pass CI.
An additional local independent NumPy 2.3.5 SVD oracle compared exact rank
for 1,120 invented integer matrices (rows 1–40, columns 1–14, two draws
per size, seed 101, integers -1 through 1, tolerance 1e-10); all matched.

Locally tested Git blobs: code ea4b4da52c1aebe9c59a4788d9527595590cdb2b;
tests 7ea08f6d934cccd95e9f3319c1bd5ac5551a6d7f. Full native verification
was unavailable: no pinned Python 3.15.2, Rscript, Cargo, Ruff or Pyright;
DNS prevented cloning, and no Desktop Commander device was connected.
Do not claim current-base hosted native-hook, full Strict, coverage provider,
independent review, merged integration or actual scientific receipt yet.

## Remaining T01/T07/T02 implementation

1. Execute and receive actual selected-40 QC in the qualified private
   environment.
2. Complete actual assay-only decisions and run this design review on exact
   receipts.
3. Implement/qualify actual labelled-M input assembly, post-QC and per-feature
   missingness/rank, reference coordinates and the selected numerical consumer.
4. Resolve full-scale limma reference disagreement in #188 without silently
   choosing a reference profile or changing tolerances.
5. Complete analysis-specific N1 and admission; execute frozen E2/E3; retain
   complete effects, region/pathway families, uncertainty and N2 decision.

All 40 candidates remain held, and all scientific milestones retain their
status.
Existing T01/T07 plans and #15 own these requirements; no new track is created.

## 10 December — actual review, correction and reconciliation

The first [Strict CI run
48462375965](https://github.com/edithatogo/rare-venomics/actions/runs/48462375965)
on candidate `aa2c8f37a811c2f87cc687372a29d6a208649ee0` failed only Python
formatting: 43 of 44 strict checks passed, including 386 harness tests,
98 publisher tests, strict types and 98.4% changed-line branch-aware coverage.
The installed native hook correctly failed; no successful hook or provider
qualification is inferred. Artifact 16361587697 is 217364 bytes, SHA-256
`3e4757ceee42273e8f907b073c29ad354e180e2eec4fba1e6e873bd429f419db`,
with 62 unique CRC-valid members. Preserve that failed receipt.

An independent agent inspected the actual source-manifest, archive-preflight
and native-QC producers and tested the candidate with their complete modules.
All 12 original tests passed in 0.816 s on Python 3.12.16. A separate numerical
construction checked 3075 categorical designs: sizes 0–40, 25 draws each,
three models, NumPy 2.3.5 SVD rank at tolerance 1e-10, seed 189. Rank,
case estimability and structural readiness all agreed. Sparse, aliased,
case/chip-confounded and held-decision cases did not falsify the bounded
contract. The review identified one nonblocking provenance omission.

The successor records its own script SHA-256 and Python version in the private
receipt. The new provenance test failed first with the missing receiver field;
all 13 tests then passed using the full checkout and pinned Python 3.15.2.
The observed run took 0.810 s; branch-enabled coverage was 126/127 statements
and 45/46 branch outcomes (99% rounded). The independent amended-code review
repeated those 13 tests successfully in 0.829 s and confirmed unchanged
rank/design/audit bodies. Reviewed blobs: code
`c3060fe03102219956388a7f352385e938afd121`, tests
`2398835436f8386b69b738326cc9e0b2ac9f6b72`. Pinned Ruff formatting/lint and
strict Pyright passed locally. Exact rational rank is a structural check;
it does not assess floating-point conditioning or qualify the actual fit.

Direct cloning and frozen Python tooling are now available in this session.
The actual local full-strict baseline nevertheless failed because the native
Rust/scanner toolchain is absent, with related harness/consumer/report failures.
Use the already-authorized exact-current-base hosted installed-hook replay and
complete required checks before receiving this successor. Neither missing
tooling nor the earlier failed hook is converted to a pass.

The same bounded receiving change reconciles existing evidence in
[the dated machine-readable
receipt](acquisition-admission-reconciliation-2026-12-10.json):
22 pipeline inputs now match 22 source-ledger registrations; 12 existing
accession rows and five additional-source descriptions receive actual
publication evidence. Six Conductor scopes distinguish the received PR181
technical invocation from the unexecuted selected-40 workload and identify
the current unfrozen N1 v0.3. All 62 milestone statuses/dependencies and the
original 29-row source-ledger denominator are preserved. PR185/188-owned
track Markdown remains with its existing owners.

The historical publisher artifact was independently downloaded and checked;
this is not a new download of all original or Hub bytes. Its small ordinary
objects used the then-current Git-blob verification; PR187's later SHA-256
read-back implementation is a separate received change. Actual selected-40
execution, adjudication, production M receiving, admission and N1 remain open.
