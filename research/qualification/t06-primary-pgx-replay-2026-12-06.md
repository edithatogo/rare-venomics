# T06 native source receipt and primary reconciliation candidate

6 December 2026;
[issue #117](https://github.com/edithatogo/rare-venomics/issues/117).
[#121](https://github.com/edithatogo/rare-venomics/pull/121) merged as
`0d3c0b42c790af3be101c8eff885644a28cc2575`, tree
`e0559f4ee01b1f7b60b5aa55a2880f58072a1b60`. Downloaded strict artifact
15982551645, 264050 bytes, SHA-256
`df779c8b10b781cc68c711ecab74801fbc98f697adc13ef38b41cbd88dd4e43e`, 52 members,
CRC clean. Full 34/34 checks passed; native-hook base
`1fa76e91ff9751f80d1b5d530b7851e2e89f9f3c`, candidate
`05507af7c661c8c2fceb5e5f5a029ee8a9b9b80a`, matching tree, replay commit
`bd369af4faed44569e58f35b890e000953075fa3`, hook passed. All provider checks
passed; receiving-main run
[47637254882](https://github.com/edithatogo/rare-venomics/actions/runs/47637254882)
in progress at preparation.

1. Observed source receipt from run 47636670760: 15982430904; SHA-256
   `4a3876cf68496a4414ede1d89b7f5c2beae4bf5b2e7aa03653d6fecfa1f8c84c`

   Actual result: Native replay, 21 pinned CYP3A5 rows, 42 original/reversed
   lookups, two invented unknown checks; compiler Rust 1.95.0; binary SHA-256
   `8d40f171a89677e652a4ed240ae52ebf3d39ba38242443ad8b35f493a35c234e`. Exact
   source labels reproduced; no independent clinical validation.

2. Observed source receipt from run 47636670760: 15981913213; SHA-256
   `f43cc8e19cb35b4d7d129e08f4bc012371ccb191db6981866b29b742a8680382`

   Actual result: Primary live API response from 2026-12-06T10:06:55Z, 2602
   bytes, SHA-256
   `8fd9cc791a6f9dafb3af336dffeac95e3b0e9ea299d0db4978dc20921f530c4f`, 21
   rows/keys. Release and completeness unverified; no source admission.

3. Observed source receipt from run 47636670760: 15981843645; SHA-256
   `e5a628934e70eb47f407517d67999fbfd46224f30f64bc3a63c5d09e79945b47`

   Actual result: Exact two-file CPIC change-history source replay passed;
   transfer still held on denied Hub write permission.

All three ZIPs independently downloaded, one member each, CRC and SHA-256
checked; each receipt identifies the same PR merge candidate. Neither equal
counts nor a table lookup replay demonstrates clinical validity or independent
evidence.

## Next small comparator

Reuse the existing source job, jq and a small standalone comparison filter, not
a new Java/Python service, database, broad pharmacogene adapter or workflow.
Actual CPIC lookup view is documented in the pinned [provider
schema](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/resources/db/migration/V3__views.sql).
Request only CYP3A5 known-call reference rows, ordered by diplotype, bounded
limit and Prefer count=exact. Require Content-Range matching all returned rows
before asserting query completeness at retrieval. A live response is not a
versioned CPIC release. Verify the pinned bundled source's original bytes.
Compare validated unordered simple diploid pair keys and exact labels; reject
malformed/duplicate keys, preserve source-only and differing-label counts.
Source disagreement is a valid observed result, not a pass for equivalence.
Retain aggregate receipts, no raw payloads, patient data, clinical advice, toxin
molecular data or scientific admission. File-level source and release
acquisition remains separately needed; no upload due to the existing
write-access hold.

Local focused test: wrote `scripts/tests/test_pgx_reference_compare.sh` first;
observed failure exit 4 for absent jq filter; implemented filter, reran with jq
1.7: nine invented-input checks passed; bash syntax check passed. Local Cargo
unavailable; no claim of full local strict verification. Require fresh
exact-base native-hook/strict CI and observed actual-source comparison before
protected merge. No numerical or scientific benchmark. The graph now marks the
two active source/reference milestones in progress; all existing prerequisites
and conditional scientific tasks unchanged.

## 6 December — actual comparison hold and source-specific key repair

[PR #122 source run
47637773078](https://github.com/edithatogo/rare-venomics/actions/runs/47637773078)
on initial candidate `690d98467f7909dce3c9200e25a88bfb5e9315ae`: nine synthetic
checks passed but actual comparison returned `held_invalid_reference_keys` (jq
error `reference key mismatch`). Independently downloaded artifact 15982264367,
733 bytes, SHA-256
`eb241666ff9f7a33b7dbd91c3a60e969e0d382180a59f5ccc030094be1e46acd`, one member,
CRC clean. Live response retrieved 2026-12-06T10:19:04Z, 2602 bytes, SHA-256
`d95bc2d8da8bfb3511aff1690562be5d9259acf9aaadbb673a0ab882d7bd67aa`; 21 rows,
exact reported Content-Range `0-20/21`. Query completeness at retrieval is
verified, but this does not establish source release identity or agreement.
Source payload was not preserved. Direct API download locally still fails DNS
(curl exit 6); no raw response inspection or current actual agreement claim.

Root cause candidate is a documented schema distinction, not a relaxation of
validation: the [pinned CPIC importer, lines
253–265](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/java/org/cpicpgx/importer/GenePhenotypeImporter.java#L253-L265)
constructs a JSON object containing the gene symbol and nested allele counts;
the bundled PharmCAT table contains flat allele counts. The first comparison
expected flat keys on both sources. Changed only the expected source-specific
representation, preserving exact counts, gene identity, order-invariant pairs,
label matching, duplicate rejection and discrepancy totals. Unexpected
namespaces, extra genes, string-valued counts, flat primary keys and nested
bundled keys fail closed. Confirm actual-source repair in a fresh hosted run;
the upstream schema supports the diagnosis but the exact live key shape was not
independently retrieved locally.

TDD against the exact prior filter (Git blob
`7c9bb2842bf91ba777f17ccb2818b21d4d04dde9`): new schema-faithful fixture failed
before repair (jq exit 4, reference key mismatch); after repair, jq 1.7 passed
all 14 invented-input checks and bash syntax validation. Locally tested filter
blob `afaa209e5071ef46dd04709c77d2979ee513f9a0`, test blob
`e0e3970193f7f3634c63608a3adac1362ba9dde4`. No full local CI, actual equivalence
or clinical acceptance claimed. Same PR branch updated; fresh exact-base
strict/native-hook and source replay required before merge. T06 active statuses
and dependency edges unchanged; no Hub write retry or new workflow/dependency.

## 6 December — actual primary agreement received

The corrected [source run
47638411262](https://github.com/edithatogo/rare-venomics/actions/runs/47638411262)
at candidate `7d09213bcb24a689a619ef3ac391e6ebcc60874e` returned
`exact_source_agreement`. Independently downloaded artifact 15983155351: 819
bytes, SHA-256
`7154471838ae265e1f685e0ccc6e391a976ad90a0be2f3115ad9e1435e3828ec`, one member,
CRC clean. Primary response 2026-12-06T10:26:10Z, 2602 bytes, SHA-256
`d95bc2d8da8bfb3511aff1690562be5d9259acf9aaadbb673a0ab882d7bd67aa`, same bytes
as the earlier ordered response; Content-Range `0-20/21`. All 21 keys shared, 21
labels equal, zero differences and source-only keys. Fourteen local comparison
cases also passed hosted. Source replay jobs successful. This establishes
bounded table fidelity, not independent clinical validation or the live database
release version.

[PR #122](https://github.com/edithatogo/rare-venomics/pull/122) merged as
`61ada467a86c15cf744e2de61601825b0350290d`. Strict artifact 15983650085, 264178
bytes, SHA-256
`43fb37da5c85ef21b9af495916c4ffa24ab4247c153ada61e2098de96c45f8b3`, 52 unique
CRC-valid members; full 34/34 strict checks passed; exact base
`0d3c0b42c790af3be101c8eff885644a28cc2575`, tested tree
`c9de7ca1e00baa7ead51d8224b4ac05b7cc992d5`, actual native-hook replay commit
`d61679f3a9e7c02cf22d84102e21bf4b0dee71e3`, hook passed. Received tree
identical; Codecov, privacy and dependency review passed. Receiving-main run
[47638986916](https://github.com/edithatogo/rare-venomics/actions/runs/47638986916)
in progress at preparation.

## Primary dated workbook acquisition candidate

The [official CPIC licence notice](https://www.clinpgx.org/page/cpicLicensing)
states CC0 for curated CPIC content and requests attribution, version and date.
The [pharmacogene reference tables](https://www.clinpgx.org/page/pgxGeneRef) are
the primary source family. The current general ClinPGx data policy page could
not be read without JavaScript; do not infer rights to all ClinPGx or PharmVar
content. The [pinned file-status
view](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/resources/db/migration/V9__file_view.sql),
[file-store
implementation](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/java/org/cpicpgx/util/FileStoreClient.java)
and [workbook
contract](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/java/org/cpicpgx/workbook/DiplotypeWorkbook.java)
establish the dated report path and explicit workbook name. Reuse existing
read-only workflow, one bounded file_status query for the first CYP3A5 diplotype
workbook. Require exact single-record range, gene, artifact type/name, dated
HTTPS URL on provider host and latest-change metadata. Fetch only that exact
file, bounded compressed and expanded sizes, unique safe ZIP members, no
macro/external-link parts, CRC check and SHA-256. No formula evaluation or
extraction. Record actual status, source identity and hashes; retain only
receipt, not workbook payload. A dated URL and file history identify a candidate
snapshot, not an immutable global release; hash actual bytes and later qualify
workbook contents/rights before preservation or consumption. A missing/invalid
response remains a hold. No full DB download, source publication, patient data,
new workflow/dependency or scientific acceptance. Existing Hub permission hold
unchanged. Actual hosted job and receiving verification pending.

## 6 December — dated primary workbook receiving and semantic qualification candidate

[#123](https://github.com/edithatogo/rare-venomics/pull/123) merged as
`efaa4304812d5def58f1f330f4977c117160617f` with receiving tree
`e7cbb14ce344c2598c622658ea8443492d46e653`. Strict artifact 15983417632 (264057
bytes, SHA-256
`b659f79bd4b21c1c6d9db96085ccdc58a74cb83741b5e1117f6387a03862f33f`),
independently downloaded and inspected: 52 members, CRC clean, full strict
checks and native hook passed; base `61ada467a86c15cf744e2de61601825b0350290d`,
candidate `4e433f035f5acfed0dda075b0daac949896f91f8`, replay commit
`7065daa371f4162393953dc645bcb5540eb30419`, exact tested tree. Previous #122
receiving run 47638986916 and #123 receiving run
[47639864969](https://github.com/edithatogo/rare-venomics/actions/runs/47639864969)
report success.

Actual dated workbook receipt from source run
[47639301718](https://github.com/edithatogo/rare-venomics/actions/runs/47639301718),
artifact 15983287107, 746 bytes, SHA-256
`614badd360ea62be70e8d8a7bbd4ab7a5626d8d0bdc05ef7b3e6ec058327f39f`, one
CRC-valid member. Metadata range 0-0/1, artifact ID 1405719, latest change
2026-10-26T15:17:47.712142. [Dated source
workbook](https://files.cpicpgx.org/data/report/2026-10-26/diplotype_phenotype/CYP3A5_Diplotype_Phenotype_Table.xlsx),
5335 bytes, SHA-256
`c3ed80d15a2def3b4cfdba635437f8e52ab436a920bbf6712288e4f904498ae1`, 11 ZIP
members, 14041 expanded bytes; status
dated_workbook_bytes_observed_not_admitted. No persistent original bytes or
scientific acceptance.

Next implementation: reuse existing literal OOXML row reader and existing
comparator. Re-fetch only the exact dated workbook, require its observed hash
and size, select the visible Diplotypes sheet, reject formulas, error cells,
unsupported declarations, invalid headers, missing/unknown pairs and duplicate
unordered keys. The [pinned upstream
exporter](https://github.com/cpicpgx/cpic-data/blob/bb3fe1ff0513e1bd3aac396ef273ccfeb1601137/src/main/java/org/cpicpgx/exporter/DiplotypePhenotypeExporter.java)
explicitly prefixes phenotype labels with the gene symbol. Require that prefix
and remove only that literal prefix for matching; retain original source label
in the ephemeral projection. No general string normalisation or
activity-score/EHR advice interpretation. Require the actual dated edition in
the comparator rather than pretending it is the bundled PharmCAT edition.
Compare to the same complete primary API response in the existing source job;
its legacy bundled_keys field refers to the dated workbook reference for this
nested comparison. Retain separate comparison disposition, counts and exact
source identity only. No data publication, new dependency or separate workflow.
Global database release version remains unverified; source fidelity does not
establish clinical validity.

Local TDD on exact staged candidate logic: dated-version test failed with jq
exit 4 before the comparator fix; 17 jq invented-input checks passed afterwards.
New gene-prefix fixture failed against the previous projection (four failing
unittest methods); corrected projection passed all four unittest methods with
multiple negative subcases, 24/24 executable statements and 10/10 branch
outcomes covered (local coverage). Exact locally tested blob hashes: projection
`94b0661fc39e6661d02350e290f8447d2954fea2`, tests
`5cd496684b2a6795c11a483699f06d88332d1833`, jq filter
`59e66ae206144057f3d4b34d122b6346f77e66d0`, shell tests
`c49a00fcda764740b0ecf6481cd71d91b94f2f67`. Actual integrated workbook replay,
full strict and current-base native-hook verification pending. No Cargo or full
strict local execution claimed. Hub token write hold remains unchanged; no new
source mirror or clinical/scientific acceptance. Parent milestones stay open.

## 6 December — actual dated workbook semantics received

[PR #124](https://github.com/edithatogo/rare-venomics/pull/124) merged as
`5d0abc0038e0e2be275f55a66262029ece16c5c8`. Downloaded and independently
inspected strict artifact 15985366909 (264345 bytes, SHA-256
`4979e81b3171e70cfd0fbb995ddeb8209b21c4aa1d0eec95c0eaea2528769a78`), 52 unique
CRC-valid members, full strict pass, no excluded checks; native hook passed on
base `efaa4304812d5def58f1f330f4977c117160617f`, candidate
`3949f479866d1ea701b448c2bed46f1b253a7113`, tree
`a11bee3f05904bb42e711b2645c28592ff45f065`, replay commit
`a1ce58049d57936310188c637de96c21d0da2c88`. Received tree identical. All eight
GitHub checks successful, no inline review threads. Receiving-main run
[47644428047](https://github.com/edithatogo/rare-venomics/actions/runs/47644428047)
in progress at preparation.

Actual comparison artifact 15984827540 from
[47643631020](https://github.com/edithatogo/rare-venomics/actions/runs/47643631020),
1035 bytes, SHA-256
`1e014a53290654f847ccd883f0264f47906ab8ac0b7a6db86ed7478231e66be6`, one
CRC-valid member; same merge candidate. Retrieved 2026-12-06T11:24:30Z; primary
response SHA-256
`d95bc2d8da8bfb3511aff1690562be5d9259acf9aaadbb673a0ab882d7bd67aa`, 2602 bytes,
complete range 0-20/21. Bundled source and dated primary workbook each matched
all 21 unordered keys and exact phenotype labels, zero differences, zero
source-only keys. Dated workbook original bytes independently pinned by exact
size/hash and source artifact identity. All 17 comparison checks and four Python
test methods passed hosted. Source fidelity only; live database global release
still unverified. No independent clinical validation, source redistribution or
patient-level use.

## Bounded primary workbook panel candidate

The first CYP3A5 technical reference chain has passed. Reuse the same
source-qualification job as a fixed four-entry matrix: CYP3A5 retains its
regression check and TPMT, NUDT15 and DPYD are selected from the existing
therapeutic pharmacogenomics reference plan. Each job obtains exactly one
provider metadata row and verifies the requested gene, artifact type/name,
provider-host dated URL and latest-change identity before bounded workbook
download, CRC/ZIP structure and SHA-256. Separate per-gene receipt names;
fail-fast disabled so one unavailable source does not cancel the others. No
additional workflow, dependency, clinical scoring logic, patient data, formula
execution or payload publication. Record any access/identity/structure hold
distinctly; no new genes admitted to the Rust consumer. DPYD may require
different activity-score/allele semantics: do not assume the CYP3A5 simple-pair
contract. Qualify actual source shapes before any consumer change. Locally
tested the same parameterised metadata predicate using jq 1.7: 32 invented
acceptance/rejection cases (four genes, seven rejected mutations each) passed;
bash syntax check passed. The complete matrix, current-base strict/native-hook
and actual source replay have not yet run. No global release identity, clinical
inference, scientific milestone closure or HF upload. Existing write-permission
hold and original scientific prerequisites unchanged.

## 6 December — selected four-workbook panel received

[#125](https://github.com/edithatogo/rare-venomics/pull/125) merged as
`694a79d3cdaa2510b8695f1b9bf72dd6c283e47b`, tree
`19eacee9ea65d937281ad29cc78d5bc041c863b7`. Strict artifact 15985144860, 264187
bytes, SHA-256
`7acb26de9236768d725c960affe6c4010bd0775e603d7638882b5f9e66c2af61`,
independently downloaded: 52 unique members, CRC clean, full 34/34 checks
passed; native hook base `5d0abc0038e0e2be275f55a66262029ece16c5c8`, candidate
`0e40da0509d4c016153621258c14d99cac0dcf16`, matching tree, replay commit
`da64f3bf0dfc1bfaedc019335a0f12949149daa5`, hook passed. All 11 GitHub checks
successful, no unresolved review threads; #124 receiving-main run 47644428047
succeeded. #125 receiving-main
[47646020189](https://github.com/edithatogo/rare-venomics/actions/runs/47646020189)
in progress at preparation.

Actual hosted [source acquisition run
47644692739](https://github.com/edithatogo/rare-venomics/actions/runs/47644692739).
All four receipts independently downloaded, exact SHA-256 and ZIP CRC checked;
status dated_workbook_bytes_observed_not_admitted; each identifies the same
candidate, exact metadata range 0-0/1, provider-host dated URL, 11 safe ZIP
members. Each source filename is `<gene>_Diplotype_Phenotype_Table.xlsx` under
<https://files.cpicpgx.org/data/report/2026-10-26/diplotype_phenotype/>.

1. Gene: CYP3A5

   Provider artifact ID: 1405719

   Exact original bytes: 5335

   SHA-256: `c3ed80d15a2def3b4cfdba635437f8e52ab436a920bbf6712288e4f904498ae1`

   Expanded bytes: 14041

   Receipt artifact ID / SHA-256: 15985079568 /
   `ef39cdfdec010fb4117dbfd7c559bc249742dba72f45ec9fa965031a6479d079`

2. Gene: TPMT

   Provider artifact ID: 1405731

   Exact original bytes: 29239

   SHA-256: `d4940877c682e7a30ff3e180710b23b64f34418018536a758dd5eeccc491211a`

   Expanded bytes: 243272

   Receipt artifact ID / SHA-256: 15985242277 /
   `7bc6c07ff7f915a6b4ed71c79346a30a36dc0d48f112ad2956c2ea5773eb62a8`

3. Gene: NUDT15

   Provider artifact ID: 1405725

   Exact original bytes: 10516

   SHA-256: `a32bb38898006838544f21c209b2889f6acac6ecb1ed3c17a7b9c91614078399`

   Expanded bytes: 61843

   Receipt artifact ID / SHA-256: 15985323312 /
   `4bb08e8252b4368435471ecb096bd5de1e8bc0758a98d9487f7cf0c6ca8823c9`

4. Gene: DPYD

   Provider artifact ID: 1405721

   Exact original bytes: 79493

   SHA-256: `3634bd0ad1f92d2ac7a3acc081a840c6f72b02027bb78b3cc556e9e9401fbfa8`

   Expanded bytes: 752327

   Receipt artifact ID / SHA-256: 15985192519 /
   `8fe146dd61496b3192c7c4bc624cd1ba98f4aeb326becb58fe70b4579be811d9`

All three new sources remain semantically unqualified; downloaded bytes were
ephemeral. No global release identity, scientific acceptance or publication is
implied.

## Bounded literal source-shape profile

Reuse existing workbook matrix, pinned exact source identity and existing OOXML
literal reader. Reject source drift (date/path, ID, size and hash),
invalid/hidden sheet, formula/error cells and over 10000 rows; maintain
byte-qualification status separately from profile status. Count rows, simple
unordered-pair format, non-simple/missing pairs, duplicates, gene-prefixed label
presence, unexpected columns/row gaps and occupancy of activity-score column. No
reference key/label/score values in receipt and no score computation,
patient-specific inference or native support admission. The profile is an
engineering compatibility check, not a biological or clinical benchmark. If a
gene does not match the simple format, retain the hold rather than weaken the
current CYP3A5 consumer. Reuse the existing reader and source job; no new
runtime/dependency or workflow.

Local TDD: test import failed before implementing profile_diplotypes
(ImportError); after implementation and test formatting,
`python -m coverage run --branch --source=scripts -m unittest discover -s
scripts/tests -p 'test_pgx*.py' -v`
passed all seven tests (three profile and four existing projection methods);
`coverage report` for touched module recorded 54/54 statements and 20/20 branch
outcomes. Exact tested source blob `65325dd2c4deed39441f5a6b33c1232071342634`
and test blob `2f2d32fe307e66f8099a597c314622e67ff017c0`. Actual integrated
source profile and full strict/native-hook checks pending. No full local CI, new
consumer admission or HF publication. Source-specific clinical research gates
and external HF write hold unchanged.

## 6 December — actual four-workbook profiles and strict formatting hold

Initial [PR #126 source run
47646530667](https://github.com/edithatogo/rare-venomics/actions/runs/47646530667),
exact candidate `b62d36b2defa360ee6ad362893f893707e405829`, returned four actual
pinned-source profiles. Each of the following receipt ZIPs was independently
downloaded, checked against the GitHub-reported SHA-256 digest, verified to
contain one unique CRC-valid member, and read locally. All identify the same
merge candidate and prior workbook SHA-256; no original payload was archived.

1. Gene: CYP3A5

   Source rows: 21

   Simple pairs: 21

   Non-simple/missing: 0

   Receipt artifact / SHA-256: 15986656327 /
   `b3ceb6d6c01da0c4590694a6100a25b69f6f62f895837d352ae9c9c6a583675d`

2. Gene: NUDT15

   Source rows: 276

   Simple pairs: 276

   Non-simple/missing: 0

   Receipt artifact / SHA-256: 15986666116 /
   `d3b31d837850690a94e53617bead8ba6e9d15f954406b1b9b54f4d72b8656486`

3. Gene: TPMT

   Source rows: 1225

   Simple pairs: 1081

   Non-simple/missing: 144

   Receipt artifact / SHA-256: 15986536733 /
   `62220edae41ba4df2a6f841f85fad97cd9cb142e9bc44aa684101da449833112`

4. Gene: DPYD

   Source rows: 3570

   Simple pairs: 0

   Non-simple/missing: 3570

   Receipt artifact / SHA-256: 15986256785 /
   `db5a5d3517423845bfb10a6d6eba5d01453b97d153f55e905a655e3ad2f8f7f2`

All four report zero duplicate simple pairs, invalid gene-prefixed labels,
unexpected populated columns and noncontiguous rows. Activity-score fields were
populated in all 5092 rows; only occupancy was counted (no score-value
validation or inference). CYP3A5 and NUDT15 report
simple_literal_shape_observed. TPMT and DPYD report
held_non_simple_or_invalid_shape. These are source representation counts, not a
clinical evidence analysis. Do not generalise the native consumer or interpret
excluded rows. Next selected comparison is the dated NUDT15 reference against
complete primary CPIC data, keeping TPMT/DPYD holds explicit and the optional
comparator separate.

Initial [strict run
47646530647](https://github.com/edithatogo/rare-venomics/actions/runs/47646530647)
failed; downloaded artifact 15986775591, 191143 bytes, SHA-256
`001f59a748388663314e994eec40f20d4c1a74aff01ab7b923bfd80c1623721a`, 50 unique
CRC-valid members. Actual receipt: full 34 checks, 33 passed, python-format
failed exit 1, `Would reformat: scripts/pgx_workbook_reference.py`; native-hook
replay failed and no successful hook receipt generated. Local exact original
blob `65325dd2c4deed39441f5a6b33c1232071342634` contained one 101-character
expression under the repo's 100-character line limit. Changed only expression
wrapping, not behavior; locally re-ran seven unittest methods, 54/54 statements
and 20/20 branch outcomes covered, no over-length lines in touched module.
Corrected blob `4d87d807f5f2fc292317c6332825d2dde385e020`. Pinned Ruff
unavailable locally; fresh hosted strict verification required and not yet
claimed. Same PR, no gate weakened, no clinical/Hub publication claim. All graph
IDs, statuses and edges remain unchanged.

## 6 December — corpus-first direction and #126 receiving

Owner explicitly directs bulk implementation, not gene-by-gene, and
dependency-stacked PR integration. Abandon the proposed NUDT15-only increment.
Retain #119–126 as regression evidence; do not discard verified work.
[#126](https://github.com/edithatogo/rare-venomics/pull/126) merged as
`bde6de1acde58ebc5ff2adc9dc1b1939d1a649a9`, exact tree
`9d79f248d132530ff521fa7e47896dc22f1a4865`. Independently verified corrected
strict artifact 15986409329 (264457 bytes, SHA-256
`4b9d86848679e8ba626859fdd1b36ab2d78a9dde9836d94b5c2cf5dd59681d1f`, 52 unique
CRC-valid members, 34/34 strict, actual native hook base
`694a79d3cdaa2510b8695f1b9bf72dd6c283e47b`, candidate
`0a333da6aa2517b6afa0facf059de03d52dae99f`, replay
`4e83662b3b07b87d564d3bb77334f303128fd42a`). Reverified four corrected source
receipt ZIPs: 15986368880, 15986453396, 15986926420, 15986217785 (exact hashes
and CRC); same four profiles as initial run. #125 receiving main passed; #126
receiving
[47648158653](https://github.com/edithatogo/rare-venomics/actions/runs/47648158653)
in progress at preparation.

### Corpus acquisition (root)

Enumerate the entire public CPIC file-status catalogue, not a hardcoded gene
list: exact count/range pagination, ordered unique numeric artifact IDs,
per-page SHA-256 and per-object disposition. The first eligible payload class is
curated human therapeutic pharmacogenomic DIPLOTYPE_PHENOTYPE reference
workbooks. Verify singleton gene, artifact type, exact filename, provider HTTPS
dated URL and change identity; retain nonselected types as ID/type metadata, not
raw payload or inferred clinical suitability. Fetch all eligible files within
128-artifact and 32 MiB aggregate budgets, 2 MiB per file and 16 MiB expanded
archive. Record source identity, SHA-256, integrity and explicit
access/identity/structure/budget holds. No redirects, executable content, full
database dump, clinical inference, new toxin molecular data or publication. A
complete paginated retrieval is not transactional snapshot or global release
identity. A held source does not block other eligible references. Existing
four-gene jobs remain regression checks during transition; consolidate after
actual corpus receipts demonstrate equivalent coverage. Broader CPIC reference
families, ClinPGx and PharmVar require source-specific rights/consumer
decisions; metadata enumeration is not permission to redistribute everything.

Local tests: missing filter reproduced exit 4; then 16 invented catalogue checks
passed, five mocked transport cases passed (complete two-page response, one
corrupt workbook, four invalid ranges), bash syntax check passed. Exact tested
blobs: filter fc186e7b2b814c8543387685ba9a462d4c932d8c; catalogue tests
d2d85d5c4a1f3b597cff397c1fcdd07e5e1de969; acquisition
2ca27eb70c7657062dbc18fe35b4693be4e287cb; transport tests
0da6c0a2515a0cbe86a2bce76464386b4769ba47. Full actual source acquisition and
strict/native-hook verification pending. No local full CI claim. Use an ordinary
dependent PR stack if native stack interface unavailable: root targets main,
child targets root; never merge child into intermediate parent as delivery.
Receive root against current main, verify its received tree, then retarget and
requalify each child on main, retaining exact paths and ancestry. No force
pushes or protection changes.

### Dependent implementation stages

1. Corpus-wide literal shape profiling and representation-class contract
   (child): reuse existing ZIP/XML reader; profile all selected source files
   without outputting their literal values. Hold invalid formats at affected
   records/representations. No speculative separate gene adapters.
2. Once observed corpus receipts qualify actual representations, extend the
   existing native known-call reference consumer by representation class,
   explicit source/gene/version/hash identity and fail-closed unsupported cases.
   Compare only established human drug-reference annotations; no
   patient-specific or toxin susceptibility prediction. Corpus-level regression
   and exact source comparisons; retain source distinctions. No new clinical or
   scientific milestone closure.
3. Qualify ClinPGx/PharmVar and other eligible source families using the same
   identity/rights/provenance conventions; publish only reviewed exact objects
   with parent-guarded read-back after authorised Hub write access is resolved.

Both active T06 milestones remain in progress; conditional benchmark and
clinical feasibility retain all prerequisites. No HF permission change or write
retry.

## 6 December — actual corpus acquisition and dependent representation profile

Root [PR #127](https://github.com/edithatogo/rare-venomics/pull/127), candidate
`62c90bfba68a208e3a3494387dd3485466dc8c2b`, source run
[47648814172](https://github.com/edithatogo/rare-venomics/actions/runs/47648814172)
completed. Independently downloaded and verified artifact 15986648847, 5311
bytes, SHA-256
`429cb39b0c33f490a61058b8389a4fd5cf92268dbc85d54867a6efb137bb020c`, one
CRC-valid ZIP member. Exact ranges 0-199/785, 200-399/785, 400-599/785,
600-784/785; complete ordered count at retrieval, not transactional snapshot.
785 entries across 12 types, 16 diplotype-phenotype records; 15 eligible
workbooks downloaded and archive-qualified (2209435 bytes), one artifact 1405723
held on identity, 769 other-type metadata-only records. No raw workbook bytes
retained or clinical/scientific admission. [Exact observed pin
register](../registries/t06-cpic-corpus-pins-2026-12-06.json) retains all 16
reference-family dispositions, including per-source hashes, provider IDs and
dated paths for the 15 acquired files, four metadata page hashes and parent
receipt identity.

Dependent profile PR targets #127's branch, not main until root received. Reuse
the bulk acquisition and existing literal reader; compare each acquired file to
the observed register by ID, gene, URL, last-change, size and SHA-256 before
semantic shape inspection. Newly discovered or drifted files remain held pending
new source pins. Generalise the aggregate profiler to a syntactically valid
catalogue gene symbol, not a fixed list or new native clinical capability.
Distinguish simple pairs, missing values, non-simple two-token and other literal
representations; preserve duplicate/label/column/row-gap counts and score-field
occupancy only. No literal reference key, label or score data emitted. Retain
separate held profile status, no claims of source agreement or clinical
validity. Bound selected worksheet to 100000 rows, within existing archive
size/CRC constraints; larger or invalid sheets held. No full dump, new toxin
data or prediction.

Local RED reproduced two failures (unseen gene and missing new count fields);
GREEN seven Python tests, 59/59 statements and 24/24 branch outcomes in touched
module. Exact tested blobs: profile `36e550642ed165d3b2e5422e9088238c17ec66e7`,
profile tests `4855a78f8e0631e8a7457e52a7903a2c36608237`, bulk script
`9130e79749bf417ff9b3eb81b3dfc1979d371ee7`, transport tests
`805f15f0aec3ce4661edb0366608d7a4f2d6bcd8`, pin register
`8fd175f12dc369f81a2e847a0e032421cc67b76f`. All 16 catalogue and five transport
mock cases passed, including unpinned-source hold; bash syntax passed. Actual
reader integration and corpus profile results require hosted execution; local
tests do not establish those. Root still awaiting exact-base strict receipt at
preparation. Receive root, observe current main, retarget child and requalify
exact current-base candidate. Never merge child into parent as delivery. Next
consumer change only after actual source shape and fidelity evidence, no
per-gene adapter sequence. T06 source/reference milestones remain in progress,
all clinical gates and HF write hold unchanged.

## 6 December — corpus profile receiving and bulk export-fidelity candidate

[#128](https://github.com/edithatogo/rare-venomics/pull/128) merged as
`d28df97f42ddb44858969e8b97cfa2bc7fcd3da0`. Strict artifact 15987598449 (264568
bytes; SHA-256
`7c862d984ec171c6c1a2ddd84a56f1d81f94d715904e7009f38ac282ad8115a0`)
independently downloaded, 52 unique CRC-valid entries, 34/34 full strict checks,
native-hook base `4d775410428268a2f5f4f022b5e9d29ba17208ab`, candidate
`00901a84f63be2af07b7bea1abd5c49421c634b8`, matching tree
`ee0a3233848bb6ce8ec8d65e7e279c5759e29ecf`, replay commit
`c6217711e1445cd5f0826dbee39f477e22b01cdd`, hook passed. #127 receiving artifact
15987912069, SHA-256
`d175cbdf94b0d64f35126627214284aa51bd3921953d25aa5c7661865c2d6b24`, 50 unique
CRC-valid entries, 34/34 passed, zero dirty paths. #128 receiving-main run
[47651742031](https://github.com/edithatogo/rare-venomics/actions/runs/47651742031)
in progress at preparation.

Actual #128 source run
[47649549672](https://github.com/edithatogo/rare-venomics/actions/runs/47649549672):
downloaded corpus artifact 15987752089 (6083 bytes; SHA-256
`2125cf21847641fac6be0d890e89520e0dc5c5e26012fc578e6f29a8a349157b`), one
CRC-valid member, exact merge candidate, all 15 pinned source identities
verified. 785 catalogue entries and four consistent exact-count pages, 15
reference workbooks byte-qualified (2209435 bytes), one reference identity hold
and 769 metadata-only. Actual aggregate source profile: 107328 rows, 20237
simple pairs, 87091 non-simple rows, including 86904 two-token literals and 187
other literals; no missing pairs, duplicate simple keys, invalid labels,
unexpected columns or noncontiguous rows. Seven entirely simple tables (7500
rows), eight mixed/non-simple tables (12737 additional simple rows plus
non-simple rows). These are structural counts, not additional admitted clinical
capabilities. All original payloads remained ephemeral.

Next corpus increment: reuse exact pinned workbook acquisition and existing
literal worksheet reader; project source pair and original label only into a
temporary file. Query only the provider's public therapeutic reference view for
the same selected gene. Exact ordered count/range pagination, 100000-row,
128-page, 2 MiB/page and 32 MiB per-source budget; hash each response page and
assembled JSON. No claim of transactional snapshot or live global database
version. For simple references validate CPIC gene-scoped count key and compare
unordered pairs as before. For every other representation compare exact source
literals only, never normalise, interpret or compute a score. Hold duplicate key
groups without discarding the other uniquely matched rows; report only counts of
matches, discrepancies, missing-side and held rows by class. Malformed
identity/key/label or incomplete pagination remains source-comparison hold. No
individual values emitted, no patient calls, new clinical interpretation or
scientific analysis. Native CLI remains unchanged. Do not generalise its
accepted inputs solely from source agreement. The actual corpus response and any
unsupported formats will determine the next shared consumer decision; no
one-PR-per-gene sequence.

Local TDD: comparator fixture failed exit 4 before filter existed, 16
invented-input cases passed after implementation. Paginated fidelity transport
fixture failed exit 127 before script existed; seven invented transport cases
passed after implementation, including range mismatches, source mismatch and
explicit disagreement. Existing 16 catalogue and five transport cases and seven
Python regressions passed after integration; bash syntax passed for changed
shell scripts. Exact locally tested blobs are filter
`5e893ee553e91defc9db32adadebf830ed692c98`, filter tests
`cbaa16e51dd3aa36468e32035c63de2a8ba8e7a6`, transport
`b1ecc6d80a4289208601f2e66286e960ae3d9ac4`, transport tests
`ec618df3a9948e6f2abeda6b0c191eb03d5e94cf`, corpus
`e650d20c5a92a58c2abe5af0a45aaa03af2bbfd9`. Actual pinned reader/transport
integration and full strict/native-hook CI remain unobserved for this candidate.
Local Cargo unavailable; no full local strict pass claimed. T06 parent
milestones remain in progress, conditional scientific prerequisites unchanged.
Hub write-access hold remains separate; no new upload.

## 6 December — corpus-wide fidelity received and aggregate native replay

[#129](https://github.com/edithatogo/rare-venomics/pull/129) merged as
`eb7708d10d0b8f863f4c5620033914aa864990f0`; tree
`17b9bc230ec2663a724a7a5e13a9c09e2e736b55` matches native-hook candidate. Strict
artifact 15989013153 independently inspected (264405 bytes, SHA-256
`4494cea72d3e39ec4eb76bb33216261eb6acccb6bbdf009e9154758d722fd9de`, 52 unique
CRC-valid members); 34/34 checks, no exclusions. Native hook replay
`def8b7a958ed2e0545d6a52d2a86ae29c186b72b`, base
`d28df97f42ddb44858969e8b97cfa2bc7fcd3da0`, candidate
`f062b154b4c9e54316777d158eac33a1e574f388`. #128 receiving passed; #129
[receiving run
47653222562](https://github.com/edithatogo/rare-venomics/actions/runs/47653222562)
reports completed/success. Preparation rechecked main and rebased the candidate
onto `24d620a85530dad97e7226227a419cf3309e203c`, which additionally includes a
release-tool dependency/lockfile update. Compared changed paths; no reference
code overlap, dependency update preserved.

Actual corpus artifact 15989325825, [run
47652613377](https://github.com/edithatogo/rare-venomics/actions/runs/47652613377),
13958 bytes, SHA-256
`b003cfaae91ac6ae7639cf0357e7b4a7c6e86bf0fdb18c23c5f018cf85b211c6`, one
CRC-valid member, same exact merge candidate. All 15 pinned source comparisons
passed: 107328 rows (20237 simple, 87091 literal-only), no discrepancies,
missing-side or ambiguous groups. 785 catalogue entries, 769 metadata-only, one
identity hold. Exact-count retrieval is not an immutable global release; no
clinical or scientific admission or raw publication.

Reuse Rust simple-pair resolver for single-load aggregate replay with explicit
gene/version/hash. Additional genes replay-only; single-call CYP3A5 scope
unchanged. After verified pinned workbook and complete primary agreement,
project only simple reference rows ephemerally, bind fidelity-receipt and
projection digests, test both reference key orders, count exact row matches and
retain literal-only holds. No individual labels/calls from replay, score
computation, patient inference or clinical support expansion. Expected workload:
20237 simple rows from ten tables, 40474 replay checks and five no-simple-row
holds. Actual hosted evidence required; no new dependency/workflow.

Local wrapper RED exit 127, then nine invented boundary checks passed; 16
catalogue, five transport, 16 literal-comparison, seven fidelity and seven
Python regression tests passed with integrated shell changes. Bash syntax
passed. Exact local tested blobs: wrapper
`60024e6fc490632f059f16cbf12539041e18a233`, tests
`9c5b35cbeb2b84f6ccf84ca562bd20196b6715e2`, corpus
`e1b15e28a9d8edc4a744b7931a06d06c995161bd`. Rust tests authored but local
Cargo/rustfmt unavailable; no local Rust execution or full strict pass claimed.
Existing hosted job builds once, executes focused Rust tests and requires every
pinned source to match the expected replay/hold disposition. Actual receipts,
current-base strict/native hook and receiving verification required before
merge. HF write hold and clinical/scientific gates unchanged.

## 6 December — observed native replay and formatting hold

Initial #132 candidate `c8571c1c9ba77d4e63126e555162e15f502e7220` ran both
focused Rust tests successfully and replayed 40,474 known simple-reference
lookups with no mismatches (20,237 rows across ten tables); five tables have no
simple rows, and all 87,091 literal-only rows remain held. All 15
source-fidelity comparisons passed. Independently downloaded corpus artifact
15989214756 from [run
47654593740](https://github.com/edithatogo/rare-venomics/actions/runs/47654593740):
SHA-256 `774a561a1d614b83180a9eea2b91f7305b54fa8c8ce220767b81cc4fdfd48769`,
CRC-valid sole member SHA-256
`0e514b281df2f1a9a3865e80f877a5190c0cab47f853d9c642795ecfba9bb8d8`. Strict run
47654593729 artifact 15989188792 SHA-256
`1ca97e9d1b5af42373107db98a4c664fef89947c6726ad48e976e2082592db9f` independently
read, 50 CRC-valid members, sole failure rust-format (33/34 checks passed).
Apply exact rustfmt diff from observed log; no behavior or gate changes. Fresh
current-base hosted verification required. Initial failed attempt and source
success are separate evidence; no clinical admission or publication.
