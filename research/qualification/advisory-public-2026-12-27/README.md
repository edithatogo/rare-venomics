# Advisory comparison on public repository work

This is the frozen input to a read-only comparison for
[WP-ASSURANCE-01](../../../conductor/work-packages/WP-ASSURANCE-01.json).
The [qualification receipt](qualification.json) covers preparation,
offline tests and an earlier retrieval pilot. A live result needs a
separate successful protected run and replay.

## Which judgments count

The [protocol](protocol.json) fixes five issues, five pull requests and
three failed runs from the public repository. The
[snapshot](snapshot.json) captures maintainer engineering work. It
excludes comments, log bodies and participant records. Failed steps give
context without establishing their cause. The [inventory](inventory.json)
contains seven labels, seven precedents and the paths and hashes of 107
packages at `44e8ed9d905223fdc351766317f6d078653e3354`. The workflow
checks out this exact catalogue separately from its own source.

Two agents in separate contexts saw the full candidate texts and the
cases before scoring. They independently recorded [judgments](judgments.json).
Their model family is shared. No human review or external timestamp
attestation is claimed. The [reference](reference.json) uses exact set
agreement. Each of the 13 cases contributes one judgment per kind. The
39 judgments comprise 24 positives, nine explicit negatives and six
unresolved cases. Disagreement and uncertainty stay unresolved.

Each of ten related-work families stays in one split. Five cases form
development, four calibration and four held out, by snapshot update
time. These are retrospective snapshots. The catalogue can contain
information from later work. No threshold was fitted. These cases cannot
establish future performance, maintainer acceptance or calibration.

## How to run and read the comparison

Use the existing A07 advisory reranker pilot on protected main with
`public_panel` enabled. The public panel uses the existing CPU runtime
and offline caches. Preserve the bootstrap and all four files under
`public-panel/` from the same successful attempt. Check the provider
repository, workflow, revision, tree, job steps and artifact hash. Use
the same runner source with the fixed catalogue to verify the saved
comparison without importing the optional model runtime.

```sh
python scripts/advisory_public_snapshot.py \
  --inventory-root "$FROZEN_CHECKOUT" \
  --output-dir "$ARTIFACT/public-panel" --verify
```

The three comparisons share the same deterministic and lexical baseline.
Each uses at most ten candidates per kind. The alternatives rerank that
shortlist with MiniLM, rank a BGE hybrid shortlist by lexical score, or
rerank the hybrid shortlist with MiniLM. Each comparison fits the
existing four MiB input limit. Never sum repeated baselines. Report
shortlist recall separately from reciprocal rank and recall at five.
Keep explicit negatives, missing observations and unresolved cases in
their own categories. See the
[reference rules](../advisory-reranker-2026-12-17/real-task-reference-protocol.md).

If one backend fails, the job retains available comparisons and marks
unavailable methods. Missing scores preserve shortlist evidence. Missing
requests have no shortlist. Missing positive observations contribute
zero observed hits to the full denominator. Missing rankings cannot be
scored as paired regressions. The job fails and a partial inventory
cannot pass replay. An interruption before execution can leave no
comparison. Offline consistency alone cannot demonstrate inference.

The [review](review.json) records both independent challenges and repairs.
Run the following from the repository root for the offline controls.

```sh
PYTHONPATH=scripts:tools/hf-release python -m unittest \
  scripts/tests/test_advisory_public_snapshot.py \
  scripts/tests/test_advisory_reference_evaluation.py \
  scripts/tests/test_advisory_triage.py \
  scripts/tests/test_advisory_reranker.py \
  scripts/tests/test_dense_encoder.py scripts/tests/test_dense_retrieval.py \
  scripts/tests/test_a07_ops_telemetry_audit.py \
  scripts/tests/test_a02_supply_chain_audit.py
```

## Earlier shared retrieval evidence

The [initial pilot](../advisory-reranker-2026-12-17/receiving.json)
records the received PR #371 tree. Its seven-day model archives have
expired. The separate [PR #445 main run][dense] still had both model
archives when checked. For each one, all 15 files matched the downloaded
archive inventory. Its source, model and dependency locks matched the
exact revision. Recomputing retrieval and evaluation from cold and
offline-warm embeddings reproduced all four reports for 118 candidates,
13 judged queries and two unjudged queries. Vector differences were zero
within each model. MiniLM truncated 11 chunks and BGE truncated none.

These measurements concern the existing small encoders and package
queries. The gated biomedical challenger has no execution, numerical
reference or independent task qualification here. No new issue writes,
automatic labels, scientific decisions or model adoption follow.

[dense]: https://github.com/edithatogo/rare-venomics/actions/runs/50656818035
