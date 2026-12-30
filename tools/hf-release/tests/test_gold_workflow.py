"""Admission and side-effect controls for the manual hosted Gold publisher."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github/workflows/publish-hf.yml"
RUNTIME_ACTION = (
    "edithatogo/rare-venomics/.github/actions/publisher-runtime-sbom@"
    "c4a65ab4656eeb75447c7c5f701826a5b9410e79"
)
REVISION = "a" * 40
GOLD_DRY_NAME = "Qualify the exact provider artifact and complete Gold family without publication"
GOLD_PUBLISH_NAME = (
    "Publish through the existing guarded client and reread the complete immutable Gold export"
)
CONTEXT = {
    "github.repository": "edithatogo/rare-venomics",
    "github.repository_id": "1467227964",
    "github.ref": "refs/heads/main",
    "github.event_name": "workflow_dispatch",
    "inputs.target": "hosted-gold",
}


def job_block(workflow: str, name: str) -> str:
    """Read a literal top-level job without a YAML-version-dependent boolean parser."""
    body = workflow.split("\n  " + name + ":\n", 1)[1]
    return re.split(r"\n  [A-Za-z][A-Za-z0-9_-]*:\n", body, maxsplit=1)[0]


def step_block(job: str, name: str) -> str:
    body = job.split("      - name: " + name + "\n", 1)[1]
    return body.split("\n      - ", 1)[0]


def script(step: str) -> str:
    marker = re.search(r"^        run: (\||>-)[ \t]*\n", step, re.MULTILINE)
    if marker is None:
        raise ValueError("step has no supported literal script")
    body = textwrap.dedent(step[marker.end() :]).rstrip()
    return " ".join(body.splitlines()) if marker.group(1) == ">-" else body


def python_script(step: str) -> str:
    return script(step).split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]


def guard(job: str) -> str:
    match = re.search(r"^    if: >-\n((?:      .*(?:\n|$))+)", job, re.MULTILINE)
    if match is None:
        raise ValueError("job has no explicit admission expression")
    return " ".join(line.strip() for line in match.group(1).splitlines())


def evaluate_guard(expression: str, context: dict[str, object]) -> bool:
    """Interpret only the boolean/comparison syntax used by these actual job guards."""
    expression = (
        re.sub(
            r"\b(?:github|inputs|needs)\.[A-Za-z0-9_.-]+",
            lambda match: repr(context[match.group()]),
            expression,
        )
        .replace("&&", " and ")
        .replace("||", " or ")
    )

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (str, bool, int):
            return node.value
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            return all(visit(value) for value in node.values)
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
            return any(visit(value) for value in node.values)
        if isinstance(node, ast.Compare):
            values = [visit(node.left), *(visit(value) for value in node.comparators)]
            outcomes = []
            for left, operator, right in zip(values[:-1], node.ops, values[1:], strict=True):
                if isinstance(operator, ast.Eq):
                    outcomes.append(type(left) is type(right) and left == right)
                elif isinstance(operator, ast.NotEq):
                    outcomes.append(type(left) is not type(right) or left != right)
                else:
                    raise ValueError("unsupported workflow comparison")
            return all(outcomes)
        raise ValueError("unsupported workflow admission syntax")

    result = visit(ast.parse(expression, mode="eval"))
    if type(result) is not bool:
        raise ValueError("admission expression must return a boolean")
    return result


def step_environment(step: str) -> dict[str, str]:
    """Resolve only explicit step-local credentials into nonsecret test sentinels."""
    match = re.search(r"^        env:\n((?:          .*(?:\n|$))+)", step, re.MULTILINE)
    result = {}
    if match is not None:
        for line in match.group(1).splitlines():
            name, value = line.strip().split(":", 1)
            value = value.strip()
            if value == "${{ github.token }}":
                result[name] = "test-github-token"
            elif value[:1] in ("'", '"') and value[-1:] == value[:1]:
                result[name] = value[1:-1]
            else:
                result[name] = value
    return result


class WorkflowShellFixture(unittest.TestCase):
    """Execute literal workflow commands with an offline process boundary."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        self.calls = self.base / "calls.jsonl"
        stub = self.bin / "uv"
        stub.write_text(
            "#!" + sys.executable + "\n"
            "import json, os, sys\n"
            "record = {\n"
            "    'arguments': sys.argv[1:],\n"
            "    'credentials': {name: os.environ[name] for name in\n"
            "        ('GH_TOKEN', 'HF_TOKEN', 'HF_OIDC_RESOURCE') if name in os.environ},\n"
            "    'offline': {name: os.environ[name] for name in\n"
            "        ('HF_HUB_DISABLE_IMPLICIT_TOKEN', 'HF_HUB_OFFLINE',\n"
            "         'TRANSFORMERS_OFFLINE') if name in os.environ},\n"
            "}\n"
            "with open(os.environ['WORKFLOW_TEST_CALLS'], 'a', encoding='utf-8') as stream:\n"
            "    stream.write(json.dumps(record) + '\\n')\n"
            "raise SystemExit(int(os.environ.get('WORKFLOW_TEST_EXIT', '0')))\n",
            encoding="utf-8",
        )
        stub.chmod(0o700)
        self.env = {
            "PATH": str(self.bin) + os.pathsep + os.defpath,
            "RUNNER_TEMP": str(self.base),
            "SOURCE_REVISION": REVISION,
            "WORKFLOW_TEST_CALLS": str(self.calls),
        }

    def tearDown(self):
        self.temporary.cleanup()

    def run_script(self, step, *, env=None):
        return subprocess.run(
            ["/bin/bash", "-c", script(step)],
            env={**self.env, **step_environment(step), **(env or {})},
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def recorded(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    @staticmethod
    def option(arguments, name):
        if arguments.count(name) != 1:
            raise AssertionError(f"expected one {name} option")
        return arguments[arguments.index(name) + 1]


class HostedGoldWorkflow(WorkflowShellFixture):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.job = job_block(cls.workflow, "hosted-gold")
        cls.strict = job_block(cls.workflow, "strict-gate")
        cls.dry = step_block(cls.job, GOLD_DRY_NAME)
        cls.publish = step_block(cls.job, GOLD_PUBLISH_NAME)
        cls.audit = step_block(
            cls.job, "Inventory and audit the actual pinned Gold receiving environment"
        )

    def setUp(self):
        super().setUp()
        self.work = self.base / "gold-publication"
        self.evidence = self.work / "evidence"
        self.evidence.mkdir(parents=True)
        self.env.update(GOLD_WORK=str(self.work), GOLD_RUN_ID="51234567890")

    def test_actual_job_admission_rejects_every_foreign_or_automatic_context(self):
        expression = guard(self.job)
        self.assertTrue(evaluate_guard(expression, CONTEXT))
        for field, value in (
            ("github.repository", "elsewhere/rare-venomics"),
            ("github.repository_id", "1"),
            ("github.ref", "refs/heads/contribution"),
            ("github.ref", "refs/pull/1/merge"),
            ("github.event_name", "pull_request"),
            ("github.event_name", "push"),
            ("github.event_name", "schedule"),
            ("inputs.target", "hosted-silver"),
            ("inputs.target", ""),
        ):
            with self.subTest(field=field, value=value):
                self.assertFalse(evaluate_guard(expression, {**CONTEXT, field: value}))
        self.assertIn("    needs: strict-gate\n", self.job)
        self.assertNotRegex(expression, r"\b(always|failure|cancelled)\(")
        self.assertTrue(evaluate_guard(guard(self.strict), CONTEXT))
        self.assertIn("      actions: read\n", self.strict)
        self.assertNotIn("id-token:", self.strict)
        prerequisite = step_block(
            self.strict, "Wait for successful Strict CI on exact current main"
        )
        self.assertEqual(
            script(prerequisite),
            "uv run --no-project --python 3.15.2 python scripts/publisher_gate_wait.py "
            '--source-revision "$SOURCE_REVISION" '
            '--receipt "$RUNNER_TEMP/publisher-strict-gate.json"',
        )

    def test_gold_run_input_is_explicit_and_checkout_matches_the_checked_source(self):
        input_block = self.workflow.split("      gold_run_id:\n", 1)[1].split("permissions:", 1)[0]
        self.assertIn("        type: string\n", input_block)
        self.assertIn("        default: ''\n", input_block)
        self.assertIn("      GOLD_RUN_ID: ${{ inputs.gold_run_id }}", self.job)
        self.assertIn("ref: ${{ github.sha }}", self.job)
        self.assertIn("persist-credentials: false", self.job)
        self.assertIn("enable-cache: false", self.job)
        self.assertNotIn("self-hosted", self.job)
        self.assertNotIn("continue-on-error:", self.job)
        self.assertNotIn("HF_TOKEN:", self.job)

    def test_checkout_history_can_read_exact_frozen_protocol_bytes(self):
        import test_silver_workflow as boundary

        checkout = [
            step
            for step in boundary.steps(boundary.job_block(self.workflow, "hosted-gold"))
            if boundary.field(step, "uses", 8).startswith("actions/checkout@")
        ]
        self.assertEqual(len(checkout), 1)
        depth_value = boundary.field(checkout[0], "fetch-depth", 10) or "1"
        self.assertRegex(depth_value, r"^(0|[1-9][0-9]*)$")
        configured_depth = int(depth_value)
        environment = {
            **self.env,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Synthetic history fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Synthetic history fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        }

        def git(directory, *arguments, check=True):
            return subprocess.run(
                ["git", "-C", str(directory), *arguments],
                env=environment,
                capture_output=True,
                check=check,
                timeout=30,
            )

        origin = self.base / "synthetic-origin"
        origin.mkdir()
        git(origin, "init", "--quiet", "--initial-branch=main")
        git(origin, "config", "core.autocrlf", "false")
        protocol = Path("research/analyses/frozen-fixture/v01/n1.json")
        frozen_bytes = b'{"scope":"invented frozen history fixture only"}\n'
        (origin / protocol).parent.mkdir(parents=True)
        (origin / protocol).write_bytes(frozen_bytes)
        git(origin, "add", "--", protocol.as_posix())
        git(origin, "commit", "--quiet", "-m", "Synthetic frozen protocol")
        frozen_revision = git(origin, "rev-parse", "HEAD").stdout.decode().strip()
        (origin / "freeze.json").write_text(json.dumps({"n1_revision": frozen_revision}))
        git(origin, "add", "--", "freeze.json")
        git(origin, "commit", "--quiet", "-m", "Synthetic current source")
        current_revision = git(origin, "rev-parse", "HEAD").stdout.decode().strip()

        for label, depth in (("shallow-control", 1), ("workflow-configured", configured_depth)):
            with self.subTest(checkout=label, depth=depth):
                destination = self.base / label
                arguments = ["clone", "--quiet", "--no-checkout", "--branch", "main"]
                if depth:
                    arguments.extend(["--depth", str(depth)])
                # file:// makes Git honor depth while keeping this fixture entirely offline.
                git(self.base, *arguments, origin.as_uri(), str(destination))
                git(destination, "checkout", "--quiet", "--detach", current_revision)
                self.assertEqual(
                    git(destination, "rev-parse", "HEAD").stdout.decode().strip(),
                    current_revision,
                )
                self.assertEqual((destination / protocol).read_bytes(), frozen_bytes)
                frozen = json.loads((destination / "freeze.json").read_bytes())["n1_revision"]
                result = git(destination, "show", f"{frozen}:{protocol.as_posix()}", check=False)
                shallow = git(destination, "rev-parse", "--is-shallow-repository").stdout.strip()
                if label == "shallow-control":
                    self.assertEqual(shallow, b"true")
                    self.assertNotEqual(result.returncode, 0)
                else:
                    self.assertEqual(shallow, b"false")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, frozen_bytes)

    def test_literal_commands_keep_run_identity_and_separate_dry_and_writer_paths(self):
        self.assertEqual(self.run_script(self.dry).returncode, 0)
        self.assertEqual(self.run_script(self.publish).returncode, 0)
        dry, publish = self.recorded()
        for item in (dry, publish):
            arguments = item["arguments"]
            self.assertEqual(self.option(arguments, "--source-revision"), REVISION)
            self.assertEqual(self.option(arguments, "--run-id"), "51234567890")
            self.assertEqual(self.option(arguments, "--project"), "tools/hf-release")
            self.assertEqual(self.option(arguments, "--python"), "3.15.2")
            self.assertEqual(self.option(arguments, "--with"), "pyarrow==26.0.1")
            self.assertIn("--frozen", arguments)
            self.assertIn("tools/hf-release/gold_release.py", arguments)
        self.assertNotIn("--upload", dry["arguments"])
        self.assertEqual(dry["credentials"], {"GH_TOKEN": "test-github-token"})
        self.assertEqual(publish["arguments"].count("--upload"), 1)
        self.assertEqual(
            publish["credentials"],
            {
                "GH_TOKEN": "test-github-token",
                "HF_OIDC_RESOURCE": "datasets/edithatogo/rare-omics-atlas",
            },
        )
        outputs = [Path(self.option(item["arguments"], "--work")) for item in (dry, publish)]
        receipts = [Path(self.option(item["arguments"], "--receipt")) for item in (dry, publish)]
        self.assertNotIn("--dry-receipt", dry["arguments"])
        self.assertEqual(Path(self.option(publish["arguments"], "--dry-receipt")), receipts[0])
        self.assertEqual(len(set(outputs)), 2)
        self.assertEqual(len(set(receipts)), 2)
        for output, receipt in zip(outputs, receipts, strict=True):
            self.assertEqual(output.parent, self.work)
            self.assertEqual(receipt.parent, self.evidence)
            self.assertFalse(receipt.is_relative_to(output))

    def test_shell_preserves_the_run_input_as_one_argument_and_propagates_failure(self):
        result = self.run_script(
            self.dry, env={"GOLD_RUN_ID": "not a run id", "WORKFLOW_TEST_EXIT": "37"}
        )
        self.assertEqual(result.returncode, 37)
        self.assertEqual(self.option(self.recorded()[0]["arguments"], "--run-id"), "not a run id")
        self.assertFalse((self.evidence / "publication.json").exists())

    def audit_runtime(self, paths, *, failure=False):
        # Run the actual checked-in program in a subprocess. Only its dependency
        # inventory and pip-audit process boundary are offline fixture doubles.
        prefix = (
            "import importlib.metadata, json, os, subprocess, sys\n"
            "from pathlib import Path\n"
            "from types import SimpleNamespace\n"
            f"sys.path = {paths!r}\n"
            "importlib.metadata.distributions = lambda: [\n"
            "    SimpleNamespace(metadata={'Name': 'fixture-package'}, version='1.2.3')\n"
            "]\n"
            "def observe(command, **kwargs):\n"
            "    Path(os.environ['AUDIT_CALL']).write_text(\n"
            "        json.dumps({'arguments': command, 'options': kwargs}))\n"
            "    if os.environ.get('AUDIT_FAIL') == 'true':\n"
            "        raise subprocess.CalledProcessError(1, command)\n"
            "subprocess.run = observe\n"
        )
        return subprocess.run(
            [sys.executable, "-c", prefix + python_script(self.audit)],
            env={
                **self.env,
                "AUDIT_CALL": str(self.base / "audit-call.json"),
                "AUDIT_FAIL": "true" if failure else "false",
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def test_runtime_audit_uses_every_actual_site_packages_path(self):
        paths = [
            str(self.base / "overlay/site-packages"),
            str(self.base / "frozen/site-packages"),
            str(self.base / "not-a-distribution-path"),
        ]
        result = self.audit_runtime(paths)
        self.assertEqual(result.returncode, 0, result.stderr)
        audit = json.loads((self.base / "audit-call.json").read_text())
        args = audit["arguments"]
        observed = [args[i + 1] for i, value in enumerate(args) if value == "--path"]
        self.assertEqual(observed, sorted(paths[:2]))
        self.assertIn("--strict", args)
        self.assertEqual(self.option(args, "--format"), "cyclonedx-json")
        self.assertEqual(
            self.option(args, "--output"), str(self.evidence / "python-runtime.cyclonedx.json")
        )
        self.assertTrue(audit["options"]["check"])
        runtime = json.loads((self.evidence / "runtime.json").read_text())
        self.assertEqual(runtime["audited_installation_paths"], sorted(paths[:2]))
        self.assertEqual(runtime["packages"], [["fixture-package", "1.2.3"]])
        self.assertEqual(runtime["source_revision"], REVISION)
        self.assertFalse(runtime["scientific_admission"])

    def test_missing_paths_and_audit_failure_stop_the_literal_runtime_program(self):
        result = self.audit_runtime([str(self.base / "stdlib")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No actual installed", result.stderr)
        self.assertFalse((self.evidence / "runtime.json").exists())
        self.assertFalse((self.base / "audit-call.json").exists())
        result = self.audit_runtime([str(self.base / "site-packages")], failure=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CalledProcessError", result.stderr)
        self.assertFalse((self.evidence / "publication.json").exists())

    def test_enforced_runtime_scan_and_dry_receiving_precede_the_writer(self):
        ordered = (
            "Inventory and audit the actual pinned Gold receiving environment",
            "Catalogue the actual installed Gold receiving runtime",
            "Scan the actual installed Gold receiving runtime",
            GOLD_DRY_NAME,
            GOLD_PUBLISH_NAME,
        )
        offsets = [self.job.index("      - name: " + name + "\n") for name in ordered]
        self.assertEqual(offsets, sorted(offsets))
        inventory = step_block(self.job, ordered[1])
        self.assertIn("uses: " + RUNTIME_ACTION, inventory)
        self.assertIn("runtime-profile: gold", inventory)
        self.assertIn("source-revision: ${{ github.sha }}", inventory)
        scan = step_block(self.job, ordered[2])
        self.assertIn("sbom: ${{ steps.runtime-inventory.outputs.sbom }}", scan)
        self.assertIn("mode: enforce", scan)
        self.assertIn("severity-cutoff: critical", scan)
        for name in ordered:
            step = step_block(self.job, name)
            self.assertNotIn("continue-on-error:", step)
            self.assertNotIn("if: always()", step)
        for step in (self.audit, inventory, scan, self.dry):
            self.assertNotIn("HF_OIDC_RESOURCE", step)
            self.assertNotIn("--upload", step)

    def test_overlay_cache_is_initialized_in_the_same_fixed_gold_runtime_root(self):
        initialize = step_block(self.job, "Initialize ephemeral Gold receiving paths")
        environment_file = self.base / "step-environment"
        result = self.run_script(initialize, env={"GITHUB_ENV": str(environment_file)})
        self.assertEqual(result.returncode, 0, result.stderr)
        observed = dict(line.split("=", 1) for line in environment_file.read_text().splitlines())
        self.assertEqual(
            observed,
            {
                "GOLD_WORK": str(self.work),
                "HF_HOME": str(self.work / "hub-cache"),
                "UV_CACHE_DIR": str(self.work / "uv-cache"),
            },
        )

    def test_failed_catalogue_prevents_provider_receiving_and_publication_but_keeps_evidence(self):
        import test_silver_workflow as boundary

        job = boundary.job_block(self.workflow, "hosted-gold")
        items = boundary.steps(job)
        inventory = next(
            index
            for index, step in enumerate(items)
            if boundary.field(step, "uses", 8) == RUNTIME_ACTION
        )
        context = {
            "github": {
                "repository": CONTEXT["github.repository"],
                "repository_id": CONTEXT["github.repository_id"],
                "ref": CONTEXT["github.ref"],
                "event_name": CONTEXT["github.event_name"],
            },
            "inputs": {"target": "hosted-gold"},
        }
        active = boundary.enabled_steps(job, context, failed_step=inventory)
        for index, step in enumerate(items):
            if "gold_release.py" in boundary.field(step, "run", 8):
                self.assertNotIn(index, active)
            if boundary.field(step, "if", 8) == "always()":
                self.assertIn(index, active)

    def test_failure_evidence_is_retained_and_cleanup_removes_only_ephemeral_payloads(self):
        retention = step_block(
            self.job, "Retain source, runtime, immutable readback and failure evidence"
        )
        self.assertIn("if: always()", retention)
        self.assertIn("retention-days: 14", retention)
        self.assertIn("gold-publication/evidence/", retention)
        for forbidden in ("dry-output", "publish-output", "hub-cache", "uv-cache"):
            self.assertNotIn(forbidden, retention)
        cleanup = step_block(self.job, "Remove ephemeral Gold export and remote cache")
        self.assertIn("if: always()", cleanup)
        for name in ("dry-output", "publish-output", "hub-cache", "uv-cache"):
            directory = self.work / name
            directory.mkdir()
            (directory / "ephemeral").write_text("synthetic")
        receipt = self.evidence / "failure.json"
        receipt.write_text('{"status":"failed"}')
        owner = self.base / "owner-file"
        owner.write_text("preserve")
        self.assertEqual(self.run_script(cleanup).returncode, 0)
        self.assertTrue(receipt.is_file())
        self.assertEqual(owner.read_text(), "preserve")
        self.assertTrue(
            all(
                not (self.work / name).exists()
                for name in ("dry-output", "publish-output", "hub-cache", "uv-cache")
            )
        )


if __name__ == "__main__":
    unittest.main()
