# MuseumVenomics source qualification — 15 December 2026

The exact MuseumVenomics `v1.0.0` archive is now received. Its eight files match
the pinned author Git tree, and a bounded metadata replay reconciles the study
summary's sample labels, documented omissions and five authored pairs. This
qualifies source identity and record coverage. It supplies no new biological
result or independent-animal count.

The [archive receipt](archive-qualification.json) records the actual acquisition,
file identities and metadata checks. The earlier [assessment](assessment.json)
remains unchanged: its unreceived-payload statements describe the preceding
metadata-only review. The owner subsequently authorised this exact archive and
its sample/exclusion qualification while retaining the limits on biological
analyses, contact, publication and merging.

## Exact source and provenance

| Link | Verified identity |
| --- | --- |
| [Final publication][paper] | DOI `10.1111/2041-210x.70457`, published 7 December 2026 |
| Versioned archive | DOI `10.5281/zenodo.24184640`, release `v1.0.0` |
| Archive concept | DOI `10.5281/zenodo.24184639` (all versions) |
| Author commit | `44f7965fc77f019da1f3cba59ebb2effec3739c9` |
| Author Git tree | `14f0f80fcf197daeefd0b44aaf047deb7e0b095b` |
| Received ZIP | 556,010 bytes; MD5 `58a6689ac0e94f601fb0e406173e2452` |
| Documentation | [README][author-readme] and [CC0 licence][author-licence] |

The ZIP SHA-256 is
`3d71fd5471ad502aa14682f8f6162aa82fc5215a4d1b90e084a5d2959bb26b15`.
Its measured MD5 equals the [Zenodo record][zenodo] checksum. The nine ZIP
entries comprise one directory and eight regular files. Bounded reads,
CRC checks, member-path checks and Git blob comparisons passed for every file.
The receipt retains each member's byte count, SHA-256 and Git blob identity.
Source files remain outside Git; this package contains code, documentation and
qualification evidence.

Zenodo and [DataCite][datacite] record CC0 for the archive. The article's own
licence remains separate. The README still has an archive DOI placeholder and
raw-data accession `PXDXXXXXX`; the publisher and versioned archive establish
the route above, but the raw-data accession remains unresolved.

## What was inspected

The replay reads CSV structure and an explicit set of identity, taxonomy,
preparation and literature-reference fields. It does not interpret numeric
measurements, protein annotations, sequences, dates, lengths or biological
activity. Author R code was inspected for declared pairs, exclusions and
data-handling semantics; it was not executed.

| File | Structure | Identity observations |
| --- | --- | --- |
| `SummaryResults_ThisStudy.csv` | 92 rows, 36 columns | 92 unique sample labels |
| `MassSpecData.csv` | 100 rows, 7,649 columns | Seven annotation rows, then 93 uniquely labelled samples |
| `PublishedProteomes.csv` | 413 rows, 60 columns | 413 unique profile labels; 182 distinct publication-reference strings |

The seven leading MassSpec rows are `Protein`, `Family`, `Group`, `Subgroup`,
`Function`, `Notes` and `UniProt_ID`. They are annotations, not extra samples.
In the literature file, every collection-field value equals its `Reference`
value. Those repeated publication labels cannot establish animal identity.

## Sample labels and exclusions reconcile

Matching the full study `Sample` string to the full MassSpec `Fasta headers`
string gives **84 shared labels, nine MassSpec-only labels and eight
summary-only labels**. All labels are unique within each file. The exact set
relationship is therefore **93 − 9 + 8 = 92**. It verifies record coverage, not
numerical derivation of the summary.

The nine absent summary labels are exactly the [README omissions][author-readme]:
`DEVC_015`, `DEVC_016`, `DEVC_020_g`, `DEVC_021_g`, `DEVC_048`, `DEVC_054`,
`DEVC_087`, `DEVC_095` and `DEVC_096`. The README identifies `015` as a labelling
error, describes low content and/or divergence collectively for six records,
and replaces the two `_g` records with the corresponding `_v` records from the
same glands. The metadata does not allocate individual threshold-failure
reasons to the six records.
This reconciles the omitted identifiers, not the publisher's conflicting
five-versus-nine below-threshold descriptions.

