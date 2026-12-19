#!/usr/bin/env python3
"""Tests for the modular reusable medallion workflows and orchestrator."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import a02_supply_chain_audit as a02  # noqa: E402
import a07_ops_telemetry_audit as a07  # noqa: E402

MODULAR_WORKFLOWS = (
    ".github/workflows/reusable-discovery-intake.yml",
    ".github/workflows/reusable-silver-normalize.yml",
    ".github/workflows/reusable-graphrag-build.yml",
    ".github/workflows/reusable-analysis-tranche.yml",
    ".github/workflows/medallion-graphrag-orchestrator.yml",
)


class TestModularWorkflows(unittest.TestCase):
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
            env = {
                **os.environ,
                "DRY_RUN": "true",
                "GITHUB_SHA": "a" * 40,
                "SOURCE_REVISION": "a" * 40,
                "EXPECTED_SHA256": hashlib.sha256(payload).hexdigest(),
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


if __name__ == "__main__":
    unittest.main()
