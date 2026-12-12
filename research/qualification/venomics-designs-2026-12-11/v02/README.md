# V02 animal units and measurement qualification

11 December 2026. Source base: `d09702ba4de6bfa8e853c80622bd8f31a471a50e`.
This is source and design qualification, with a selected descriptive comparison.
It is not a fitted analysis, a frozen N1 protocol or completion of the parent
V02 track. The integrator owns milestone changes and independent review.

## Decision

Select **observed inter-individual venom spectral-profile variation in the
14 source-reported culprit *Bothrops atrox* snakes** as the first independent
animal comparison. Keep the target population restricted to this selected
series. Exclude the ambiguous Control column and all patient variables.
The source already describes variation, so this is a reproducibility and
measurement benchmark rather than a claim of a new biological mechanism.

There is enough biological replication to describe variation among the
14 physical snakes. There is no qualified animal sex, size, age, life-stage,
genotype or locality contrast in these files. In particular, **Gender and Age
in the article's Table 1 belong to patients**. They cannot be used as snake
covariates. The same 14 animals can support the separately specified joint
V01/V02 pilot; using them twice does not provide independent validation.

The [unit register](units.json) maps all 33 original objects to six source
groups representing five study/deposition contexts. The exact objects remain
at [the received Hugging Face revision](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/5d6bc611a16e39b061c670f60611a05a3b187afe).
Unknown contributors and metadata are retained as unknown, with their
consequences below. No source script was executed.

## Biological units that the acquired sources support

### Source: *Morbakka virulenta*, GCA_003991215.1

**Actual unit and replication:** One reference assembly. OIST describes DNA
from one male; the original Methods describe gonads from three males.
Individual contributions to the assembly are unresolved.

**Consequence:** Reference use; no individual or population comparison. Its
4,538 scaffolds are sequence records.

### Source: *Alatina alata*, GEUJ01 and 2016 supplements

**Actual unit and replication:** Four adult tissues from one female, plus one
pool of thousands of larvae from different females. Contributors and mixture
proportions of the pool are not individually resolved.

**Consequence:** Tissue and stage observations are descriptive. Four adult
tissues are not four animals; the larval pool is not thousands of independent
assay units.

### Source: *Alatina alata*, GCA_008930755.2

**Actual unit and replication:** One monoisolate whole-animal source, voucher
IRGN:RG_05287, collected in 2011.

**Consequence:** Different specimen/project from the April 2014 transcriptome.
No matched genotype-expression pair. The fragmented assembly is unsuitable for
confident gene-absence claims without further qualification.

### Source: *Chironex fleckeri*, 2012 proteome

**Actual unit and replication:** Nematocysts from excised tentacles of one
mature specimen near Weipa. Multiple fractions, peptides and identification
approaches describe that preparation.

**Consequence:** Single-animal reference; 61 FASTA entries are not biological
replicates. No population contrast or directly comparable abundance contrast
against an RNA resource.

### Source: *Bothrops atrox*, 2020

**Actual unit and replication:** Fourteen individually obtained culprit
venoms. Two LC-MS analyses per sample are technical replicates; S1 has one
aggregate profile per animal.

**Consequence:** A bounded descriptive comparison among 14 profiles is
supported. Assay and biological sources of variation cannot be separated with
this export.

### Source: *Bothrops* Control

**Actual unit and replication:** Results describe pooled captive venoms;
Figure 3 describes a single captive snake.

**Consequence:** Contributor identity remains unresolved. Exclude it from the
selected independent and linked comparisons. It is not a fifteenth independent
animal or a case-control group.

