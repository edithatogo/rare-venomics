# Evidence graph: reuse audit and implementation boundary

Audit date: 18 December 2026. Audited input revision:
`9a413a35018c212f81311da93100ec1ed6fc70bf`.

Three separate agent contexts inspected source/provenance, statistical
design and real study inputs before implementation. The repository already
had the catalogue, admission and numerical building blocks. It lacked one
metadata projection connecting them to a complete per-study design bundle.

## Existing components and decisions

1. `tools/catalogue/src/sample_contract.rs` already distinguishes assay,
   specimen and participant, retains unknown identity, and flags repeated
   units, role conflict and cross-partition overlap. Its structural review
   does not itself confer analysis admission.
2. `scripts/t01_multidisease_intake.py` and
   `scripts/t03_provenance_adapter.py` already qualify multidisease intake,
   shared controls and cohort overlap. Their received harnesses are
   explicitly synthetic and require established participant identifiers.
   Tentative identities cannot be passed to them as established matches.
3. `scripts/cohort_source_manifest.py` and
   `scripts/post_qc_design.py` already bind the private Kabuki source,
   integrity, QC and adjudication chain. The new adapter reuses exact
   rational `rank()` without changing those frozen scientific consumers.
4. `scripts/experiment_pipeline.py` already provides canonical JSON,
   immutable hash validation and the execution-arrival graph. Its existing
   metadata helpers are reused. The new graph represents source and
   biological evidence; it does not replace milestone readiness or add a
   scheduler.
5. `tools/hf-release/publisher.py`, reviewed manifests and retained
   publication receipts already own source-file preservation. Exact
   repository/revision/path/size/hash tuples are reused without another
   uploader or a new network acquisition.
6. Existing private stream/JSON writers and execution-route checks protect
   output paths, reject overwrite and preserve the public/private boundary.

The implementation adds three small Python adapters for graph validation,
source projection and categorical design reporting. This is the existing
metadata/receipt boundary, with no new runtime dependency or statistical
fitting engine. A Rust rewrite would duplicate the already qualified
catalogue and exact-rank receiving logic without advancing this consumer.

## Sources and actual coverage

The source adapter uses the existing December catalogue, dataset-rights
register, experiment plan, current T01 plan and canonical Kabuki acceptance
history. The current
`fair-hub-refresh34-input-readback.json` inventory supplies observed,
immutable release identities. The study specification pins every consumed
source by SHA-256. Both manifest and object read-back proofs must agree.

| Accession | Measurement | Catalogue assays |
| --- | --- | ---: |
| GSE97362 | DNA methylation | 235 |
| GSE116300 | DNA methylation | 44 |
| GSE218186 | DNA methylation | 62 |
| GSE74432 | DNA methylation | 122 |
| GSE191276 | DNA methylation | 7 |
| GSE191274 | RNA expression | 25 |
| GSE152427 | DNA methylation | 57 |
| GSE152421 | RNA expression | 36 |

The 588 assay records comprise 527 methylation and 61 expression records.
Their independent participant identifiers are unknown in this catalogue.
Literal tissue annotations remain source annotations, not inferred clinical
observations. The graph contains no biological identity nodes in this
public projection and no assay-to-file relationship inferred from accession
membership alone.

## Scientific state preserved

The old 8 December selected40 candidate receipt predates canonical
admission. Current E0/E2/E3 and WP-KABUKI-CPG-01 record the received
Kabuki CpG work through PR #206 at
`98cbcbd768c1ce62edde1b8490f603f2cdfac888`.
The canonical adjudication/design lineage is distinct from the separate
component/no-fit lineage. Neither is silently substituted for the other.

The current graph cannot recreate private assay membership or frozen
factor levels from aggregate receipts. It reports unavailable inputs for
this replay while retaining the historical acceptance. It does not impose
a new private-identifier requirement on the accepted source-reported
recruitment tier.

The Sotos/Weaver plan retains a joint within-study contrast and shared
controls. The small Sotos source includes pooled parental material, which
cannot be promoted to an independent participant. Existing Sotos/ADNP
pairing reconciliation found no shared BioSample accessions. That is no
established individual match; it is not proof that all donors are distinct.

E5 and E6 have conditional baseline comparisons, rather than a frozen
cross-modality coefficient or common scale. The generated requests retain
those comparisons with explicit holds. No new scientific contrast or
pairing is manufactured to fill an output table.

## Verification and receiving

The first required strict baseline ran before implementation. It failed
in the fresh checkout because native tools/context and external privacy
setup were absent, and lazy historical Git retrieval did not yet use the
workspace's trusted certificate bundle. The original failed receipt is
retained separately. Pinned tool installation, complete Git object
materialization and the native hook were then completed without a bypass.

Focused graph, source and design tests include positive controls and
adversarial failure cases. Separate reviewers cross-check implementation
they did not author. Their findings, repairs and actual rechecks are
retained in this qualification directory. Complete current-candidate
verification and receiving remain subject to the existing repository gates;
synthetic tests do not establish scientific admission.

## Concurrent receiving audit

After the original audit, PR383 received a graph and design adapter with
its manual study orchestrator on main. The independent receiving audit at
`521f5e4bc1e563ed16b6e040ae35e309df008d14` found real functional overlap in
graph construction, eligibility and categorical diagnostics. The original
audit above remains an observation of its stated source revision.

`scripts/studies_orchestrator.py` remains the sole manual execution owner.
Its `rare_disease_graph.py` consumes a reconciliation inventory and optional
explicit local sample declarations. It uses a different graph schema,
admission fields and contrast API. Its registered frozen consumers remain
authoritative for their existing scientific scope.

This increment supplies the bounded catalogue-evidence projection: 588
assay candidates, certainty-bearing relationships and twelve fixed-design
diagnostic specifications. It does not wire these rows into private QC,
benchmark replay or inference. Both paths reuse `experiment_pipeline`
helpers and `post_qc_design.rank`; neither replaces Conductor readiness.
A direct substitution would require reviewed identity, evidence-tier,
admission, factor-level and contrast translation. No automatic bridge is
introduced by this receiving increment.

The newly received dry-run graph has eleven cohorts, twenty file nodes,
eleven rights nodes and thirty-one edges, but no sample rows or sample
manifest hashes. It supplies no approved private sample metadata. All
nineteen inputs bound by this catalogue graph remain byte-identical, so
its existing 588 candidates and twelve held designs remain accurate.
The [receiving record](receiving-integration.json) preserves the overlap,
schema boundary, exact incoming repairs and shared-configuration handoff.