The retained `DEVC_020_v` and `DEVC_021_v` records occur in both tables.
Their source form is still `FrozenEthanolGland`, as it is for the omitted `_g`
records. The replay preserves these suffixes and forms; it does not recode
`_v` as `MilkedVenom` or independently verify the physical same-gland claim.

### Five authored pairs

Each pair member matches exactly one summary record under the [author's
selector][author-code]. The matched taxon and preparation labels agree with
the declared venom/gland roles.

| Authored taxon | Venom ID | Gland ID | Present in MassSpec |
| --- | --- | --- | --- |
| *Pseudechis australis* | `DEVC_145` | `DEVC_146` | Both |
| *Agkistrodon contortrix* | `DEVC_331` | `DEVC_333` | Neither |
| *Agkistrodon piscivorus* | `DEVC_319` | `DEVC_321` | Neither |
| *Crotalus atrox* | `DEVC_328` | `DEVC_330` | Neither |
| *Sistrurus miliarius* | `DEVC_310` | `DEVC_312` | Neither |

The four viper pairs are exactly the eight summary-only records. Their
upstream measurement provenance is unresolved within these archived tables;
this does not establish that their underlying data are unavailable elsewhere.
Same-individual pairing remains an author assertion supported by consistent
metadata, without an independently verified universal animal identifier.

The four viper gland identifiers also match the source's age-analysis
exclusions. They remain in the summary; this is an analysis-specific exclusion,
not a global deletion. Likewise, the exact literature label
`Vanuopadath et al. 2022` occurs once and is excluded only from the stated PCA
comparison, while the source retains it for other displays.

## Counts and discrepancies remain visible

Three shared records (`023`, `103`, `105`) use `stephensi` in MassSpec and
`stephensii` in the summary. The `146` collection identifier has two internal
spaces in MassSpec and one in the summary. These four differences are retained
literally. A collection-string join would therefore recover 83 shared keys,
whereas the full sample-label join recovers 84.

The conflicting manuscript taxon splits occur in different metadata selections:

| Summary selection | Rows | Literal taxon labels | Elapidae / Viperidae labels |
| --- | --- | --- | --- |
| All records | 92 | 42 | 34 / 8 |
| `PreservedFixedGland` only | 55 | 33 | 29 / 4 |
| Both gland-coded forms | 60 | 38 | 31 / 7 |
| Exact sample-label matches to MassSpec, all forms | 84 | 38 | 34 / 4 |

These are counts of source strings, not independently validated species.
Locating both 31/7 and 34/4 does not identify the authors' intended denominator
or reconcile their statement about 61 preserved snakes. The 84 shared rows
include milked venom, and the 60 gland-coded rows include five
`FrozenEthanolGland` records. No subfamily field establishes Hydrophiinae.

The literature file also has two different literal key granularities: 220
`Species2` strings and 204 `Genus + Species` strings, differing on 44 rows.
The replay applies no synonym resolution or taxonomic correction.

Several questions require evidence beyond this metadata qualification:

- The inspected metadata and documentation do not establish a universal animal,
  pooling or independent-replicate identifier. Sample counts and five authored
  pairs do not resolve the wider animal denominator.
- The inspected eight-file tree has no separate specimen table, exclusion
  ledger or upstream Python build script. The publisher mentions a Python
  transformation; its complete protein-to-summary construction is not present
  in this version. External supplements were not acquired in this pass.
- The author R code replaces selected missing values with zero. That
  implementation does not reconcile the README's unreported literature entries
  with the publisher's broader description of blanks. The replay leaves values
  untouched and evaluates no biological missingness.
