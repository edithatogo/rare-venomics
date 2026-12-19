# Rare-disease study evidence graph

This versioned metadata graph connects the existing catalogue and immutable
release evidence to the existing rare-disease study requests. It generates
structural design diagnostics without reading outcome matrices, fitting an
effect, changing scientific admission or publishing data.

The archived [v1 graph](v1/graph.json) and [output manifest](v1/manifest.json)
remain bound to their original
[study specifications](../qualification/study-pipeline-2026-12-18/historical-studies-v1.json)
and source snapshots. The [current study requests](studies.json) advance
separately. The
[audit](../qualification/study-evidence-graph-2026-12-18/audit.md) explains
which existing components are reused and which scientific limits remain.

## What the current public projection establishes

The projection contains eight cohorts, 588 catalogue assay records and 16
immutable Hub file references: five raw archives, eight processed sources
and three catalogue metadata objects. These are assay records, not 588
independent participants. The graph preserves 625 source-backed
relationships; no public catalogue record receives an invented person,
specimen, family, clinical group or QC decision.

Each Hub reference carries repository, full revision, path, byte count,
SHA-256, exact manifest evidence and retained publication read-back evidence.
The generator verifies those declarations against the already recorded
read-back. It does not perform a new Hub download or imply that an archive
has a verified member-to-assay mapping.

The existing selected40 Kabuki CpG acceptance remains received in its
original scope. Its private curated rows and fixed factor levels are absent
from this public checkout. Their absence holds this new graph replay; it
does not reverse the accepted analysis. Source-reported distinct recruitment
remains a bounded evidence tier, distinct from verified person identifiers
or genetic unrelatedness.

## Study outputs

Every study directory contains `eligible.tsv`, `exclusions.tsv`,
`contrasts.tsv`, `design.tsv` and `report.json`. The report binds the graph,
specification and source inputs, and records declared factor levels, empty
combinations, rank, residual degrees of freedom and contrast estimability.
Reports include eligible and held counts and relative references to the
complete sample tables. The manifest binds every emitted file by size and
SHA-256.

| Existing study | Output specifications |
| --- | --- |
| E2 Kabuki discovery, GSE97362 | Primary, array row, row plus column |
| E3 Kabuki replication, GSE116300 | Primary, array row, row plus column |
| E3 conditional EPIC, GSE218186 | Separate candidate primary model |
| E4 Sotos/Weaver, GSE74432 | Joint case/control and direct disease contrasts |
| E4 Sotos, GSE191276 | Descriptive-only candidate under the current residual-df floor |
| E5 cross-study transfer | Existing conditional model comparisons |
| E6 Sotos and ADNP | Two conditional multiomics comparisons |

GSE191276 has a structural inferential hold in addition to its unresolved
metadata. The [T03 specification](../../conductor/tracks/t03-comparison/spec.md)
records three cases and three individual controls plus a pooled parental
assay. Even if all six individual assays were admissible
independent units, an intercept and disease term leave at most four residual
degrees of freedom, below the unchanged required minimum of five. Additional
batch terms or QC exclusions cannot raise this bound; the pooled assay
cannot supply a seventh independent unit. This calculation does not verify
the source participants' independence. Any descriptive use remains subject
to the existing rights, linkage, QC and design requirements. Completing
metadata alone cannot release the requested inferential design.

All twelve current public projections have empty eligible tables and
explicit candidate-level reasons. The 588 source assays remain inspectable
in the graph; repeated appearances across model specifications are not
additional biological samples. E5 and E6 retain their requested baseline
comparisons, but have no invented coefficient contrasts or common numerical
scale. Missing private factor levels remain unresolved. Their absence is
not repaired by selecting new levels from outcomes.

## Reproduce

Run the current bootstrap in an approved hosted runner with the repository's
pinned runtime:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  scripts/study_evidence_graph.py --bootstrap-public \
  --out artifacts/study-evidence/public-current
