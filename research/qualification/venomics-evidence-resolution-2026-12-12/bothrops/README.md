# Bothrops original quantitative source recovery

**12 December 2026 — WP-VENOMICS-EVIDENCE-04.** The original 2018 protein
abundance workbook has been recovered. Source qualification is implemented;
independent review and the proposed N1 admission remain pending. No biological
outcome analysis has been executed in this increment.

## What was recovered

The official publisher attachments for
[Amazonas et al., 2018](https://doi.org/10.1016/j.jprot.2018.03.032)
contain four supplementary figures followed by three workbooks. Earlier
candidate URLs covered the wrong attachment numbers or extensions. Reading the
received figures established the later workbook numbering. Failed candidate
URLs did not establish that the quantitative data were absent.

| Attachment | Source identity | Size in bytes |
| --- | --- | ---: |
| `mmc1.pdf` to `mmc4.pdf` | Supplementary Figures 1–4 | See source receipt |
| `mmc5.xlsx` | Supplementary Table 1: feature annotation | 76,278 |
| `mmc6.xlsx` | Supplementary Table 2: quantitative values | 37,208 |
| `mmc7.xlsx` | Supplementary Table 3: peptide observations | 1,540,760 |

[Sources and rights](sources.json) record each exact original URL, byte count,
SHA-256 and identified role. [Acquisition attempts](acquisition-attempts.json)
preserve successful and failed requests. The graphical supplements contain
binned displays; their symbols were not converted into numeric measurements.
Sequence columns in the annotation workbook were not exported or interpreted.

Table 2 has 152 unique feature rows, 16 source groups and four separate blocks
of five animal columns: RNA expected counts, RNA TMM-FPKM, normalized total
protein spectra and exclusive protein spectra. All 3,040 numeric cells are
present, finite and nonnegative. Table 1 and Table 2 have exactly the same
feature identifiers in the same order. The published exclusive-count block
includes 127 fractional values, all halves, among its 760 cells. The values
are retained exactly; their presence does not establish an averaging rule.

The [source replay](source-qc.json) records these structural checks and source
discrepancies. It does not contain a measurement matrix or biological effects.

## Animals, samples and technical repetitions

Table 2 identifies five source-reported individuals: ATXF24, ATXF30, ATXF31,
ATXO15 and ATXO16. These match the existing study-specific animal crosswalk.
The main article describes five adult females, individual venom samples and
replicate preparations whose digests were measured in triplicate. Its RNA
profile combines the two glands per animal; gland sampling followed venom
collection by four days. See the article's Sections 2.1–2.4, pages 61–62.

Table 3 contains ten labels spanning the same animal stems and Rep03/Rep04.
The later PRIDE deposit has six run records per animal stem. Neither those
ten technical labels nor the 30 deposited runs increase the biological count.
The [unit record](biological-units.json) preserves exact column coordinates,
earlier crosswalk hashes and the remaining limits. It adds no link to the
14 culprit animals in the separate clinical study.

The main article's Table 2 protein measurements came from its 2018
Mascot/X!Tandem/Scaffold workflow. The 2023 PRIDE metadata instead describes
PatternLab/Comet processing. The current PRIDE inventory remains 61 files;
the 62-entry ProteomeXchange inventory adds only `checksum.txt`. The
[inventory comparison](repository-inventory.json) uses newly received metadata
and checksum bytes. It does not claim a new download of all search files or
extend a deposit inventory into a claim that publisher tables do not exist.

## Resolved questions and retained source conflicts

| Question | Disposition |
| --- | --- |
| Original quantitative values available? | Resolved: complete Table 2 |
| Feature and animal-column identities? | Source axes reconciled |
| All source groups retained? | Yes: 152 features and 16 groups |
| Technical aggregation rule? | Unresolved; use published values directly |
| Table 3 sample caption? | Conflicts with article and observed labels |
| Table 3 acceptance and completeness? | Specific discrepancies retained |
| Population or clinical inference? | Not admitted by this source recovery |
| Original or complete-table redistribution? | Source-linked; not admitted |

The Table 3 caption describes pooled venoms from four habitats and 86
isoforms. Its actual workbook contains 94 feature sheets with individual-coded
technical labels. The article and Table 2 describe five individual samples
from two sites. An inherited caption from earlier pooled work is a plausible
explanation, but it has not been proved or silently corrected.

Table 3 also says that its peptide records show representative spectra.
Consequently, its 30,608 rows cannot serve as original exclusive spectral
counts. No aggregation formula was chosen because it appeared to fit values.
Thirty sheet names use an abbreviated metalloproteinase namespace; the
candidate naming reconciliation is explicit. Even after that reconciliation,
one of Table 2's 95 features with a positive exclusive value has no Table 3
sheet. Its measurement remains unchanged.

Finally, 25 Table 3 probability cells are at or below 0.99, while its caption
states a stricter threshold. Their exact source coordinates are recorded.
This is a literal source inconsistency, not an independently estimated false
discovery rate, and it does not justify selectively deleting Table 2 values.

These checks reject several tempting interpretations: search-hit rows as
abundance, peptide rows as complete spectrum counts, fractional values as raw
integer counts, and technical labels as independent animals. They leave a
coherent but qualified target: the complete source-reported Table 2 itself.

## Proposed finite benchmark

The [N0/N1 proposal](n0-n1-proposal.json) is a reviewable draft. It would use
every source feature and group to describe each published column, preserving
zeros and fractional values. Exclusive spectra are the primary measurement;
normalized total spectra remain a separately labelled measurement block.
Each group would be divided by the total of all features in that same column.
The three metalloproteinase classes would remain separate, without an extra
aggregate row that would count them twice.

The target is exact representation and arithmetic for five source-reported
columns. It supports no population, habitat, sex, genotype, potency or clinical
comparison. It contains no hypothesis test, confidence interval or invented
replicate uncertainty. Unknown original aggregation remains a limitation.
The source study already published these profiles; this is a reproducibility
benchmark, not independent biological replication or a new mechanism.

[Actual literature searches](literature-search.json) include the exact source,
107 paged overlap-query records, six preprint records, accession searches and
targeted primary comparators. A July 2026 individual-composition study was
identified and checked. Search coverage and targeted reading are distinguished
from exhaustive review; a zero-hit accession query is not evidence of novelty.

## Replaying the source check

The qualifier reuses the repository's received, hash-pinned ZIP/XML helpers
and Python standard library. It does not add a spreadsheet dependency or
replace a numerical backend. Place the three exact publisher workbooks outside
the checkout, retaining their complete original filenames. From this folder:

```sh
python qualify.py --source-root /path/to/bothrops-sources \
  --repo-root ../../../..
```

[Author validation](author-validation.json) compared all 3,040 numeric values
against the existing openpyxl 3.1.5 reader and checked rejection of an altered
copy of each workbook. This is source-parser validation; an independent
reviewer still needs to inspect the original bytes, unit interpretation,
complete measurement family and proposed N1 scope before execution.

## Rights and preservation

The publisher supplements were publicly downloadable without login. The
[publisher's end-user policy](https://www.elsevier.com/about/policies-and-standards/open-access-licenses)
supports noncommercial text/data mining where lawful access is obtained, while
limiting redistribution and adaptations. The general research-data policy
does not automatically license material published as article supplements.
PRIDE's accession-specific CC0 does not extend to these files, and the author
site limits its article reprints to personal use.

This increment therefore contains code, source identities, methodology and
quality metadata. Original supplements and complete extracted or adapted
measurement tables stay outside Git and public Hub storage. The proposed
local benchmark and any later public artifact require their respective
scientific and artifact-specific review. Existing historical qualification
records remain unchanged.