- The code's species/genus comparison predicates do not require every
  comparator to be a gland. They cannot establish that every possible
  comparison is gland–venom or between independent animals.

## Replay and evidence boundary

The source-specific [offline adapter][replay] reuses the existing checked-file
and strict CSV readers. It accepts only the pinned archive and performs no
network request, author-code execution or measurement analysis. Run from the
repository root, with a fresh output path:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/v02_museumvenomics_archive.py \
  --archive /absolute/path/MuseumVenomics-v1.0.0.zip \
  --output /absolute/path/qualification.json
```

The [committed receipt](archive-qualification.json) combines that computed
qualification with the actual acquisition, declared authority and static source
review. It binds the replay and shared helper hashes, runtime, member identities
and inspected fields. It does not contain a full specimen table. Synthetic
regressions exercise malformed inputs, archive integrity, row roles, matching
ambiguity and exclusion scope within the existing test suite.

## Scientific disposition and other source gaps

The N0 decision remains **benchmark-only**. The paper already addresses
preservation and gland–venom questions. This source qualification makes a later
processed-output benchmark more concrete, but supplies no N1 freeze, analysis
admission, new biological effect or standalone manuscript. An unresolved raw
accession need not block a question that uses only qualified processed outputs.

The received [Bothrops Table 2 reconstruction][scientific-use] and
[V02 curation][curation] retain their accepted finite scopes. The earlier
[source catalogue](../v02-data-inclusion-2026-12-14/README.md) remains a dated
inventory; this receipt supplies the subsequent MuseumVenomics acquisition.
Missing clinical linkage does not block the independent animal route.

The [Morbakka Crossmark record][crossmark] was observed as current, with no
listed update. That publication-status observation supplies no resolution of
the exact chromosome-8 reference, voucher aliases or collection date. The
Crotalus export identity, row key, aggregation, coverage mapping and missingness
definitions also remain unresolved. Their dated searches and limitations are
preserved in the original assessment; absence from those searches is not proof
that further documentation does not exist.

## Delivery

`WP-V02-SOURCE-ROUTE-01` owns this increment in draft PR276. The
[prior receiving record](prior-semantics-receiving.json) reconciles PR275 and
releases the completed `WP-V02-SOURCE-SEMANTICS-01` reservations within the same
package, following [workflow §5][workflow].

Current-use rights remain owner-confirmed, with provider terms recorded
separately. The later authorisation is specific to this archive qualification;
biological analyses, experiments, clinical-linkage extension, contact,
publication, access changes and merging remain excluded. Candidate reviews and
hosted verification belong in the PR evidence and do not confer scientific
admission. Prose was edited directly; Authentext was unavailable and was not run.

[paper]: https://besjournals.onlinelibrary.wiley.com/doi/10.1111/2041-210x.70457
[zenodo]: https://zenodo.org/api/records/24184640
[datacite]: https://api.datacite.org/dois/10.5281/zenodo.24184640
[author-readme]: https://github.com/DEsquerre/MuseumVenomics/blob/44f7965fc77f019da1f3cba59ebb2effec3739c9/README.md
[author-code]: https://github.com/DEsquerre/MuseumVenomics/blob/44f7965fc77f019da1f3cba59ebb2effec3739c9/MuseumVenomics_analysis.R
[author-licence]: https://github.com/DEsquerre/MuseumVenomics/blob/44f7965fc77f019da1f3cba59ebb2effec3739c9/LICENSE
[crossmark]: https://crossmark.crossref.org/dialog-content?doi=10.1080%2F23802359.2026.2657115&domain=pdf&date_stamp=2026-04-24
[scientific-use]: ../scientific-use-2026-12-12/README.md
[curation]: ../venomics-curation-2026-12-11/v02/README.md
[replay]: ../../../scripts/v02_museumvenomics_archive.py
[workflow]: ../../../conductor/workflow.md#5-receive-archive-and-measure