```

Outputs require a fresh directory and are never overwritten. Exit 2 means
the diagnostics completed with explicit study holds; it is not a successful
scientific-admission decision. Invalid or stale evidence is an error.

The committed v1 graph requires its original source bytes. Supplying it to
the CLI with today's default study plan and registry files is correctly
rejected. The existing
[historical regression](../../scripts/tests/test_study_graph_sources.py)
restores `historical-studies-v1.json` and the pinned registry snapshots in a
temporary test root, verifies the committed graph, and checks that current
source bytes cannot satisfy the historical pins. Run it in the hosted
validation lane:

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest discover -s scripts/tests -p test_study_graph_sources.py
```

Current bootstrap outputs do not replace or repin the retained v1 evidence.

## Graph and design rules

The graph uses plain versioned JSON with typed nodes and relationships.
Supported entities are cohort, assay, file, specimen, participant, family
and an explicitly evidenced biological unit. Tissue, platform, batch, QC
and rights are bounded attributes. Large methylation or expression matrices
remain external file references.

Relationships retain confirmed, uncertain and rejected assertions.
Uncertain assertions do not participate in matching and propagate a hold
along the affected identity path. A dataset's disease description remains
cohort context; it is not an observed diagnosis for each catalogue assay.
Public metadata rejects biological identity nodes and clinical attributes.

The design consumer uses the existing exact rational rank implementation.
Declared levels fix treatment coding, including zero and aliased columns.
Each contrast is tested against the row space of the design. Missing cells,
non-estimable cell means and non-estimable contrasts are reported separately.
Each varying platform, batch or tissue requires its own effective
main-effect coding. An interaction-only occurrence does not satisfy this
adjustment rule, even when the interaction produces nonzero columns.

All observations sharing a declared unit, participant, specimen or family
are held unless a separately supported dependence strategy exists. This
version never selects the first repeat or treats technical repeats as new
people. Matched multiomics modelling remains a separate, unsupported
consumer; a pair of disease-labelled accessions does not establish matches.

## Relationship to study execution

The [existing study orchestrator][orchestration] owns the single manual
entry point, cohort QC, retained benchmark replay and registered scientific
execution. Its version 2 `rare_disease_graph.py` adapter now consumes this
shared typed graph and fixed-design projection engine. It binds the reviewed
catalogue and immutable input files without maintaining another graph or
categorical-design implementation.

The adapter preserves certainty-bearing identity links, declared factor
levels, contrast definitions and source evidence. Its twelve public
projections remain held until approved sample linkage, factors and QC support
the requested designs. Public source recruitment evidence cannot invent
private identities or confer scientific admission. Large matrices remain in
versioned files, and the existing private consumers retain their independent
execution and acceptance requirements.

The earlier receiving audit describes the two schemas at its recorded
revision. This integration receives the shared core through an explicit
translation, with frozen provenance and synthetic rejection tests. Conductor
remains the sole milestone-readiness record.

[orchestration]: ../experiments/rare-disease-orchestration.md

## Boundaries and current acceptance

Graph integrity and structural eligibility do not grant scientific or
institutional approval. The private graph classification is not an approval
receipt. Existing approved private consumers and their exact admission,
source, QC, adjudication and N1 bindings remain authoritative. Private
outputs use the existing guarded, exclusive writer beneath ignored
`data/silver`; private rows are never printed to stdout.

Synthetic fixtures exercise the complete graph-to-design route and the
specified failure cases. The bounded implementation is tracked in
[WP-RD-STUDY-EVIDENCE-GRAPH-01](../../conductor/work-packages/WP-RD-STUDY-EVIDENCE-GRAPH-01.json).
The [validation receipt][validation] records 72 passing tests, genuine
coverage and byte-identical public replay. The [review record][review]
retains independent challenges, repaired findings and scientific limits.
Required installed-hook, hosted, privacy and receiving checks remain
separate from these fixtures. T03-T05 parent scientific work remains open.

[validation]: ../qualification/study-evidence-graph-2026-12-18/validation.json
[review]: ../qualification/study-evidence-graph-2026-12-18/review.md
