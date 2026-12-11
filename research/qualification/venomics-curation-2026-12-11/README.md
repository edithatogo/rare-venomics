# Venomics source curation and the separate immunotherapy pilot

Date: 11 December 2026 (Australia/Brisbane). Work package:
`WP-VENOMICS-CURATION-02`. Starting main:
`9a2fdc8c91ea3e9e141748a4011129e5a47a37ea`.

This package continues source acquisition and qualification after the
[first bounded results](https://github.com/edithatogo/rare-venomics/blob/main/research/releases/2026-12-11-venomics-first-results/N2.md).
The clinical, animal and host-response streams remain independently usable.
Cross-stream work requires an explicit biological or clinical link. Shared
taxon names, numeric specimen suffixes and shared reference libraries do not
create that link.

## What has changed

| Stream | Additional completed work | Supported use | Remaining limit |
|---|---|---|---|
| V01 clinical and event sources | Private, protocol-bound eAtlas version/timing QC; catalogue provenance and mandatory accompanying terms preserved | Aggregate source quality and coverage description | Historical 2017 workbook is still unrecovered; source records are not unique patients or independent sting events |
| V01 Australian burden | Source-specific case-unit correction and exact AIHW/AVIP numerator reconciliation | Separate published aggregate burden questions | Different selectors and unresolved source discrepancies prevent a single pooled count |
| V02 five reference snakes | 30 complete Comet search files and original checksum manifest, with animal, gland-library, aliquot and run mapping | Provenance and measurement qualification | Accepted abundance tables remain inaccessible; search hits are not validated abundance estimates |
| V02 jellyfish references | Morbakka library/pool mapping, two Chironex article originals and an additional versioned Morbakka mitochondrial reference | Animal identification and reference provenance | Pooling, reused specimens and accession/version discrepancies limit biological comparisons |
| T06 mouse and human sources | Original mouse-study supplement, full VIT CEL acquisition and additional accession/platform/batch checks | Source-specific qualification; separate VIT paired descriptive benchmark | Mouse control/animal units, RNA protocol and batch questions remain source-specific |

The static acquisition selection contains 91 complete originals totalling
408,300,158 bytes: 31 PXD043541 files (288,579,838 bytes), 59 GSE92866 CEL files
(117,520,824 bytes) and the GSE248215 article supplement ZIP (2,199,496 bytes).
Small immutable metadata, labelled projections, source XML and GenBank snapshots are additional
manifest objects. Acquisition, repository delivery, scientific execution and
Hugging Face publication have separate receipts; a local acquisition does not
by itself establish remote publication.

## V01: clinical time, source records and Australian burden

The existing 116-patient cohort analysis remains frozen. Its 831 sample records
and 14,589 laboratory rows use patient units and relative clinical timing;
the cumulative-window comparison is a descriptive measure of observed flags,
not clinical recovery or a causal antivenom effect. This package does not
retrospectively alter its endpoints, thresholds or results.

The expanded eAtlas extract contains 1,081 records: 1,013 sting records,
61 specimen records and 7 salp records. All 265 keys in the historical service
extract occur in the expanded extract, which has 816 additional keys. This
establishes overlap of source keys, not equivalence of every field or
independence of events. Fifteen shared day fields and 122 shared clock fields
differ. All 15 changed days are marked inexact in the expanded extract;
117 clock changes replace a historical blank with a zero clock and an inexact
flag. A zero clock must therefore not be treated as a confirmed midnight event.

Among the expanded sting records, date precision is negative for 421 and
unknown for 592; time precision is negative for 712 and unknown for 301.
Blank flags are not affirmative evidence of precision. Calendar syntax checks
do not establish exact clinical timing. No row-level narratives, individual
dates, coordinates, demographic subgroups or stable row fingerprints are
selected for the public projection. The exact source acknowledgement,
disclaimer and accompanying metadata travel with the aggregate projection.
The expanded catalogue is an explicitly derived factual projection; its
nonessential geographic-extent geometry is omitted, while the full original
XML remains privately preserved with its source URL and hash.

The original `eAtlas_extract_event_20171018.xlsx` remains unrecovered. The
current historical catalogue points to the expanded archive, which contains
no original workbook. The larger source database includes unreleased material;
no attempt is made to infer it from the public extract. See the
[V01 source receipt](v01/source-evidence.json),
[aggregate projection](v01/eatlas-aggregate-projection.json) and
[source-bound administrative addendum](v01/administrative-unit-addendum.md).

For Australian burden, the AIHW unit is an estimated index injury
hospitalisation case under its episode-exclusion rules. It is not a raw
separation or a distinct person. AVIP uses its own acute-care and transfer
selection and describes public hospitals. Keep the two estimates separate.
The AIHW workbook's 2,173 poisoning/toxic-effect cases within its nominal
venomous-animal category and the live Table 8 total of 2,292 T63 cases within
all report-scope animal-contact causes answer different selection questions.
Their difference is not an identified error or a resolved subgroup.
The 2,293 narrative versus 2,292 table total, and 2,867 narrative versus
2,887 frozen workbook total, remain explicit source inconsistencies.
Source code labels are retained literally rather than silently recoded.

## V02: preserve the biological unit before choosing a comparison

PXD043541 maps to five adult female B. atrox reference animals. Two are from
the northern Oriximina context and three from the southern Tapajos context.
Each animal has two aliquot/replicate labels and three instrument runs per
label, giving 30 search files. These technical runs do not increase the
animal sample size. Ten D/E gland RNA libraries represent two glands from
each of the five animals; the source article combines glands for its analysis.
The single generic BioSample location cannot override the individual animal
origins in the article.

The acquired files are Comet 2021.01 search outputs with 2023 search timestamps.
The 2018 publication describes Mascot/X!Tandem/Scaffold and exclusive spectral
counts. Those are different measurement pipelines. The accepted supplementary
abundance tables have not been acquired. An initial truncated HTTP-200 object
was rejected; complete range-validated acquisitions match provider sizes,
PRIDE SHA1s and the original checksum manifest. The publisher remains unchanged
apart from reviewed exact source URLs; a later hosted full transfer must pass
the same size/hash checks before publication can be called complete.

The future animal comparison is therefore conditional: describe the five
animals first, and consider a small, explicitly exploratory two-versus-three
geographic contrast only after the actual quantitative export, feature
definition and animal aggregation are qualified. Geography and habitat are
confounded; technical replication cannot resolve that. These five reference
animals are not five additional patient-snake pairs. Numeric suffixes shared
with the separate 14-culprit study are insufficient for joining datasets.

The existing 14-pair Bothrops pilot remains the first linked animal–clinical
analysis. Its captive `Control` description still conflicts between a pool
and a single animal. The frozen pilot excludes it and retains the original
clinical-variable limits. The new reference files do not resolve that conflict.

For Morbakka, the eight older libraries include six genomic libraries from
one source-described adult male testis context, one pool of seven juvenile
medusae and one pool of 15 polyps. The article's three collected males and the
repository's single-male description remain unresolved. Chironex 2015 RNA and
earlier proteomic material reuse a specimen; the paper is not another
independent biological replicate.

An additional 2026 Morbakka mitochondrial source contains eight chromosome
records for one reported DNA-animal context. It is distinct from the older
Japanese reference. Its current GenBank voucher and collection date differ
from the article/BioSample; chromosome 8 is 2,083 bp in PV987729.2 versus
702 bp in the article table, and PV987728.2 is labelled partial. Preserve
accession versions and these discrepancies before any phylogenetic comparison.
No venom-function or sequence-effect analysis is run here.

See the [V02 qualification](v02/qualification.json),
[animal table](v02/animals.csv), [assay table](v02/assays.csv),
[comparison conditions](v02/next-comparison-protocol.md) and
[additional mitochondrial source](v02/morbakka-2026-mitogenome-qualification.json).

## T06: a separate, estimable descriptive pilot

The existing GSE287744 finite donor-response benchmark remains frozen.
GSE92866 is a separate bee-venom allergy/immunotherapy question. Eleven persons
have one pre-VIT and one 12-month post-VIT array. The remaining 37 arrays are
inventory only for this pilot: one unmatched post array, 12 healthy controls,
12 early-response samples from different people, and 12 beekeepers.

All 18,487 submitted feature keys map to the declared GPL22841/BrainArray
feature identifiers. The author matrix is already RMA on a log2 scale.
The proposed consumer uses it directly, with no second log transform,
normalisation, filtering, clipping or batch correction. Paired differences
receive equal person weights. Complete feature-level means, medians, ranges,
direction counts and aggregate leave-one-person-out sensitivity are retained.
No participant-labelled derived table is public, and there are no p-values,
FDR estimates, population confidence intervals or causal treatment claims.

All 11 pairs were scanned on the same day within person: five pairs on one
day and six on another. A person-plus-visit design has rank 12 with 10 residual
degrees of freedom. Adding scan day does not add independent information
because day is nested within person. The post array was scanned earlier in
nine pairs and later in two; sample collection, extraction, labelling and
hybridisation allocation remain incompletely described. Whole-blood cell
composition is not qualified. Pairing supports a descriptive within-person
contrast, not attribution to immunotherapy or separation from every technical
and biological change.

Fresh N0/N1 and actual independent numerical/source review precede an immutable
freeze. The [analysis specification](https://github.com/edithatogo/rare-venomics/blob/main/research/analyses/venomics-vit-pilot-2026-12-11/README.md)
and its exact protocol define execution. A 2024 published reuse was identified,
so the project makes a reproducibility/benchmark claim, not a novel discovery
or priority claim. The result milestone remains separate from source admission.

For GSE248215, the acquired original supplement resolves the platform as a
targeted mouse NanoString panel: the 760 exported features and 15,200 raw
values agree with the supplementary table; log2 values agree within source
rounding. The third control remains unexplained, and full RCC/spike-in data,
selected normalisers and cartridge/lane allocation remain missing. For
GSE334138, the 16 public accession records still do not establish animal IDs,
sex, pooling or selection, while collection date is confounded with group and
the mRNA/small-RNA descriptions conflict. Neither source advances to a new
biological contrast on the strength of extra metadata alone.

## Publication and execution boundaries

The eligible source selection uses the existing
[manifest publisher](https://github.com/edithatogo/rare-venomics/blob/main/research/releases/2026-12-11-venomics-curation/manifest.json).
Its legacy `source_repository` field remains the existing validated contract;
the actual code repository is `edithatogo/rare-venomics`. Source-specific
licences and qualifications are retained. There is no blanket relicensing.
Private event rows, person-labelled derived tables, raw contact-heavy metadata,
vendor reference material without a redistribution basis and restricted
article copies are not included.

The publisher extension adds 91 exact reviewed URLs and no transport or
authentication behaviour. The active metadata verifier's operational hash
advances to these independently reviewed bytes; its historical baseline hash
does not change. The older first-results freeze pins the entire historical
publisher file and therefore correctly rejects a replay from the modified
current tree. Reproduction of that frozen run uses its recorded immutable
source revision. Its original execution and published outputs remain valid.
The new VIT freeze pins the final new implementation separately.

The initial clean-base verification recorded 43 of 44 checks passing because
an interrupted setup left an incomplete limma checkout. The original failed
receipt is retained. A verified fetch and checkout of the already-pinned
dependency repaired the environment; the affected limma qualification then
passed. Final candidate and receiving-main verification are recorded separately,
without rewriting the baseline failure into a pass.

## Concrete information still needed from source custodians

These are prepared questions, not messages sent to anyone.

| Source | Required clarification or file | What it would unlock |
|---|---|---|
| Historical eAtlas | Exact 2017 workbook/version, record-identity and date/time precision definitions, terms for any further extract | Reconcile source versions and assess a valid event-level clinical question |
| Five-reference-snake study | Original accepted abundance tables, feature/identification filters and mapping from deposited 2023 searches to the published 2018 analysis | Freeze a supported five-animal descriptive comparison |
| 14-pair Bothrops study | Captive Control composition; original clinical variable dictionary, timing, ascertainment and missingness | Assess control eligibility and expand the linked pilot without inventing definitions |
| GSE248215 | Third-control identity and treatment, per-animal mapping, RCC/spike-ins, selected normalisers and cartridge/lane allocation | Determine an estimable mouse-response design |
| GSE334138 | Animal IDs, sex/pooling, selection, exact library protocol and group/date batch allocation | Resolve biological independence and design estimability |
| GSE92866 | Collection/extraction/labelling/hybridisation batches and paired blood-cell composition | Qualify stronger response modelling beyond the bounded paired description |
| Morbakka references | Specimen/pool aliases; 2026 voucher/date/collector and chromosome-version reconciliation | Qualify additional animal-reference comparisons |

No routine implementation decision requires user confirmation. Contacting
custodians is a separate external communication and has not been performed.
