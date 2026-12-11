# V02 source follow-up, 11 December 2026

## Completed preservation work

The additional Bothrops reference cohort is now available as 30 intact original
Comet search-output files: **288,572,511 bytes**. Every file matches the size and
SHA1 supplied independently by the PRIDE file API and original `checksum.txt`.
Local SHA256s are recorded. The checksum file brings the static release selection
to 31 objects and 288,579,838 bytes. No biological effects have been fitted.

Source: [PRIDE PXD043541](https://www.ebi.ac.uk/pride/archive/projects/PXD043541),
[project metadata](https://www.ebi.ac.uk/pride/ws/archive/v2/projects/PXD043541),
[original file directory](https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/).

The first ordinary GET returned HTTP 200 with only 8,455,784 of 9,815,398 expected
bytes. That object is quarantined and excluded. Normal HTTP byte-range retrieval
then produced complete files; every accepted range had the requested Content-Range
and length, and the concatenated result matched the source checksum. This is a
transport recovery, not a change to the originals.

The file index covers all 61 deposited files: 30 search outputs preserved here,
30 instrument RAW files indexed and deferred, and one sequence database indexed
and deferred. The full deposition is 16,325,647,616 bytes. Downloading those RAW
files is unnecessary for the current source-curation consumer.

## Actual animals and measurement units

| Published animal | PRIDE file token | RNA library stem | Published group |
|---|---|---|---|
| ATXO15 | ATX_O15 | BATXO15 | Oriximiná, north |
| ATXO16 | ATX_O16 | BATXO16 | Oriximiná, north |
| ATXF24 | ATX_F24 | BATXF24 | Tapajós National Forest, south |
| ATXF30 | ATX_F30 | BATXF30 | Tapajós National Forest, south |
| ATXF31 | ATX_F31 | BATXF31 | Tapajós National Forest, south |

These are five adult females, with two animals from the northern site and three
from the southern site. North is described as a recently cleared pasture and
south as national forest. Site, population and habitat are confounded. Each
animal has Rep03/Rep04 and Run01/Run02/Run03 file labels: six technical records,
not six animals. The nested labels are consistent with repeated preparations
and triplicate injections in the methods; the archive does not supply a separate
preparation/batch log.

The same five animals supplied ten gland libraries, two per animal. Published
analysis combines the two glands per snake. RNA was sampled four days after the
venom collection. The native D/E library codes are preserved; a literal
D/E-to-left/right dictionary has not been verified. All ten libraries share
BioSample SAMN03453198, whose generic Tapajós location does not represent the
paper's separate northern animals. The library names and explicit study mapping,
not BioSample alone, define the five source individuals.

These facts are from [Amazonas et al. 2018](https://doi.org/10.1016/j.jprot.2018.03.032)
and the [ten deposited SRA experiments](https://www.ncbi.nlm.nih.gov/sra/?term=SRP056745).
`animals.csv`, `assays.csv` and `rna-libraries.csv` provide exact mappings.

## What the new files measure

All 30 preserved files identify themselves as CometVersion 2021.01 rev. 0, with
2023 search timestamps and 20 tab-separated fields. They contain search-engine
hits, candidate ranks, scores, peptide mappings and source protein identifiers.
They are **not** a validated animal-by-protein abundance matrix. Counting rows,
protein-name occurrences or rank-one matches would not reproduce accepted protein
abundance or an identification FDR.

The original 2018 paper reports Mascot/X!Tandem/Scaffold processing and exclusive
spectral-count measurements. The 2023 deposition describes PatternLab/Comet
processing. These are distinct processing versions. The published Supplementary
Table 2/3 abundance exports have not been acquired in this follow-up; publisher,
publisher API and the tested public supplement location returned HTTP 403.
No claim of a missing or nonexistent supplement is made.

The next defensible biological comparison remains a descriptive, per-animal
profile benchmark using a verified accepted-abundance export. Its conditional
protocol is supplied separately. No geographic, habitat, sex or clinical effect
is qualified by these files alone.

## Relationship to the 14 clinical pairs

This is the five-animal reference cohort used by the later paired study for
identification context. It supplies **no additional clinical pairs**. Identical
numeric suffixes do not establish identity: reference ATXO15 or ATXF24 is not
culprit BATX15 or BATX24. Dataset-qualified animal IDs in these tables prevent an
accidental join. Neither the original study nor this archive supplies individual
DNA genotypes or patient records for these five snakes.

The 2018/2023 reference materials may support transparent feature/provenance
crosswalks after qualification. They cannot serve as an independent clinical
validation cohort or be merged into 19 patient–snake pairs. The reference library
was used in the later study, so shared identification context also needs to be
acknowledged in any comparison of the studies.

## Captive Control follow-up

The [current paired-study article](https://journals.plos.org/plosntds/article?id=10.1371/journal.pntd.0008299)
still describes a captive pool in Results and a single captive specimen in
Figure 3. The [Crossref record](https://api.crossref.org/works/10.1371/journal.pntd.0008299)
has a self-referential new-version entry dated 18 June 2020; it does not identify
control contributors or resolve the inconsistency. A bounded primary-source
correction search found no specific resolution. This is not proof that no
clarification exists. The Control remains excluded; this does not invalidate the
already completed 14-pair analysis that excluded it.

## Morbakka follow-up

Eight [SRA experiments in SRP164641](https://www.ncbi.nlm.nih.gov/sra/?term=SRP164641)
have now been mapped explicitly. Six genomic-library records all reference
SAMN10219777 / `Morbakka_jellyfish_3`, an adult male testis sample collected on
8 December 2014. The other records represent **one pool of seven whole juvenile
medusae** (SAMN10219779) and **one pool of fifteen whole polyps** (SAMN10219778),
collected from laboratory culture on different dates in 2015. The alias suffix 3
is a sample label, not a contributor count.

This identifies the deposited units but does not resolve the discrepancy between
the [article's three collected male specimens](https://www.nature.com/articles/s41559-019-0853-y)
and the [OIST single-male genome description](https://marinegenomics.oist.jp/morbakka_virulenta/viewer/info?project_id=70).
Neither six genomic libraries nor seven/fifteen contributors to single pools
provide independently measured animal replicates. A stage-effect comparison
would have one pool per stage and remains unqualified.

## Chironex follow-up

Two additional openly licensed article XMLs were accessed for specimen and reuse
curation. [Brinkman et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4445812/)
describes one RNA specimen and reanalysis of earlier 2012 MS data alongside new
technical fractionation. It does not establish new independent animal replication
for a between-animal contrast. [Firing the Sting](https://pmc.ncbi.nlm.nih.gov/articles/PMC4379534/)
uses plural collection wording but a single specimen for one preparation and no
complete individual-to-preparation map. No extraction-method effect or new
experiment is proposed. The full texts are source evidence, not additional
independent cohorts. Existing Alatina single-female/larval-pool constraints remain.

## Public package and private provenance

The public metadata projections are explicitly labelled as derived projections.
They omit contacts, unneeded protocols and mutable download counters, and retain
hashes of the exact original API responses held privately. They must not be
described as original response bytes. The static search outputs and checksum
file retain original bytes. No shared repository, frozen protocol or frozen first
result was edited by this source-research agent.
