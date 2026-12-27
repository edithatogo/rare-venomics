"""Evaluate manual Silver publication and reference inspection boundaries.

The small expression reader implements only the boolean/status subset used here.
The actual audit script runs with synthetic package metadata and a mocked command
boundary on the hosted test runner; these tests never audit a live environment or
publish/download scientific payloads.
"""

from __future__ import annotations

import ast
import importlib.metadata
import json
import os
import re
import runpy
import shlex
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github/workflows/publish-hf.yml"
RUNTIME_ACTION = (
    "edithatogo/rare-venomics/.github/actions/publisher-runtime-sbom@"
    "c4a65ab4656eeb75447c7c5f701826a5b9410e79"
)
STATUS_FUNCTIONS = {"always", "success", "failure", "cancelled"}


def job_block(workflow, name):
    # Match the repository's existing workflow-test block extraction convention.
    jobs = workflow.split("\njobs:\n", 1)[1]
    found = re.search(rf"(?ms)^  {re.escape(name)}:\n.*?(?=^  [A-Za-z0-9_-]+:\n|\Z)", jobs)
    if found is None:
        raise AssertionError(f"Missing workflow job {name}")
    return found.group()


def field(block, key, indent):
    """Read a scalar or folded/literal block; reject duplicate declarations."""
    lines = block.splitlines()
    prefix = " " * indent + key + ":"
    matches = [index for index, line in enumerate(lines) if line.startswith(prefix)]
    if len(matches) > 1:
        raise AssertionError(f"Duplicate workflow field {key}")
    if not matches:
        return ""
    index = matches[0]
    value = lines[index][len(prefix) :].strip()
    if value not in {"|", "|-", ">", ">-"}:
        return value
    body = []
    for line in lines[index + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    content = textwrap.dedent("\n".join(body)).strip("\n")
    return " ".join(content.split()) if value.startswith(">") else content


def steps(job):
    body = job.split("    steps:\n", 1)[1]
    return ["        " + block for block in re.split(r"(?m)^      - ", body)[1:]]


def condition(expression, context, *, success=True):
    """Evaluate actual guard text without eval or executing workflow expressions."""
    text = expression.strip()
    if text.startswith("${{") and text.endswith("}}"):
        text = text[3:-2].strip()
    tree = ast.parse(text.replace("&&", " and ").replace("||", " or "), mode="eval")
    explicit_status = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in STATUS_FUNCTIONS
        for node in ast.walk(tree)
    )
    if not explicit_status and not success:
        return False

    def visit(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str | bool):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in {"true", "false"}:
                return node.id == "true"
            return context[node.id]
        if isinstance(node, ast.Attribute):
            return visit(node.value)[node.attr]
        if isinstance(node, ast.BoolOp):
            values = [bool(visit(value)) for value in node.values]
            if isinstance(node.op, ast.And):
                return all(values)
            if isinstance(node.op, ast.Or):
                return any(values)
        if isinstance(node, ast.Compare) and len(node.ops) == len(node.comparators) == 1:
            left, right = visit(node.left), visit(node.comparators[0])
            if isinstance(left, str) and isinstance(right, str):
                left, right = left.casefold(), right.casefold()
            if isinstance(node.ops[0], ast.Eq):
                return left == right
            if isinstance(node.ops[0], ast.NotEq):
                return left != right
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in STATUS_FUNCTIONS
            and not node.args
            and not node.keywords
        ):
            return {
                "always": True,
                "success": success,
                "failure": not success,
                "cancelled": False,
            }[node.func.id]
        raise AssertionError(f"Unhandled workflow expression: {ast.dump(node)}")

    return bool(visit(tree.body))


