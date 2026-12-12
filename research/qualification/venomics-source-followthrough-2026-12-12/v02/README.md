# V02 source-version follow-through, 12 December 2026

The archived Morbakka mitochondrial records have now been recovered and checked.
They rule out one proposed explanation for the article's chromosome-length
discrepancy: **PV987729.1 and PV987729.2 both contain 2,083 bases; the article's
Table 1 reports 702.** Retrieving the older sequence version does not reconcile
that difference. The exact five-animal Bothrops abundance source remains
unreceived, so its proposed biological comparison remains held.

This is source qualification under the existing V02 scope. It preserves the
earlier records and frozen results. It introduces no biological effect estimate,
functional sequence interpretation, experimental perturbation or new N1
admission. The [structured qualification](qualification.json),
[minimal source projection](metadata-projection.json) and
[actual access attempts](acquisition-attempts.json) distinguish observed facts
from remaining requirements.

## Resolved and held requirements

**Recover exact historical Morbakka versions.** PV987723.1, PV987728.1 and
PV987729.1 received; each version, sequence length and source digest checked.
Archived reference-version access resolved.

**Test whether a length revision explains chromosome 8.** Both retrieved
versions contain 2,083 bases, against 702 in the independently rereceived
article. That explanation is rejected for these versions; source discrepancy
remains.

**Check whether equal lengths establish identical sequences.** All three
`.1`/`.2` pairs have different sequence digests despite equal lengths. Exact
accession versions remain necessary.

**Check current records against the prior retained snapshot.** All three
current projections, including sequence digests, match the previous
eight-record snapshot. No current-source drift observed in these projected
fields.

**Look for newly deposited Bothrops abundance.** Entire current PRIDE response
is identical to the prior 61-file response. No additional quantitative export
appeared in that inventory.

**Recover published abundance supplements.** Publisher routes returned 403;
bounded, explicitly unconfirmed CDN candidates returned 404. Original accepted
abundance and its measurement contract remain required.

**Reconcile Morbakka voucher and collection date.** Both sequence versions
retain the previously conflicting GenBank values. Exact specimen alias and
date remain unresolved.

**Admit another animal comparison.** No new N0/N1 or source-method acceptance.
No new biological comparison is executed.

## Morbakka: exact versions rather than an assumed correction

The [historical NCBI response](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=PV987723.1,PV987728.1,PV987729.1&rettype=gb&retmode=text)
contains 13,531 bytes, SHA256
`1074b2c3bd4de4e9b84664ec9eede1608428136b84710696e10fc2d4026336e8`.
The [current-version response](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=PV987723.2,PV987728.2,PV987729.2&rettype=gb&retmode=text)
contains 13,533 bytes, SHA256
`ca39176bfff9953a6ce5760ca560b51030c3e0b8e87f2be6876d1bca254e51fe`.
The source itself records the replacements on 5 February 2026.

| Accession | Historical length | Current length |
| --- | ---: | ---: |
| PV987723 | 1,021 bp | 1,021 bp |
| PV987728 | 1,568 bp | 1,568 bp |
| PV987729 | 2,083 bp | 2,083 bp |

All three sequence digests differ across versions. PV987728's source label
changes from complete to partial. Neither PV987729 version matches the
article's 702 bp.

The original [article XML](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC13112870/fullTextXML)
was rereceived at its existing SHA256
`0a271143e128c75d351d862dd0280ddff501f3de5fee5f7a81e580d6a5197dca`.
The parser reconstructed all eight published lengths, totalling 16,608 bp.
This establishes a disagreement between named sources; it does not establish
which representation is biologically correct. An unrecorded intermediate
analysis or publication error remains possible and is not inferred as fact.
The existing article/BioSample versus GenBank voucher and date conflicts are
unchanged. These records remain one reported DNA-animal context, not new
independent animals or linked patient observations.

## Bothrops: the missing quantitative source remains specific

The [official PXD043541 file inventory](https://www.ebi.ac.uk/pride/ws/archive/v2/projects/PXD043541/files?pageSize=200&page=0)
is again 72,163 bytes with SHA256
`efe9dc937fef5705ff985afbf4330628ed197f20194050b1a4b79e60fbcb1b90`,
exactly matching the previous receipt. It contains 30 RAW, 30 SEARCH and one
FASTA object. The original 30 Comet search outputs remain search-engine hits;
unchanged inventory does not supply a validated protein-abundance export.

The original article and Crossref still direct the reader to the publisher.
The exact attempted routes and their failures are retained. The 404 responses
for unconfirmed CDN candidates establish failure of those attempted locations,
not absence of the supplementary tables. A mistakenly selected PRIDE endpoint
returned HTTP 200 with zero bytes; that response was rejected before the
correct, previously recorded provenance URL was used. HTTP status alone was
not accepted as source receipt.

The existing [conditional five-animal protocol](../../venomics-curation-2026-12-11/v02/next-comparison-protocol.md)
still supplies the next action: receive the accepted 2018 abundance export or
qualify an independently versioned accepted 2023 export, then freeze its actual
feature definitions and measurement semantics. Counting search hits does not
satisfy that requirement. No additional RAW acquisition, new patient linkage
or re-execution of the already completed fourteen-pair benchmark is warranted
by this source check.

## Replay and publication boundary

[qualify.py](qualify.py) is a small standard-library receiver for these five
exact source objects. It verifies every original byte length and SHA256 before
parsing; checks exact accession sets, record termination, sequence alphabet and
declared versus observed lengths; and emits only source identities and digests.
No network request is made by the receiver. Full provider responses, article
text, contacts and new sequence payloads are outside this public candidate.
The projection is labelled derived and cannot be mistaken for original bytes.

With the named originals in `SOURCE_DIRECTORY`, run from this directory:

```sh
python qualify.py SOURCE_DIRECTORY
python -m unittest -v test_qualify.py
```

`morbakka-prior-current.gb` is a byte-identical private working copy of the
already retained
[eight-record snapshot](../../venomics-curation-2026-12-11/v02/source-snapshots/Morbakka2026-GenBank-2026-12-11.gb).
All other exact source URLs and input identities are in the qualification
record. Three actual unit tests passed, covering a valid invented source and
four rejection cases: wrong version, truncation, duplicate version and length
mismatch. Actual source replay checked all five pinned objects (211,267 bytes),
and isolated Ruff lint passed. These local results do not claim the repository's
full native hook, Strict CI or receiving-main acceptance.

The existing NCBI public molecular-data terms and source attribution apply to
the reference metadata; the PRIDE source's recorded licence remains unchanged.
The article retains its own CC BY-NC 4.0 and publisher wording. No new article
redistribution, Hugging Face release, author contact or expanded scientific
permission is claimed. The source author performed these checks; independent
review and package receiving are recorded separately by the integrator.
