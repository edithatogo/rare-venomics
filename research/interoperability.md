# Minimal cross-language interoperability contract

**Ponytail decision: approve** file-based Arrow/Parquet interchange for tabular metadata, provenance and results. Follow **Rust > Julia > Python > R** among suitable implementations; no language permanently owns a scientific stage. Julia/Bioconductor can remain reference or fallback methods while an existing Rust candidate is qualified. See [selection policy](language-dependency-triage.md).

1. When an admitted source is downloaded, preserve original GEO data files without conversion in local Bronze, with SHA256 and licence/access state. Public Bronze can contain source links/checksum manifests; it does not require mirroring participant files. Apply the separate [hosting and redistribution decision](resources-hosting-reuse.md) before any Hugging Face release.
2. Store sample, assay, ontology and feature annotations as typed Parquet. Use the chosen Polars/DataFusion/DuckDB route for local joins; do not maintain duplicate engines for the same stage. Record exact `study_id`, `sample_id`, `feature_id` and reference genome.
3. Keep methylation beta/M matrices as labelled dense or chunked matrices when appropriate; do not melt all CpGs to a gigantic long table simply to use Parquet.
4. Emit analytical effects and uncertainty as small stable Parquet outputs, with units and finite/missing semantics documented. Distinguish beta differences, M-value contrasts, ordinary coefficient SEs, moderated SEs and unscaled design factors. A field called `lfcSE` is not sufficient evidence of its meaning; see the [source audit](methylation-backend-audit.md).
5. Before using new language backends, **later** run one cross-language synthetic round trip, asserting same identifiers, order mapping, nulls, types, numbers and hashes. A file's read success alone is not numerical equivalence.
6. Prefer file-based process boundaries. Defer custom `extendr`/`jlrs`/`PyO3` bindings, in-process embedding and service APIs until profiling or failure isolation justify them.

**Practical metadata contract (proposal, not implemented):** study/accession, participant identity confidence, sample/assay IDs, tissue, batch, disease OMIM/MONDO ID, HPO evidence source, raw rights, provenance pointer, array version, reference genome, feature ID, M-value vs beta-value flag, adjusted effect estimates, uncertainty, originating model version.

**Lakehouse decision:** local Bronze / Silver / Gold logical folders and typed outputs are enough. No Delta, Iceberg, Fabric, Spark, Databricks, catalog service or streaming until actual collaboration, scale or lineage demands them.

**Precision decision:** qualify the actual production export and import path, not only an internal float64 test helper. SeSAMe2's compact beta and text exports have different precision from its R-comparison helper. Beta values near 0/1 can magnify rounding on conversion to M values; record clipping/offset rules and test effects, SEs and inferential tails after the full round trip. Arrow preserves a declared number type; it cannot restore information already rounded upstream.

## Replaceable backend decision

See [language-agnostic scientific backend qualification](backend-replacement-policy.md). Portability requires a **scientific contract** (estimand, controls, QC, numeric semantics, FDR, provenance), not a generic runtime plugin interface. The default orchestration is a small number of isolated command-line stages writing typed artifacts. Replacement from R or Julia by Rust is permitted only after exact-input numerical comparison, public cohort and simulation-based statistical qualification, and acceptable measured resource/deployment/maintenance costs. A speed advantage is not the only valid reason to select Rust. No such benchmark has yet been run.


## 7 December 2026 — standards selection and receiving boundaries

Owner direction: complete useful engineering before admitting scientific data.
Use domain-specific Silver contracts, a common identity/provenance discipline
and separately qualified exports; do not make every stream an OMOP database.
No new dependency, vocabulary download, external service or clinical row is
required for the current engineering increment.

