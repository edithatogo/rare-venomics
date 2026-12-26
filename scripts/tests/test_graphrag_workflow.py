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
CASES = ROOT / "research/qualification/public-graphrag-relevance-2026-12-23/cases.json"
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
    "relevance",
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
        report = self.evidence / "catalogue-relevance.json"
        methods = {
            method: {"ids": [], "seconds": 0.1, "citations": []}
            for method in ("identifier_sql", "file_traversal", "lexical", "dense", "hybrid")
        }
        comparison = {**methods, "conjunction": methods["lexical"]}
        confirmation = CASES.with_name("confirmation.json")
        report.write_text(
            json.dumps(
                {
                    "source_revision": REVISION,
                    "snapshot_id": "b" * 64,
                    "scientific_admission": False,
                    "clinical_admission": False,
                    "publication": False,
                    "default_changed": False,
                    "hybrid_clears_prespecified_margin": False,
                    "cases_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
                    "confirmation": {
                        "cases_sha256": hashlib.sha256(confirmation.read_bytes()).hexdigest(),
                        "rankings": {f"c{i:02}": comparison for i in range(1, 21)},
                        "summary": {
                            split: {
                                name: {"positive_queries": positive, "no_answer_queries": negative}
                                for name in comparison
                            }
                            for split, positive, negative in (
                                ("development", 3, 1),
                                ("holdout", 11, 5),
                            )
                        },
                        "meets_criteria": False,
                    },
                    "scope": "public_catalogue_metadata_only",
                    "rankings": {f"q{i:02}": methods for i in range(1, 25)},
                    "summary": {
                        split: {
                            name: {"positive_queries": positive, "no_answer_queries": negative}
                            for name in methods
                        }
                        for split, positive, negative in (("development", 6, 0), ("holdout", 14, 4))
                    },
                }
            )
        )
        self.env["RELEVANCE_SHA256"] = hashlib.sha256(report.read_bytes()).hexdigest()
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
        self.assertNotIn("          ref:", self.job)
        self.assertNotIn("          repository:", self.job)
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
        self.assertIn("--no-cache-dir", install)
        self.assertNotIn("--disable-pip-version-check", install)
        self.assertNotIn("-m pip", install)
        for line in self.job.splitlines():
            if "uv run " in line:
                self.assertIn("--project tools/hf-release --frozen --python 3.15.2", line)
        dry = self.script("Qualify the exact typed candidate without publication")
        self.assertIn("--with pyarrow==26.0.1 --with duckdb==2.0.1", dry)
        self.assertIn("python tools/hf-release/graph_release.py", dry)
        self.assertIn('--source-revision "$SOURCE_REVISION"', dry)

    def test_actual_encoder_bootstrap_excludes_seeded_pip_and_stops_install_failure(self):
        script = self.script(
            "Install the hash-locked CPU encoder and frozen projection environment"
        )
        self.assertIn("venv --without-pip", script)
        self.assertNotIn("-m pip", script)
        binary = self.base / "bootstrap-bin"
        binary.mkdir()
        (binary / "python").symlink_to(sys.executable)
        installer = binary / "uv"
        installer.write_text(
            "#!/bin/sh\n"
            'printf "CALL\\n" >> "$UV_CALL_LOG"\n'
            'printf "%s\\n" "$@" >> "$UV_CALL_LOG"\n'
            'if test "$1" = pip && test "$BOOTSTRAP_PIP_FAIL" = 1; then exit 23; fi\n'
        )
        installer.chmod(0o700)
        for failed in (False, True):
            with self.subTest(encoder_install_failed=failed):
                work = self.base / f"bootstrap work {failed}"
                work.mkdir()
                log = work / "uv-calls.txt"
                environment = {
                    **self.env,
                    "GRAPH_WORK": str(work),
                    "PATH": str(binary) + os.pathsep + os.defpath,
                    "PYTHONPATH": "",
                    "PYTHONNOUSERSITE": "1",
                    "PIP_NO_INDEX": "1",
                    "UV_OFFLINE": "1",
                    "UV_CALL_LOG": str(log),
                    "BOOTSTRAP_PIP_FAIL": "1" if failed else "0",
                }
                result = subprocess.run(
                    ["/bin/bash", "-c", script],
                    env=environment,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(result.returncode, 23 if failed else 0, result.stderr)
                calls = [entry.splitlines() for entry in log.read_text().split("CALL\n")[1:]]
                expected = [
                    [
                        "pip",
                        "install",
                        "--python",
                        str(work / "model-runtime/bin/python"),
                        "--require-hashes",
                        "--only-binary=:all:",
                        "--no-cache-dir",
                        "-r",
                        "tools/triage-reranker/requirements-linux-x64-py312.lock",
                    ]
                ]
                if not failed:
                    expected.append(
                        ["sync", "--project", "tools/hf-release", "--frozen", "--python", "3.15.2"]
                    )
                self.assertEqual(calls, expected)
                probe = subprocess.run(
                    [
                        str(work / "model-runtime/bin/python"),
                        "-I",
                        "-c",
                        "import importlib.metadata; assert not list(importlib.metadata.distributions())",
                    ],
                    env=environment,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(probe.returncode, 0, probe.stderr)

    def test_runner_paths_are_initialized_only_after_runner_allocation(self):
        header = self.job.split("    steps:", 1)[0]
        self.assertNotIn("${{ runner.", header)
        runner = self.base / "fresh runner"
        runner.mkdir()
        environment_file = self.base / "step-environment"
        command = [
            "bash",
            "-c",
            self.script("Initialize isolated graph qualification paths"),
        ]
        environment = {
            **self.env,
            "RUNNER_TEMP": str(runner),
            "GITHUB_ENV": str(environment_file),
        }
        result = subprocess.run(
            command,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        work = runner / "graph-biomedical"
        original = environment_file.read_text()
        self.assertEqual(
            dict(line.split("=", 1) for line in original.splitlines()),
            {
                "GRAPH_WORK": str(work),
                "HF_HOME": str(work / "hub-cache"),
                "UV_CACHE_DIR": str(work / "uv-cache"),
            },
        )
        self.assertTrue((work / "evidence").is_dir())
        repeated = subprocess.run(
            command,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertNotEqual(repeated.returncode, 0)
        self.assertEqual(environment_file.read_text(), original)

    def test_both_event_bound_checkouts_stop_source_drift_before_repository_code(self):
        binary = self.base / "source-check-bin"
        binary.mkdir()
        git = binary / "git"
        git.write_text(
            "#!/bin/sh\n"
            'test "$#" -eq 2 && test "$1" = rev-parse && test "$2" = HEAD || exit 64\n'
            'printf "%s\\n" "$OBSERVED_REVISION"\n'
            'exit "$GIT_EXIT"\n'
        )
        git.chmod(0o700)
        for job, name, next_step in (
            (
                self.metadata,
                "Verify event-bound metadata checkout",
                "      - uses: astral-sh/setup-uv@",
            ),
            (
                self.job,
                "Verify event-bound biomedical checkout",
                "      - name: Set up isolated encoder Python",
            ),
        ):
            self.assertNotIn("          ref:", job)
            self.assertNotIn("          repository:", job)
            self.assertIn("persist-credentials: false", job)
            self.assertIn("submodules: false", job)
            self.assertLess(job.index("uses: actions/checkout@"), job.index(name))
            self.assertLess(job.index(name), job.index(next_step))
            block = job.split("      - name: " + name + "\n", 1)[1].split("\n      - ", 1)[0]
            script = textwrap.dedent(block.split("        run: |\n", 1)[1])
            for observed, exit_code, accepted in (
                (REVISION, "0", True),
                ("f" * 40, "0", False),
                (REVISION, "17", False),
            ):
                with self.subTest(job=name, observed=observed, git_exit=exit_code):
                    result = subprocess.run(
                        ["/bin/bash", "-c", script],
                        env={
                            **self.env,
                            "PATH": str(binary) + os.pathsep + os.defpath,
                            "GITHUB_SHA": REVISION,
                            "OBSERVED_REVISION": observed,
                            "GIT_EXIT": exit_code,
                        },
                        capture_output=True,
                        text=True,
                        check=False,
                        timeout=30,
                    )
                    self.assertEqual(result.returncode == 0, accepted, result.stderr)

    def test_actual_runtime_paths_are_audited_before_any_model_execution(self):
        name = "Audit both actual installed runtime inventories"
        # The two jobs have separate write permissions but use one runtime record contract.
        trusted = (ROOT / ".github/workflows/publish-hf.yml").read_text(encoding="utf-8")
        trusted = trusted.split("\n  hosted-graph:\n", 1)[1]
        step = trusted.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]
        self.assertEqual(self.step(name), step)
        audit = self.python_script(name)
        ast.parse(audit)
        helper = ".github/actions/publisher-runtime-sbom/inventory.py"
        self.assertIn(helper, self.step("Retain exact source and locked model identity"))
        self.assertIn(f'runpy.run_path("{helper}")', audit)
        self.assertIn('for name in ("encoder", "projection"):', audit)
        self.assertIn('inventory["write_graph_runtime"](name, Path.cwd(), dict(os.environ))', audit)
        self.assertIn('sys.executable, "-m", "pip_audit", "--strict"', audit)
        self.assertIn('command.extend(["--path", path])', audit)
        self.assertIn("subprocess.run(command, check=True, timeout=300)", audit)
        for role in ("encoder", "projection"):
            block = self.step(f"Enforce the installed {role} runtime vulnerability policy")
            self.assertIn("mode: enforce", block)
            self.assertIn("severity-cutoff: critical", block)
            self.assertIn("sbom: ${{ steps." + role + "-inventory.outputs.sbom }}", block)
            inventory = self.step(f"Catalogue the actual installed {role} runtime")
            self.assertIn(
                "uses: edithatogo/rare-venomics/.github/actions/publisher-runtime-sbom@"
                "c4a65ab4656eeb75447c7c5f701826a5b9410e79",
                inventory,
            )
            self.assertIn(f"runtime-profile: {role}", inventory)
            self.assertIn("source-revision: ${{ github.sha }}", inventory)
            self.assertLess(
                self.job.index(f"Catalogue the actual installed {role} runtime"),
                self.job.index(f"Enforce the installed {role} runtime vulnerability policy"),
            )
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
            "missing",
            "changed-source",
            "snapshot",
            "quality",
            "nonfinite",
            "shape",
            "oversize",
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

    def test_relevance_is_offline_bound_and_does_not_promote_a_default(self):
        block = self.step("Evaluate the frozen public catalogue questions offline")
        self.assertIn("HF_HUB_OFFLINE: '1'", block)
        self.assertIn("TRANSFORMERS_OFFLINE: '1'", block)
        self.assertIn('"$GRAPH_WORK/model-runtime/bin/python" "$check" encode', block)
        self.assertIn('python "$check" score', block)
        path = self.evidence / "catalogue-relevance.json"
        self.write_fixture_receipts()
        path.write_bytes(path.read_bytes() + b" ")
        result, receipt = self.finalize()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(receipt["status"], "incomplete")
        (self.evidence / "qualification.json").unlink()
        for change in (
            lambda r: r.update(snapshot_id="c" * 64),
            lambda r: r.update(source_revision="d" * 40),
            lambda r: r.update(publication=True),
            lambda r: r.update(clinical_admission=True),
            lambda r: r.update(default_changed=True),
            lambda r: r.update(hybrid_clears_prespecified_margin=0),
            lambda r: r["rankings"]["q01"]["dense"].update(ids=["x", "x"]),
            lambda r: r["rankings"]["q02"]["lexical"].update(ids=[" "]),
            lambda r: r["rankings"]["q03"]["hybrid"].update(seconds=True),
            lambda r: r["rankings"]["q04"]["dense"].update(seconds=-1),
            lambda r: r["rankings"]["q05"]["lexical"].update(seconds=float("inf")),
            lambda r: r["confirmation"]["rankings"]["c01"]["conjunction"].update(citations={}),
            lambda r: r["rankings"].pop("q07"),
            lambda r: r["rankings"]["q08"].clear(),
            lambda r: r["rankings"]["q08"]["dense"].clear(),
            lambda r: r["summary"]["holdout"]["dense"].update(no_answer_queries=3),
            lambda r: r.update(rankings=list(r["rankings"])),
            lambda r: r["summary"]["holdout"].pop("hybrid"),
            lambda r: r.update(scope="replaced"),
            lambda r: r.update(cases_sha256="1" * 64),
            lambda r: r.pop("confirmation"),
            lambda r: r["confirmation"].update(meets_criteria=1),
            lambda r: r["confirmation"].update(cases_sha256=r["cases_sha256"]),
            lambda r: r["confirmation"]["rankings"].pop("c01"),
            lambda r: r["confirmation"]["rankings"]["c03"].pop("conjunction"),
            lambda r: r["confirmation"]["summary"]["holdout"]["hybrid"].update(no_answer_queries=4),
        ):
            self.write_fixture_receipts()
            report = json.loads(path.read_bytes())
            change(report)
            path.write_text(json.dumps(report))
            result, receipt = self.finalize(
                RELEVANCE_SHA256=hashlib.sha256(path.read_bytes()).hexdigest()
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(receipt["status"], "incomplete")
            (self.evidence / "qualification.json").unlink()

    def test_matching_digest_cannot_justify_duplicate_receipt_keys(self):
        self.write_fixture_receipts()
        path = self.evidence / "catalogue-relevance.json"
        key = b'"meets_criteria": '
        raw = path.read_bytes()
        self.assertEqual(raw.count(key), 1)
        altered = raw.replace(key, key + b"true, " + key)
        path.write_bytes(altered)
        result, receipt = self.finalize(RELEVANCE_SHA256=hashlib.sha256(altered).hexdigest())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(receipt["status"], "incomplete")
        self.assertEqual(receipt["dry_run_failure_type"], "ValueError")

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
