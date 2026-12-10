# T06 independent host-response originals

Preserve the original processed observations and series/GSM records for
[GSE248215](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE248215),
[GSE334138](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE334138),
[GSE287744](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE287744), and
[GSE92866](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE92866).
Attribute the source authors and accessions in the original records.

The
[NCBI public molecular-data policy](https://www.ncbi.nlm.nih.gov/home/about/policies/)
places no NCBI use/distribution restriction while retaining contributor
intellectual-property qualifications. No accession-specific Creative Commons
licence is asserted. Exact mutable metadata snapshots must match their whole
byte pins. These are storage-only inputs; no source script or model is executed.

- **GSE248215**: Source observations: Mouse muscle, 760 features and 20 assays;
  Limit before analysis: Sample organism is mouse despite a human platform
  label; normalized export has ten empty trailing fields; independent units and
  assay design require qualification.
- **GSE334138**: Source observations: Mouse skin, 51,826 features and 16 assays;
  Limit before analysis: Reported control collection dates differ from exposure
  dates; examine calendar/batch confounding.
- **GSE287744**: Source observations: Human iPSC-derived neural cells, 53,826
  features and 24 assays; Limit before analysis: Four source-reported donors
  recur across conditions; 24 assays are not 24 people; original bytes require
  lossless cp1252 decoding.
- **GSE92866**: Source observations: Human whole blood, 18,487 features and 59
  arrays; Limit before analysis: Includes paired pre-/post-immunotherapy
  participants and separate comparison groups; venom hypersensitivity is
  distinct from toxic envenomation.

No source supplies qualified germline genotype, natural-envenomation exposure
and clinical outcomes together. Biological replication, patient/specimen joins,
method qualification and N0/N1 remain separate. Existing VenomSeq, skin-study,
urinary-proteomics and CPIC releases are reused, not duplicated. An initial
GSE287744 UTF-8 parse failure is retained in the acquisition receipt; the
original gzip passed CRC and a lossless cp1252 round trip.
