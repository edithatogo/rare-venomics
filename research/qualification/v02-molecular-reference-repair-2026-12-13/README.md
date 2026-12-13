# Received molecular-reference repair

Date: 13 December 2026 (Australia/Brisbane). This completes the bounded source
QA and engineering repair of the received PR #235. The original
private sources and earlier public outputs remain retained. No scientific
admission or dependency state changes are made.

## Findings and repaired interpretation

The first audit expected eight PV records but omitted all eight received BK
records because it read fields that do not exist in the accepted receiving
schema. The repaired loader uses `morbakka.tpa_versions` and the accepted
`reference-comparison.json`, verifying its exact byte size and SHA-256 before
using its source-bound lengths. The recovered original GenBank objects were
independently checked: all 16 accession, sequence length and sequence digest
values agree with that accepted comparison.

The corrected saved-snapshot reconciliation matches all 16 expected versions
and lengths: eight BK records totalling 27,688 bp and eight PV records totalling
17,989 bp. These are source-reference records, not 16 independent animals or
paired biological observations. The original SRR7983773 reuse remains explicit.

The retained snapshot contains 45 unique Morbakka nuccore summaries against a
reported query count of 45. No 702 bp whole-record length was observed among
those records. This does not establish absence of a 702 bp feature or
subsequence, or absence throughout NCBI. The paper's exact cited chromosome 8
identity, specimen aliases and collection date remain unresolved. The original
search response bodies were not reconstructed or re-fetched; saved record-count
coverage passes; search-ID coverage is unverified (`null`) for this retained
snapshot. These remain separate fields.

The Bothrops references are up to five reviewed Viperidae entries for each
family query. They do not identify proteins measured in the 14 clinical pairs,
and their InterPro/PDB/AlphaFold links do not establish retrieved or validated
structures. The Cubozoa and Europe PMC results are first pages of up to ten
entries. They provide no systematic literature, complete-inventory or novelty
finding.

## Reproduction and safeguards

`replay_saved_metadata.py` calls the repaired existing helper on the retained
query metadata and exact accepted comparison. Supply the private comparison via
`--received-comparison` and a fresh `--output` path. The execution receipt binds
every input and both script hashes. This replay performs zero HTTP requests.
Raw original sequences and the private source archive are not selected for
public release.

For a new live audit, `scripts/v02_molecular_reference.py` supports the same
optional comparison argument. Without it, all eight BK identities remain in
the expected set with unavailable expected lengths; their comparisons cannot
be counted as successful. The helper rejects altered accepted-output bytes,
inconsistent source mappings, omitted expected records, duplicate query
identities and invalid counts. A fresh output directory prevents accidental
overwriting of historical reports.

The source-literal health correction preserves two exact UniProt labels through
a file-scoped spelling dictionary. It changes neither the source data nor the
privacy, security or coverage gates.

## Evidence and acceptance boundary

The initial independent finding, source recovery, local baseline, focused
validation and later independent code/source review are retained here. The
initial local full verifier failed because native tools and isolated scanners
were unavailable. That failure is not a passing receipt. The API staging route
requires the actual installed native-hook replay on the current-base candidate,
all applicable hosted checks, exact changed-blob read-back and receiving-main
verification. Those later observations are recorded in the PR and CI artifacts.

PR #240's completed helper receiving is reconciled in this substantive package
using its actual candidate and receiving-main artifacts. This source audit
changes no clinical extraction output, Bothrops comparison, PGx label or frozen
scientific result. Source QA is distinct from new biological evidence.
