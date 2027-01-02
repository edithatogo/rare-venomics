# Minimal cross-language interoperability contract

**Ponytail decision: approve** file-based Arrow/Parquet interchange for tabular
metadata, provenance and results. Follow **Rust > Julia > Python > R** among
suitable implementations; no language permanently owns a scientific stage.
Julia/Bioconductor can remain reference or fallback methods while an existing
Rust candidate is qualified. See [selection
policy](language-dependency-triage.md).

1. When an admitted source is downloaded, preserve original GEO data files
   without conversion in local Bronze, with SHA256 and licence/access state.
   Public Bronze can contain source links/checksum manifests; it does not
   require mirroring participant files. Apply the separate [hosting and
   redistribution decision](resources-hosting-reuse.md) before any Hugging Face
   release.
2. Store sample, assay, ontology and feature annotations as typed Parquet. Use
   the chosen Polars/DataFusion/DuckDB route for local joins; do not maintain
   duplicate engines for the same stage. Record exact `study_id`, `sample_id`,
   `feature_id` and reference genome.
3. Keep methylation beta/M matrices as labelled dense or chunked matrices when
   appropriate; do not melt all CpGs to a gigantic long table simply to use
   Parquet.
4. Emit analytical effects and uncertainty as small stable Parquet outputs, with
   units and finite/missing semantics documented. Distinguish beta differences,
   M-value contrasts, ordinary coefficient SEs, moderated SEs and unscaled
   design factors. A field called `lfcSE` is not sufficient evidence of its
   meaning; see the [source audit](methylation-backend-audit.md).
5. Before using new language backends, **later** run one cross-language
   synthetic round trip, asserting same identifiers, order mapping, nulls,
   types, numbers and hashes. A file's read success alone is not numerical
   equivalence.
6. Prefer file-based process boundaries. Defer custom `extendr`/`jlrs`/`PyO3`
   bindings, in-process embedding and service APIs until profiling or failure
   isolation justify them.

**Practical metadata contract (proposal, not implemented):** study/accession,
participant identity confidence, sample/assay IDs, tissue, batch, disease
OMIM/MONDO ID, HPO evidence source, raw rights, provenance pointer, array
version, reference genome, feature ID, M-value vs beta-value flag, adjusted
effect estimates, uncertainty, originating model version.

**18 December storage decision:** retain immutable files and the existing
study/release manifests. The [measured candidate comparison and adoption
criteria](storage-evolution-2026-12-18.md) distinguish direct Parquet queries,
DuckLake multi-table transactions and Iceberg table interoperability. Select a
backend only for a demonstrated consumer requirement and qualified
engine/catalogue pair. Keep the coherent study manifest binding tables,
external matrices, graph, annotations, rights, code and protocol under every
option. No production migration, new catalogue service or default dependency
is selected by the local synthetic comparison.

**Precision decision:** qualify the actual production export and import path,
not only an internal float64 test helper. SeSAMe2's compact beta and text
exports have different precision from its R-comparison helper. Beta values near
0/1 can magnify rounding on conversion to M values; record clipping/offset rules
and test effects, SEs and inferential tails after the full round trip. Arrow
preserves a declared number type; it cannot restore information already rounded
upstream.

## Replaceable backend decision

See [language-agnostic scientific backend
qualification](backend-replacement-policy.md). Portability requires a
**scientific contract** (estimand, controls, QC, numeric semantics, FDR,
provenance), not a generic runtime plugin interface. The default orchestration
is a small number of isolated command-line stages writing typed artifacts.
Replacement from R or Julia by Rust is permitted only after exact-input
numerical comparison, public cohort and simulation-based statistical
qualification, and acceptable measured resource/deployment/maintenance costs. A
speed advantage is not the only valid reason to select Rust. No such benchmark
has yet been run.

## 7 December 2026 — standards selection and receiving boundaries

Owner direction: complete useful engineering before admitting scientific data.
Use domain-specific Silver contracts, a common identity/provenance discipline
and separately qualified exports; do not make every stream an OMOP database.
No new dependency, vocabulary download, external service or clinical row is
required for the current engineering increment.

