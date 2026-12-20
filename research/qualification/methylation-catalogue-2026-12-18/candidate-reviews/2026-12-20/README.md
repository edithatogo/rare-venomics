# Reviewed methylation candidates — 20 December 2026

This is a later, metadata-only continuation of the 18 December catalogue review
under WP-RD-ORCHESTRATION-01. The original five qualification files in the parent
directory retain their original contents and observation date. This review adds
the ten accessions proposed by the owner to the existing reconciler; it does not
add them to the frozen 35-source catalogue or any release manifest.

## What this input establishes

[reviewed-candidates.json](reviewed-candidates.json) contains ten accession records
and 53 exact source-listed filenames. Source observations were made on
18 December; the canonical Hub directory check was made on 20 December at
`ad10e775599ae7c85226275ada3f26692ff28bec`. Nine canonical accession directories
were absent. GSE97362's directory was present. This is a bounded path observation,
not an exhaustive search for aliases or identical bytes elsewhere on the Hub.

Each record separates the measured assay, file layer, source update and
observation dates, metadata response SHA-256, advertised size, access, research
reuse, redistribution and scientific limits. Source metadata hashes identify GEO
SOFT responses or provider member-list responses. They do not identify the
measurement files. All `verified_payload_sha256` fields in this annotation are
null. GSE97362's previously qualified payload identity remains in the legacy
reconciliation and its exact release manifests.

| Accession | Correction preserved |
| --- | --- |
| GSE97362 | 235 source assays span CHARGE, Kabuki, variant-labelled diagnostic groups and controls. The existing selected-cohort decisions remain separate. |
| GSE104451 | 61 heterogeneous Silver-Russell/comparison records; the RAW archive lists platform references only. Beta, methylated/unmethylated signal and detection-P exports are separate files. |
| GSE52588 | 87 records comprise 29 Down syndrome subjects, 29 siblings and 29 mothers. Family correlation matters. The RAW archive contains reference files according to the provider list. |
| GSE64495 | Historical developmental syndrome X: five strict cases and one each of atypical Down and ring-X Turner, with family/control subjects. This is not metabolic syndrome X. |
| GSE111629 | 572 Parkinson's/control sample records but 571 provider-listed complete IDAT pairs. GSM3035420 lacks a listed raw pair. Full processed-matrix column coverage was not inspected. |
| GSE42861 | 689 rheumatoid arthritis/control records; 1,378 advertised IDAT channels. Pair identity/completeness was not independently qualified. Derived reuse in GSE207605 is recorded. |
| GSE106648 | 279 multiple sclerosis/control peripheral blood records. Signal matrices are present at the source; its RAW archive lists no IDATs. |
| GSE40279 | 656 adult blood records, not automatically a diagnosis-free independent control set. Prior programme reuse and GSE207605 overlap remain unresolved. |
| GSE36054 | 192 mixed labelled records, including Failed/dup labels. Only 134 have both age and sex; 58 lack them. Family grouping and overlap require qualification. |
| GSE207605 | 19 derived files with 2,374 age-selected CpGs and 11,910 reported source observations; zero new GEO sample records. These are not an independent full methylome control cohort. |

The six reference-only RAW archives are GSE104451, GSE52588, GSE64495,
GSE106648, GSE40279 and GSE36054. Equal advertised archive sizes do not establish
identical bytes.

## Reuse the existing reconciler

Pass the review explicitly on an authorised free hosted runner:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/methylation_catalogue_reconcile.py \
  --snapshot research/qualification/methylation-catalogue-2026-12-18/hub-observation.json \
  --candidate-review research/qualification/methylation-catalogue-2026-12-18/candidate-reviews/2026-12-20/reviewed-candidates.json \
  --out "$RUNNER_TEMP/methylation-candidate-reconciliation.json"
```

Schema version 1 is bounded to these exact ten accessions. GSE97362 is its
only annotation of an existing reconciled DNA-methylation accession. GSE207605
retains its derived age-feature classification and source-file overlap links;
a coordinated rewrite cannot turn it into a new full methylome. Additional
reviewed batches require their own explicit profile qualification.

The CLI validates and serializes the complete input before creating the exclusive output,
hashes the exact review bytes and appends a distinct `candidate_review` section.
The original accession set and intake plan are unchanged. A new CLI run truthfully
records the current script hash; it is not byte-identical to a report produced by
the older script.

Validation rejects transfer/admission authority, unknown payload identities
presented as verified, changed existing-object claims, invalid count denominators,
ambiguous metadata provenance, and a derivative represented as a new full
methylome. It performs no source fetch or publication. Candidate records never
enter `intake_plan`.

## Intake and remaining qualification

Use the existing exact-release intake planner and publisher when a finite set of
additional objects is actually qualified. For each selected file, bind the exact
source bytes, version, source-specific redistribution basis and approved release;
compare against an immutable Hub inventory. Existing logic skips exact matches
and same-content aliases, copies approved missing objects, and holds conflicting
or unqualified objects with reasons. No new downloader or publication route is
introduced here.

The nine unregistered accessions remain held for exact payload identity,
source-specific redistribution qualification and finite release selection.
Their source listings are public; this review does not invent a controlled-access
barrier. Scientific eligibility additionally depends on molecular/specimen
linkage, cohort overlap, QC, biological independence, platform/tissue compatibility,
design estimability and the existing study decisions.

The earlier expanded assessment also covers other genetic, acquired and exposure
conditions. It remains contextual evidence. The seven additional genetic
accessions GSE120428, GSE125367, GSE128801, GSE167230, GSE221644, GSE269416 and
GSE66552 are already registered and are not duplicated in this batch. Existing
venomics labels continue to distinguish explicit DNA methylation from expression,
chromatin marks and proteomics. This increment selects no additional venom
dataset for acquisition or mirroring.

## Evidence and receiving boundary

The exact original assessment is identified by filename and SHA-256 in the input.
Its current Library copy was read at version 0; small metadata observations from
that retained assessment were reused. Primary source URLs are recorded per
accession and file. The age-feature derivative is also documented by the
[original GP-age article](https://pmc.ncbi.nlm.nih.gov/articles/PMC10545910/).

[continuation.json](continuation.json) records scope, existing owners and the
source baseline. Actual independent review and hosted verification are recorded
separately when observed. Code qualification does not advance the parent
scientific milestones. PR443 owns concurrent package-record changes; this
continuation leaves those package files and its historical evidence repair alone.
