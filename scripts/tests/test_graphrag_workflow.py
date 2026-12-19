"""Controls for the read-only hosted biomedical graph qualification job."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/reusable-graphrag-build.yml"
JOB_NAME = "\n  biomedical-snapshot:\n"
STAGES = (
    "source",
    "install",
    "runtime",
    "encoder_scan",
    "projection_scan",
    "inputs",
    "cold",
    "warm",
    "qualify",
)
REVISION = "a" * 40


class BiomedicalGraphWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.metadata, cls.job = cls.workflow.split(JOB_NAME, 1)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.work = self.base / "graph-biomedical"
        self.evidence = self.work / "evidence"
        self.evidence.mkdir(parents=True)
        self.env = {
            **os.environ,
            "RUNNER_TEMP": str(self.base),
            "GRAPH_WORK": str(self.work),
            "SOURCE_REVISION": REVISION,
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "2",
            **{name.upper() + "_OUTCOME": "success" for name in STAGES},
        }

    def tearDown(self):
        self.temporary.cleanup()

    def step(self, name):
        return self.job.split("      - name: " + name + "\n", 1)[1].split("\n      - ", 1)[0]

    def script(self, name):
        return textwrap.dedent(self.step(name).split("        run: |\n", 1)[1])

    def python_script(self, name):
        return self.script(name).split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]

    def encoder(self, phase):
        # These observations exercise only the workflow's bounded finalizer.
        # The graph/encoder suites own numerical, model and vector validation.
        return {
            "quality_qualified": False,
            "receipt_sha256": "c" * 64,
            "corpus_sha256": "d" * 64,
            "queries_sha256": "e" * 64,
            "documents": [{"id": "fixture", "vector": ["DO_NOT_RETAIN_VECTOR"]}],
            "queries": [
                {"id": name, "vector": ["DO_NOT_RETAIN_QUERY_VECTOR"]}
                for name in ("first", "second", "third")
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
                "runtime_versions": {"onnxruntime": "fixture"},
                "runtime_identity": {
                    "python": "3.12.16",
                    "platform": "linux",
                    "architecture": "x86_64",
                },
                "cache": {"offline": phase == "warm", "assets": []},
            },
        }

    def write_fixture_receipts(self):
        for phase in ("cold", "warm"):
            (self.work / f"encoder-{phase}.json").write_text(json.dumps(self.encoder(phase)))
        (self.evidence / "dry-run.json").write_text(
            json.dumps(
                {
                    "status": "dry_run_verified",
                    "source_revision": REVISION,
                    "scientific_admission": False,
                    "snapshot_id": "b" * 64,
                    "objects": [{"fixture": index} for index in range(9)],
                }
            )
        )

    def finalize(self, **changes):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                self.python_script(
                    "Retain bounded aggregate qualification and failure observations"
                ),
            ],
            env={**self.env, **changes},
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        path = self.evidence / "qualification.json"
        return result, json.loads(path.read_text())

    def test_hosted_job_is_read_only_and_uses_exact_source_and_cpu_runtime(self):
        self.assertIn("if: github.event.repository.private == false", self.job)
        self.assertIn("runs-on: ubuntu-24.04", self.job)
        self.assertIn("timeout-minutes: 30", self.job)
        self.assertIn("permissions:\n      contents: read", self.job)
        self.assertIn("ref: ${{ github.sha }}", self.job)
        self.assertIn("persist-credentials: false", self.job)
        self.assertIn("python-version: '3.12.16'", self.job)
        self.assertIn("enable-cache: false", self.job)
        for forbidden in (
            "id-token:",
            "HF_TOKEN:",
            "HF_OIDC",
            "GH_TOKEN:",
            "secrets.",
            "self-hosted",
            "continue-on-error:",
            "--upload",
        ):
            self.assertNotIn(forbidden, self.job)
        install = self.script(
            "Install the hash-locked CPU encoder and frozen projection environment"
        )
        self.assertIn("--require-hashes --only-binary=:all:", install)
        self.assertIn("tools/triage-reranker/requirements-linux-x64-py312.lock", install)
        self.assertIn("--no-cache-dir --disable-pip-version-check", install)
        for line in self.job.splitlines():
            if "uv run " in line:
                self.assertIn("--project tools/hf-release --frozen --python 3.15.2", line)
        dry = self.script("Qualify the exact typed candidate without publication")
        self.assertIn("--with pyarrow==26.0.1 --with duckdb==2.0.1", dry)
        self.assertIn("python tools/hf-release/graph_release.py", dry)
        self.assertIn('--source-revision "$SOURCE_REVISION"', dry)

    def test_actual_runtime_paths_are_audited_before_any_model_execution(self):
        audit = self.python_script("Audit both actual installed runtime inventories")
        ast.parse(audit)
        self.assertIn("importlib.metadata.distributions()", audit)
        self.assertIn("sys.path", audit)
        self.assertIn('"paths":', audit)
        self.assertIn('sys.executable, "-m", "pip_audit", "--strict"', audit)
        self.assertIn('command.extend(["--path", path])', audit)
        self.assertIn('"encoder", model, "3.12.16"', audit)
        self.assertIn('"projection", projection, "3.15.2"', audit)
        self.assertIn("subprocess.run(command, check=True, timeout=300)", audit)
        for role in ("encoder", "projection"):
            block = self.step(f"Enforce the installed {role} runtime vulnerability policy")
            self.assertIn("mode: enforce", block)
            self.assertIn("severity-cutoff: critical", block)
            self.assertIn(f"/{role}-runtime.cyclonedx.json", block)
            self.assertIn("upload-artifact: 'false'", block)
        self.assertLess(
            self.job.index("Enforce the installed projection runtime vulnerability policy"),
            self.job.index("Encode MedEmbed with a new empty cache"),
        )

    def test_cold_cache_must_be_absent_before_encoder_can_start(self):
        runtime = self.work / "model-runtime/bin/python"
        runtime.parent.mkdir(parents=True)
        runtime.write_text('#!/bin/sh\nprintf started > "$GRAPH_WORK/encoder-started"\n')
        runtime.chmod(0o700)
        cache = self.work / "model-cache"
        cache.mkdir()
        script = self.script("Encode MedEmbed with a new empty cache")
        blocked = subprocess.run(
            ["bash", "-c", script],
            env=self.env,
            capture_output=True,
            check=False,
            timeout=30,
        )
        self.assertNotEqual(blocked.returncode, 0)
        self.assertFalse((self.work / "encoder-started").exists())
        cache.rmdir()
        started = subprocess.run(
            ["bash", "-c", script],
            env=self.env,
            capture_output=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(started.returncode, 0)
        self.assertTrue((self.work / "encoder-started").is_file())
        warm = self.step("Replay MedEmbed using the complete offline cache")
        self.assertIn("HF_HUB_OFFLINE: '1'", warm)
        self.assertIn("TRANSFORMERS_OFFLINE: '1'", warm)
        self.assertIn("--model medembed-small-int8 --offline", warm)
        self.assertIn('--cache-dir "$GRAPH_WORK/model-cache"', warm)

    def test_aggregate_retains_measured_identities_and_metrics_without_vectors(self):
        self.write_fixture_receipts()
        result, receipt = self.finalize()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(receipt["status"], "engineering_qualified")
        self.assertEqual(receipt["source_revision"], REVISION)
        for phase in ("cold", "warm"):
            raw = (self.work / f"encoder-{phase}.json").read_bytes()
            observed = receipt["encoder_receipts"][phase]
            self.assertEqual(observed["actual_file_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(observed["actual_file_bytes"], len(raw))
            self.assertEqual(observed["document_rows"], 1)
            self.assertEqual(observed["query_rows"], 3)
            self.assertEqual(observed["diagnostics"], self.encoder(phase)["diagnostics"])
            self.assertNotIn("documents", observed)
            self.assertNotIn("queries", observed)
        self.assertNotIn("DO_NOT_RETAIN", json.dumps(receipt))
        for flag in (
            "publication",
            "independent_retrieval_qualified",
            "numerical_reference_qualified",
            "scientific_admission",
            "clinical_admission",
        ):
            self.assertIs(receipt[flag], False)

    def test_missing_or_failed_stages_remain_incomplete_with_observations(self):
        self.write_fixture_receipts()
        for stage in STAGES:
            for state in ("failure", "skipped", ""):
                with self.subTest(stage=stage, state=state):
                    result, receipt = self.finalize(**{stage.upper() + "_OUTCOME": state})
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(receipt["status"], "incomplete")
                    self.assertEqual(receipt["step_outcomes"][stage], state)
                    self.assertFalse(receipt["scientific_admission"])
                    (self.evidence / "qualification.json").unlink()

    def test_missing_changed_or_unqualified_receipts_cannot_complete(self):
        for change in (
            "missing", "changed-source", "snapshot", "quality", "nonfinite", "shape", "oversize"
        ):
            with self.subTest(change=change):
                self.write_fixture_receipts()
                cold = self.work / "encoder-cold.json"
                if change == "missing":
                    cold.unlink()
                elif change in ("changed-source", "snapshot"):
                    path = self.evidence / "dry-run.json"
                    value = json.loads(path.read_text())
                    if change == "snapshot":
                        del value["snapshot_id"]
                    else:
                        value["source_revision"] = "f" * 40
                    path.write_text(json.dumps(value))
                elif change == "oversize":
                    with cold.open("wb") as stream:
                        stream.truncate(64 * 1024 * 1024 + 1)
                else:
                    value = json.loads(cold.read_text())
                    if change == "quality":
                        value["quality_qualified"] = True
                    elif change == "nonfinite":
                        value["diagnostics"]["elapsed_seconds"] = float("nan")
                    else:
                        value["diagnostics"] = []
                    cold.write_text(json.dumps(value))
                result, receipt = self.finalize()
                self.assertEqual(result.returncode, 1)
                self.assertEqual(receipt["status"], "incomplete")
                self.assertFalse(receipt["scientific_admission"])
                self.assertNotIn("DO_NOT_RETAIN", json.dumps(receipt))
                (self.evidence / "qualification.json").unlink()

    def test_receipt_conflict_cannot_relabel_existing_evidence(self):
        self.write_fixture_receipts()
        destination = self.evidence / "qualification.json"
        destination.write_text('{"original":true}')
        result, receipt = self.finalize()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(receipt, {"original": True})

    def test_artifact_selection_is_closed_and_failure_evidence_is_always_retained(self):
        candidate = self.step("Retain the qualified closed graph candidate")
        self.assertIn(
            "if: steps.qualify.outcome == 'success' && steps.receipt.outcome == 'success'",
            candidate,
        )
        paths = candidate.split("          path: |\n", 1)[1].split(
            "          if-no-files-found:", 1
        )[0]
        names = {Path(line.strip()).name for line in paths.splitlines() if line.strip()}
        self.assertEqual(
            names,
            {
                "graph.json",
                "nodes.parquet",
                "edges.parquet",
                "lexical-index.parquet",
                "dense-index.parquet",
                "embedding.json",
                "NOTICE.md",
                "manifest.json",
            },
        )
        evidence = self.step("Retain aggregate source runtime and encoder evidence")
        self.assertIn("if: always()", evidence)
        self.assertIn("/graph-biomedical/evidence/", evidence)
        self.assertIn("github.run_id", evidence)
        self.assertIn("github.run_attempt", evidence)
        self.assertIn("retention-days: 14", evidence)
        finalizer = self.step("Retain bounded aggregate qualification and failure observations")
        self.assertIn("if: always()", finalizer)
        for stage in STAGES:
            self.assertIn(stage.upper() + "_OUTCOME:", finalizer)

    def test_cleanup_removes_only_ephemeral_model_inputs_and_caches(self):
        block = self.step("Remove all ephemeral weights caches inputs and encoder receipts")
        self.assertIn("if: always()", block)
        directories = ("model-cache", "hub-cache", "uv-cache", "model-runtime", "inputs")
        for name in directories:
            directory = self.work / name
            directory.mkdir()
            (directory / "temporary.txt").write_text("temporary")
        for phase in ("cold", "warm"):
            (self.work / f"encoder-{phase}.json").write_text("temporary")
        candidate = self.work / "candidate"
        candidate.mkdir()
        (candidate / "graph.json").write_text("qualified candidate")
        (self.evidence / "qualification.json").write_text("retained evidence")
        outside = self.base / "keep.txt"
        outside.write_text("outside task")
        result = subprocess.run(
            [
                "bash",
                "-c",
                self.script("Remove all ephemeral weights caches inputs and encoder receipts"),
            ],
            env=self.env,
            capture_output=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0)
        self.assertTrue(all(not (self.work / name).exists() for name in directories))
        self.assertFalse((self.work / "encoder-cold.json").exists())
        self.assertFalse((self.work / "encoder-warm.json").exists())
        self.assertEqual((candidate / "graph.json").read_text(), "qualified candidate")
        self.assertEqual((self.evidence / "qualification.json").read_text(), "retained evidence")
        self.assertEqual(outside.read_text(), "outside task")

    def test_original_metadata_handoff_and_historical_receivers_remain_separate(self):
        self.assertNotIn("biomedical-snapshot", self.metadata)
        self.assertEqual(self.metadata.count("factorial_pipeline.py receive-result"), 2)
        self.assertIn("github.ref == 'refs/heads/main'", self.metadata)
        self.assertIn(
            "(github.event_name == 'workflow_dispatch' || github.event_name == 'schedule')",
            self.metadata,
        )
        self.assertIn("jobs.graphrag-build.outputs.plan-sha256", self.metadata)
        self.assertIn("jobs.graphrag-build.outputs.matrix", self.metadata)
        self.assertIn("jobs.graphrag-build.outputs.shard-count", self.metadata)
        self.assertNotIn("factorial_pipeline.py", self.job)


if __name__ == "__main__":
    unittest.main()
