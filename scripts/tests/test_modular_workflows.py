#!/usr/bin/env python3
"""Tests for the modular reusable medallion workflows and orchestrator."""

from __future__ import annotations

import sys
import tempfile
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