Sources: [Morbakka original Methods and data availability](https://doi.org/10.1038/s41559-019-0853-y),
[OIST project description](https://marinegenomics.oist.jp/morbakka_virulenta/viewer/info?project_id=70),
[Alatina original study](https://doi.org/10.1186/s12864-016-2944-3),
[Alatina BioSample](https://www.ncbi.nlm.nih.gov/biosample/SAMN08133470),
[Chironex original Methods](https://doi.org/10.1371/journal.pone.0047866), and
[Bothrops original study and supplements](https://doi.org/10.1371/journal.pntd.0008299).

The *Alatina* morphological voucher USNM 1248604 is a separately collected
female, not proof that the sequenced female was deposited under that voucher.
The 2016 study explicitly acknowledges absent biological replication and uses
a fixed dispersion for its exploratory expression analysis. Its selected
matrices therefore do not supply a new replicated experiment. The
[published erratum](https://doi.org/10.1186/s12864-016-3305-y) also restricts the
original opsin interpretation to two candidates, comp71410 and comp74136;
other original labels refer more broadly to rhodopsin-family GPCRs. Preserve
this correction with annotation reuse.

## Bothrops measurement contract and actual QC

The [replay receipt](qualification.json) binds complete original bytes,
the source manifest, the replay script and the existing shared reader. All
33 originals, totalling **916,021,439 bytes**, match the received SHA-256 hashes
and sizes. XLSX cells are read using the repository's bounded ZIP/XML reader.
Cached source values are retained; formulas are not evaluated.

### Field or source region: `BATX_3` through the 14 declared animal IDs

**Meaning and curation rule:** One source-reported snake and its venom
collection/profile. Retain exact source IDs and study namespace.

### Field or source region: `BBATX_5`

**Meaning and curation rule:** Explicit source typo in S1 row 4, column S, and
row 122, columns C and S. Map only this observed alias to `BATX_5`; do not use
fuzzy matching.

### Field or source region: S1 columns B:O

**Meaning and curation rule:** Normalised total spectral counts for the 14
individual profiles. These are not mass concentrations or venom dose.

### Field or source region: S1 columns R:AE

**Meaning and curation rule:** Normalised exclusive unique spectral counts for
the same 14 profiles. This is a second measurement representation, not another
cohort.

### Field or source region: S1 columns P and AF

**Meaning and curation rule:** Control; retain source bytes and exclude from
selected comparisons.

### Field or source region: S1 rows 123–135

**Meaning and curation rule:** Thirteen disjoint family/subclass summaries: 11
protein families with SVMP represented by classes I, II and III.

### Field or source region: S1 row 97

**Meaning and curation rule:** Redundant combined SVMP total. Do not add it to
the three subclass totals.

### Field or source region: S1 isoform labels

**Meaning and curation rule:** Retain source label; remove numeric
zero-padding only for the verified S2 worksheet join. Four single-copy rows
map explicitly to HYAL1, NGF1, NUC1 and PDE1.

### Field or source region: S2 workbook

**Meaning and curation rule:** Identification evidence, not correlation
results or new animals. Actual structure has Index plus **93** isoform sheets.
Its caption says 92; the caption is inconsistent with the bytes.

### Field or source region: A zero spectral count

**Meaning and curation rule:** No assigned signal under the original workflow;
neither missing data nor proof of biological absence.

### Field or source region: Source database of five snakes

**Meaning and curation rule:** Identification reference used by the original
study. It is not matched genomic information for the 14 culprit animals.

The replay verifies **93 unique isoform identities**, with exact agreement
between S1 and S2 after the declared zero-padding mapping. It checks the
complete family, without selecting the 27 prominent isoforms in article
Table 2. Each metric has 1,302 animal-by-isoform cells and 182
animal-by-family/subclass cells. There are no missing, negative or nonfinite
values in these selected source regions.

The per-animal family totals close to **6,000** for total spectra and **730**
for exclusive unique spectra. Summed isoform values match the corresponding
family rows within the prespecified `1e-9` numeric consistency tolerance.
The largest observed difference is below `8e-13`; this tolerance concerns
source arithmetic, not scientific equivalence or assay accuracy. The repeated
lower family table matches the individual source sums. Minor rounding in the
Control summaries is outside the selected comparison.

There are seven zero family/subclass cells for total spectra and two for
exclusive unique spectra. The corresponding complete isoform tables contain
551 and 403 zero cells. These measured differences mean the two representations
should remain separate; neither can silently replace the other.

The original workflow's identification thresholds are source-reported.
This qualification does not reconstruct raw spectra, establish independent
false-discovery rates or certify the underlying assay. S1 does not expose
separate technical-run measurements, so it cannot estimate technical variance.

## Selected prospective descriptive comparison

Question: **How variable are the observed family-level spectral profiles
among these 14 culprit snakes?**

The analysis unit is one snake profile. The primary representation uses all
11 families, combining the three SVMP subclasses exactly once. Secondary
resolution retains the 13 source family/subclass groups. Report every admitted
profile and family in the complete output family, including zeros. No
clinical severity, patient age, sex or outcome enters this animal-only route.

Convert each profile to its own closed spectral share by dividing by the
observed sum, after the source checks above. Label this quantity **share of
normalised spectral signal**, not venom mass fraction. Report per-family
median, interquartile range, range and count of zero observations. Use a
square-root-proportion distance, with no pseudocount, for a descriptive
between-profile summary:

\[
H(p,q)=\sqrt{\frac{1}{2}\sum_g(\sqrt{p_g}-\sqrt{q_g})^2}.
\]

This handles the observed zeros without inventing an undetected concentration.
The 91 pairwise distances are dependent summaries of **14** animals, not
91 biological replicates. A heatmap or distance summary is descriptive and
does not establish subtypes or a population clustering model. Repeat the
same complete summaries using exclusive unique spectra as a labelled
robustness representation; do not choose the representation yielding the
largest apparent difference. The source's selected Table 2 isoforms are
context, not the feature-selection rule.

No case-control hypothesis test, clinical prediction, multivariable model,
species comparison or gene-expression mechanism is proposed. Patient
ascertainment selected the snakes: the source excludes delayed/unavailable
material and dry bites. Consequently this is a selected series of measured
culprit venoms, not a random sample of the species. Size, sex, environment,
collection method, storage and measurement error remain possible explanations
for observed differences. The proposed output cannot apportion them.

Before execution, independently receive the specimen/measurement contract,
rerun the targeted N1 overlap check, freeze the complete descriptive family
and output definition, and qualify the small calculation against known
identical/disjoint/composition examples. No numerical model or descriptive
effect summary has been executed in this package. No fresh external
permission is invented for the already received public-use scope.

## N0 and attempted falsification

The [dated search receipt](n0-search.json) retains exact queries, provider
response identities, returned record IDs, incomplete pagination and primary
sources. The closest work is the original 2020 article using exactly these
measurements. Earlier individual, captive-longitudinal, habitat and
sex-comparison studies establish substantial existing work on this question.
The bounded searches do not establish that no later reanalysis exists.

Decision: **benchmark-only** for the animal descriptive increment; retain its
independent question and reuse the qualified source for the linked pilot.
There is no justified standalone novelty claim or independent-validation
claim. Publication evidence should be combined coherently with the larger
linked study if results later warrant it. Journal suitability and policies
are not submission approval.

Actual challenges and outcomes:

- Treating assembly scaffolds, transcripts, tissues, fractions or duplicate
  assays as animals fails the source unit checks. Each remains at its actual
  measurement level.
- Treating Table 1 Gender or Age as animal phenotype fails the source's
  clinical table definition. Those covariates are excluded.
- Taking the S2 caption's 92 at face value fails an exact S1/S2 identity
  census: both workbooks contain 93 distinct isoform identities.
- Adding SVMP total to its subclasses fails the intended disjoint family
  definition. The prospective calculation combines them once.
- Substituting relative abundance for absolute concentration fails the
  observed closures and measurement definition.
- Using Control to create a captive-versus-wild comparison fails its
  unresolved individual/pool description and lack of independent replicates.

The strongest competing explanation is that some observed variation reflects
technical or collection differences in a selected clinical series. The
design therefore reports observed spectral variation, with no genetic,
developmental, ecological or toxicity explanation attributed to it.

## Replay

Run from the repository root with the already received original-source folder:

```sh
python research/qualification/venomics-designs-2026-12-11/v02/qualify.py \
  --sources /path/to/acquisition/v02 \
  --out /tmp/v02-qualification.json
```

The replay includes negative checks for unfamiliar aliases, nonfinite and
negative measurements, and altered arithmetic identity. The actual execution
used Python 3.12.16 and succeeded. Repository integration, full strict/native
hook checks and independent scientific review belong to the integrator's
complete candidate receipt; this contribution does not claim them.
