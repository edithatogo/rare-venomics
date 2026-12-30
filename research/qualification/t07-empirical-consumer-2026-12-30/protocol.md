# Kabuki empirical enrichment comparison protocol

Protocol date: 30 December 2026, Australia/Brisbane.

Scope: a prospective computational comparison of the installed native
missMethyl method and the existing Rust enrichment receiver on the accepted
Kabuki primary-model discovery exports. Protect this protocol and its
[machine-readable contract](../../contracts/kabuki-enrichment-empirical-v1.json)
before the first empirical dispatch. The frozen CpG findings are already known;
the enrichment outputs have not been observed by this implementation package.
This is not a new fit of the CpG models or a new independent disease cohort.

## Inputs and reference identity

The [existing input contract](../../contracts/kabuki-enrichment-inputs-v1.json)
remains authoritative for the outer archive, all seven selected members,
accepted scientific source, protocol, N1 and admission identities. The
consumer must receive its successful same-job receipt and recheck the five
private projections and their provenance before and after use. Do not read a
historical absolute path from a native receipt.

| Family | Ordered tested CpGs | Frozen foreground CpGs |
| --- | ---: | ---: |
| Primary | 385,605 | 283 |
| Missingness sensitivity | 401,271 | 272 |

Keep the complete 408,966-row eligibility audit, including excluded and held
rows. Preserve original universe order and the recorded foreground order and
membership. The existing receiver verifies the original inclusive recorded
BH threshold of 0.05; this consumer does not refit, reselect, intersect with
replication, trim for runtime or regenerate the foreground. Other model
families, including the recorded empty position-adjusted selections, remain
outside this named comparison and are not silently recoded as tested here.

Use the seven installed native package versions in the contract. Retain the
actual R version and platform; the permitted R range is at least 4.5.0 and
below 4.6.0. A historical container digest does not describe a different
current runtime. The approved runtime and installed sources require their own
execution receipt. The existing DESCRIPTION, annotation, database and deparsed
function identities do not identify every compiled native library. Activation
requires a reviewed image or equivalent binary closure, including the loaded
BiasedUrn and limma libraries; that runtime approval is outstanding.

Pin annotation and database bytes to the separately received installation in
the [native-reference companion][companion], including its installed-input
inventory and native function identities. That installation was received at
`d8677ac367e10e359c8a64f4a0078760747292ce` in run `50599410143`.
Its provenance must not be attributed retrospectively to the older original
archive. Exact package-version equality alone is not a substitute for the
available byte identities.

Map established CpG identifiers with the native HM450 hg19 annotation. Keep
annotation-absent and unmapped probes as explicit dispositions. This identifier
join establishes no coordinate conversion or equivalence to the CpG study's
hg38 coordinate contract. Preserve native aliases, multigene mappings, inverse
mapping weights, equivalent CpG counts and fractional selected counts.

## Native method and complete families

The empirical entry point is `scripts/tests/kabuki_enrichment_reference.R`.
Keep the historical `meth_enrichment_reference.R` exporter byte-identical to
its received native companion. Both invoke the installed native method; the
separate entry point preserves the historical archive and its integrity gate.

Invoke the installed original `gometh` and `gsameth`, with native mapping and
probability weighting. Use `prior.prob=TRUE`, `equiv.cpg=TRUE`,
`fract.counts=TRUE`, `genomic.features="ALL"`, `sig.genes=FALSE` and
`plot.bias=FALSE`. The source functions and dependency identities remain
pinned; no replacement statistical method is introduced.

Use the complete native GO collection from the pinned GO.db and org.Hs.eg.db
databases. For Reactome v98, use the exact source bytes and the existing
[selection policy][reactome]: numeric human Entrez identifiers, all levels,
both IEA and TAS evidence, and unique gene/pathway pairs. The original resource
contract remains a synthetic-source record; this protocol declares the
separate empirical use of those same resource bytes.

There are four separate multiple-testing families: primary GO, primary
Reactome, sensitivity GO and sensitivity Reactome. Within each, retain the
complete source set index and every membership and disposition. Apply BH to
the full tested family defined by native eligibility. No result-dependent
pathway selection, significant-only table or failed-term deletion is allowed.
Sets with no gene in the tested universe retain their explicit untested
disposition. A missing or invalid required result prevents family acceptance.

## Comparison and decision rules

Compare the reference and Rust calculations using identical inputs. Require
exact identifiers, order, set membership, integer counts and categorical
dispositions. Compare floating-point mapping summaries, equivalent/fractional
counts, probability weights, set odds, native probabilities and complete-family
adjusted probabilities using the existing absolute **or** relative tolerance:

`abs(reference - candidate) <= 1e-12` or
`abs(reference - candidate) <= 1e-12 * max(abs(reference), abs(candidate))`.

Require identical significance decisions at the binary64 inclusive
`adjusted_p <= 0.05` boundary. Tolerance does not excuse a changed decision.
Record primary and sensitivity outcomes separately; a pass in one does not
replace a failure or unavailable outcome in the other.

