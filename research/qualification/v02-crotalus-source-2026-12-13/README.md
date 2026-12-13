# Nine-animal Crotalus source qualification

Date: 13 December 2026 (Australia/Brisbane).
Owner: `WP-V02-CROTALUS-SOURCE-01`; stream V02.

This package qualifies the source relationships for a separate published
western diamondback rattlesnake cohort. It adds a defensible source-reported
nine-animal cohort to the catalogue, with an executable specimen/assay
crosswalk. It adds no human clinical pair, biological result or novelty claim.
The existing 14-pair Bothrops study and its frozen results remain unchanged.

## Evidence and biological unit

The primary source is [Dowell and colleagues, PLOS ONE
2025](https://doi.org/10.1371/journal.pone.0319316). Its Methods and Results
explicitly describe individual venom from nine adult animals. The
[primary-paper assessment](paper-assessment.json) binds that interpretation to
the received article and section locators. Source tables alone had established
specimen labels; the [initial table-only
assessment](initial-table-only-assessment.json) retains that narrower historical
interpretation without rewriting its null animal count.

The wider source collection has a reported count discrepancy. It does not
expand the received nine-specimen peptide table. The evidence tier is
source-reported individuals. Physical animal-register verification, collection
event independence and genetic unrelatedness remain unverified; these are
explicit limitations, not automatic barriers to every bounded secondary use.

## Actual received relationships

The [pinned source contract](source-contract.json) binds three original tables,
their three provider metadata responses, and a separately reviewed private alias
file. The original misspelling in one provider filename is preserved.
The original source files and row-level projection remain private.

| Identity or relationship | Observed count |
| --- | ---: |
| Source specimen labels | 9 |
| Peptide-table rows | 2,955 |
| Specimens with a sequencing accession | 8 |
| Specimens with RNA / DNA / both | 7 / 8 / 7 |
| Specimens with no sequencing accession supplied | 1 |
| Unique sequencing runs | 27 |
| Unique BioSamples | 15 |
| Populated / unknown assay slots | 27 / 9 |
| Explicit reviewed specimen aliases | 3 |

| Assay column | Populated | Unknown |
| --- | ---: | ---: |
| RNA IsoSeq | 4 | 5 |
| RNA paired-end | 7 | 2 |
| DNA capture, first source column | 8 | 1 |
| DNA capture, second source column | 8 | 1 |

The [executed aggregate](crosswalk-summary.json) and
[execution receipt](execution-receipt.json) record the actual input and output
hashes. The [root transcription comparison](root-source-comparison.json)
checks all nine source rows, 36 assay slots and 27 run/BioSample pairs against
a separately derived source transcription. Root also owns the implementation;
the independent agent reviews are a distinct acceptance boundary.

Blank assay cells mean unknown or not supplied. They are neither negative
assays nor zero measurements. Multiple libraries and runs can share one
BioSample within the same specimen and material class. They do not create
additional animals. One specimen appears in the peptide table and accession
crosswalk but has no sequencing accession supplied. This does not invalidate
its source-reported individual proteomic observation.

## Executable contract

The narrow offline qualifier is
[`scripts/v02_crotalus_source.py`](../../../scripts/v02_crotalus_source.py).
It reuses the existing `venomics_metadata` bounded byte reader and strict JSON
parser. Python remains the existing source-IO and test owner; a new runtime,
generic ingestion framework or statistical port adds no capability here.

Before parsing, the qualifier checks expected SHA-256 and byte size for every
input. Provider metadata must identify the expected article, version, file,
download URL and MD5. The provider checksum supplements the expected SHA-256;
neither checksum supplies a license or authenticates a source independently.
The qualified provider snapshot has null license fields. Changed license
evidence requires a new reviewed contract.

The parser validates exact table headers and complete run membership. Explicit
aliases must be unambiguous, used and one-to-one; no integer conversion or
general zero padding is performed. The original identifiers, source row
locations and alias review remain in the private projection.

Run joins check specimen/library names, material class, assay strategy,
selection, layout and platform. BioSamples cannot cross specimens or material
classes. Instrument models are preserved, including both observed PacBio
models. Submission status is retained as a deposited value and does not prove
that an NCBI record is currently live.

Only `specimenID` and `geoID` are consumed from the peptide table. Measurement,
sequence, protein-assignment and coverage fields are not interpreted. Fresh
private output directories are required. Existing destinations and linked
paths are rejected. Late filesystem failure can leave a partial new directory;
it raises and does not produce a completed execution receipt. The final receipt
is renamed into place only after writing and permission setting succeed.

## Rights, publication and remaining work

The article's CC BY license does not establish redistribution permission for
the separate Figshare deposits. All three received provider records have null
license fields. This package uses source-linked Bronze: exact locations,
identities and aggregate qualification. Raw mirroring and public row-level
exports remain held. Null license metadata is an unresolved condition, not a
claim that research use is prohibited.

Only reviewed repository code, invented tests, aggregate/source metadata and
qualification evidence enter the existing trusted publisher. There is no new
uploader, workflow or scientific consumer. Private aliases, assay rows,
sequences and measurements are excluded from the public selection.

A later processed-value comparison needs its own N0/N1 and an exact measurement
contract: count field, row/feature grain, aggregation, repeated-cell handling,
and zero/non-detection/missingness semantics. Raw MS, technical replicate maps
and exact filtering thresholds become required when the chosen question
depends on them. They are not blanket prerequisites for this source package.
No toxin activity, causal effect or clinical linkage is inferred.