| Boundary / owner | Selected direction and official source | Receiving rule |
|---|---|---|
| Clinical events, encounters, treatment and observations (V01) | [OMOP CDM 5.5](https://ohdsi.github.io/CommonDataModel/cdm55.html), [release announcement](https://forums.ohdsi.org/t/omop-cdm-v5-5-release/25881), [conventions](https://ohdsi.github.io/CommonDataModel/dataModelConventions.html) | A clinical export is a projection of an admitted, source-reconciled local event ledger; not the authoritative narrative or evidence store. Use released v5.5 DDL when an actual consumer exists; retain compatibility with supported v5.4 fields when needed. |
| Clinical terminology (V01/T01) | [OHDSI vocabularies](https://ohdsi.github.io/BookOfOhdsi-2ndEdition/representation/vocabularies.html); SNOMED CT, LOINC, RxNorm and standard units where supported | Retain original code/system/version and literal, exact mapping evidence, target domain, mapping date and uncertainty; require active Standard Concept and valid relationships from pinned, lawfully obtained Athena release. Do not invent IDs, equate local codes to US codes, or redistribute licensed vocabularies. Preserve Australian ICD-10-AM/ACHI and AR-DRG versions as source fields where actually recorded; no fabricated billing/diagnosis codes. |
| Rare disease phenotype and genotype (T01/T05/T06) | [GA4GH Phenopackets v2](https://phenopacket-schema.readthedocs.io/en/latest/schema.html), [VRS](https://vrs.ga4gh.org/en/latest/), source HGVS, MONDO/HPO/HGNC and original molecular classification | Export observed phenotypes, excluded findings, biosamples, interpretations and age/time precision only when supported. Never instantiate an individual phenotype from a disease annotation. Preserve assembly, accession/version, alleles, transcript and source classification; use validated variant normalisation, not ad hoc string matching. |
| Array/sequencing assay (T01/T07/T02/T03/T05) | [GEO MIAME/MINSEQE](https://www.ncbi.nlm.nih.gov/geo/info/MIAME.html), original IDAT/sequence formats, existing named matrix exchange | Preserve subject/specimen/aliquot/assay/repeat IDs, native controls, platform, probes, reference build, protocols, masks and QC; use existing UBERON/CL and selected annotation releases. Keep dense matrices out of OMOP; clinically reported discrete results may be projected separately if supported. |
| Clinical interoperability (conditional) | [HL7 FHIR R4 Genomics Reporting STU3](https://www.hl7.org/fhir/uv/genomics-reporting/general.html) | Use official profiles for exchange with an actual clinical system; not a new FHIR server or alternative analytical CDM. Validate a chosen profile/version and local terminology before use. |
| Animal and venom context (V02) | [Darwin Core](https://dwc.tdwg.org/terms/), [OBIS event/occurrence/eMoF](https://manual.obis.org/data_format.html) | Preserve event, taxon, organism, voucher, material sample, pool, collection and measurement separately; NCBI Taxonomy and WoRMS identifiers where verified. No creation of occurrence or individual animal from a BioSample accession alone; no inference of delivered venom from species-only evidence. |
| Provenance (T00/T09, all streams) | [W3C PROV](https://www.w3.org/TR/prov-o/) semantics | Existing source/derived artifact receipts act as entities, exact commands/runs as activities, responsible software/operator as agents. Link actual hashes and revisions; no RDF service or new provenance framework. |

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
receive the smallest useful ETL using version-pinned official DDL and vocabulary,
explicit field-level maps, keys/FKs, domain/standard/validity and unit/date
checks, missingness and loss audit, reproducible counts and
[Data Quality Dashboard](https://ohdsi.github.io/DataQualityDashboard/index.html)
where applicable. [DQD 2.9.0 release notes](https://github.com/OHDSI/DataQualityDashboard/blob/main/NEWS.md)
document v5.5 support (5 October 2026); do not assume every OHDSI tool supports
all new features. Synthetic routing does not establish CDM conformance.
No patient-level source, vocabulary archive, clinical text or CDM table is
downloaded, published or processed by this change.


### V01 — bounded vocabulary receiving preflight (2026-12-07)

The [OMOP vocabulary conventions](https://ohdsi.github.io/CommonDataModel/dataModelConventions.html) and [CDM 5.5 field definitions](https://ohdsi.github.io/CommonDataModel/cdm55.html) govern the selected mapping rows. The local `scripts/omop_vocabulary.py` preflight checks exact source vocabulary/code, release-date validity, explicit active Maps to relationships, target standard status and target domain. Multiple targets, Maps to value, inactive or missing concepts, inconsistent standard self-maps, and duplicate relationships remain explicitly held. An inactive source is conservatively held; historical replacement requires a separate reviewed rule. No implicit punctuation/case normalisation, fabricated concept ID, equivalence claim or one-to-many expansion is permitted. A release date is not a clinical event date.

For the existing `clinical_cdm_route.py` boundary, a candidate mapping's target domain may be supplied to the receiving rule only after source-code evidence and the complete, lawful vocabulary slice (including all matching concepts and outgoing mappings) are checked. A held mapping is not an invitation to use the source domain or invent an unknown code. The caller owns snapshot provenance and slice completeness. No actual Athena release, patient data, terminology service, CDM records or scientific inference is included. Composite mappings, units, numeric conversions, referential constraints and data quality checks against an admitted source remain distinct receiving work.

Development-container receipt: Python 3.13.5 / coverage 7.13.3; invented vocabulary fixtures only. Missing module and then malformed relationship IDs reproduced failures before implementation/fix. Final command: `PYTHONPATH=scripts python -m coverage run --branch --source=omop_vocabulary -m unittest discover -s scripts/tests -p test_omop_vocabulary.py -q`, then `python -m coverage report -m`. Nine tests passed; 67/67 statements and 26/26 branches in the selected module. Full exact-tree hosted checks, independent review and receiving-main verification remain required. No admission or qualification gate changes.
