# Bothrops: first linked V01/V02 pilot qualification

Assessment date: 11 December 2026, Australia/Brisbane. This is a source and
design qualification, with a prospective analysis protocol. No association has
been fitted and N1 is not yet frozen.

## Decision

Use the 14 directly linked animal–patient exposure pairs as the first shared
pilot. The original study already analysed venom–clinical associations, so this
is a reproducibility and uncertainty benchmark. It is not an independently
recruited validation cohort or a discovery of a new mechanism.

The external captive reference is excluded. Its biological identity remains
unresolved: the Results describe pooled venoms, whereas the Figure 3 caption
describes a single captive animal. Neither statement is silently preferred.
The analytical treatment is settled without inventing a biological resolution:
the reference contributes neither a fifteenth animal nor a clinical control,
and is not used for any new normalisation, a fold change, hypothesis testing
or an
estimate of population variability. A captive-versus-culprit comparison remains
held pending source clarification. This does not prevent the explicitly
narrowed comparison within the 14 paired cases.

The deposited spectra are already normalised by the source workflow. Excluding
the reference from a new calculation does not retrospectively qualify that
upstream normalisation or establish that its original processing was independent
of the reference.

## Original evidence and actual replay

The source is Moura-da-Silva et al., 2020,
[DOI
10.1371/journal.pntd.0008299](https://doi.org/10.1371/journal.pntd.0008299),
Methods, clinical Table 1, Results, Figure 3 and original supplements S1/S2.
The four acquired original objects match the received V02 manifest byte for
byte. Their exact hashes, aggregate checks and command are in
[qualification.json](qualification.json). Sources are retained at
[immutable Hugging Face revision
5d6bc61](https://huggingface.co/datasets/edithatogo/rare-omics-atlas/tree/5d6bc611a16e39b061c670f60611a05a3b187afe/bronze/venomics/bothrops-pairs).

The [replay](qualify.py) reads all 224 clinical cells: 16 variables across 14
source codes, with no empty cells. It matches the ordered clinical animal codes
to all four S1 axes, covering the two spectral metrics and their family tables.
An explicit source alias, `BBATX_5` to `BATX5`, is accepted only for that exact
label; zero padding and the documented underscore/space variants are also
normalised. Unknown aliases, duplicated codes, unknown clinical levels and
misaligned axes fail. Positive and malformed time/identifier checks run before
the real audit. No patient row is exported to Git or the public receipt.

The companion [V02 qualification](../v02/README.md) owns animal identity,
specimen and measurement semantics. Clinical Table 1 belongs to V01; these two
source responsibilities meet in this one joint protocol. The animal-only V02
benchmark and this joint pilot reuse the same 14 animals and cannot validate
each other independently.

## Unit and selection contract

The primary unit is one source-reported distinct patient, exposure and culprit
animal pair, keyed by the published snake code. The study reports 32 people who
brought the responsible snake, 16 exclusions related to the eight-hour
eligibility rule, and two further dry-bite exclusions, leaving 14 symptomatic
cases. Two instrument acquisitions per sample are technical replication, not
28 independent animals or patients. Source recruitment supports distinct cases;
no claim of genetic unrelatedness or probability sampling is made.

The eligibility descriptions also differ: Methods refer to living snakes or
animals killed less than eight hours before admission, while Results refer to
delay after the bite. The case flow is preserved, but the original eligibility
decision cannot be reconstructed from these public columns. The target
population is therefore this selected deposit, not all Manaus snakebites.

All 14 patient gender entries are male. Age spans 6–89 years and reported delay
from bite to assistance spans 40–390 minutes. Those are clinical covariates,
not animal phenotype. Animal sex, age, length, genotype, delivered venom dose,
individual antivenom dose/time and exact specimen collection time are not
available here. Post-bite collected venom is evidence about the culprit animal;
it is not a direct observation of the venom quantity or composition injected
into that patient.

## Clinical variables and permissible interpretations

- **Source variable:** Snake code

  **Curated interpretation:** Published link among clinical case, animal and
  measured venom

  **Disposition:** One-to-one source linkage; namespace separately from other
  studies

- **Source variable:** Gender

  **Curated interpretation:** Patient gender as recorded, all male

  **Disposition:** No sex contrast or adjustment possible

- **Source variable:** Age (years)

  **Curated interpretation:** Patient age in reported whole years

  **Disposition:** Descriptive covariate; no inference about animal age

- **Source variable:** Municipality

  **Curated interpretation:** Source place label

  **Disposition:** Coarse clinical context; not a verified animal collection
  coordinate

- **Source variable:** Anatomical site

  **Curated interpretation:** Source categorical bite site

  **Disposition:** Preserve `Foot/hand` as multisite; nine foot-only plus one
  mixed case explains the narrative total involving a foot

- **Source variable:** Time elapsed bite/assistance

  **Curated interpretation:** Source delay converted from literal hours/minutes
  to integer minutes

  **Disposition:** Assistance is not asserted to be antivenom administration or
  venom collection

- **Source variable:** Previous history of snakebite

  **Curated interpretation:** Reported yes/no history

  **Disposition:** Two yes and twelve no; not host genotype or measured immunity

- **Source variable:** Preadmission procedures

  **Curated interpretation:** No procedure versus tourniquet

  **Disposition:** Three tourniquets; indication, duration and other unrecorded
  care are unknown

- **Source variable:** Severity of envenomation

  **Curated interpretation:** Source ordinal grade: mild 1, moderate 2, severe 3

  **Disposition:** Counts 4/9/1; do not assume equal spacing or independence
  from its component clinical signs

- **Source variable:** Unclottable blood

  **Curated interpretation:** Recorded Lee–White-based binary observation at
  admission, 1 present and 0 absent

  **Disposition:** Eight present, six absent; primary candidate endpoint,
  labelled as source-reported

- **Source variable:** Edema

  **Curated interpretation:** Source ordinal grade 1/2/3

  **Disposition:** Counts 3/9/2; all cases have edema. Segment wording is
  ambiguous and raw extent is absent, so no reconstruction or numeric interval
  scale

- **Source variable:** Local bleeding

  **Curated interpretation:** Source binary clinical sign

  **Disposition:** Six present, eight absent; secondary descriptive endpoint

- **Source variable:** Local ecchymosis

  **Curated interpretation:** Source binary clinical sign

  **Disposition:** Three present; sparse secondary descriptive endpoint

- **Source variable:** Pain

  **Curated interpretation:** Source binary clinical sign

  **Disposition:** Thirteen present, one absent; no inferential screen in this
  pilot

- **Source variable:** Systemic hemorrhage

  **Curated interpretation:** Source binary clinical sign

  **Disposition:** One present; descriptive only

- **Source variable:** Blistering

  **Curated interpretation:** Source binary clinical sign

  **Disposition:** One present; descriptive only; individual onset time
  unavailable

- **Source variable:** Complications after 48 hours

  **Curated interpretation:** Mixed source categories, despite a binary footnote

  **Disposition:** Nine literal zeros and five nonzero cases; preserve
  categories and overlapping diagnoses; no claim that a new binary coding
  reproduces the authors' unpublished coding

Complication categories comprise one compartment syndrome, one abscess, one
cellulitis and two combined necrosis/abscess entries. Thus four infection cases,
two necrosis cases and five cases with any recorded complication are compatible;
the diagnoses are not mutually exclusive. A reproducible `any_complication`
projection uses literal `0` as absent and a recognised nonzero category as
present, retains the original category, and is explicitly our derivation.
The recorded `48 hours` does not supply exact onset or complete follow-up time.
The study reports that all patients were evaluated for at least 48 hours;
individual observation schedules and the complete duration are not deposited.

The cited Lee–White diagnostic study
([Brito Sousa et al., 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC5953394/))
describes a bedside clotting measure distinct from the 20-minute whole-blood
clotting test and from a laboratory fibrinogen diagnosis. It studied a different
2014–2016 cohort. Its protocol cannot backfill missing per-case clotting times,
fibrinogen concentrations, laboratory validation or an exact cutoff into this
2017 dataset. Preserve the source binary; do not relabel it as independently
confirmed venom-induced consumption coagulopathy or infer treatment response.

## Prospective shared analysis boundary

The selected question is: **among these 14 linked cases, how reproducible and
precise are associations between the source-defined venom spectral-family
profiles and recorded unclottable blood at admission?**

The following is the proposed N1 content, not a retrospective claim of a
completed freeze:

1. Use all 14 pairs and all 13 non-overlapping source family/subclass groups
   (11 families, with SVMP split into I/II/III). Use the source-normalised total
   spectral metric for the family analysis. Preserve the exclusive-unique
   metric as a different measurement and do not substitute it silently.
2. Compare the eight source-positive with the six source-negative cases in
   separate, prespecified rank-based descriptive associations. The full primary
   family contains 13 comparisons, including null or non-estimable entries.
   These are dependent components of closed spectral measurements, not 13
   independent concentrations, independent animals or causal predictors.
3. If inference is later admitted, qualify a tie-aware exact conditional
   permutation implementation against an independent numerical reference.
   There are 3,003 allocations with the observed 8/6 group sizes. Specify the
   statistic and two-sided extremeness rule before execution. Any probability
   statement depends on the stated exchangeability assumptions; this
   observational design does not establish random exposure or absence of
   confounding. Apply a predeclared Holm correction over all 13 comparisons.
4. Retain all 14 leave-one-pair sensitivity runs for every primary comparison,
   not only influential cases selected after seeing results. Never select
   isoforms from the published significant table and call that independent
   confirmation. No train/test split or predictive classifier is supportable
   as independent validation here.
5. Report the remaining clinical variables and their missing/ambiguous
   definitions as a descriptive secondary register. No inferential search over
   singleton outcomes or post-48-hour complications is part of this first
   protocol. A later change requires an explicit new protocol, not silent
   expansion of the current family.
6. Treat differences as exploratory associations in this selected cohort.
   Unmeasured delivered dose, patient biology, access delay, tourniquet use,
   venom collection route and technical effects are competing explanations.
   No multivariable causal adjustment, antivenom-effectiveness comparison,
   clinical predictor or animal-genotype conclusion follows from these data.

The remaining pre-fit conditions are independent acceptance of the clinical
dictionary and V02 measurement receipt; exact N1 refresh/freeze; and
qualification
of the actual chosen statistical implementation. A source reply is necessary
only for a question that uses the ambiguous captive reference or attempts to
reconstruct missing original protocol details. No author message has been sent.

## Novelty and manuscript disposition

The [dated search receipt](searches.json) records targeted article/DOI,
correction, reanalysis and preprint searches. The original publication already
reports Spearman associations and a relaxed 90% confidence convention. A new
execution is therefore a reproducibility benchmark with complete-family,
definition and uncertainty checks. The bounded search did not identify an
indexed correction resolving the captive reference; it does not prove that no
clarification or reuse exists.

Provisional reporting home is the repository's joint reproducibility report.
A standalone manuscript is conditional on a substantive result at N2; the
original journal is context, not a promise of novelty or publication. Retain
unresolved source disagreements and null findings. No journal submission or
new experiment is authorised by this qualification.