Preserve original native raw tails, native fallback flags, raw BH values and
the received values. The only receiving correction is the existing
mathematically corroborated zero-DE boundary rule: a native value within the
original tolerance of one at that exact boundary is received as one. Recompute
BH over the complete family and require unchanged native significance
decisions. Do not clip other probabilities, broaden tolerance, require the
empirical data to reproduce historical synthetic failures or manufacture
historical native outputs.

Keep the independent Rust recurrence diagnostic separate from native-tail
receiving. Its existing 1,000-draw limit remains fixed. Unsupported requests,
non-finite values, incomplete results or budget exhaustion retain an explicit
unavailable outcome. Do not truncate a family or enlarge the supported domain
to obtain a pass. An incomplete recurrence family cannot supply a complete BH
comparison. Numerical disagreement requires recorded attribution; a diagnostic
difference is not automatically a candidate error or native error.

Assess ranking descriptively with Spearman correlation using average ranks for
exact ties. Rank the native received p-values and original complete-family
adjusted p-values against their independent Rust recurrence counterparts.
Do not rank the preserved raw native tails in place of received values or merge
distinct values using numerical tolerance. Fewer than two pairs and constant
vectors are explicitly undefined. If any recurrence result in a collection is
unavailable, its complete-family ranking and significance comparison are
unavailable, including when the failed term lies outside a later intersection.
No rank-correlation acceptance cutoff is introduced.

Compare primary and sensitivity results by collection and set identifier.
Preserve source-family adjusted p-values, unmatched terms and untested
dispositions. Never recompute BH on the intersection. Record inclusive 0.05
significance agreement and directional discordance without a numerical-tolerance
exception. These are descriptive computational comparisons; they do not imply
biological replication or additional independent observations.

Bind the private diagnostics to the same source, tree, run, attempt and contract
as the consumer. Require the authoritative input-contract tested and selected
counts and the generator, universe and foreground identities. Pin all seven
consumed exchange files by size and SHA-256 after the existing native/Rust
validation. Validate consumed native manifest entries while preserving the full
manifest identity, including unconsumed exports. Keep diagnostic aggregate
results and failure details private; the public receipt schema is unchanged.

Invocation receipts retain elapsed wall time and descriptive serial
RUSAGE_CHILDREN observations after reaping the direct child. CPU seconds and
filesystem operation counts are deltas. Linux RSS is the waited-child lifetime
high-water mark, not a per-command or complete process-tree peak. Unavailable
or invalid accounting remains unavailable and cannot replace the original
command result or exception. These observations have no performance acceptance
threshold. Detailed profiling and a paired comparison of equivalent workloads
remain separate outstanding work; neither elapsed time nor these counters
establish a speed or efficiency claim.

## Containment, review and interpretation

Run actual scientific work only in the approved private GitHub Actions job,
after input receiving and before cleanup. Keep the archive, projections,
per-CpG/per-gene/per-pathway exchange, logs, exception text and intermediate
results within that execution boundary. Only the explicitly validated aggregate
receipt may leave it. Do not send private inputs or outputs to external agents,
GitHub source, public Actions artifacts or Hugging Face.

Record exact source/tree, protocol/input/reference identities, actual commands,
native and candidate outcomes, elapsed time, failures and cleanup disposition.
An interrupted or failed cleanup requires operator follow-through; a pending
receipt is not proof of removal. Preserve the original failed attempts.

Activation also requires an approved same-boundary arrangement for retaining
and independently reviewing the detailed exchanges and invocation receipts
before temporary workspace removal. The current workflow deletes these details;
its public aggregate counters cannot replace them for discrepancy attribution.
No storage destination or private evidence export is authorized by this code.
Keep empirical execution disabled until the governed evidence lifecycle is
implemented and reviewed together with the concrete runtime and host.

Obtain independent engineering and scientific agent-panel review of the exact
source and eligible aggregate evidence. Review source code and invented
fixtures in ordinary public qualification; real private scientific evidence
requires reviewers within its approved access boundary. Synthetic passes do
not demonstrate empirical receiving or scientific equivalence.

Keep engineering implementation, numerical assessment, supported-domain
scientific qualification, named-consumer acceptance, production replacement,
clinical suitability and publication suitability as separate decisions. This
protocol grants none of the latter decisions automatically. Preserve the R
reference wherever replacement has not been independently justified.

The [EN07 result][en07] remains scientifically inconclusive: the 99/128
strong-threshold endpoint has a simultaneous interval crossing the frozen 0.80
power floor. Reusing or reproducing it adds no trials. Empirical computational
concordance cannot resolve that calibration endpoint or admit T02's distinct
Brown/CAMERA programme. Existing N0–N3 and source-governance requirements apply
to any broader scientific interpretation or publication; no new literature
search, institutional approval or biological discovery is claimed here.

[companion]: ../t07-native-reference-attribution-2026-12-20/archive-companion.json
[reactome]: ../../contracts/reactome-v98.json
[en07]: ../t07-supported-domain-2026-12-28/receiving.json
