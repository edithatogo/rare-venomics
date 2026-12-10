# V02 taxonomic-context reconciliation — 30 November 2026

Base `07569bab0a2253fedd9b4945af39b064f99d1c6b`. Follow the [previous accepted
provenance correction](v02-provenance-reconciliation-2026-11-29.md) and the
existing [nine-source register](../registries/v02-source-feasibility.json). The
first consumer is V02 animal-evidence qualification for V01 clinical question 4.
This is a source-context decision, not a scientific or clinical data receipt.

## Source checks

Connected PubMed executed the query `(Irukandji[tiab] OR Carukia[tiab] OR Malo
kingi[tiab] OR Alatina[tiab]) AND (sting*[tiab] OR envenomation[tiab]) AND
(identification[tiab] OR specimen[tiab] OR species[tiab] OR nematocyst*[tiab])`:
35/35 records, no next offset, no warnings, abstract and nested fields bounded.
Exact PMID 27820907, 11837877, 19409658 follow-up retrieved 3/3; no underlying
clinical records. This is a targeted comparator-source search, not N1 or a
comprehensive taxonomic survey.

[Lawley et al. 2016](https://www.journals.uchicago.edu/doi/10.1086/690095), PMID
27820907, PMCID PMC5599302, DOI 10.1086/690095, publisher online 7 November 2016
/ PubMed October 2016 issue. The [published article in
PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC5599302/) describes specimens
sampled at four geographic locations and concludes that the three historical
names below correspond to one species (Methods: Sampling and morphology;
Discussion/Systematics; Concluding Remarks). Other nominal species and
individual specimen identifications remain separate uncertainties. Retain
locality, source literal and voucher; do not equate geographically distinct
collections or measurements. No sequence or venom-file retrieval, licence
expansion or actual animal specimen mapping.

1. Original taxon label: [Alatina
   alata](https://www.marinespecies.org/aphia.php?id=289378&p=taxdetails)

   AphiaID: 289378

   Retrieved WoRMS disposition: accepted

   Mapping target: 289378

2. Original taxon label: [Alatina
   moseri](https://www.marinespecies.org/aphia.php?id=289382&p=taxdetails)

   AphiaID: 289382

   Retrieved WoRMS disposition: unaccepted junior synonym

   Mapping target: 289378

3. Original taxon label: [Alatina
   mordens](https://www.marinespecies.org/aphia.php?id=289381&p=taxdetails)

   AphiaID: 289381

   Retrieved WoRMS disposition: unaccepted synonym through A. moseri

   Mapping target: 289378

The WoRMS public name pages were inspected through indexed web retrieval; their
source citation dates for the two synonym pages are 27–28 September 2026. No
live API response/hash or future taxonomic stability is claimed. Retain
provider-specific original labels and check the accepted-name chain again if a
real new source uses these names. WoRMS page text is CC BY 4.0 as shown on the
moseri page; these are paraphrased factual mappings, not redistributed molecular
data. No inferred taxon identity for other named or unidentified organisms.

## Clinical boundary and disposition

[O'Reilly et al. 2001](https://pubmed.ncbi.nlm.nih.gov/11837877/), DOI
10.5694/j.1326-5377.2001.tb143765.x,
[publisher](https://www.mja.com.au/journal/2001/175/11/prospective-study-jellyfish-stings-tropical-australia-including-major-box),
17 December 2001 online. Abstract reports 40 ED presentations, 39 sampled;
microscopy detected no nematocysts in all four clinical Irukandji presentations.
The full publisher text requires access; do not infer a species or negative
species presence from failed detection. Its 1999–2000 Darwin recruitment period
sits within the [1990–2007 Northern Territory
series](https://pubmed.ncbi.nlm.nih.gov/19409658/); potential overlap is
unresolved, not demonstrated duplicate cases. Clinical records, outcome
reconciliation and source admission remain with V01; this is a source-level
handoff only.

Narrow/source-work/hold decision unchanged. The current taxonomy maps historical
synonyms, not actual specimens or culprits. Do not treat them as distinct
species or infer equivalent venom, biological independence, population effects
or any clinical mechanism from that mapping. No new repository, dependency,
metadata ingestion service, assay download, patient-level access, statistical
analysis, N1 freeze or release. The nine source objects and original archived
evidence are preserved; only the existing Alatina source's context and
amendments are extended. Scientific and device gates stay open. Structural
comparison verified in memory; full current-base repository verification and
independent review remain required before merge.
