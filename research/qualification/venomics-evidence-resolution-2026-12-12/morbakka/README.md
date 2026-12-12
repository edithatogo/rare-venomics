# Morbakka reference and specimen reconciliation

This audit resolves the relationship between three deposited sequence versions
and establishes the public raw-read sample chain. It also rules out several
specific explanations for the chromosome 8 discrepancy. **It does not identify
the paper's exact 702 bp reference or reconcile the GenBank specimen alias and
collection date.** Those requirements remain open before a new comparison.

The [source inventory](sources.json) pins 22 original objects, including exact
reuse of earlier receipts. Originals remain outside Git. The fresh eight-record
GenBank response is byte-identical to the retained snapshot. The
[replay output](sequence-audit.json) contains derived lengths, source feature
locations, identifiers and hashes; it exports no sequence bases. The
[reference crosswalk](reference-context.json) separates the article's table,
tree, map, coverage figure, software citations and deposited annotations.

## What changed between accession versions

For every pair below, reversing and complementing the complete historical
sequence gives the current sequence exactly. Plain reversal and equality in
the original orientation both fail. Thus the different hashes in the
[prior qualification](../../venomics-source-followthrough-2026-12-12/v02/README.md)
reflect orientation changes; they are not evidence of nucleotide-content
differences between these exact versions.

| Versions | Length | Feature-coordinate result |
| --- | ---: | --- |
| PV987723.1 to .2 | 1,021 bp | Exact `rns` coordinate reversal |
| PV987728.1 to .2 | 1,568 bp | Both coding annotations also change |
| PV987729.1 to .2 | 2,083 bp | Exact `CYTB` coordinate reversal |

The `rns` interval moves from `18..911` to `complement(111..1004)`.
The `CYTB` interval moves from `complement(95..757)` to `1327..1989`.

Chromosome 7 must therefore retain its annotation version. Its `dnaB` endpoint
is `338..>1568`, one position beyond the orientation-only transformation
`338..>1567`; its deposited protein identifier is unchanged. Its `orf314`
annotation changes from 237 to 309 nominal coordinate positions, changes
strand/context, and changes protein version from `XYE63802.1` to `.2`.
The current record is labelled partial. Fuzzy coordinates describe the source
annotation; their nominal spans do not establish complete biological lengths.
These are annotation comparisons, with no functional reassignment.

## Chromosome 8: stronger exclusions, still no exact reference

