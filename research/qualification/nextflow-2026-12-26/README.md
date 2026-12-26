# Nextflow executor qualification

26 December 2026 · T00 modular workflows

The run guide at `tools/nextflow/README.md` in this revision covers setup,
expected trial outcomes, retained files and rollback. The
[review record](review.json) identifies each implementation and test file
checked before integration. Use the [Actions runs][runs] on the PR and
receiving commit for hosted acceptance.

## Decision

Keep the [direct commands][native] and the existing publisher in place.
Nextflow runs both invented table checks as an isolated comparison. It has
no authority over intake, cohort selection, rights, publication or the
result index. Its checkpoint directory is confined to one job.

The December [orchestration criteria][criteria] require measured recurring
costs or failures before adopting another production executor. The current
comparison tests the runtime. It does not establish such costs or justify
replacing existing analysis methods. No nf-core method was substituted.
The verification and comparison code add maintenance work, including
runtime pins and independent cache and output checks.

## Independent engineering review

Two read-only agent contexts inspected the initial tree and returned
findings separately. Both rechecked the repaired code and the six local
traces. Clinical, cohort, assay and statistical admission checks do not
apply to this synthetic engineering comparison.

| Findings | Observation and resolution |
| --- | --- |
| R05-NF01, R06-NF01 | A timeout or launch error could erase the attempted step from the report. The driver now retains its elapsed time, bounded error type, null exit and applicable controls. |
| R05-NF02, R06-NF02 | The initial checks accepted malformed measurements and stale task identities. The receiver checks trace columns, metrics and cache continuity. A renewed request must use a new task identity. |
| R05-NF03, R06-NF03 | The first local restart reused an earlier successful comparison. Comparison caching is now disabled. Local checks with dummy programs cannot establish the results of the real hosted commands. Require the installed hook, protected checks and exact PR and main artifacts. |
| R06-NF04 | The original rollback omitted the driver, tests and guide link. The reviewer checked the corrected list. |
| R06-NF05 | The [prior T00 receiving record][bronze] reconciles the protected prerequisite and registered transfers. It leaves whole-source coverage open. |
| R06-NF06 | A relative link here would break on retirement. The record now names the guide at the reviewed revision. |

The archive test rejected a new link in the pinned root README. Restoring
that file and linking the guide from `research/local-development.md` cleared
both archive tests without changing the software release manifest.

Before the repairs, the new regression cases produced nine assertion
failures and three errors. All 14 focused tests then passed, with 98%
coverage of the Python driver. The installed Nextflow distribution and
Temurin runtime matched their release digests. Nextflow lint and the
workflow syntax check passed. In a separate local test, two stand-in
programs exercised the real engine. A wrong reference failed with exit 44.
After correction the two table tasks were cached and the comparison ran
again. These observations provide no performance estimate for the hosted
commands or claim about network isolation.

Run the receiver regression tests from a full development clone.

```sh
uv run --project tools/hf-release --frozen --python 3.15.2 python \
  -m unittest discover -s scripts/tests -p test_nextflow_qualification.py
```

[native]: ../../../.github/workflows/reusable-silver-normalize.yml
[runs]: https://github.com/edithatogo/rare-venomics/actions/workflows/nextflow-qualification.yml
[criteria]: ../../acquisition-orchestration-2026-12-07.md#orchestrator-admission-and-migration
[bronze]: ../bronze-bootstrap-2026-12-25/receiving.json