def enabled_steps(job, context, *, strict="success", failed_step=None):
    """Respect actual needs, default success(), explicit conditions and error handling."""
    required = field(job, "needs", 4).strip("[]").split(",")
    required = [name.strip() for name in required if name.strip()]
    outcomes = {"strict-gate": strict}
    prerequisite = all(outcomes.get(name) == "success" for name in required)
    if not condition(field(job, "if", 4) or "success()", context, success=prerequisite):
        return []
    enabled = []
    successful = True
    for index, step in enumerate(steps(job)):
        if not condition(field(step, "if", 8) or "success()", context, success=successful):
            continue
        enabled.append(index)
        if index == failed_step:
            ignored = condition(field(step, "continue-on-error", 8) or "false", context)
            if not ignored:
                successful = False
    return enabled


class SilverWorkflowBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.job = job_block(cls.workflow, "hosted-silver")
        cls.steps = steps(cls.job)
        cls.context = {
            "github": {
                "repository": "edithatogo/rare-venomics",
                "repository_id": "1467227964",
                "ref": "refs/heads/main",
                "event_name": "workflow_dispatch",
            },
            "inputs": {"target": "hosted-silver"},
        }

        def one(predicate):
            matches = [index for index, step in enumerate(cls.steps) if predicate(step)]
            if len(matches) != 1:
                raise AssertionError(f"Expected one workflow boundary, found {matches}")
            return matches[0]

        cls.upload = one(
            lambda step: (
                "tools/hf-release/silver_release.py" in field(step, "run", 8)
                and "--upload" in shlex.split(field(step, "run", 8))
            )
        )
        cls.dry = one(
            lambda step: (
                "tools/hf-release/silver_release.py" in field(step, "run", 8)
                and "--upload" not in shlex.split(field(step, "run", 8))
            )
        )
        cls.audit = one(lambda step: '"pip_audit"' in field(step, "run", 8))
        cls.inventory = one(lambda step: field(step, "uses", 8) == RUNTIME_ACTION)
        cls.scan = one(lambda step: "/grype-scan@" in field(step, "uses", 8))
        cls.retention = one(lambda step: "actions/upload-artifact@" in field(step, "uses", 8))
        cls.cleanup = one(lambda step: "rm -rf --" in field(step, "run", 8))

    def test_methylation_is_a_separate_fixed_family_under_the_same_trust_boundary(self):
        context = {
            "github": self.context["github"].copy(),
            "inputs": {"target": "hosted-methylation"},
        }
        strict = job_block(self.workflow, "strict-gate")
        self.assertTrue(condition(field(strict, "if", 4), context))
        active = enabled_steps(self.job, context)
        selection = [
            i
            for i, step in enumerate(self.steps)
            if "tools/hf-release/methylation_release.py" in field(step, "run", 8)
        ]
        self.assertEqual(len(selection), 2)
        dry, upload = selection
        self.assertLess(self.scan, dry)
        self.assertLess(dry, upload)
        self.assertNotIn(self.upload, active)
        self.assertNotIn(self.dry, active)
        self.assertNotIn(upload, enabled_steps(self.job, self.context))
        self.assertNotIn(dry, enabled_steps(self.job, self.context))
        for index in selection:
            self.assertIn(index, active)
            command = shlex.split(field(self.steps[index], "run", 8))
            self.assertEqual(command[:2], ["uv", "run"])
            self.assertIn("--frozen", command)
            self.assertEqual(command[command.index("--project") + 1], "tools/hf-release")
            self.assertEqual(command[command.index("--python") + 1], "3.15.2")
            self.assertEqual(command[command.index("--source-revision") + 1], "$SOURCE_REVISION")
            self.assertEqual(
                set(command[i + 1] for i, c in enumerate(command) if c == "--with"),
                {"pyarrow==26.0.1", "duckdb==2.0.1"},
            )
            self.assertEqual("--upload" in command, index == upload)
            self.assertEqual(
                field(self.steps[index], "METHYLATION_TARGET", 10), "${{ inputs.target }}"
            )
        dry_args = shlex.split(field(self.steps[dry], "run", 8))
        write_args = shlex.split(field(self.steps[upload], "run", 8))
        self.assertEqual(
            dry_args[dry_args.index("--receipt") + 1],
            write_args[write_args.index("--dry-receipt") + 1],
        )
        self.assertNotEqual(
            dry_args[dry_args.index("--work") + 1], write_args[write_args.index("--work") + 1]
        )
        self.assertNotIn("HF_OIDC_RESOURCE", self.steps[dry])
        self.assertNotIn("GH_TOKEN", self.steps[dry])
        self.assertEqual(
            field(self.steps[upload], "HF_OIDC_RESOURCE", 10),
            "datasets/edithatogo/rare-omics-atlas",
        )
        for invalid, val in (
            ("ref", "refs/heads/other"),
            ("repository_id", "1"),
            ("repository", "other/rare-venomics"),
            ("event_name", "push"),
            ("event_name", "pull_request"),
            ("event_name", "schedule"),
        ):
            other = dict(context, github={**context["github"], invalid: val})
            self.assertNotIn(upload, enabled_steps(self.job, other))
        for bad_gate in ("failure", "cancelled", "skipped", None):
            self.assertNotIn(upload, enabled_steps(self.job, context, strict=bad_gate))
        for failed in (self.audit, self.inventory, self.scan, dry):
            active = enabled_steps(self.job, context, failed_step=failed)
            self.assertNotIn(upload, active)
            self.assertIn(self.retention, active)
            self.assertIn(self.cleanup, active)

    def test_cpic_and_expression_are_separate_fixed_families_under_the_same_trust_boundary(self):
        strict = job_block(self.workflow, "strict-gate")
        cases = (
            ("hosted-cpic-silver", "tools/hf-release/cpic_silver_release.py"),
            ("hosted-expression-silver", "tools/hf-release/expression_silver_release.py"),
            ("hosted-proteomics-silver", "tools/hf-release/proteomics_silver_release.py"),
        )
        for target, script in cases:
            with self.subTest(target=target):
                context = {
                    "github": self.context["github"].copy(),
                    "inputs": {"target": target},
                }
                self.assertTrue(condition(field(strict, "if", 4), context))
                active = enabled_steps(self.job, context)
                selection = [
                    i for i, step in enumerate(self.steps) if script in field(step, "run", 8)
                ]
                self.assertEqual(len(selection), 2)
                dry, upload = selection
                self.assertLess(self.scan, dry)
                self.assertLess(dry, upload)
                self.assertNotIn(self.upload, active)
                self.assertNotIn(self.dry, active)
                self.assertNotIn(upload, enabled_steps(self.job, self.context))
                self.assertNotIn(dry, enabled_steps(self.job, self.context))
                for index in selection:
                    self.assertIn(index, active)
                    command = shlex.split(field(self.steps[index], "run", 8))
                    self.assertEqual(command[:2], ["uv", "run"])
                    self.assertIn("--frozen", command)
                    self.assertEqual(command[command.index("--project") + 1], "tools/hf-release")
                    self.assertEqual(command[command.index("--python") + 1], "3.15.2")
                    self.assertEqual(
                        command[command.index("--source-revision") + 1], "$SOURCE_REVISION"
                    )
                    self.assertEqual(
                        set(command[i + 1] for i, c in enumerate(command) if c == "--with"),
                        {"pyarrow==26.0.1", "duckdb==2.0.1"},
                    )
                    self.assertEqual("--upload" in command, index == upload)
                    self.assertEqual(
                        field(self.steps[index], "SILVER_TARGET", 10), "${{ inputs.target }}"
                    )
                dry_args = shlex.split(field(self.steps[dry], "run", 8))
                write_args = shlex.split(field(self.steps[upload], "run", 8))
                self.assertEqual(
                    dry_args[dry_args.index("--receipt") + 1],
                    write_args[write_args.index("--dry-receipt") + 1],
                )
                self.assertNotEqual(
                    dry_args[dry_args.index("--work") + 1],
                    write_args[write_args.index("--work") + 1],
                )
                self.assertNotIn("HF_OIDC_RESOURCE", self.steps[dry])
                self.assertNotIn("GH_TOKEN", self.steps[dry])
                self.assertEqual(
                    field(self.steps[upload], "HF_OIDC_RESOURCE", 10),
                    "datasets/edithatogo/rare-omics-atlas",
                )
                for invalid, val in (
                    ("ref", "refs/heads/other"),
                    ("repository_id", "1"),
                    ("repository", "other/rare-venomics"),
                    ("event_name", "push"),
                    ("event_name", "pull_request"),
                    ("event_name", "schedule"),
                ):
                    other = dict(context, github={**context["github"], invalid: val})
                    self.assertNotIn(upload, enabled_steps(self.job, other))
                for bad_gate in ("failure", "cancelled", "skipped", None):
                    self.assertNotIn(upload, enabled_steps(self.job, context, strict=bad_gate))
                for failed in (self.audit, self.inventory, self.scan, dry):
                    active_fail = enabled_steps(self.job, context, failed_step=failed)
                    self.assertNotIn(upload, active_fail)
                    self.assertIn(self.retention, active_fail)
                    self.assertIn(self.cleanup, active_fail)

    def test_only_explicit_manual_main_repository_can_reach_publication(self):
        self.assertIn(self.upload, enabled_steps(self.job, self.context))
        changes = (
            ("github", "repository", "other/rare-venomics"),
            ("github", "repository_id", "1"),
            ("github", "ref", "refs/heads/feature"),
            ("github", "event_name", "pull_request"),
            ("github", "event_name", "pull_request_target"),
            ("github", "event_name", "push"),
            ("github", "event_name", "schedule"),
            ("inputs", "target", "hosted-pipeline"),
            ("inputs", "target", "unregistered"),
        )
        for group, key, value in changes:
            context = {name: dict(fields) for name, fields in self.context.items()}
            context[group][key] = value
            with self.subTest(group=group, key=key, value=value):
                self.assertNotIn(self.upload, enabled_steps(self.job, context))
        for state in ("failure", "cancelled", "skipped", "pending", None):
            with self.subTest(strict=state):
                self.assertNotIn(self.upload, enabled_steps(self.job, self.context, strict=state))

    def test_every_audit_or_dry_failure_prevents_write_and_retains_evidence(self):
        self.assertLess(self.audit, self.inventory)
        self.assertLess(self.inventory, self.scan)
        self.assertLess(self.scan, self.dry)
        self.assertLess(self.dry, self.upload)
        for failed in (self.audit, self.inventory, self.scan, self.dry):
            with self.subTest(failed=failed):
                active = enabled_steps(self.job, self.context, failed_step=failed)
                self.assertNotIn(self.upload, active)
                self.assertIn(self.retention, active)
                self.assertIn(self.cleanup, active)
        active = enabled_steps(self.job, self.context, failed_step=self.upload)
        self.assertIn(self.retention, active)
        self.assertIn(self.cleanup, active)
        inventory = self.steps[self.inventory]
        self.assertEqual(field(inventory, "runtime-profile", 10), "projection")
        self.assertEqual(field(inventory, "source-revision", 10), "${{ github.sha }}")
        self.assertEqual(field(inventory, "id", 8), "runtime-inventory")
        scan = self.steps[self.scan]
        self.assertEqual(field(scan, "sbom", 10), "${{ steps.runtime-inventory.outputs.sbom }}")
        self.assertEqual(field(scan, "mode", 10), "enforce")
        self.assertEqual(field(scan, "severity-cutoff", 10), "critical")

    def test_publication_reuses_pinned_runtime_and_separate_generated_directories(self):
        work = []
        for index in (self.dry, self.upload):
            command = shlex.split(field(self.steps[index], "run", 8))
            self.assertEqual(command[:2], ["uv", "run"])
            for option, value in (
                ("--project", "tools/hf-release"),
                ("--python", "3.15.2"),
                ("--source-revision", "$SOURCE_REVISION"),
            ):
                self.assertEqual(command[command.index(option) + 1], value)
            self.assertIn("--frozen", command)
            extras = [command[i + 1] for i, value in enumerate(command) if value == "--with"]
            self.assertEqual(set(extras), {"pyarrow==26.0.1", "duckdb==2.0.1"})
            work.append(command[command.index("--work") + 1])
        audit_shell = field(self.steps[self.audit], "run", 8)
        audit_run = "uv run" + audit_shell.split("uv run", 1)[1].split("<<'PY'", 1)[0]
        audit_command = shlex.split(audit_run.replace("\\\n", " "))
        self.assertIn("--frozen", audit_command)
        self.assertEqual(audit_command[audit_command.index("--project") + 1], "tools/hf-release")
        self.assertEqual(audit_command[audit_command.index("--python") + 1], "3.15.2")
        audit_extras = [
            audit_command[i + 1] for i, value in enumerate(audit_command) if value == "--with"
        ]
        self.assertEqual(set(audit_extras), {"pyarrow==26.0.1", "duckdb==2.0.1"})
        self.assertNotEqual(work[0], work[1])
        self.assertTrue(all(path.startswith("$SILVER_WORK/") for path in work))
        self.assertEqual(
            field(self.steps[self.upload], "HF_OIDC_RESOURCE", 10),
            "datasets/edithatogo/rare-omics-atlas",
        )
        self.assertEqual(field(self.job, "SOURCE_REVISION", 6), "${{ github.sha }}")
        checkout = next(
            step for step in self.steps if field(step, "uses", 8).startswith("actions/checkout@")
        )
        self.assertEqual(field(checkout, "ref", 10), "${{ github.sha }}")
        self.assertEqual(field(checkout, "persist-credentials", 10), "false")

    def test_overlay_cache_initialization_and_cleanup_use_only_the_fixed_ephemeral_root(self):
        initialize = next(
            step
            for step in self.steps
            if field(step, "name", 8) == "Initialize ephemeral Silver paths"
        )
        with tempfile.TemporaryDirectory(prefix="silver runner ") as temporary:
            runner = Path(temporary)
            environment_file = runner / "environment"
            environment = {
                "PATH": os.defpath,
                "RUNNER_TEMP": str(runner),
                "GITHUB_ENV": str(environment_file),
            }
            result = subprocess.run(
                ["/bin/bash", "-c", field(initialize, "run", 8)],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            work = runner / "silver-publication"
            observed = dict(
                line.split("=", 1) for line in environment_file.read_text().splitlines()
            )
            self.assertEqual(
                observed,
                {
                    "SILVER_WORK": str(work),
                    "HF_HOME": str(work / "hub-cache"),
                    "UV_CACHE_DIR": str(work / "uv-cache"),
                },
            )
            (work / "uv-cache").mkdir()
            (work / "uv-cache/fixture").write_text("ephemeral overlay")
            owner = runner / "owner"
            owner.write_text("preserve")
            result = subprocess.run(
                ["/bin/bash", "-c", field(self.steps[self.cleanup], "run", 8)],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((work / "uv-cache").exists())
            self.assertTrue((work / "evidence").is_dir())
            self.assertEqual(owner.read_text(), "preserve")

    def test_actual_audit_snippet_inventories_all_installation_paths_and_blocks_failure(self):
        shell = field(self.steps[self.audit], "run", 8)
        start = shell.index("<<'PY'\n") + len("<<'PY'\n")
        script = shell[start : shell.rindex("\nPY")] + "\n"
        distributions = [
            SimpleNamespace(metadata={"Name": "fixture-arrow"}, version="1.0"),
            SimpleNamespace(metadata={"Name": "fixture-project"}, version="2.0"),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "evidence").mkdir()
            script_path = root / "audit.py"
            script_path.write_text(script, encoding="utf-8")
            paths = [root / "overlay/site-packages", root / "project/site-packages"]
            selected = [path for path in sys.path if not path.endswith("site-packages")]
            selected += [str(path) for path in paths]
            calls = []

            def audit(command, *, check=False, timeout=None):
                calls.append((command, check, timeout))
                if failing and check:
                    raise subprocess.CalledProcessError(1, command)
                return subprocess.CompletedProcess(command, int(failing))

            for failing in (False, True):
                with (
                    self.subTest(failing=failing),
                    mock.patch.dict(
                        os.environ, {"SILVER_WORK": str(root), "SOURCE_REVISION": "a" * 40}
                    ),
                    mock.patch.object(sys, "path", selected),
                    mock.patch.object(
                        importlib.metadata, "distributions", return_value=distributions
                    ),
                    mock.patch.object(subprocess, "run", side_effect=audit),
                ):
                    if failing:
                        with self.assertRaises(subprocess.CalledProcessError):
                            runpy.run_path(str(script_path), run_name="__main__")
                    else:
                        runpy.run_path(str(script_path), run_name="__main__")
            self.assertEqual(len(calls), 2)
            command, check, timeout = calls[0]
            self.assertEqual(command[:4], [sys.executable, "-m", "pip_audit", "--strict"])
            observed_paths = [
                command[i + 1] for i, value in enumerate(command) if value == "--path"
            ]
            self.assertEqual(set(observed_paths), {str(path.resolve()) for path in paths})
            self.assertEqual(command[command.index("--format") + 1], "cyclonedx-json")
            sbom = str(root / "evidence/python-runtime.cyclonedx.json")
            self.assertEqual(command[command.index("--output") + 1], sbom)
            self.assertTrue(check)
            self.assertEqual(timeout, 300)
            runtime = json.loads((root / "evidence/runtime.json").read_text(encoding="utf-8"))
            self.assertEqual(runtime["source_revision"], "a" * 40)
            self.assertEqual(
                runtime["packages"], [["fixture-arrow", "1.0"], ["fixture-project", "2.0"]]
            )
            self.assertEqual(set(runtime["audited_installation_paths"]), set(observed_paths))
            self.assertFalse(runtime["scientific_admission"])


class ReferenceWorkflowBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.job = job_block(cls.workflow, "hosted-reference-check")
        cls.steps = steps(cls.job)
        cls.context = {
            "github": {
                "repository": "edithatogo/rare-venomics",
                "repository_id": "1467227964",
                "ref": "refs/heads/main",
                "event_name": "workflow_dispatch",
            },
            "inputs": {"target": "hosted-reference-check"},
        }

        def one(predicate):
            matches = [index for index, step in enumerate(cls.steps) if predicate(step)]
            if len(matches) != 1:
                raise AssertionError(f"Expected one reference boundary, found {matches}")
            return matches[0]

        cls.authority = one(lambda step: "publisher_strict_gate.py" in field(step, "run", 8))
        cls.inspection = one(lambda step: "reference_evidence.py" in field(step, "run", 8))
        cls.retention = one(lambda step: "actions/upload-artifact@" in field(step, "uses", 8))
        cls.cleanup = one(lambda step: "rm -rf --" in field(step, "run", 8))

    def test_carrier_inspection_requires_manual_main_and_successful_strict(self):
        prerequisite = job_block(self.workflow, "strict-gate")
        self.assertTrue(condition(field(prerequisite, "if", 4), self.context))
        self.assertIn(self.inspection, enabled_steps(self.job, self.context))
        changes = (
            ("github", "repository", "other/rare-venomics"),
            ("github", "repository_id", "1"),
            ("github", "ref", "refs/heads/feature"),
            ("github", "event_name", "pull_request"),
            ("github", "event_name", "pull_request_target"),
            ("github", "event_name", "push"),
            ("github", "event_name", "schedule"),
            ("inputs", "target", "hosted-silver"),
            ("inputs", "target", "hosted-pipeline"),
            ("inputs", "target", "unregistered"),
        )
        for group, key, value in changes:
            context = {name: dict(fields) for name, fields in self.context.items()}
            context[group][key] = value
            with self.subTest(group=group, key=key, value=value):
                self.assertNotIn(self.inspection, enabled_steps(self.job, context))
        for state in ("failure", "cancelled", "skipped", "pending", None):
            with self.subTest(strict=state):
                active = enabled_steps(self.job, self.context, strict=state)
                self.assertNotIn(self.authority, active)
                self.assertNotIn(self.inspection, active)

    def test_current_main_failure_blocks_carrier_and_keeps_aggregate_receipts(self):
        self.assertLess(self.authority, self.inspection)
        self.assertLess(self.inspection, self.retention)
        self.assertLess(self.retention, self.cleanup)
        active = enabled_steps(self.job, self.context, failed_step=self.authority)
        self.assertNotIn(self.inspection, active)
        self.assertIn(self.retention, active)
        self.assertIn(self.cleanup, active)
        active = enabled_steps(self.job, self.context, failed_step=self.inspection)
        self.assertIn(self.retention, active)
        self.assertIn(self.cleanup, active)
        self.assertEqual(
            field(self.steps[self.retention], "path", 10),
            "${{ runner.temp }}/reference-inspection/evidence/",
        )
        self.assertEqual(field(self.steps[self.retention], "retention-days", 10), "14")
        cleanup = shlex.split(field(self.steps[self.cleanup], "run", 8).replace("\\\n", " "))
        self.assertEqual(
            cleanup[cleanup.index("rm") :],
            [
                "rm",
                "-rf",
                "--",
                "$RUNNER_TEMP/reference-inspection/carrier-inspection",
                "$RUNNER_TEMP/reference-inspection/hub-cache",
            ],
        )

    def test_fixed_adapter_receives_no_publication_or_source_selection_authority(self):
        declared = re.search(r"(?m)^    permissions:\n((?:      [^\n]*\n)+)", self.job)
        self.assertIsNotNone(declared)
        permissions = dict(line.strip().split(": ", 1) for line in declared.group(1).splitlines())
        self.assertEqual(permissions, {"contents": "read", "actions": "read"})
        for step in self.steps:
            self.assertEqual(field(step, "HF_OIDC_RESOURCE", 10), "")
            self.assertEqual(field(step, "HF_TOKEN", 10), "")
        for index, script in (
            (self.authority, "scripts/publisher_strict_gate.py"),
            (self.inspection, "tools/hf-release/reference_evidence.py"),
        ):
            command = shlex.split(field(self.steps[index], "run", 8))
            self.assertEqual(command[:2], ["uv", "run"])
            self.assertIn("--frozen", command)
            self.assertEqual(command[command.index("--project") + 1], "tools/hf-release")
            self.assertEqual(command[command.index("--python") + 1], "3.15.2")
            self.assertEqual(command[command.index("--source-revision") + 1], "$SOURCE_REVISION")
            arguments = command[command.index(script) + 1 :]
            options = arguments[::2]
            self.assertEqual(len(arguments), 2 * len(options))
            expected = {"--source-revision", "--receipt"}
            if index == self.inspection:
                expected.update({"--work", "--compare-run"})
                self.assertEqual(command[command.index("--compare-run") + 1], "50624402656")
                self.assertEqual(
                    command[command.index("--work") + 1], "$REFERENCE_WORK/carrier-inspection"
                )
            self.assertEqual(set(options), expected)
            self.assertNotIn("--upload", command)
            receipt = command[command.index("--receipt") + 1]
            self.assertTrue(receipt.startswith("$REFERENCE_WORK/evidence/"))
        self.assertEqual(field(self.job, "SOURCE_REVISION", 6), "${{ github.sha }}")
        checkout = next(
            step for step in self.steps if field(step, "uses", 8).startswith("actions/checkout@")
        )
        self.assertEqual(field(checkout, "ref", 10), "${{ github.sha }}")
        self.assertEqual(field(checkout, "persist-credentials", 10), "false")


if __name__ == "__main__":
    unittest.main()
