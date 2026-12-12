# T06 additional source and design qualification

11 December 2026. This package acquires and qualifies additional originals.
It does not fit new biological effects. The source selection separates exact
originals, explicitly derived scientific metadata and private reference material.

## GSE248215: platform and scale clarified

The original [MDPI supplementary archive](https://mdpi-res.com/d_attachment/biomolecules/biomolecules-14-00278/article_deploy/biomolecules-14-00278-s001.zip)
is 2,199,496 bytes, SHA256
`8f8cc4e680f237e63a07ad221b4a38082e15a008fe5ff1f4b7db809e3a76b9bb`,
under the article's CC BY 4.0 licence. Table S1 supplies 760 endogenous and
10 internal-reference mouse probes. All 760 exported feature names map
without collision; all 770 probe records match the current vendor reference.
The vendor catalogue remains private reference material.

Table S2 contains 200 housekeeping measurements and explicitly labels the
expression export as log2 normalised. All 15,200 raw-count values match GEO
exactly; the 15,200 normalised values agree within 5e-9 of the workbook because
of export precision. Four negative log2 values are retained. Ten blank trailing
columns are padding, not additional assays. A separate sample-name list in
AB2:AB21 repeats the assay labels and lies outside the measurement rectangle.
Source GeneID missingness and combined-target probes remain explicit.

The supplement and QC figure show two controls. They do not explain the
Methods' 21 tissue blocks, establish a third control, identify the selected
five normalisers or supply full RCC/cartridge/lane records. The source-specific
panel supports mouse measurement, while the conflicting declared human
GPL31258 record is preserved. Other mouse-panel platform records are reference
comparisons, not silently substituted study annotations.

## GSE334138: stronger archive identity; biological design held

Sixteen GEO assays map one-to-one to 16 ENA experiments, runs and BioSamples
and to the independent NCBI SRA run table. Archive statistics support paired
150 bp sequencing. The cDNA-selection field does not settle the conflict
between GEO's small-RNA/CLC description and the paper's poly-A/HISAT2/featureCounts
Methods. All 16 SRA subject-ID/sex fields are blank; BioSamples do not supply
an animal-to-library selection or pooling map. Distinct library accessions do
not establish 16 independent mice.

The count matrix has 51,826 feature rows and 16 assay columns. Dates in the
source treatment descriptions align with group: 6 h/12 h on 25 June 2025,
24 h on 26 June and controls on 28 June. The structured BioSample collection-date
field itself is missing. Group plus date has rank 4 for 6 columns; each
exposure-control contrast is non-estimable after date adjustment. A 12 h minus
6 h library contrast is algebraically estimable, but its biological units,
processing provenance and time-of-day interpretation remain unqualified.
The 32 advertised FASTQs total 59,834,525,801 bytes; the preserved archive
index contains their URLs and provider MD5s. It does not claim acquired reads.

## GSE92866: a separate paired allergy question

All 59 original CEL files were acquired, totalling 117,520,824 bytes.
Independent recursive Calvin-header parsing confirms the physical PrimeView
platform and scan-day records. Five complete pairs were scanned on
22 January 2015 and six on 29 January 2015; each pair shares its scan day.
Adding scan day to the person-plus-visit design gives 22 rows, 13 columns and
rank 12, with the visit contrast still estimable. Day is nested within person,
so it is not a separately identifiable coefficient in that model.

This resolves scan-day allocation only. The post array was scanned earlier
in 9 of 11 pairs and later in 2; signed gaps range from -25.78 to +6.48 minutes.
Extraction, labelling, hybridisation, collection dates and within-day order
remain relevant uncertainties. The early-VIT and beekeeper arrays were scanned
separately in July 2016 and cannot supply missing visits. The paper's
12-person description remains distinct from the deposit's 11 complete pairs
and one unmatched post array.

All 18,487 matrix feature keys match GPL22841 BrainArray Entrez20 annotation,
and all 1,090,733 matrix values are finite. No blood-count value belongs to
the 22 paired assays. The separately frozen benchmark uses the provided
log2-RMA matrix to describe whole-blood temporal differences during VIT.
It does not estimate causal efficacy, natural-envenomation injury or
composition-adjusted expression.

## Exact sources, projections and exclusions

`source-proposal.json` identifies the selected 60 static originals already in
the root manifest, five additional exact article/supplement/archive snapshots,
four scientific GPL projections and the minimal 16-record BioSample projection.
`source-publication-proposal.json` binds the exact retained snapshots.
`receipt.json` binds the aggregate qualifications. Original person-labelled
scan/pair maps remain private.

The five exact snapshots are two CC BY 4.0 article XMLs, the PLoS study's
CC BY 4.0 supplement PDF and two public archive run indices. Four GPL SOFT
projections remove only contact-header lines; the complete scientific table
bytes remain unchanged. Their original and derived hashes, removal rules and
platform roles are in `source-projections/GPL-projection-provenance.json`.
Full GPL responses and BioSample service metadata remain private. The original
hashes are preserved with the derived scientific metadata.

Elsevier abstract metadata and the vendor catalogue are reference only.
The initial PMC supplement response was challenge HTML and is excluded;
the valid publisher ZIP is retained. No source script was executed. Earlier
source families, the neural-cell protocol and its results remain unchanged.
