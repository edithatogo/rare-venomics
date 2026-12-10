# V02 source feasibility: 29 November 2026

Status: bounded assessment and replay [accepted and
archived](../../archive/v02_source_feasibility_20261129/index.md). V02 remains
open. No clinical analysis or scientific data admission is recorded.

## Decision

Narrow continued work to public source and linkage qualification. Hold inference
about differences in human Irukandji severity between animal species or life
stages. The inspected sources do not establish sufficient independently
identified comparator groups with compatible, linked clinical outcomes. This
finding concerns the selected sources; it does not establish that suitable data
are absent elsewhere.

The candidate remains [V01 clinical source question
4](../v01-toxinology/spec.md). V01 owns the clinical analysis, with one N1
contract and one results receipt. V02 supplies the animal evidence and its
qualifications. Reference genomes, geographical categories and unknown
identifications cannot substitute for observed exposure groups.

## Assessment performed

The assessment checked primary publications, official bibliographic records and
animal BioSample metadata, while retaining the existing V01 source register as
authoritative for clinical access and overlap. It retrieved and hashed public
metadata responses and inspected published methods and source descriptions.
Patient rows and raw molecular files were not acquired, and no scientific
analysis was run.

The [source register](../../../research/registries/v02-source-feasibility.json)
records identifiers, measurement and linkage distinctions, missing inputs and
source locations. The [execution
receipt](../../../research/qualification/v02-source-feasibility-2026-11-29.json)
records requests, response hashes and access failures. This targeted assessment
supplies N0 inputs; it is not a completed systematic search or an N1 freeze.

The [later provenance
reconciliation](../../../research/qualification/v02-provenance-reconciliation-2026-11-29.md)
corrects the Alatina interpretation and adds a full-source refinement of two
existing V01 clinical reports. The original execution receipt is pinned to its
historical matrix; its response hashes and metadata projection remain unchanged.

The [offline metadata replay](../../../scripts/venomics_metadata.py) validates
four recorded provider responses against six PMIDs, one Crossref DOI and eight
BioSample identifiers. It preserves source hashes, leaves independent-animal
counts unknown and keeps scientific admission false. The execution receipt
distinguishes replay results from hosted integration checks.

The actual replay produced the committed [metadata
projection](../../../research/catalogue/v02/2026-11-29/metadata.json). Its eight
targeted test methods, formatting, linting and type checks passed on Python
3.15.2; branch-enabled targeted coverage was 99%. These results qualify the
bounded projection, not source rights or a scientific analysis.

To replay a received snapshot, place the four files named in the projection's
`source_files` list in a local response directory outside Git. The receipt lists
their retrieval URLs, byte counts and hashes. Use an existing output directory
and a new filename:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 \
  python scripts/venomics_metadata.py \
  --source-dir path/to/response-directory \
  --output path/to/new-projection.json
