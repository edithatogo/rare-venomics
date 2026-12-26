"""Offline boundary controls for the manual biomedical graph publisher."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gold_workflow as controls  # noqa: E402

DRY_NAME = "Qualify the exact typed candidate without publication"
PUBLISH_NAME = "Publish through the existing guarded client and qualify immutable graph queries"
RECEIPT_NAME = "Retain bounded aggregate publication and failure observations"
CLEANUP_NAME = "Remove all ephemeral weights caches inputs generated output and encoder receipts"
STAGES = (
    "source",
    "install",
    "runtime",
    "encoder_inventory",
    "projection_inventory",
    "encoder_scan",
    "projection_scan",
    "inputs",
    "cold",
    "warm",
    "qualify",
    "publish",
)
SNAPSHOT = "b" * 64
HUB_REVISION = "c" * 40


class HostedGraphWorkflow(controls.WorkflowShellFixture):
    @classmethod
    def setUpClass(cls):
        cls.workflow = controls.WORKFLOW.read_text(encoding="utf-8")
        cls.job = controls.job_block(cls.workflow, "hosted-graph")
        cls.strict = controls.job_block(cls.workflow, "strict-gate")
        cls.dry = controls.step_block(cls.job, DRY_NAME)
        cls.publish = controls.step_block(cls.job, PUBLISH_NAME)
        cls.finalizer = controls.step_block(cls.job, RECEIPT_NAME)

    def setUp(self):
        super().setUp()
        self.work = self.base / "graph-publication"
        self.evidence = self.work / "evidence"
        self.evidence.mkdir(parents=True)
        self.env.update(
            GRAPH_WORK=str(self.work),
            GITHUB_RUN_ID="51234567890",
            GITHUB_RUN_ATTEMPT="2",
            **{name.upper() + "_OUTCOME": "success" for name in STAGES},
        )

    def test_actual_manual_guard_rejects_foreign_and_automatic_invocations(self):
        context = {**controls.CONTEXT, "inputs.target": "hosted-graph"}
        expression = controls.guard(self.job)
        self.assertTrue(controls.evaluate_guard(expression, context))
        self.assertTrue(controls.evaluate_guard(controls.guard(self.strict), context))
        for key, value in (
            ("github.repository", "elsewhere/rare-venomics"),
            ("github.repository_id", "1"),
            ("github.ref", "refs/heads/contribution"),
            ("github.ref", "refs/pull/12/merge"),
            ("github.event_name", "pull_request"),
            ("github.event_name", "push"),
            ("github.event_name", "schedule"),
            ("inputs.target", "hosted-gold"),
            ("inputs.target", ""),
        ):
            with self.subTest(key=key, value=value):
                self.assertFalse(controls.evaluate_guard(expression, {**context, key: value}))
        self.assertIn("    needs: strict-gate\n", self.job)
        self.assertNotRegex(expression, r"\b(always|failure|cancelled)\(")
        self.assertNotIn("id-token:", self.strict)
        self.assertNotIn("self-hosted", self.job)
        self.assertNotIn("continue-on-error:", self.job)
        self.assertNotIn("HF_TOKEN:", self.job)
        self.assertIn("ref: ${{ github.sha }}", self.job)
        self.assertIn("persist-credentials: false", self.job)

    def test_runner_cache_paths_are_initialized_after_runner_allocation(self):
        self.assertNotIn("${{ runner.", self.job.split("    steps:", 1)[0])
        runner = self.base / "allocated runner"
        runner.mkdir()
        environment = self.base / "step-environment"
        step = controls.step_block(self.job, "Initialize isolated graph publication paths")
        overrides = {"RUNNER_TEMP": str(runner), "GITHUB_ENV": str(environment)}
        result = self.run_script(step, env=overrides)
        self.assertEqual(result.returncode, 0, result.stderr)
        original = environment.read_text()
        work = runner / "graph-publication"
        self.assertEqual(
            dict(line.split("=", 1) for line in original.splitlines()),
            {
                "GRAPH_WORK": str(work),
                "HF_HOME": str(work / "hub-cache"),
                "UV_CACHE_DIR": str(work / "uv-cache"),
            },
        )
        self.assertTrue((work / "evidence").is_dir())
        self.assertNotEqual(self.run_script(step, env=overrides).returncode, 0)
        self.assertEqual(environment.read_text(), original)

    def test_installer_creates_pip_free_venv_and_targets_the_unchanged_hashed_wheels(self):
        # Create the actual disposable venv. The uv process boundary is offline;
        # no model wheels, data, or credentials are available to this test.
        (self.bin / "python").symlink_to(sys.executable)
        work = self.base / "encoder work with spaces"
        work.mkdir()
        step = controls.step_block(
            self.job, "Install the hash-locked CPU encoder and frozen projection environment"
        )
        environment = {
            "GRAPH_WORK": str(work),
            "PIP_NO_INDEX": "1",
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
            "PIP_CONFIG_FILE": "/dev/null",
        }
        result = self.run_script(step, env=environment)
        self.assertEqual(result.returncode, 0, result.stderr)
        interpreter = work / "model-runtime/bin/python"
        probe = subprocess.run(
            [
                str(interpreter),
                "-I",
                "-c",
                "import importlib.metadata, importlib.util, json, sys\n"
                "print(json.dumps({\n"
                "    'prefix': sys.prefix,\n"
                "    'pip': importlib.util.find_spec('pip') is not None,\n"
                "    'packages': len(list(importlib.metadata.distributions())),\n"
                "}))\n",
            ],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(probe.returncode, 0, probe.stderr)
        self.assertEqual(
            json.loads(probe.stdout),
            {"prefix": str(work / "model-runtime"), "pip": False, "packages": 0},
        )
        installation, projection = self.recorded()
        arguments = installation["arguments"]
        self.assertEqual(arguments[:2], ["pip", "install"])
        self.assertEqual(self.option(arguments, "--python"), str(interpreter))
        self.assertIn("--require-hashes", arguments)
        self.assertIn("--only-binary=:all:", arguments)
        self.assertIn("--no-cache-dir", arguments)
        self.assertEqual(
            self.option(arguments, "-r"), "tools/triage-reranker/requirements-linux-x64-py312.lock"
        )
        self.assertEqual(installation["credentials"], {})
        self.assertEqual(
            projection["arguments"],
            ["sync", "--project", "tools/hf-release", "--frozen", "--python", "3.15.2"],
        )
        self.assertIn("version: '0.13.15'", self.job)
        self.calls.unlink()
        failure = self.run_script(step, env={**environment, "WORKFLOW_TEST_EXIT": "37"})
        self.assertEqual(failure.returncode, 37, failure.stderr)
        self.assertEqual(len(self.recorded()), 1)
        self.assertEqual(self.recorded()[0]["arguments"][:2], ["pip", "install"])

    def test_both_audited_runtimes_and_offline_replay_precede_any_writer(self):
        order = (
            "Retain exact source and locked model identity",
            "Install the hash-locked CPU encoder and frozen projection environment",
            "Audit both actual installed runtime inventories",
            "Catalogue the actual installed encoder runtime",
            "Enforce the installed encoder runtime vulnerability policy",
            "Catalogue the actual installed projection runtime",
            "Enforce the installed projection runtime vulnerability policy",
            "Prepare the bounded source-bound graph corpus",
            "Encode MedEmbed with a new empty cache",
            "Replay MedEmbed using the complete offline cache",
            DRY_NAME,
            PUBLISH_NAME,
        )
        positions = [self.job.index("      - name: " + name + "\n") for name in order]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("python-version: '3.12.16'", self.job)
        install = controls.step_block(self.job, order[1])
        self.assertIn("--require-hashes --only-binary=:all:", controls.script(install))
        self.assertIn("requirements-linux-x64-py312.lock", install)
        for role in ("encoder", "projection"):
            step = controls.step_block(
                self.job, f"Enforce the installed {role} runtime vulnerability policy"
            )
            self.assertIn("sbom: ${{ steps." + role + "-inventory.outputs.sbom }}", step)
            inventory = controls.step_block(
                self.job, f"Catalogue the actual installed {role} runtime"
            )
            self.assertIn("uses: " + controls.RUNTIME_ACTION, inventory)
            self.assertIn(f"runtime-profile: {role}", inventory)
            self.assertIn("source-revision: ${{ github.sha }}", inventory)
            self.assertIn("mode: enforce", step)
            self.assertIn("severity-cutoff: critical", step)
        for name in order:
            step = controls.step_block(self.job, name)
            self.assertNotIn("continue-on-error:", step)
            self.assertNotIn("if: always()", step)
            if name != PUBLISH_NAME:
                self.assertNotIn("HF_OIDC_RESOURCE", step)
                self.assertNotIn("GH_TOKEN:", step)
                self.assertNotIn("--upload", step)

    def test_literal_publication_commands_reuse_exact_receipts_with_exclusive_output_paths(self):
        self.assertEqual(self.run_script(self.dry).returncode, 0)
        self.assertEqual(self.run_script(self.publish).returncode, 0)
        dry, published = self.recorded()
        for record in (dry, published):
            arguments = record["arguments"]
            self.assertEqual(self.option(arguments, "--source-revision"), controls.REVISION)
            self.assertEqual(self.option(arguments, "--project"), "tools/hf-release")
            self.assertEqual(self.option(arguments, "--python"), "3.15.2")
            overlays = [
                arguments[index + 1] for index, value in enumerate(arguments) if value == "--with"
            ]
            self.assertEqual(overlays, ["pyarrow==26.0.1", "duckdb==2.0.1"])
            self.assertIn("--frozen", arguments)
            self.assertIn("tools/hf-release/graph_release.py", arguments)
            self.assertEqual(
                self.option(arguments, "--cold-receipt"), str(self.work / "encoder-cold.json")
            )
            self.assertEqual(
                self.option(arguments, "--warm-receipt"), str(self.work / "encoder-warm.json")
            )
        self.assertEqual(dry["credentials"], {})
        self.assertNotIn("--upload", dry["arguments"])
        self.assertEqual(published["arguments"].count("--upload"), 1)
        self.assertEqual(
            published["credentials"],
            {
                "GH_TOKEN": "test-github-token",
                "HF_OIDC_RESOURCE": "datasets/edithatogo/rare-omics-atlas",
            },
        )
        outputs = [Path(self.option(row["arguments"], "--work")) for row in (dry, published)]
        receipts = [Path(self.option(row["arguments"], "--receipt")) for row in (dry, published)]
        self.assertEqual(len(set(outputs)), 2)
        self.assertEqual(len(set(receipts)), 2)
        for output, receipt in zip(outputs, receipts, strict=True):
            self.assertEqual(output.parent, self.work)
            self.assertEqual(receipt.parent, self.evidence)
            self.assertFalse(receipt.is_relative_to(output))
        self.assertEqual(
            self.run_script(self.publish, env={"WORKFLOW_TEST_EXIT": "37"}).returncode, 37
        )

    def test_cold_cache_guard_and_offline_encoder_arguments_are_executed(self):
        interpreter = self.work / "model-runtime/bin/python"
        interpreter.parent.mkdir(parents=True)
        interpreter.write_bytes((self.bin / "uv").read_bytes())
        interpreter.chmod(0o700)
        cold = controls.step_block(self.job, "Encode MedEmbed with a new empty cache")
        warm = controls.step_block(self.job, "Replay MedEmbed using the complete offline cache")
        self.assertEqual(self.run_script(cold).returncode, 0)
        cache = self.work / "model-cache"
        cache.mkdir()
        self.assertNotEqual(self.run_script(cold).returncode, 0)
        self.assertEqual(len(self.recorded()), 1)
        self.assertEqual(self.run_script(warm).returncode, 0)
        first, second = self.recorded()
        self.assertNotIn("--offline", first["arguments"])
        self.assertIn("--offline", second["arguments"])
        for row in (first, second):
            arguments = row["arguments"]
            self.assertEqual(self.option(arguments, "--model"), "medembed-small-int8")
            self.assertEqual(self.option(arguments, "--cache-dir"), str(cache))
            self.assertEqual(
                self.option(arguments, "--corpus"), str(self.work / "inputs/corpus.json")
            )
            self.assertEqual(
                self.option(arguments, "--queries"), str(self.work / "inputs/queries.json")
            )
            self.assertEqual(row["credentials"], {})
        self.assertEqual(first["offline"], {"HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"})
        self.assertEqual(
            second["offline"],
            {
                "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
            },
        )
        self.assertNotEqual(
            self.option(first["arguments"], "--output"),
            self.option(second["arguments"], "--output"),
        )

    def audit_runtime(self, *, encoder_version="3.12.16", failure=False):
        audit = controls.step_block(self.job, "Audit both actual installed runtime inventories")
        helper = Path(".github/actions/publisher-runtime-sbom/inventory.py")
        self.assertIn(
            str(helper),
            controls.step_block(self.job, "Retain exact source and locked model identity"),
        )
        (self.base / helper).parent.mkdir(parents=True, exist_ok=True)
        (self.base / helper).write_bytes((controls.ROOT / helper).read_bytes())
        encoder = self.work / "model-runtime"
        projection = self.base / "tools/hf-release/.venv"
        cache = self.work / "uv-cache"
        encoder_paths = [str(encoder / "lib/python3.12/site-packages")]
        projection_paths = [
            str(projection / "lib/python3.15/site-packages"),
            str(cache / "archive-v0/overlay/lib/python3.15/site-packages"),
        ]
        for location in encoder_paths + projection_paths:
            Path(location).mkdir(parents=True, exist_ok=True)
        for runtime in (encoder, projection):
            exe = runtime / "bin/python"
            if not exe.exists():
                exe.parent.mkdir()
                exe.symlink_to(sys.executable)
        model = {
            "python": encoder_version,
            "paths": encoder_paths,
            "packages": [["synthetic-encoder", "1.0"]],
            "prefix": str(encoder),
            "executable": str(encoder / "bin/python"),
            "resolved_executable": str(Path(sys.executable).resolve()),
            "user_site_enabled": False,
            "user_site_on_path": False,
            "distribution_paths": encoder_paths,
        }
        prefix = (
            "import importlib.metadata, json, os, site, subprocess, sys\n"
            "from pathlib import Path\n"
            "from types import SimpleNamespace\n"
            "sys.version = '3.15.2 synthetic-fixture'\n"
            f"sys.prefix = {str(projection)!r}\n"
            f"sys.executable = {str(projection / 'bin/python')!r}\n"
            "site.ENABLE_USER_SITE = False\n"
            f"sys.path = [p for p in sys.path if not p.endswith('site-packages')] + {projection_paths!r}\n"
            "importlib.metadata.distributions = lambda: [\n"
            "    SimpleNamespace(metadata={'Name': 'synthetic-projection'}, version='1.0',\n"
            f"                    locate_file=lambda _: {projection_paths[0]!r})\n"
            "]\n"
            f"model = {model!r}\n"
            "def observe_audit(command, **options):\n"
            "    if command[-1] == '--probe':\n"
            "        Path(os.environ['MODEL_CALL']).write_text(\n"
            "            json.dumps({'arguments': command, 'options': options}))\n"
            "        return SimpleNamespace(stdout=json.dumps(model).encode())\n"
            "    with Path(os.environ['AUDIT_CALL']).open('a') as stream:\n"
            "        stream.write(json.dumps({'arguments': command, 'options': options}) + '\\n')\n"
            "    if os.environ.get('AUDIT_FAIL') == 'true':\n"
            "        raise subprocess.CalledProcessError(1, command)\n"
            "subprocess.run = observe_audit\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", prefix + controls.python_script(audit)],
            cwd=self.base,
            env={
                **self.env,
                "UV_CACHE_DIR": str(cache),
                "MODEL_CALL": str(self.base / "model-inventory-call.json"),
                "AUDIT_CALL": str(self.base / "runtime-audit-calls.jsonl"),
                "AUDIT_FAIL": "true" if failure else "false",
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        return result, encoder_paths, sorted(projection_paths)

    def test_actual_runtime_program_audits_both_complete_installed_path_sets(self):
        result, encoder_paths, projection_paths = self.audit_runtime()
        self.assertEqual(result.returncode, 0, result.stderr)
        model = json.loads((self.base / "model-inventory-call.json").read_text())
        self.assertEqual(
            model["arguments"],
            [
                str(self.work / "model-runtime/bin/python"),
                "-I",
                str(self.base / ".github/actions/publisher-runtime-sbom/inventory.py"),
                "--probe",
            ],
        )
        observations = [
            json.loads(line)
            for line in (self.base / "runtime-audit-calls.jsonl").read_text().splitlines()
        ]
        self.assertEqual(len(observations), 2)
        for role, row, paths in zip(
            ("encoder", "projection"), observations, (encoder_paths, projection_paths), strict=True
        ):
            args = row["arguments"]
            actual_paths = [args[i + 1] for i, value in enumerate(args) if value == "--path"]
            self.assertEqual(actual_paths, paths)
            self.assertIn("--strict", args)
            self.assertEqual(self.option(args, "--format"), "cyclonedx-json")
            self.assertTrue(row["options"]["check"])
            runtime = json.loads((self.evidence / f"{role}-runtime.json").read_text())
            self.assertEqual(runtime["paths"], paths)
            self.assertEqual(runtime["source_revision"], controls.REVISION)
            self.assertFalse(runtime["scientific_admission"])

    def test_runtime_identity_and_audit_failure_prevent_progress(self):
        result, _, _ = self.audit_runtime(encoder_version="3.12.15")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("actual interpreter version differs", result.stderr)
        self.assertFalse((self.base / "runtime-audit-calls.jsonl").exists())
        result, _, _ = self.audit_runtime(failure=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CalledProcessError", result.stderr)
        self.assertFalse((self.evidence / "projection-runtime.json").exists())

    @staticmethod
    def encoder_observation(phase):
        # These are finalizer fixtures, not encoder or numerical qualifications.
        return {
            "quality_qualified": False,
            "receipt_sha256": "d" * 64,
            "corpus_sha256": "e" * 64,
            "queries_sha256": "f" * 64,
            "documents": [{"id": "fixture", "vector": ["DO_NOT_RETAIN_VECTOR"]}],
            "queries": [
                {"id": str(index), "vector": ["DO_NOT_RETAIN_QUERY"]} for index in range(3)
            ],
            "diagnostics": {
                "truncated_chunks": 0,
                "maximum_original_chunk_tokens": 12,
                "tokens_before_truncation": 12,
                "tokens_after_truncation": 12,
                "document_chunks": 1,
                "query_chunks": 3,
                "elapsed_seconds": 2.0,
                "inference_seconds": 1.0,
                "peak_rss_bytes": 4096,
                "peak_rss_scope": "process_high_water_mark",
                "runtime_versions": {"synthetic-fixture": "1"},
                "runtime_identity": {
                    "python": "3.12.16",
                    "platform": "linux",
                    "architecture": "x86_64",
                },
                "cache": {"offline": phase == "warm", "assets": []},
            },
        }

    def fixture_receipts(self):
        for phase in ("cold", "warm"):
            (self.work / f"encoder-{phase}.json").write_text(
                json.dumps(self.encoder_observation(phase))
            )
        dry = {
            "status": "dry_run_verified",
            "source_revision": controls.REVISION,
            "snapshot_id": SNAPSHOT,
            "objects": [{"synthetic_object": index} for index in range(9)],
            "scientific_admission": False,
        }
        published = {
            **copy.deepcopy(dry),
            "status": "published_verified",
            "hub_commit": HUB_REVISION,
            "remote_qualification": {
                "schema_version": 1,
                "hub_revision": HUB_REVISION,
                "snapshot_id": SNAPSHOT,
                "publication_verified": True,
                "remote_read_verified": True,
                "actual_object_bytes_verified": 9,
                "joined_rows": 1,
                "node_vector_rows": 1,
                "row_limit": 2049,
                "independent_retrieval_qualified": False,
                "numerical_reference_qualified": False,
                "scientific_admission": False,
            },
        }
        (self.evidence / "dry-run.json").write_text(json.dumps(dry))
        (self.evidence / "publication.json").write_text(json.dumps(published))
        return dry, published

    def finalize(self, **changes):
        return subprocess.run(
            [sys.executable, "-c", controls.python_script(self.finalizer)],
            env={**self.env, **changes},
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def qualification(self):
        return json.loads((self.evidence / "qualification.json").read_text())

    def test_finalizer_requires_complete_receiving_and_retains_no_vectors_or_quality_claim(self):
        self.fixture_receipts()
        result = self.finalize()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = self.qualification()
        self.assertEqual(receipt["status"], "publication_verified")
        self.assertTrue(receipt["publication"])
        self.assertTrue(receipt["remote_read_verified"])
        self.assertEqual(receipt["hub_revision"], HUB_REVISION)
        self.assertEqual(receipt["actual_object_bytes_verified"], 9)
        raw = (self.evidence / "publication.json").read_bytes()
        self.assertEqual(receipt["publication_receipt_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(receipt["publication_receipt_bytes"], len(raw))
        for name in (
            "independent_retrieval_qualified",
            "numerical_reference_qualified",
            "scientific_admission",
            "clinical_admission",
        ):
            self.assertFalse(receipt[name])
        self.assertNotIn("DO_NOT_RETAIN", json.dumps(receipt))
        self.assertIn("if: always()", self.finalizer)

    def test_positive_flags_cannot_replace_identity_byte_or_join_denominators(self):
        mutations = (
            lambda r: r.update(source_revision="0" * 40),
            lambda r: r.update(snapshot_id="0" * 64),
            lambda r: r.update(hub_commit="main"),
            lambda r: r["objects"].pop(),
            lambda r: r.update(scientific_admission=True),
            lambda r: r["remote_qualification"].update(actual_object_bytes_verified=8),
            lambda r: r["remote_qualification"].update(actual_object_bytes_verified=True),
            lambda r: r["remote_qualification"].update(hub_revision="0" * 40),
            lambda r: r["remote_qualification"].update(snapshot_id="0" * 64),
            lambda r: r["remote_qualification"].update(publication_verified=False),
            lambda r: r["remote_qualification"].update(remote_read_verified=False),
            lambda r: r["remote_qualification"].update(joined_rows=0),
            lambda r: r["remote_qualification"].update(node_vector_rows=2),
            lambda r: r["remote_qualification"].update(row_limit=2048),
            lambda r: r["remote_qualification"].update(independent_retrieval_qualified=True),
            lambda r: r["remote_qualification"].update(numerical_reference_qualified=True),
            lambda r: r["remote_qualification"].update(scientific_admission=True),
        )
        for mutation in mutations:
            _, published = self.fixture_receipts()
            mutation(published)
            (self.evidence / "publication.json").write_text(json.dumps(published))
            (self.evidence / "qualification.json").unlink(missing_ok=True)
            with self.subTest(mutation=mutation):
                self.assertNotEqual(self.finalize().returncode, 0)
                self.assertEqual(self.qualification()["status"], "incomplete")
                self.assertFalse(self.qualification()["publication"])

    def test_each_failed_stage_and_missing_encoder_receipt_prevents_aggregate_acceptance(self):
        for stage in STAGES:
            self.fixture_receipts()
            (self.evidence / "qualification.json").unlink(missing_ok=True)
            with self.subTest(stage=stage):
                result = self.finalize(**{stage.upper() + "_OUTCOME": "failure"})
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.qualification()["publication"])
        self.fixture_receipts()
        (self.evidence / "qualification.json").unlink(missing_ok=True)
        (self.work / "encoder-warm.json").unlink()
        self.assertNotEqual(self.finalize().returncode, 0)
        self.assertEqual(self.qualification()["encoder_receipts"]["warm"]["status"], "unavailable")

    def test_receipt_bounds_and_exclusive_final_output_preserve_existing_evidence(self):
        self.fixture_receipts()
        publication = self.evidence / "publication.json"
        publication.write_bytes(b" " * (1024 * 1024 + 1))
        self.assertNotEqual(self.finalize().returncode, 0)
        self.assertEqual(self.qualification()["status"], "incomplete")
        original = (self.evidence / "qualification.json").read_bytes()
        self.fixture_receipts()
        self.assertNotEqual(self.finalize().returncode, 0)
        self.assertEqual((self.evidence / "qualification.json").read_bytes(), original)
        (self.evidence / "qualification.json").unlink()
        owner = self.base / "owner-receipt.json"
        owner.write_text(publication.read_text())
        publication.unlink()
        publication.symlink_to(owner)
        self.assertNotEqual(self.finalize().returncode, 0)
        self.assertEqual(self.qualification()["status"], "incomplete")

    def test_always_retention_and_cleanup_keep_only_aggregate_evidence(self):
        retention = controls.step_block(
            self.job, "Retain aggregate source runtime encoder and immutable publication evidence"
        )
        self.assertIn("if: always()", retention)
        self.assertIn("retention-days: 14", retention)
        self.assertIn("graph-publication/evidence/", retention)
        self.assertNotIn("encoder-cold.json", retention)
        self.assertNotIn("publish-output", retention)
        names = (
            "model-cache",
            "hub-cache",
            "uv-cache",
            "model-runtime",
            "inputs",
            "dry-output",
            "publish-output",
        )
        for name in names:
            path = self.work / name
            path.mkdir()
            (path / "ephemeral").write_text("synthetic")
        for phase in ("cold", "warm"):
            (self.work / f"encoder-{phase}.json").write_text("{}")
        evidence = self.evidence / "failure.json"
        evidence.write_text('{"status":"failed"}')
        owner = self.base / "owner-file"
        owner.write_text("preserve")
        cleanup = controls.step_block(self.job, CLEANUP_NAME)
        self.assertIn("if: always()", cleanup)
        self.assertEqual(self.run_script(cleanup).returncode, 0)
        self.assertTrue(evidence.is_file())
        self.assertEqual(owner.read_text(), "preserve")
        self.assertTrue(all(not (self.work / name).exists() for name in names))
        self.assertFalse((self.work / "encoder-cold.json").exists())
        self.assertFalse((self.work / "encoder-warm.json").exists())


if __name__ == "__main__":
    unittest.main()