The official PMC PDF and images match the provider's manifest checksums.
The [original paper](https://doi.org/10.1080/23802359.2026.2657115) confirms
702 bp and 61.3% AT in Table 1. This is not an XML-only transcription discrepancy.

The first seven deposited chromosome lengths and AT percentages agree with
Table 1 at its reported precision. Chromosome 8 differs in both fields:
2,083 bp and 64.3303% AT in both deposited orientations, against 702 bp and
61.3% in the paper. The published total is 16,608 bp; the deposited total is
17,989 bp. The 1,381 bp difference is entirely chromosome 8.

| Candidate | Actual observation | Disposition |
| --- | --- | --- |
| Sequence version | Both 2,083 bp | Rejected |
| CDS length | 663 bp, 62.8959% AT | Rejected |
| CDS plus 39 bases | 40 windows; AT 62.2507–62.9630% | Rejected |
| Transcript/amplicon | Genomic DNA, paired-end WGS | Unsupported |
| Terminal duplication | Exact inverted: 0 bp; direct: 1 bp | Unsupported |

All 40 windows include the complete annotated CDS. None also matches the
paper's 61.3% AT. Neither the GenBank source field nor the linked library
identifies a transcript or targeted amplicon. The terminal-repeat test is
limited to exact matches anchored at both deposited sequence ends.
It does not test imperfect or internal repeats.

Ten other 702 bp windows happen to match 61.3% AT after rounding. None includes
the full annotated CDS. These coincidences cannot identify the paper's sequence.
The article says no inverted terminal repeats were detected; our exact endpoint
check does not reproduce its repeat-finder analysis or establish biological
completeness.

## Reference contexts are now separated

The printed Figure 2 and its original image name only `PV987722`, `PV987724` and
`PV987725` as this study's references for the stated six-gene phylogeny. Their
current `.1` records contain the corresponding annotated features. Chromosome 8,
and the other two revised accessions, are absent from that stated subset.
The exact aligned/trimmed sequence matrix is still unreceived, so this is an
accession/context mapping, not validation of the published phylogenetic result.

The original Figure 3 is a genome map. Its chromosome 7 label `polB` differs
from the deposited `dnaB` label; no functional equivalence is asserted.
Its chromosome 8 label is `cob`, while GenBank uses `CYTB`. The article XML's
alternate descriptions of Figures 2 and 3 are swapped relative to the actual
images. The crosswalk uses the printed captions and images rather than that
misleading alternate text.

The already received Figure S1 remains an eight-panel coverage image, with no
raw depth arrays, accession versions, alignment file or exact reference FASTA.
Its displayed spans cannot supply the missing reference identity.

The methods name NOVOPlasty 4.3.1 and SPAdes 3.15.4; the GenBank assembly comment
also names Getorganelle 1.7.7.1. The crosswalk retains the article's separate
coverage, annotation and display software/version statements and citation
identifiers, including inconsistent version labels in two references. None of
the assembly or analysis software was executed, and no parameter/configuration
or reference-file hash was recovered.

## Sample identity and collection date

The actual NCBI records and ENA cross-check establish:

| Object | Source identifier |
| --- | --- |
| Run | `SRR34067441` |
| Experiment | `SRX29262482` |
| SRA sample | `SRS25522739` |
| BioSample and sample alias | `SAMN49478967`, `MJU-CUB-1` |
| Study and BioProject | `SRP593213`, `PRJNA1279356` |

The source describes adult tentacle DNA, genomic WGS and paired-end NovaSeq
6000 sequencing. Run metadata reports 36,301,919 spots and 10,890,575,700 bases.
These are provider-reported aggregates, not independently processed reads.
The article additionally associates the DNA alias `CUB-DNA-MV1` with
`MJU-CUB-1`. The GenBank voucher remains `MJU-CUB-MVDNA`, without an explicit
alias crosswalk in the inspected sources. A bounded exact BioSample search
returns no record for that voucher; this does not prove an alias cannot exist.

The [BioProject](https://www.ncbi.nlm.nih.gov/bioproject/PRJNA1279356)
description introduces another distinct source representation: **partial,
six chromosomes, 1,373–3,790 bp**. It does not provide those six sequences or an
intermediate-to-final mapping. It cannot be treated as the explanation for 702 bp.
The queried project-to-assembly endpoint returns no linked assembly identifiers.

The paper, BioSample and SRA sample give 23 March 2023; every inspected GenBank
record gives `22-Mar-2023`. Both date notations are valid under the
[GenBank source convention](https://submit.ncbi.nlm.nih.gov/help/genbank/source_modifiers)
and [BioSample attribute convention](https://www.ncbi.nlm.nih.gov/biosample/docs/attributes/).
Normalizing them preserves a one-calendar-day difference. These fields contain
no collection time or timezone that would justify shifting a date. Collector
attribution also differs; personal names are omitted from the new projection.

## Replay, controls and acceptance boundary

[audit.py](audit.py) reuses the frozen earlier GenBank receiver, checks every
original byte count and SHA256 before parsing, then checks sequence orientation,
all deposited feature locations, composition, bounded windows and sample links.
It uses only the standard library and does not access the network.
[test_audit.py](test_audit.py) contains six control groups, including changed
source bytes, a same-length base substitution, plain reversal, malformed/fuzzy
locations and positive direct/inverted-repeat controls. The
[qualification receipt](qualification.json) records the actual commands,
outcomes and an initial incorrect synthetic-window expectation that was repaired.

From the repository root, with the named originals in `SOURCE_DIRECTORY`:

```sh
audit_dir=research/qualification/venomics-evidence-resolution-2026-12-12
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  "$audit_dir/morbakka/audit.py" SOURCE_DIRECTORY
```

An exact 702 bp reference or primary correction, a reference-to-figure/table
mapping, and an explicit voucher/date reconciliation are still required for
the affected future comparison. No new animal, biological replication,
patient linkage, toxin function, biological result or scientific admission is
created by this audit. Earlier receipts and frozen results remain unchanged.