```

The command performs no network retrieval and refuses an existing output file.
Original responses are transient; later retrievals may have different bytes and
must receive their own dated receipt. The retained projection contains selected
metadata rather than the complete provider responses.

## Available evidence and limits

1. Source: [Huynh et al., PMID
   12492390](https://pubmed.ncbi.nlm.nih.gov/12492390/)

   Verified contribution: Blinded cnidome identification was matched to clinical
   findings. Thirty-nine samples were consistent with *Carukia barnesi*; the
   sole possible alternative remained ambiguous.

   Disposition for the first comparison: The study links skin material to
   clinical observations. The authors explicitly declined species-severity
   inference. No patient-linked animal life stage was established.

2. Source: [Carrette and Seymour, PMID
   23508658](https://pubmed.ncbi.nlm.nih.gov/23508658/)

   Verified contribution: Full Methods reports 347 envenomations in Cairns
   during 1995 to 2007, refining the earlier abstract-only unknown total.
   Outcomes include symptoms, physiological measures and treatment requirements.

   Disposition for the first comparison: Onshore, island and reef categories
   describe geography. Inspected methods do not establish independent species or
   life-stage labels. The total is not an independent cohort increment.

3. Source: [eAtlas: existing V01
   assessment](../../../research/qualification/v01-source-metadata-qc-2026-11-27.md)

   Verified contribution: Published dictionaries describe mixed sting/specimen
   records and fields including `SPECIES_NAME` and `NEMATO_SAMPLES`.

   Disposition for the first comparison: Field names do not establish completed
   identification or usable values. Original event bytes, overlap, clinical QC
   and applicable processing approval remain held. No event data were fetched
   here.

4. Source: [O'Hara et al., DOI
   10.1016/j.toxicon.2026.109305](https://doi.org/10.1016/j.toxicon.2026.109305)

   Verified contribution: Venom composition was compared between polyps and
   newly detached medusae across temperatures.

   Disposition for the first comparison: Animal context only; human severity and
   adult sting outcomes were not measured. Underlying data remain on request.
   Direct publisher access returned 403; indexed metadata does not qualify the
   files.

5. Source: [UQ DOI 10.14264/89cc2ac](https://doi.org/10.14264/89cc2ac)

   Verified contribution: Crossref identifies Cebrina Nolan's PhD thesis on
   *Chironex* and *Carukia* venom.

   Disposition for the first comparison: Correct the earlier genome-deposit
   label to thesis. Underlying molecular accessions, artifacts, biological units
   and reuse conditions remain unverified.

6. Source: [*Morbakka*,
   PRJNA494059](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA494059);
   [*Alatina*, PRJNA312373](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA312373)

   Verified contribution: *Morbakka* has assembly context and pooled
   developmental samples. *Alatina* is transcriptomic: four tissues from one
   female and a larval pool from different females.

   Disposition for the first comparison: Reference context, without paired human
   outcomes. BioSamples and experiments are not independent animal counts.
   Preserve pooling, shared provenance, reused material and the relevant
   *Alatina* annotation correction.

7. Source: [*Bothrops atrox*, DOI
   10.1371/journal.pntd.0008299](https://doi.org/10.1371/journal.pntd.0008299)

   Verified contribution: Fourteen selected culprit-venom/patient pairs provide
   a possible reproducibility benchmark; supporting files are listed.

   Disposition for the first comparison: Conditional benchmark with clinical
   observations. Files, identifiers, reuse and scientific suitability require
   admission. No paired animal genomes or delivered-dose measurement were
   established.

8. Source: [VenomSeq,
   GSE126575](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE126575)

   Verified contribution: Human IMR-32 cell responses to venoms from 25 species
   provide a possible experimental-response reference.

   Disposition for the first comparison: Cell-line observations cannot establish
   patient effects. Retain the existing V01/T06 source record; separate use
   requires a named consumer and qualification.

### Follow-up: identification and observation units

The [dated V01
refinement](../../../research/literature/2026-11-29-v01-identification-refinement.json)
preserves the earlier abstract-only receipt and records the inspected Methods
and Results. In [Thaikruea 2020](https://doi.org/10.5603/IMH.2020.0017), six of
19 reported cases were assigned to *Morbakka* at genus level; the Thai species
remained unidentified. Those observations cannot be assigned to the separate *M.
virulenta* reference genome. In [Thaikruea
2023](https://pubmed.ncbi.nlm.nih.gov/37251904/), single- and multiple-tentacle
groups are broad exposure categories. The pain tables count multiple pain
descriptions per case, with endpoint-specific denominators. Neither report
establishes a species or life-stage comparison for V01 question 4. Their
possible overlap remains unresolved.

## Consequences for study design

The clinical limitation is comparator identity. Comparing a confirmed species
with an unidentified group would primarily compare ascertainment and
uncertainty. It would not estimate a biological difference between species.
Geographical contrasts could support a different estimand, but require their own
justification and cannot inherit species labels.

The Cairns publications cover overlapping hospital periods. Exact event overlap
remains unresolved, so their reported counts cannot be pooled as independent
observations. Outcome compatibility also needs attention: testing intensity,
drug choice, timing and incomplete records can change apparent severity. A
within-species descriptive question is possible only if usable observations and
a worthwhile contribution beyond existing reports are established.

## Evidence required before clinical execution

Release the hold only for a specified comparison with:

- Event-linked identification, its method and uncertainty, and enough eligible
  comparator observations to support the estimand.
- A prespecified clinical endpoint with compatible definitions, measurement
  timing and explicit testing/missingness information.
- Resolved source/report overlap and appropriate handling of host
  characteristics, exposure context, treatment and access to care.
- Qualified animal inputs where consumed, applicable reuse, institutional and
  device evidence, selected-method acceptance and the single V01-owned N1
  freeze.

Public metadata work can continue without inventing the missing links. The
assessment required no new downloader, database, model adapter or analytical
framework. The archive records independent review and passing implementation and
receiving-main checks. The animal-evidence and shared clinical-results
milestones remain open.