1. Boundary / owner: Clinical events, encounters, treatment and observations
   (V01)

   Selected direction and official source: [OMOP CDM
   5.5](https://ohdsi.github.io/CommonDataModel/cdm55.html), [release
   announcement](https://forums.ohdsi.org/t/omop-cdm-v5-5-release/25881),
   [conventions](https://ohdsi.github.io/CommonDataModel/dataModelConventions.html)

   Receiving rule: A clinical export is a projection of an admitted,
   source-reconciled local event ledger; not the authoritative narrative or
   evidence store. Use released v5.5 DDL when an actual consumer exists; retain
   compatibility with supported v5.4 fields when needed.

2. Boundary / owner: Clinical terminology (V01/T01)

   Selected direction and official source: [OHDSI
   vocabularies](https://ohdsi.github.io/BookOfOhdsi-2ndEdition/representation/vocabularies.html);
   SNOMED CT, LOINC, RxNorm and standard units where supported

   Receiving rule: Retain original code/system/version and literal, exact
   mapping evidence, target domain, mapping date and uncertainty; require active
   Standard Concept and valid relationships from pinned, lawfully obtained
   Athena release. Do not invent IDs, equate local codes to US codes, or
   redistribute licensed vocabularies. Preserve Australian ICD-10-AM/ACHI and
   AR-DRG versions as source fields where actually recorded; no fabricated
   billing/diagnosis codes.

3. Boundary / owner: Rare disease phenotype and genotype (T01/T05/T06)

   Selected direction and official source: [GA4GH Phenopackets
   v2](https://phenopacket-schema.readthedocs.io/en/latest/schema.html),
   [VRS](https://vrs.ga4gh.org/en/latest/), source HGVS, MONDO/HPO/HGNC and
   original molecular classification

   Receiving rule: Export observed phenotypes, excluded findings, biosamples,
   interpretations and age/time precision only when supported. Never instantiate
   an individual phenotype from a disease annotation. Preserve assembly,
   accession/version, alleles, transcript and source classification; use
   validated variant normalisation, not ad hoc string matching.

4. Boundary / owner: Array/sequencing assay (T01/T07/T02/T03/T05)

   Selected direction and official source: [GEO
   MIAME/MINSEQE](https://www.ncbi.nlm.nih.gov/geo/info/MIAME.html), original
   IDAT/sequence formats, existing named matrix exchange

   Receiving rule: Preserve subject/specimen/aliquot/assay/repeat IDs, native
   controls, platform, probes, reference build, protocols, masks and QC; use
   existing UBERON/CL and selected annotation releases. Keep dense matrices out
   of OMOP; clinically reported discrete results may be projected separately if
   supported.

5. Boundary / owner: Clinical interoperability (conditional)

   Selected direction and official source: [HL7 FHIR R4 Genomics Reporting
   STU3](https://www.hl7.org/fhir/uv/genomics-reporting/general.html)

   Receiving rule: Use official profiles for exchange with an actual clinical
   system; not a new FHIR server or alternative analytical CDM. Validate a
   chosen profile/version and local terminology before use.

6. Boundary / owner: Animal and venom context (V02)

   Selected direction and official source: [Darwin
   Core](https://dwc.tdwg.org/terms/), [OBIS
   event/occurrence/eMoF](https://manual.obis.org/data_format.html)

   Receiving rule: Preserve event, taxon, organism, voucher, material sample,
   pool, collection and measurement separately; NCBI Taxonomy and WoRMS
   identifiers where verified. No creation of occurrence or individual animal
   from a BioSample accession alone; no inference of delivered venom from
   species-only evidence.

7. Boundary / owner: Provenance (T00/T09, all streams)

   Selected direction and official source: [W3C
   PROV](https://www.w3.org/TR/prov-o/) semantics

   Receiving rule: Existing source/derived artifact receipts act as entities,
   exact commands/runs as activities, responsible software/operator as agents.
   Link actual hashes and revisions; no RDF service or new provenance framework.

Conditional future consumers: use MIxS/BioSample checklists for sequence/sample
metadata, HUPO-PSI native proteomics formats (mzML, mzIdentML, mzTab), UniProt
and appropriate chemical/metabolomics identifiers when actual source and
analytical needs are established. Preserve original assay units, limits,
method, controlled vocabulary, missingness, batch and reference version;
do not silently convert measurements, normalize across incompatible assays,
or add packages for hypothetical users. Review the exact standard versions and
rights then. Normalisation of identity, terminology and units is distinct
from statistical preprocessing; existing scientific QC and N1 remain unchanged.

### Bounded OMOP receiving preflight (V01.02/03)

The existing single-fact extraction contract distinguishes missing, abstention,
affirmed, negated and uncertain evidence, subject and temporality. The
candidate [routing function](../scripts/clinical_cdm_route.py) consumes that
contract only after review and returns a table candidate or a hold reason.
It neither resolves codes nor creates person, event or OMOP rows. Conditions,
measurements, observations, drug, procedure and device events route according
to the supplied reviewed standard-concept domain. Nonpositive, ambiguous,
unlinked, undated, unconfirmed or unsupported facts stay in the source ledger.
A candidate is not a verified mapping, source admission, or valid CDM row.
Visit, specimen, death, cost, observation periods and all other projections
require their own source-supported ETL rules; report-only dates are not event
dates and visits must not be inferred from publication mentions. Negative
findings may be represented by an independently justified standard concept
and value mapping in a future appropriate context; never turn them into
positive conditions. No longitudinal observation period, birth year, exposure
date, person ID, measurement value, or cost is invented. Source-validated
patient linkage and exact eligible date precision remain separate from the
extraction benchmark. Preserve unknowns without translating them to zero.

Next: only after actual V01 access, rights, approved environment and source QC,
receive the smallest useful ETL using version-pinned official DDL and
vocabulary,
explicit field-level maps, keys/FKs, domain/standard/validity and unit/date
checks, missingness and loss audit, reproducible counts and
[Data Quality
Dashboard](https://ohdsi.github.io/DataQualityDashboard/index.html)
where applicable. [DQD 2.9.0 release
notes](https://github.com/OHDSI/DataQualityDashboard/blob/main/NEWS.md)
document v5.5 support (5 October 2026); do not assume every OHDSI tool supports
all new features. Synthetic routing does not establish CDM conformance.
No patient-level source, vocabulary archive, clinical text or CDM table is
downloaded, published or processed by this change.

### V01 — bounded vocabulary receiving preflight (2026-12-07)

The [OMOP vocabulary
conventions](https://ohdsi.github.io/CommonDataModel/dataModelConventions.html)
and [CDM 5.5 field
definitions](https://ohdsi.github.io/CommonDataModel/cdm55.html) govern the
selected mapping rows. The local `scripts/omop_vocabulary.py` preflight checks
exact source vocabulary/code, release-date validity, explicit active Maps to
relationships, target standard status and target domain. Multiple targets, Maps
to value, inactive or missing concepts, inconsistent standard self-maps, and
duplicate relationships remain explicitly held. An inactive source is
conservatively held; historical replacement requires a separate reviewed rule.
No implicit punctuation/case normalisation, fabricated concept ID, equivalence
claim or one-to-many expansion is permitted. A release date is not a clinical
event date.

For the existing `clinical_cdm_route.py` boundary, a candidate mapping's target
domain may be supplied to the receiving rule only after source-code evidence and
the complete, lawful vocabulary slice (including all matching concepts and
outgoing mappings) are checked. A held mapping is not an invitation to use the
source domain or invent an unknown code. The caller owns snapshot provenance and
slice completeness. No actual Athena release, patient data, terminology service,
CDM records or scientific inference is included. Composite mappings, units,
numeric conversions, referential constraints and data quality checks against an
admitted source remain distinct receiving work.

Development-container receipt: Python 3.13.5 / coverage 7.13.3; invented
vocabulary fixtures only. Missing module and then malformed relationship IDs
reproduced failures before implementation/fix. Final command:
`PYTHONPATH=scripts python -m coverage run --branch --source=omop_vocabulary -m
unittest discover -s scripts/tests -p test_omop_vocabulary.py -q`,
then `python -m coverage report -m`. Nine tests passed; 67/67 statements and
26/26 branches in the selected module. Full exact-tree hosted checks,
independent review and receiving-main verification remain required. No admission
or qualification gate changes.

### V01 — synthetic numeric measurement receiving slice (7 December 2026)

Consolidate this dependent slice into the existing OMOP vocabulary PR #137
rather than open an additional PR. Reuse the existing fact router and
vocabulary resolution. The [OMOP v5.5 MEASUREMENT
definition](https://ohdsi.github.io/CommonDataModel/cdm55.html#measurement)
requires the person, measurement concept, date and provenance type; native
unit and numeric source value remain separate from any analysis conversion.
The [UCUM 2.2 specification](https://ucum.org/ucum) defines case-sensitive
unit expressions and permits limited literal/conversion-table conformance.
The narrow candidate uses exact UCUM source literals and verified standard
Unit concepts only, and supports an explicitly reviewer-selected mg/L-to-g/L
(or same g/L) analysis conversion. It does not implement full UCUM, molar/mass
conversion, specimen-specific clinical reference ranges or arbitrary synonyms.

The [synthetic projection](../scripts/omop_measurement.py) receives an already
reviewed source fact and explicit source code, value, unit, day and declared
person/visit references. Reject duplicate measurement IDs/source fact keys,
invalid registry identifiers, missing or inconsistent patient/visit links,
invalid dates, nonpositive or unconfirmed facts, unresolved terminology,
nonstandard type concepts, unsupported conversions, malformed or nonfinite
numeric literals, and conversion underflow. Missing datetime and absent
visit remain null, never fabricated. The MEASUREMENT candidate retains the
native mapped unit/value and source codes/literal; optional normalized
quantity is a separate analysis field. Held inputs remain in the receiving
denominator with a status and null candidate. This is deliberately more
conservative than production CDM rules and holds the selected row when a
required conversion is unsupported. No CDM database, real Athena slice,
clinical ETL, data loader, actual patient records or source admission.
The caller owns actual source review, lawful release pin/completeness,
type and analyte-specific unit selection, temporal precision and independent
person/visit linkage. Production DDL, load and DQD validation remain held.

Actual local TDD: missing-module failure; ten focused tests then passed.
Added adversarial cases for empty source identities, boolean registry keys,
datetime/date mixing and extreme exponents: observed failures before the
fix, then eleven measurement tests and nine existing vocabulary tests passed.
Python 3.13.5, coverage 7.13.3:
`PYTHONPATH=scripts python -m coverage run --branch
--source=omop_measurement,omop_vocabulary -m unittest discover -s scripts/tests
-p 'test_omop*.py' -q`.
New module 100/100 statements and 46/46 branch outcomes; combined 167/167
statements and 72/72 branch outcomes. Verified existing source blobs
c6e9dde9ab0448b05690e6165a25ceaf2afaeb91 (router),
acd60609c28ae62deb63bd46f848df689913f873 (fact contract),
4799b9427c6817652d8252c03025ba1aa7d3712b (mapping).
No new runtime dependency. Local Ruff and full pinned toolchain unavailable;
require current-base native-hook/strict/privacy/provider checks, exact-head
review and receiving-main verification. No changes to V01's scientific gates.

**Measurement formatting successor, 7 December.** [Strict CI
47805953134](https://github.com/edithatogo/rare-venomics/actions/runs/47805953134)
failed solely python-format; actual downloaded artifact 16052064879 (193,061
bytes, SHA-256 182e68cb4c78d325537d35ac2a174809622455f0fc32ea8c7b711ff314f74556;
ZIP CRC pass) identifies only test_omop_measurement.py. Explicit multiline
fixture arguments and named mapping pairs; no production code or fixture value
change. Re-executed all 20 OMOP tests with Python 3.13.5 and branch coverage:
167/167 statements and 72/72 branches. Exact tested test blob
48130813f9d5934fce0e4159b7e230e48dbfbe01. Pinned Ruff still unavailable locally;
fresh hosted formatting and all other checks/review required. Preserve prior
failure.

### 7 December — bounded routing and OMOP receiving reconciliation

The [engineering receiving
archive](../conductor/archive/engineering_receiving_20261207/index.md)
binds the actual code/test objects and receiving outcomes. #135's original
main run 47793251817 failed rust-advisories; #138's narrowly scoped security
repair passed main run 47797316048 with both router/test blobs unchanged.
\#137's vocabulary/measurement main run 47809738270 passed on attempt 2;
the original history-scan failure and fixture-correction evidence remain
preserved. Earlier candidate and formatting notes are historical.

The accepted boundary remains synthetic routing, vocabulary preflight and
the selected numeric measurement projection. It does not establish actual
Athena-slice completeness, production DDL/ETL/DQD conformance, official
schema acceptance for other domains, source-supported patient/visit
identity or scientific admission. Keep domain-specific qualification at
each existing consumer and all source/use, institutional and N1 gates.

## 9 December — assay-aware and borrowed numerical interfaces

The [system architecture](methylation-system-architecture.md) defines one
identity/status/provenance envelope with separate array, short-read count and
long-read modification payloads. The [workspace
proposal](contracts/sesame-rs-workspace.md) provides requested meth-* crates and
checked faer borrowed views. Use exact compatible FP64 contiguous slice for
existing named limma v1, integer count-aware inference for sequencing; do not
flatten counts to M-values. Arrow validity, IEEE NaN,
masked/no-call/unmeasured/structural status and original observations remain
distinct. R SigDF/RGChannelSet, SummarizedExperiment/BSseq, Python AnnData/H5AD,
Arrow/Parquet and optional Zarr require actual axis/roundtrip/copy
qualification. Keep file-based exchange until direct link is qualified.
Per-observation precision weights are separately calibrated M-scale data, not
detection p or arbitrary posterior variance; current named v1 cannot consume
them. No implicit FFI, mandatory heavy dependency or scientific contract change.

## Local vocabulary rights and release checks

For [issue #580](https://github.com/edithatogo/rare-venomics/issues/580),
keep the [shared contract](https://github.com/edithatogo/repository-standards/issues/950)
with the producer. The existing local preflight accepts a caller-supplied
slice. It cannot verify a licence, authenticate a manifest or establish that
the slice is complete. Before using any SNOMED CT, LOINC or RxNorm slice,
the authorised local receiver must establish all of the following.

1. Before opening a file, verify current local access for the intended
   purpose and each contributing vocabulary, field and relationship.
   Check mapping rights independently of the source and target terms. Stop
   if a decision is missing, unclear, expired, withdrawn or excludes this
   use. Check again on reuse even when the content digest matches.
2. Match the producer's canonical source and release IDs, native code system,
   edition, exact revision and manifest SHA-256. Check the selected file
   roles, schema, byte lengths and digests. Preserve source version and
   mapping provenance separately. Identical bytes can have different terms.
3. Keep the original code, mapping evidence, date, domain, uncertainty
   and validity intervals in the authorised environment. Check term and
   relationship validity at the selected edition. Record the access
   decision time separately from the clinical event date.
4. Discovery metadata, Athena access and another project's licence confer
   no distribution right. Keep restricted codes, labels, mappings, private
   handles and local receipts off public services. Any eligible discovery
   record still needs its own approval through the existing publisher.

This contract grants no entitlement. The producer release, withdrawal
checks and independent consumer replays remain open. The selected public
[catalogue references](../tools/catalogue/README.md#curated-ontology-context)
supply no clinical vocabulary approval.
