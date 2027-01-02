#!/usr/bin/env python3
"""Tests for the modular reusable medallion workflows and orchestrator."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import a02_supply_chain_audit as a02  # noqa: E402
import a07_ops_telemetry_audit as a07  # noqa: E402
import advisory_triage as triage  # noqa: E402
import factorial_pipeline as fp  # noqa: E402
import layered_hybrid_graphrag as lhg  # noqa: E402

MODULAR_WORKFLOWS = (
    ".github/workflows/reusable-discovery-intake.yml",
    ".github/workflows/reusable-silver-normalize.yml",
    ".github/workflows/reusable-graphrag-build.yml",
    ".github/workflows/reusable-analysis-tranche.yml",
    ".github/workflows/medallion-graphrag-orchestrator.yml",
)

REUSABLE_PYTHON_QUALIFICATION = ".github/workflows/reusable-python-qualification.yml"
PYTHON_QUALIFICATION_CALLERS: tuple[tuple[str, str, str, int, bool], ...] = (
    (".github/workflows/t01-t07-qualification.yml", "t01-t07-qualification", "t01-t07", 20, True),
    (".github/workflows/t03-t04-qualification.yml", "t03-t04-qualification", "t03-t04", 30, True),
    (
        ".github/workflows/t05-v01-v02-qualification.yml",
        "t05-v01-v02-qualification",
        "t05-v01-v02",
        30,
        True,
    ),
    (".github/workflows/t06-pgx-qualification.yml", "t06-pgx-qualification", "t06-pgx", 20, True),
    (
        ".github/workflows/t02-selected40-bundle-check.yml",
        "t02-selected40-bundle-check",
        "t02-selected40",
        15,
        True,
    ),
    (
        ".github/workflows/t01-lysosomal-metadata-search.yml",
        "metadata-only",
        "t01-lysosomal-metadata",
        20,
        False,
    ),
)


class TestModularWorkflows(unittest.TestCase):
    def test_work_package_handoff_to_advisory_triage(self) -> None:
        cases = ROOT / "research/qualification/advisory-reranker-2026-12-17/cases.json"
        inputs = triage.prepare_dense_inputs(
            triage.load_json(cases), ROOT, ROOT / "conductor/triage-candidates.json"
        )
        self.assertIsNotNone(inputs)
        assert inputs is not None
        corpus, _ = inputs
        self.assertCountEqual(
            (row["id"] for row in corpus["documents"] if row["kind"] == "package"),
            (f"package:{path.stem}" for path in (ROOT / "conductor/work-packages").glob("*.json")),
        )

    def test_publisher_source_inventory_matches_tracked_modules(self):
        review_path = ROOT / ".github/opengrep-reviewed-findings.json"
        inventory = json.loads(review_path.read_bytes())
        self.assertEqual(inventory["source_path"], "tools/hf-release")
        tracked = subprocess.check_output(
            [
                "git",
                "ls-files",
                "-z",
                "--",
                "tools/hf-release/*.py",
                ":(exclude)tools/hf-release/tests/",
            ],
            cwd=ROOT,
            text=True,
        ).split("\0")
        expected = {}
        for name in filter(None, tracked):
            path = ROOT / name
            self.assertFalse(path.is_symlink(), name)
            expected[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertTrue(expected)
        self.assertCountEqual((item["path"] for item in inventory["files"]), expected)
        for item in inventory["files"]:
            with self.subTest(path=item["path"]):
                self.assertEqual(item["sha256"], expected[item["path"]])

    def test_consumers_share_exact_handoffs(self) -> None:
        jobs = yaml.safe_load((ROOT / MODULAR_WORKFLOWS[-1]).read_text())["jobs"]
        for producer, first, second in [
            ("graphrag", "reconcile", "scientific-plan"),
            ("scientific-plan", "scientific-family", "scientific-reconcile"),
        ]:

            def handoff(job: str, source: str = producer) -> list[dict[str, object]]:
                steps: list[dict[str, object]] = jobs[job]["steps"]
                return [step for step in steps if f"needs.{source}.outputs." in str(step)]

            shared = handoff(first)
            self.assertIn(f"needs.{producer}.outputs.artifact-id", str(shared[0]["with"]))
            self.assertIn(f"needs.{producer}.outputs.plan-sha256", str(shared[1]["env"]))
            self.assertIn("sha256sum --check --strict", str(shared[1]["run"]))
            self.assertEqual(shared[0], handoff(second)[0])
            if producer == "graphrag":
                self.assertEqual(shared[1], handoff(second)[1])

    def test_modular_workflows_pass_a02_and_a07(self) -> None:
        for rel_path in MODULAR_WORKFLOWS:
            wf_path = ROOT / rel_path
            self.assertTrue(wf_path.is_file(), f"Missing workflow: {rel_path}")
            _summary, findings = a02.audit_workflow_file(ROOT, wf_path)
            self.assertEqual(findings, [], f"A02 findings in {rel_path}: {findings}")

        with tempfile.TemporaryDirectory() as tmp:
            snapshot = ROOT / "research/qualification/assurance-2026-12-11/operations-input.json"
            result = a07.run_audit(ROOT, snapshot, source_revision="0" * 40)
            wba = result["workflow_budget_audit"]
            self.assertEqual(wba["budget_violation_count"], 0)
            self.assertEqual(wba["cron_schedule_audit"]["utc_collision_count"], 0)
            self.assertGreaterEqual(wba["workflow_count"], 41)
            del tmp

    def test_graph_and_discovery_use_verified_producer_artifacts(self) -> None:
        def workflow(name: str) -> str:
            return (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")

        discovery = workflow("reusable-discovery-intake.yml")
        graph = workflow("reusable-graphrag-build.yml")
        steps = yaml.safe_load(graph)["jobs"]["graphrag-build"]["steps"]
        names = [s.get("name") for s in steps]
        position = names.index("Verify reviewed Silver addresses on the public graph")
        self.assertLess(names.index("Build and verify Layered Hybrid GraphRAG snapshot"), position)
        self.assertLess(
            position, names.index("Receive the two fixed complete historical result families")
        )
        reader = steps[position]
        self.assertIn("github.event.pull_request.head.repo.id == 1467227964", reader["if"])
        self.assertIn("github.ref == 'refs/heads/main'", reader["if"])
        self.assertNotIn("secrets.", str(reader))
        self.assertIn("test_receive_plan.py", reader["run"])
        self.assertIn("artifacts/medallion/silver-range-check.json", reader["run"])
        self.assertIn("duckdb==2.0.1", reader["run"])
        analysis = workflow("reusable-analysis-tranche.yml")
        orchestrator = workflow("medallion-graphrag-orchestrator.yml")
        for producer in (discovery, graph):
            self.assertIn("artifact-id:", producer)
            self.assertIn("payload-sha256:", producer)
            self.assertIn("source-revision:", producer)
            self.assertIn("github.run_attempt", producer)
        self.assertNotIn("layered_hybrid_graphrag.py build", analysis)
        self.assertNotIn("factorial_pipeline.py plan", analysis)
        self.assertNotIn("medallion_live_checks.py discovery-report", orchestrator)
        self.assertIn("artifact-ids:", analysis)
        self.assertIn("artifact-ids:", orchestrator)
        self.assertIn("sha256sum --check --strict", analysis)
        self.assertIn("sha256sum --check --strict", orchestrator)
        self.assertIn('test "$DRY_RUN" = true', analysis)
        self.assertIn("needs.graphrag.outputs.artifact-id", orchestrator)
        self.assertIn("needs.discovery.outputs.artifact-id", orchestrator)
        self.assertNotIn("force=true", orchestrator)

    def test_analysis_checkout_rejects_changed_or_unavailable_event_source(self) -> None:
        workflow = (ROOT / ".github/workflows/reusable-analysis-tranche.yml").read_text(
            encoding="utf-8"
        )
        checkout = workflow.split("      - uses: actions/checkout@", 1)[1]
        checkout = checkout.split("\n      - ", 1)[0]
        self.assertNotIn("\n          ref:", checkout)
        self.assertNotIn("\n          repository:", checkout)
        self.assertIn("persist-credentials: false", checkout)
        self.assertIn("submodules: false", checkout)
        self.assertLess(
            workflow.index("Verify the event-bound checkout"),
            workflow.index("      - uses: astral-sh/setup-uv@"),
        )
        script = self.workflow_script(
            "reusable-analysis-tranche.yml", "Verify the event-bound checkout"
        )
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()

        def receive(expected: str, directory: Path, **environment: str) -> int:
            return subprocess.run(
                ["bash", "-c", script],
                cwd=directory,
                env={**os.environ, "GITHUB_SHA": expected, **environment},
                capture_output=True,
                check=False,
            ).returncode

        self.assertEqual(receive(revision, ROOT), 0)
        changed = ("0" if revision[0] != "0" else "1") + revision[1:]
        self.assertNotEqual(receive(changed, ROOT), 0)
        self.assertNotEqual(receive("", ROOT), 0)
        self.assertNotEqual(receive("refs/heads/main", ROOT), 0)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            git = directory / "git"
            git.write_text(
                "#!/bin/sh\nprintf '%s\\n' \"$GITHUB_SHA\"\nexit 1\n",
                encoding="utf-8",
            )
            git.chmod(0o700)
            self.assertNotEqual(
                receive(revision, ROOT, PATH=str(directory) + os.pathsep + os.environ["PATH"]),
                0,
            )

    def test_exact_handoff_rejects_tampering_and_non_dry_run(self) -> None:
        workflow = (ROOT / ".github/workflows/reusable-analysis-tranche.yml").read_text(
            encoding="utf-8"
        )
        block = workflow.split(
            "      - name: Verify graph handoff and metadata-only execution boundary\n", 1
        )[1].split("\n      - name:", 1)[0]
        script = textwrap.dedent(block.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifacts/medallion/graphrag-snapshot.json"
            path.parent.mkdir(parents=True)
            payload = b'{"synthetic":true}\n'
            path.write_bytes(payload)
            plan = path.with_name("factorial-plan.json")
            plan_payload = b'{"synthetic_plan":true}\n'
            plan.write_bytes(plan_payload)
            env = {
                **os.environ,
                "DRY_RUN": "true",
                "GITHUB_SHA": "a" * 40,
                "SOURCE_REVISION": "a" * 40,
                "EXPECTED_SHA256": hashlib.sha256(payload).hexdigest(),
                "EXPECTED_PLAN_SHA256": hashlib.sha256(plan_payload).hexdigest(),
            }

            def receive(**changes: str) -> int:
                return subprocess.run(
                    ["bash", "-c", script],
                    cwd=tmp,
                    env={**env, **changes},
                    capture_output=True,
                    check=False,
                ).returncode

            self.assertEqual(receive(), 0)
            self.assertNotEqual(receive(EXPECTED_PLAN_SHA256="bad"), 0)
            plan.write_bytes(b"changed plan")
            self.assertNotEqual(receive(), 0)
            plan.unlink()
            self.assertNotEqual(receive(), 0)
            other_plan = Path(tmp) / "other-plan.json"
            other_plan.write_bytes(plan_payload)
            plan.symlink_to(other_plan)
            self.assertNotEqual(receive(), 0)
            plan.unlink()
            plan.write_bytes(plan_payload)
            self.assertNotEqual(receive(DRY_RUN="false"), 0)
            self.assertNotEqual(receive(SOURCE_REVISION="b" * 40), 0)
            self.assertNotEqual(receive(EXPECTED_SHA256="bad"), 0)
            path.write_bytes(b"changed")
            self.assertNotEqual(receive(), 0)
            path.unlink()
            self.assertNotEqual(receive(), 0)
            other = Path(tmp) / "other.json"
            other.write_bytes(payload)
            path.symlink_to(other)
            self.assertNotEqual(receive(), 0)

    def test_orchestrator_uses_bare_self_refs_and_medallion_dag(self) -> None:
        orch = (ROOT / ".github/workflows/medallion-graphrag-orchestrator.yml").read_text(
            encoding="utf-8"
        )
        doc = yaml.safe_load(orch)
        paths = doc.get("on", doc.get(True))["pull_request"]["paths"]
        inputs = {
            *fp.SOURCE_PATHS,
            *fp.ep.ENVIRONMENT_PATHS,
            "research/experiments/pipeline.json",
            "scripts/graphrag_snapshot.py",
            "scripts/layered_hybrid_graphrag.py",
            "scripts/silver_feature_lake.py",
        }
        for ref in lhg.sfl.received_publications(ROOT).values():
            assert ref is not None
            inputs.add(ref["receipt_path"])
            if "normalization_path" in ref:
                inputs.add(ref["normalization_path"])
                inputs.update(
                    f"research/releases/{key}/manifest.json" for key in ref["source_manifests"]
                )
        for path in sorted(inputs):
            with self.subTest(path=path):
                self.assertTrue(any(fnmatch.fnmatchcase(path, pattern) for pattern in paths))
        for reusable in (
            "$/" + ".github/workflows/reusable-discovery-intake.yml",
            "$/" + ".github/workflows/reusable-silver-normalize.yml",
            "$/" + ".github/workflows/reusable-graphrag-build.yml",
            "$/" + ".github/workflows/reusable-analysis-tranche.yml",
        ):
            self.assertIn(f"uses: {reusable}", orch)
            self.assertNotIn(f"{reusable}@", orch)
        self.assertIn("needs: discovery", orch)
        self.assertIn("needs: silver", orch)
        self.assertIn("needs: graphrag", orch)

    @staticmethod
    def workflow_script(name: str, step: str) -> str:
        workflow = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
        block = workflow.split("      - name: " + step + "\n", 1)[1]
        block = block.split("\n      - ", 1)[0]
        return textwrap.dedent(block.split("        run: |\n", 1)[1])

    def test_complete_matrix_handoff_uses_one_locked_runtime_and_keeps_attempts(self):
        graph = (ROOT / ".github/workflows/reusable-graphrag-build.yml").read_text()
        analysis = (ROOT / ".github/workflows/reusable-analysis-tranche.yml").read_text()
        orchestrator = (ROOT / ".github/workflows/medallion-graphrag-orchestrator.yml").read_text()
        (query,) = [
            line for line in graph.splitlines() if "layered_hybrid_graphrag.py query" in line
        ]
        self.assertIn("--with-evidence --out artifacts/medallion/hybrid-query-sample.json", query)
        self.assertIn("factorial_pipeline.py plan --snapshot", graph)
        self.assertIn("factorial_pipeline.py matrix --snapshot", graph)
        self.assertIn("factorial_pipeline.py consumer-intents", graph)
        self.assertIn("github.repository_id == '1467227964'", graph)
        self.assertIn("github.ref == 'refs/heads/main'", graph)
        self.assertIn(
            "(github.event_name == 'workflow_dispatch' || github.event_name == 'schedule')",
            graph,
        )
        self.assertEqual(graph.count("factorial_pipeline.py receive-result"), 2)
        self.assertIn(
            "--receiver vit --hub-revision 0471b1d2822a939a3de088d9f62f6a77e24e07b5", graph
        )
        self.assertIn("layered_hybrid_graphrag.py merge-received", graph)
        self.assertLess(graph.index("merge-received"), graph.index("factorial_pipeline.py plan"))
        self.assertIn("matrix: ${{ fromJSON(needs.graphrag.outputs.matrix) }}", orchestrator)
        self.assertIn("shard_index: ${{ matrix.shard_index }}", orchestrator)
        self.assertNotIn("shard_index: '0'", orchestrator)
        self.assertIn("max-parallel: 2", orchestrator)
        self.assertIn("plan_sha256: ${{ needs.graphrag.outputs.plan-sha256 }}", orchestrator)
        self.assertIn("--plan artifacts/medallion/factorial-plan.json", analysis)
        self.assertIn('--attempt-id "run-$GITHUB_RUN_ID-attempt-$GITHUB_RUN_ATTEMPT"', analysis)
        self.assertIn("--compact", analysis)
        self.assertIn("pattern: medallion-tranche-receipt-*", orchestrator)
        self.assertIn("merge-multiple: false", orchestrator)
        self.assertIn("if: always() && needs.graphrag.result == 'success'", orchestrator)
        self.assertIn("if: always() && steps.handoff.outcome == 'success'", orchestrator)
        for workflow in (graph, analysis, orchestrator):
            for line in workflow.splitlines():
                if "uv run " in line:
                    self.assertIn("--project tools/hf-release --frozen --python 3.15.2", line)

    def test_workflow_reconciliation_retains_retries_and_fails_on_missing_receipts(self):
        script = self.workflow_script(
            "medallion-graphrag-orchestrator.yml",
            "Reconcile all scheduled held failed and missing cells",
        )
        launch = (
            "uv run --project tools/hf-release --frozen --python 3.15.2 python "
            "scripts/factorial_pipeline.py"
        )
        self.assertIn(launch, script)
        # Use this hosted test's already locked interpreter for the actual CLI.
        script = script.replace(
            launch, shlex.join([sys.executable, str(ROOT / "scripts/factorial_pipeline.py")])
        )
        snapshot = lhg.build_layered_graphrag(ROOT)
        plan = fp.plan_factorial_cells(snapshot, fp.load_analysis_tranches(ROOT))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            inputs = root / "artifacts/medallion"
            inputs.mkdir(parents=True)
            (inputs / "graphrag-snapshot.json").write_text(json.dumps(snapshot))
            (inputs / "factorial-plan.json").write_text(json.dumps(plan))
            destination = root / "runner/factorial-reconciliation"
            receipt_paths = []
            for index, shard in enumerate(plan["shards"]):
                path = destination / "receipts" / f"shard-{index}" / "tranche-receipt.json"
                path.parent.mkdir(parents=True)
                report = fp.execute_shard(
                    snapshot,
                    plan,
                    tranche_id=shard["tranche_id"],
                    shard_index=shard["shard_index"],
                    attempt_id="attempt-2",
                    include_snapshot=False,
                )
                path.write_text(json.dumps(report))
                receipt_paths.append(path)
            first = plan["shards"][0]
            failed_path = destination / "receipts/earlier-failed/tranche-receipt.json"
            failed_path.parent.mkdir()
            failed_path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "status": "failed",
                        "tranche_id": first["tranche_id"],
                        "shard_index": first["shard_index"],
                        "attempt_id": "attempt-1",
                        "plan_sha256": plan["plan_sha256"],
                        "graph_rev": plan["graph_rev"],
                        "error_type": "OSError",
                        "scientific_admission": False,
                    }
                )
            )

            def receive():
                return subprocess.run(
                    ["bash", "-c", script],
                    cwd=root,
                    env={
                        **os.environ,
                        "RUNNER_TEMP": str(root / "runner"),
                        "GITHUB_OUTPUT": str(root / "outputs"),
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )

            result = receive()
            self.assertEqual(result.returncode, 0, result.stderr)
            final = destination / "reconciliation.json"
            self.assertEqual(
                (root / "outputs").read_text().strip(),
                "reconciliation-sha256=" + hashlib.sha256(final.read_bytes()).hexdigest(),
            )
            received = json.loads(final.read_text())
            self.assertEqual(len(received["attempts"]), len(plan["shards"]) + 1)
            self.assertTrue(any(row["status"] == "failed" for row in received["attempts"]))
            self.assertEqual(sum(received["counts"].values()), plan["total_cells"])
            self.assertFalse(received["scientific_admission"])
            final.unlink()
            receipt_paths[0].unlink()
            failed_path.unlink()
            result = receive()
            self.assertNotEqual(result.returncode, 0)
            received = json.loads(final.read_text())
            self.assertFalse(received["all_shards_succeeded"])
            self.assertEqual(received["counts"]["not_executed"], len(first["cell_ids"]))
            self.assertEqual(received["counts"]["held"], plan["status_counts"]["held"])

    def test_workflow_final_status_cannot_hide_a_missing_or_failed_reconciler(self):
        script = self.workflow_script(
            "medallion-graphrag-orchestrator.yml",
            "Retain reconciliation status even when the receiver could not start",
        )
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                **os.environ,
                "RUNNER_TEMP": tmp,
                "GITHUB_RUN_ID": "123",
                "GITHUB_RUN_ATTEMPT": "2",
                "GITHUB_SHA": "a" * 40,
                "HANDOFF_OUTCOME": "success",
                "ATTEMPTS_OUTCOME": "success",
                "RECONCILIATION_OUTCOME": "success",
                "EXPECTED_SHARD_COUNT": "2",
                "MATRIX_RESULT": "success",
            }
            zero = {"EXPECTED_SHARD_COUNT": "0", "MATRIX_RESULT": "skipped"}
            for changes, expected_status in (
                ({}, "metadata_complete"),
                ({"HANDOFF_OUTCOME": "failure"}, "incomplete"),
                ({"RECONCILIATION_OUTCOME": "skipped"}, "incomplete"),
                ({"RECONCILIATION_OUTCOME": "failure"}, "incomplete"),
                ({"ATTEMPTS_OUTCOME": "failure"}, "incomplete"),
                ({"MATRIX_RESULT": "failure"}, "incomplete"),
                ({"MATRIX_RESULT": "skipped"}, "incomplete"),
                ({"MATRIX_RESULT": "failure", "EXPECTED_SHARD_COUNT": "0"}, "incomplete"),
                (zero, "metadata_complete"),
                ({**zero, "ATTEMPTS_OUTCOME": "failure"}, "incomplete"),
                ({**zero, "ATTEMPTS_OUTCOME": "skipped"}, "incomplete"),
                ({**zero, "ATTEMPTS_OUTCOME": "cancelled"}, "incomplete"),
                ({**zero, "GITHUB_RUN_ATTEMPT": "1"}, "incomplete"),
                (
                    {**zero, "GITHUB_RUN_ATTEMPT": "1", "ATTEMPTS_OUTCOME": "skipped"},
                    "metadata_complete",
                ),
            ):
                with self.subTest(changes=changes):
                    result = subprocess.run(
                        ["bash", "-c", script],
                        env={**env, **changes},
                        capture_output=True,
                        check=False,
                    )
                    status = json.loads(
                        (Path(tmp) / "factorial-reconciliation/workflow-status.json").read_text()
                    )
                    self.assertEqual(status["status"], expected_status)
                    self.assertEqual(result.returncode == 0, expected_status == "metadata_complete")
                    self.assertFalse(status["scientific_admission"])
                    self.assertFalse(status["fresh_numerical_execution"])

    def test_scientific_handoff_rejects_changed_source_bytes_and_untrusted_plan(self):
        script = self.workflow_script(
            "medallion-graphrag-orchestrator.yml", "Verify scientific execution handoff"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = root / "artifacts/scientific/plan.json"
            plan.parent.mkdir(parents=True)
            content = {
                "source_revision": "a" * 40,
                "orchestration_run_id": 123,
                "orchestration_run_attempt": 2,
                "execution_enabled": True,
            }

            def receive(change=None, **environment):
                payload = json.dumps({**content, **(change or {})}).encode()
                plan.write_bytes(payload)
                return subprocess.run(
                    ["bash", "-c", script],
                    cwd=root,
                    env={
                        **os.environ,
                        "GITHUB_SHA": "a" * 40,
                        "GITHUB_RUN_ID": "123",
                        "GITHUB_RUN_ATTEMPT": "2",
                        "EXPECTED_PLAN_SHA256": hashlib.sha256(payload).hexdigest(),
                        **environment,
                    },
                    capture_output=True,
                    check=False,
                ).returncode

            self.assertEqual(receive(), 0)
            self.assertNotEqual(receive(GITHUB_SHA="b" * 40), 0)
            self.assertNotEqual(receive({"source_revision": "b" * 40}), 0)
            self.assertNotEqual(receive({"orchestration_run_id": 124}), 0)
            self.assertNotEqual(receive({"orchestration_run_attempt": 1}), 0)
            script = self.workflow_script(
                "medallion-graphrag-orchestrator.yml", "Verify scientific reconciliation handoff"
            )
            self.assertEqual(receive(), 0)
            self.assertNotEqual(receive({"orchestration_run_attempt": 1}), 0)
            script = self.workflow_script(
                "medallion-graphrag-orchestrator.yml", "Verify scientific execution handoff"
            )
            self.assertNotEqual(receive({"execution_enabled": False}), 0)
            self.assertNotEqual(receive(EXPECTED_PLAN_SHA256="bad"), 0)
            self.assertNotEqual(receive(EXPECTED_PLAN_SHA256="c" * 64), 0)

    def test_scientific_final_status_retains_missing_and_failed_receiving(self):
        script = self.workflow_script(
            "medallion-graphrag-orchestrator.yml", "Retain scientific reconciliation status"
        )
        with tempfile.TemporaryDirectory() as tmp:
            environment = {
                **os.environ,
                "RUNNER_TEMP": tmp,
                "GITHUB_RUN_ID": "123",
                "GITHUB_RUN_ATTEMPT": "2",
                "GITHUB_SHA": "a" * 40,
                "SCIENTIFIC_HANDOFF_OUTCOME": "success",
                "SCIENTIFIC_ATTEMPTS_OUTCOME": "success",
                "SCIENTIFIC_RECONCILIATION_OUTCOME": "success",
                "SCIENTIFIC_EXECUTION_ENABLED": "true",
                "MATRIX_RESULT": "success",
            }
            for changed, complete in (
                ({}, True),
                ({"SCIENTIFIC_HANDOFF_OUTCOME": "failure"}, False),
                ({"SCIENTIFIC_RECONCILIATION_OUTCOME": "failure"}, False),
                ({"SCIENTIFIC_RECONCILIATION_OUTCOME": "skipped"}, False),
                ({"SCIENTIFIC_ATTEMPTS_OUTCOME": "failure"}, False),
                ({"MATRIX_RESULT": "failure"}, False),
                ({"MATRIX_RESULT": "skipped"}, False),
                ({"MATRIX_RESULT": "cancelled", "SCIENTIFIC_EXECUTION_ENABLED": "false"}, False),
                (
                    {
                        "SCIENTIFIC_ATTEMPTS_OUTCOME": "skipped",
                        "SCIENTIFIC_EXECUTION_ENABLED": "false",
                        "MATRIX_RESULT": "skipped",
                    },
                    True,
                ),
            ):
                with self.subTest(changed=changed):
                    result = subprocess.run(
                        ["bash", "-c", script],
                        env={**environment, **changed},
                        capture_output=True,
                        check=False,
                    )
                    receipt = json.loads(
                        (Path(tmp) / "scientific-reconciliation/workflow-status.json").read_text()
                    )
                    self.assertEqual(result.returncode == 0, complete)
                    self.assertEqual(receipt["status"], "complete" if complete else "incomplete")
                    self.assertFalse(receipt["scientific_admission"])

    def test_scientific_matrix_is_closed_and_real_parquet_is_separately_qualified(self):
        workflow = (ROOT / ".github/workflows/medallion-graphrag-orchestrator.yml").read_text()
        scientific = workflow.split("\n  scientific-family:\n", 1)[1].split(
            "\n  scientific-reconcile:\n", 1
        )[0]
        self.assertIn("consumer: [first-results, vit]", scientific)
        self.assertIn("github.repository_id == '1467227964'", scientific)
        self.assertIn("github.ref == 'refs/heads/main'", scientific)
        self.assertIn("actions: write", scientific)
        self.assertIn("inputs.execute_frozen_replays == true", scientific)
        self.assertNotIn("github.event_name == 'schedule'", scientific)
        replay_input = workflow.split("      execute_frozen_replays:\n", 1)[1].split(
            "\n  pull_request:", 1
        )[0]
        self.assertIn("default: false", replay_input)
        self.assertIn("cancel-in-progress: false", scientific)
        self.assertIn("max-parallel: 2", scientific)
        self.assertIn("needs.scientific-plan.outputs.execution-enabled == 'true'", scientific)
        self.assertNotIn("workflow_call", scientific)
        reconciliation = self.workflow_script(
            "medallion-graphrag-orchestrator.yml",
            "Reconcile scientific families and validate real Parquet readback",
        )
        self.assertIn("--with pyarrow==26.0.1", reconciliation)
        self.assertIn("-mindepth 2 -maxdepth 2", reconciliation)
        self.assertIn("scripts/scientific_tranche_pipeline.py reconcile", reconciliation)
        self.assertIn("pattern: medallion-scientific-attempt-*", workflow)
        self.assertIn("name: medallion-scientific-gold-", workflow)
        self.assertIn("path: artifacts/scientific/gold/", workflow)

    def test_python_qualification_workflows_pass_a02_and_a07(self) -> None:
        targets = (
            REUSABLE_PYTHON_QUALIFICATION,
            *(caller[0] for caller in PYTHON_QUALIFICATION_CALLERS),
        )
        for rel_path in targets:
            wf_path = ROOT / rel_path
            self.assertTrue(wf_path.is_file(), f"Missing workflow: {rel_path}")
            _summary, findings = a02.audit_workflow_file(ROOT, wf_path)
            self.assertEqual(findings, [], f"A02 findings in {rel_path}: {findings}")

        snapshot = ROOT / "research/qualification/assurance-2026-12-11/operations-input.json"
        result = a07.run_audit(ROOT, snapshot, source_revision="0" * 40)
        wba = result["workflow_budget_audit"]
        self.assertEqual(wba["budget_violation_count"], 0)
        self.assertEqual(wba["cron_schedule_audit"]["utc_collision_count"], 0)
        self.assertGreaterEqual(wba["workflow_count"], 41)

    def test_python_qualification_callers_use_immutable_self_refs(self) -> None:
        expected_ref = "$/" + REUSABLE_PYTHON_QUALIFICATION
        for (
            rel_path,
            job_id,
            profile,
            timeout_minutes,
            _setup_python,
        ) in PYTHON_QUALIFICATION_CALLERS:
            with self.subTest(workflow=rel_path):
                doc = yaml.safe_load((ROOT / rel_path).read_text(encoding="utf-8"))
                self.assertEqual(doc["permissions"], {"contents": "read"})
                jobs = doc["jobs"]
                self.assertEqual(list(jobs.keys()), [job_id])
                job = jobs[job_id]
                self.assertNotIn("steps", job)
                self.assertEqual(job["permissions"], {"contents": "read"})
                uses_ref = str(job["uses"])
                self.assertEqual(uses_ref, expected_ref)
                self.assertNotIn("@", uses_ref)
                self.assertFalse(uses_ref.startswith("./"))
                self.assertEqual(job["with"]["profile"], profile)
                self.assertEqual(job["with"]["timeout_minutes"], timeout_minutes)

                triggers = doc.get("on", doc.get(True))
                self.assertIn(REUSABLE_PYTHON_QUALIFICATION, triggers["pull_request"]["paths"])
                if profile != "t01-lysosomal-metadata":
                    self.assertIn(REUSABLE_PYTHON_QUALIFICATION, triggers["push"]["paths"])
                if rel_path.endswith("t01-lysosomal-metadata-search.yml"):
                    self.assertNotIn("push", triggers)
                    self.assertNotIn("concurrency", doc)
                    guard = str(job["if"])
                    self.assertIn("github.repository == 'edithatogo/rare-venomics'", guard)
                    self.assertIn("1467227964", guard)
                    self.assertIn("refs/heads/main", guard)
                elif rel_path.endswith("t06-pgx-qualification.yml"):
                    self.assertTrue(doc["concurrency"]["cancel-in-progress"])
                elif rel_path.endswith("t03-t04-qualification.yml"):
                    self.assertIn("inputs.bundle_path", str(job["with"]["manifest_path"]))

    def test_t05_public_metadata_only_runs_for_fixed_protected_main_dispatch(self):
        command = self.workflow_script(
            "reusable-python-qualification.yml", "Execute allowlisted qualification profile"
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root / "python3"
            app.write_text('#!/bin/sh\nprintf "%s\\n" "$*"\n')
            app.chmod(0o755)
            env = {
                **os.environ,
                "PATH": folder + os.pathsep + os.environ["PATH"],
                "PROFILE": "t05-v01-v02",
                "EVENT_NAME": "workflow_dispatch",
                "INPUT_MODE": "public-metadata",
                "INPUT_SUITE": "t05",
                "MANIFEST_PATH": "",
                "EXPECTED_SHA256": "",
                "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
                "GITHUB_REPOSITORY_ID": "1467227964",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_REF_PROTECTED": "true",
                "RUNNER_TEMP": folder,
            }

            def run(**kwargs):
                return subprocess.run(
                    ["bash", "-c", command],
                    env=dict(env, **kwargs),
                    capture_output=True,
                    text=True,
                    check=False,
                )

            target = "scripts/t05_multiomics_reconcile.py"
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(
                f"{target} --out-dir {folder}/t05-v01-v02-qualification-out", result.stdout
            )
            self.assertIn("test_qualification_manifest.py", result.stdout)
            for field in (
                "GITHUB_REPOSITORY",
                "GITHUB_REPOSITORY_ID",
                "GITHUB_REF",
                "GITHUB_REF_PROTECTED",
                "MANIFEST_PATH",
                "EXPECTED_SHA256",
                "INPUT_SUITE",
            ):
                with self.subTest(field=field):
                    result = run(**{field: "other"})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn(target, result.stdout)
            for event in ("push", "pull_request"):
                result = run(EVENT_NAME=event)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn(target, result.stdout)
                self.assertIn("qualification_runner.py qualify", result.stdout)

    def test_python_qualification_rejects_invalid_profiles_and_maps_known_ones(self) -> None:
        reusable = yaml.safe_load(
            (ROOT / REUSABLE_PYTHON_QUALIFICATION).read_text(encoding="utf-8")
        )
        self.assertEqual(reusable["permissions"], {"contents": "read"})
        qualify_job = reusable["jobs"]["qualify"]
        self.assertEqual(qualify_job["permissions"], {"contents": "read"})
        self.assertEqual(qualify_job["timeout-minutes"], 30)
        self.assertEqual(
            qualify_job["steps"][-2]["timeout-minutes"], "${{ inputs.timeout_minutes }}"
        )
        upload_step = qualify_job["steps"][-1]
        self.assertEqual(upload_step["if"], "always() && steps.profile.outcome == 'success'")

        meta_script = self.workflow_script(
            "reusable-python-qualification.yml",
            "Configure allowlisted profile metadata",
        )
        exec_script = self.workflow_script(
            "reusable-python-qualification.yml",
            "Execute allowlisted qualification profile",
        )
        with tempfile.TemporaryDirectory() as tmp:
            for (
                _rel_path,
                _job_id,
                profile,
                timeout_min,
                setup_python,
            ) in PYTHON_QUALIFICATION_CALLERS:
                out_file = Path(tmp) / f"{profile}.out"
                res = subprocess.run(
                    ["bash", "-c", meta_script],
                    env={
                        **os.environ,
                        "PROFILE": profile,
                        "TIMEOUT_MINUTES": str(timeout_min),
                        "GITHUB_OUTPUT": str(out_file),
                        "GITHUB_SHA": "a" * 40,
                        "GITHUB_RUN_ID": "42",
                        "RUNNER_TEMP": tmp,
                    },
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, res.stderr)
                parsed = dict(
                    line.split("=", 1) for line in out_file.read_text(encoding="utf-8").splitlines()
                )
                self.assertEqual(parsed["setup_python"], "true" if setup_python else "false")
                if profile == "t01-lysosomal-metadata":
                    self.assertEqual(
                        parsed["artifact_name"], f"lysosomal-metadata-receipt-{'a' * 40}"
                    )
                else:
                    self.assertTrue(parsed["artifact_name"].endswith(f"-{'a' * 40}-42"))

            for bad_timeout in ("0", "-5", "abc", "16"):
                out_file = Path(tmp) / "bad-timeout.out"
                out_file.write_text("", encoding="utf-8")
                with self.subTest(timeout_minutes=bad_timeout):
                    res = subprocess.run(
                        ["bash", "-c", meta_script],
                        env={
                            **os.environ,
                            "PROFILE": "t02-selected40",
                            "TIMEOUT_MINUTES": bad_timeout,
                            "GITHUB_OUTPUT": str(out_file),
                            "GITHUB_SHA": "a" * 40,
                            "GITHUB_RUN_ID": "42",
                            "RUNNER_TEMP": tmp,
                        },
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertNotEqual(res.returncode, 0)
                    self.assertIn("Invalid timeout_minutes", res.stderr)

            for bad_profile in ("", "unknown-profile", "t01-t07; id", "../t01-t07"):
                out_file = Path(tmp) / "invalid.out"
                out_file.write_text("", encoding="utf-8")
                for label, script in (("metadata", meta_script), ("execute", exec_script)):
                    with self.subTest(step=label, profile=bad_profile):
                        res = subprocess.run(
                            ["bash", "-c", script],
                            env={
                                **os.environ,
                                "PROFILE": bad_profile,
                                "TIMEOUT_MINUTES": "20",
                                "GITHUB_OUTPUT": str(out_file),
                                "GITHUB_SHA": "a" * 40,
                                "GITHUB_RUN_ID": "42",
                                "RUNNER_TEMP": tmp,
                                "EVENT_NAME": "workflow_dispatch",
                                "INPUT_MODE": "",
                                "INPUT_SUITE": "",
                                "MANIFEST_PATH": "",
                                "EXPECTED_SHA256": "",
                            },
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        self.assertNotEqual(res.returncode, 0)
                        self.assertIn("Unsupported qualification profile:", res.stderr)
                        self.assertEqual(out_file.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
