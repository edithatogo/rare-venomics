# T06 native pharmacogenomic reference: bounded receiving candidate

Owner direction, 6 December 2026
([issue #117](https://github.com/edithatogo/rare-venomics/issues/117)):
integrate the data first, retain PharmCAT as an upstream validation oracle, not
as a routine Java dependency. No fork or full port. This is a human therapeutic
pharmacogenomics reference-table lookup only, not a new clinical interpretation,
risk or treatment system. No toxin-related molecular data, susceptibility
prediction or other clinical inference.

## Received planning baseline

PR [#118](https://github.com/edithatogo/rare-venomics/pull/118) merged as
`d325cdbb59eb0f8e1f77031116d3144a85e0a2b7`, tree
`5e6b02471ad654df5908634e2ac99e133f187441`. The actual PR run
[47631893374](https://github.com/edithatogo/rare-venomics/actions/runs/47631893374),
artifact 15980467564 (262185 bytes, SHA-256
`e97fb236c92f8eaa6b1c94ab7fe9e6272935e9cca810383a147063e7e592f1b1`), was
downloaded and inspected: 52 ZIP entries, CRC clean, 34/34 strict checks passed,
full scope. Exact base `7138047db7ed86bd41392f351a44ae3ba8a7c2c4`, candidate
`6861ff50ea0716a74bb7e8646cceaddc35dda38c`, same tree and actual native hook
pass at replay commit `e36fa40c6e820400c951da627e345587abc0a73c`. Privacy,
dependency review and Codecov checks passed. Receiving-main
[47633128221](https://github.com/edithatogo/rare-venomics/actions/runs/47633128221)
was in progress at preparation. This is not a new code qualification.

## Real first source

[PharmCAT v3.4.0](https://github.com/PharmGKB/PharmCAT/releases/tag/v3.4.0)
source commit `41f21b71886b961b24a00344ef2dad2387aaa0c9`; exact file [CYP3A5
phenotype
reference](https://github.com/PharmGKB/PharmCAT/blob/41f21b71886b961b24a00344ef2dad2387aaa0c9/src/main/resources/org/pharmgkb/pharmcat/phenotype/CYP3A5.json),
blob `ba8c52e155d7c214e236aba316eaf1dcb06496db`, version `2026-07-13-11-40`,
7014 bytes, SHA-256
`3de2ece47c53cbd8923d35e233312b9bedfa6ffffdb27667e6ea441f60088a13`. Retrieved
exact base64 bytes through GitHub; verified length/blob identity and calculated
SHA-256 (known-answer test for abc passed). Parsed 21 unique unordered simple
diploid keys; each source diplotypekey exactly matches its allele
multiplicities; five distinct source phenotype labels, including uncertain
labels. This is source structure verification, not a clinical or independently
validated association. This file is a bundled derivative reference, not the
primary CPIC database or a complete gene repertoire. Use [ClinPGx pharmacogene
tables](https://www.clinpgx.org/page/pgxGeneRef) and [CPIC documented diplotype
API](https://api.cpicpgx.org/) as future authoritative sources, and qualify
actual differences/version provenance. A direct read of the CPIC API endpoint
was unavailable through the web retrieval interface; fresh HTTPS HEAD on the
CPIC v1.61.0 export failed DNS (curl exit 6). No full export bytes were
acquired. No bundled data redistribution permission is asserted from PharmCAT's
code licence; keep the file source-linked and outside Git/Hugging Face pending
exact data terms.

## Small native consumer

Add a bin to the existing Rust catalogue package, no dependency or lockfile
change. Consume only a caller-supplied, digest-bound, versioned CYP3A5 reference
JSON and an already named simple diplotype. Preserve source labels verbatim,
handle unordered allele pairs, reject duplicate/conflicting/invalid source rows,
preserve explicit unsupported/unmapped results. Verify reference identity,
digest, nonempty table, and each allele-multiplicity key. Do not infer alleles
from variants, normalise uncertain alleles, impute reference calls, compute
activity scores, derive clinical guidance or add a Java runtime. A match to a
source row is not a verified clinical phenotype; explicitly set
analysis_admitted and source_claims_verified false. A supplied hash checks bytes
against the supplied hash, not source authenticity. Independent source receipts
remain necessary. The first consumer is a bounded known-call reference parity
check; expand only after primary tables and receiving tests justify it.

Tests specify the observable CLI contract using invented records/labels,
reversed pairs, unknown/unsupported values, malformed/duplicate rows,
hash/version mismatch and file size/missing file. Local command `cargo +1.95.0
test --locked --manifest-path tools/catalogue/Cargo.toml --bin pgx-reference`
exited 127 (cargo absent) before implementation; no local red/green or Rust
compile/lint/format success claimed. Existing prior PR strict baseline is
observed; current receiving-main CI and this new exact-base native-hook/full
hosted CI remain required. Run focused integration test via `cargo +1.95.0 test
--locked --manifest-path tools/catalogue/Cargo.toml --test pgx_reference`, then
existing strict suite and actual approved-source replay. No data files, patient
data, runtime installation, new workflow, HF mutation, scientific benchmark or
track completion in this candidate.

Keep CPIC changelog/licence exact-byte preservation as separate T09 release
after the actual reviewed release gate. Source-linked Bronze is appropriate
where terms, scope, payload access or transport remain held. No duplicate
storage or public mirror of excluded data.
