# T06: Host response and conditional genetic susceptibility

- [Specification](spec.md)
- [Bounded implementation plan](plan.md)
- [Optional compact dynamics evaluation](dynamics-evaluation.md)
- [Accepted N0 study decision](n0.md)
- [Prospective N1 protocol and synthetic consumer](n1.md)
- [Project tracks registry](../../tracks.md)

Status: the bounded VenomSeq source/N0 qualification is accepted. Its
prospective N1 and synthetic consumer do not establish a frozen scientific
run. The owner's 11 December instruction also permits independent
host-response datasets and results, with organism, donor, exposure and
measurement distinctions preserved. The selected four-donor GSE287744
finite-response benchmark has executed and reached immutable publication;
see the [complete first results][n2].
Admission remains specific to each additional workload. The original
genetic-susceptibility and clinical claims remain conditional.

- [Independent-stream acquisition and source requirements][sr]
- Independent milestones: `T06.host_response_admission` and
  `T06.host_response_results`.
- Linked susceptibility retains `T06.results` and its existing
  source-specific gates.
- The separately framed GSE92866 allergy/immunotherapy pilot uses
  `T06.allergy_response_admission` and `T06.allergy_response_results`; its
  [new protocol][gse92866-n1]
  preserves the eleven-person denominator and the author-RMA measurement
  scale.
- Its [complete executed results and independent N2][gse92866-n2]
  now retain all 18,487 features, zero exclusions and full person-omission
  sensitivity. The original-study and later reuse evidence support a
  reproducibility benchmark; clinical and population claims remain held.
- The [GSE240503 early-immunotherapy intake][gse240503]
  is a separate sorted Th2-cell RNA-seq source: 187 assays from 38
  source-labelled people. The processed workbook, article and linked original
  code are acquired; source-specific measurement, missingness and batch
  qualification precede any new analysis.
- [Remaining source and batch curation][cur]
  narrows resolved questions while retaining the mouse control, biological-unit,
  normalization, processing and clinical-interpretation limits.

## Early-VIT supplements and design, 12 December 2026

All four original GSE240503 supplements are received and source-checked. The
complete 111 published gene/group/time families show partial correspondence
with GEO, including five baseline-count discrepancies. Person plus author-batch
plus time has rank 25/27 in the venom group: 8-hour and 24-hour coefficients are
not estimable. Day 7 is algebraically estimable but measurement/export and QC
conditions remain unresolved. No new response effects or scientific admission
follow from this source check. Exact source identities, aggregate diagnostics
and replay instructions are in [the follow-through][ft].
The previously completed GSE287744 and GSE92866 benchmarks retain their own
frozen source/consumer identities and limited interpretations.

## Assay-linked archive and protocol resolution, 12 December 2026

The [new source audit][aud]
joins all 187 GEO assays to ENA through explicit experiment, BioSample and
library keys. Read counts are now assay-linked; RNA quality and missingness
decisions remain unlinked. Archive mean read lengths split into 156 runs at
75 bases and 31 at 85, conflicting with GEO's uniform nominal protocol.
Public code history supplies no exact saved export. The prospective protocol
states an estimable 12-pair Day 7 design and separates a finite-file benchmark
from a biological analysis requiring a measurement/QC/batch contract. No new
response effects or biological admission are claimed.

## 12 December bounded scientific use

Independent ClinPGx source receiving and a fixed PGxCorpus modality benchmark
are complete at their stated scope. The full 945-document/911-PMID source was
acquired; 2,835 of 2,871 relations were scored and 36 relations in nine
documents remain
held. Cue accuracy is 65.71% versus 71.08% always-affirmed, with an
independently
verified complete disposition ledger. This is not relation detection or
independently adjudicated ADR eligibility. Broader PGx and clinical gates stay
open; T06.pgx_reference remains in_progress and T06.pgx_benchmark conditional.

[Aggregate results and limits][su]
and [source/result/review identities][sui]
record this increment. Full source-derived outputs remain private.
WP-SCIENTIFIC-USE-06 owns repository receiving of this candidate; scientific
execution does not replace native-hook, hosted and receiving-main checks.

## 13 December held-source interpretation

The [separate agent-source review][ar]
now covers all 36 held relations and all 31 source notes. Two actual first
passes, all four disagreements, and third-agent adjudication are preserved.
Ten relations remain unresolved; 26 resolved interpretations span eight
contributing PMIDs. All original source notes retain their literal meaning,
including 19 noncanonical notes with undocumented modality.

The final reference and comparison code were frozen after independent source
and code review, before reading the unchanged stored predictions. On this
selected agent-reference subset, fixed cues agree on 23/26 relations versus
12/26 always affirmed; incorrect affirmation among nonaffirmed references is
2/14 versus 14/14. All seven relation-type strata, null undefined class
metrics and exclusions are retained. Neither baseline abstains. These results
are separate from the original 2,835-relation author-reference benchmark.

This completes the bounded agent interpretation and evidence-preservation
continuation; it does not correct author gold, establish independent human
ADR eligibility, or close the clinical benchmark gate. Milestone statuses and
prerequisite edges remain unchanged. WP-VENOM-EVIDENCE-RELEASE-01 owns the
receiving publication boundary; actual current-base checks, protected merge,
main verification and immutable Hub read-back establish delivery separately.

## 16 December reconciliation

`T06.host_response_admission`, `T06.host_response_results`,
`T06.allergy_response_admission`, and `T06.allergy_response_results` are
complete, with `WP-VENOMICS-RERUN-01` (PR #304) closed to received via
[pr304-receiving.json][pr304] after both frozen-consumer workflows passed.
Offline non-promoting qualification packages received on `main` include
`WP-T06-RIGHTS-01` (PR #266), `WP-T06-PGX-REPLAY-QC-01` (PR #281),
`WP-T06-SUSCEPTIBILITY-FEASIBILITY-01` (PR #291),
`WP-T06-KINETIC-IDENTIFIABILITY-01` (PR #307), `WP-T06-COMPLEMENT-PGX-01`
(PR #324), `WP-T06-GENOTYPE-TOXIN-CONTRACT-01` (PR #342), and hosted workflow
package `WP-T06-PGX-HOSTED-QUAL-01` (PR #356).
`T06.pgx_reference` and `T06.toxicology_sources` remain `in_progress`;
`T06.pgx_benchmark`, `T06.clinical_susceptibility_feasibility`, and
`T06.results` remain `conditional`.

[n2]:/research/releases/2026-12-11-venomics-first-results/N2.md#https://internal
[sr]:/research/qualification/venomics-source-expansion-2026-12-11/README.md#https://internal
[gse92866-n1]:/research/analyses/venomics-vit-pilot-2026-12-11/t06/n1.json#https://internal
[gse92866-n2]:/research/releases/2026-12-11-venomics-vit-results/N2.md#https://internal
[gse240503]:/research/releases/2026-12-11-t06-early-vit-originals/dataset-card.md#https://internal
[cur]:/research/qualification/venomics-curation-2026-12-11/README.md#https://internal
[ft]:/research/qualification/venomics-source-followthrough-2026-12-12/t06/README.md#https://internal
[aud]:/research/qualification/venomics-evidence-resolution-2026-12-12/t06/README.md#https://internal
[su]:/research/qualification/scientific-use-2026-12-12/README.md#https://internal
[sui]:/research/qualification/scientific-use-2026-12-12/receiving.json#https://internal
[ar]:/research/analyses/pgx-source-adjudication-2026-12-13/README.md#https://internal
[pr304]:/research/qualification/venomics-rerun-2026-12-14/pr304-receiving.json#https://internal
