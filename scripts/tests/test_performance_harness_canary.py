"""Consumer pin, inherited-code import and native-oracle boundary falsifiers.

These tests use invented receipts to test rejection mechanics only. Actual
MethylAid numerical/flag qualification and the unprofiled collector run remain
separate hosted workflow steps.
"""

import copy
import hashlib
import io
import os
import runpy
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import performance_harness_canary as canary
import performance_update as upgrade


def blob(raw):
    return hashlib.sha1(
        f"blob {len(raw)}\0".encode("ascii") + raw, usedforsecurity=False
    ).hexdigest()


def make_pin(payloads=None):
    payloads = payloads or [b"VALUE = 1\n"] * 3
    return {
        "schema_version": 1,
        "repository": "edithatogo/repository-standards",
        "revision": "a" * 40,
        "admission": "received",
        "receiving_run_url": ("https://github.com/edithatogo/repository-standards/actions/runs/1"),
        "files": [
            {
                "path": f"scripts/{name}.py",
                "sha256": canary.digest(raw),
                "size_bytes": len(raw),
                "git_blob": blob(raw),
            }
            for name, raw in zip(canary.MODULES, payloads, strict=True)
        ]
        + [
            {
                "path": path,
                "sha256": canary.digest(b"verified fixture\n"),
                "size_bytes": len(b"verified fixture\n"),
                "git_blob": blob(b"verified fixture\n"),
            }
            for path in sorted(canary.VERIFIER_PATHS)
        ],
        "protocol": copy.deepcopy(canary.PROTOCOL),
    }


class PerformanceCanaryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.oracle = self.root / "oracle" / "rust-summary.tsv"
        self.oracle.parent.mkdir()

    def write(self, path, raw):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return target

    def native_bundle(self):
        fixture = b"assay_id\tinput\ninvented\t1\n"
        self.write(canary.FIXTURE, fixture)
        consumer = b"# invented source boundary\n"
        driver = b"# invented native oracle\n"
        self.write(canary.NATIVE_CONSUMER, consumer)
        self.write(canary.NATIVE_DRIVER, driver)
        contract = {
            "contract_id": "meth-qc-summary-v1",
            "export": {
                "fixture": canary.FIXTURE,
                "fixture_cases": 1,
                "fixture_git_blob": blob(fixture),
            },
            "metrics": {"order": list(canary.METRICS)},
            "source_baseline": {
                "consumer": canary.NATIVE_CONSUMER,
                "consumer_git_blob": blob(consumer),
            },
            "qualification": {
                "native_driver": canary.NATIVE_DRIVER,
                "native_driver_git_blob": blob(driver),
            },
        }
        self.write(canary.CONTRACT, canary.canonical(contract))
        summary = "\t".join(canary.SUMMARY_FIELDS) + "\n"
        summary += "".join(
            f"invented\t{metric}\t0\t1\tTRUE\t1\t0\t0\n" for metric in canary.METRICS
        )
        self.oracle.write_text(summary, encoding="utf-8")
        self.write("oracle/native-summary.tsv", summary.encode())
        comparison = "\t".join(canary.COMPARISON_FIELDS) + "\n"
        comparison += "".join(
            f"invented\t{metric}\t0\tTRUE\tTRUE\tTRUE\tTRUE\n" for metric in canary.METRICS
        )
        self.write("oracle/summary-comparison.tsv", comparison.encode())
        self.write("oracle/session-info.txt", b"Invented test receipt; no R execution\n")
        self.write(
            "oracle/summary-receipt.tsv",
            b"key\tvalue\nscope\tinvented_HM450_native_intermediate_summary_only\n"
            b"status\tpassed\nnative_detection_estimator_port\tfalse\n"
            b"idat_adapter_qualified\tfalse\nscientific_admission\tfalse\n"
            b"sample_admission\tfalse\n",
        )
        self.regenerate_input_hashes()

    def regenerate_input_hashes(self):
        inputs = "file\tsha256\n"
        for path in (
            self.root / canary.FIXTURE,
            self.oracle,
            self.root / canary.NATIVE_CONSUMER,
        ):
            name = path.relative_to(self.root).as_posix()
            inputs += f"{name}\t{canary.digest(path.read_bytes())}\n"
        self.write("oracle/input-hashes.tsv", inputs.encode())

    def research_bundle(self, name="research", attempt_id="github-10-1"):
        output = self.root / name
        output.mkdir()
        self.write(canary.WORKFLOW, b"name: invented canary workflow\n")
        for name, value in (
            ("protocol.json", canary.PROTOCOL),
            ("parameters.json", {"workload_sha256": "b" * 64}),
            ("environment.json", {"system": "invented", "compiler": "observed_only"}),
            ("source-closure.json", {"source_revision": "a" * 40}),
            ("oracle-binding.json", {"native_comparison_status": "invented_test_only"}),
            ("producer-pin.json", make_pin()),
            (
                "attempt.json",
                {
                    "id": attempt_id,
                    "observed_at": "2026-12-19T00:00:00+00:00",
                    "hosted": {"GITHUB_RUN_ID": "10", "GITHUB_RUN_ATTEMPT": attempt_id},
                    "artifact_retention": {
                        "kind": "ephemeral_GitHub_Actions_artifact",
                        "retention_days": 14,
                        "durable_preservation": "held",
                        "expiry_observed": False,
                    },
                },
            ),
        ):
            canary.write_json(output / name, value)
        run_id = canary.freeze_research_definition(self.root, output, "a" * 40)
        return output, run_id

    def test_rejects_unreceived_malformed_and_changed_protocol_pins(self):
        good = make_pin()
        self.assertEqual(canary.validate_pin(good), good)
        bad_values = (
            ("revision", "main"),
            ("revision", "0" * 40),
            ("admission", "pending_receiving"),
            ("receiving_run_url", None),
            ("repository", "other/project"),
            ("schema_version", True),
        )
        for field, value in bad_values:
            changed = copy.deepcopy(good)
            changed[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                canary.validate_pin(changed)
        changed = copy.deepcopy(good)
        changed["protocol"]["expected_pairs"] = 6
        with self.assertRaisesRegex(ValueError, "invalid_performance_pin"):
            canary.validate_pin(changed)
        for update in (
            {"sha256": "0" * 64},
            {"size_bytes": True},
            {"path": "../unexpected.py"},
        ):
            changed = copy.deepcopy(good)
            changed["files"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                canary.validate_pin(changed)
        changed = copy.deepcopy(good)
        changed["files"][1] = copy.deepcopy(changed["files"][0])
        with self.assertRaises(ValueError):
            canary.validate_pin(changed)

    def test_source_size_sha256_and_git_blob_must_all_match(self):
        raw = b"VALUE = 1\n"
        item = make_pin()["files"][0]
        self.assertEqual(canary.verified_bytes(raw, item), raw)
        for altered in (raw + b"\n", b"VALUE = 2\n"):
            with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
                canary.verified_bytes(altered, item)
        item["git_blob"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
            canary.verified_bytes(raw, item)

    def test_all_three_files_verified_before_first_import(self):
        payloads = [b"raise AssertionError('must not execute')\n", b"VALUE = 1\n", b"VALUE = 1\n"]
        pin = make_pin(payloads)
        responses = [io.BytesIO(raw) for raw in (*payloads[:2], b"VALUE = 2\n")]
        with patch.object(canary, "urlopen", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
                with canary.inherited_engine(pin, self.root):
                    self.fail("mismatched producer bytes entered collector")
        self.assertTrue(all(name not in sys.modules for name in canary.MODULES))
        self.assertEqual(list(self.root.iterdir()), [self.oracle.parent])

    def test_schema_bytes_are_verified_before_any_collector_import(self):
        payloads = [b"raise AssertionError('must not execute')\n"] * 3
        pin = make_pin(payloads)
        responses = [io.BytesIO(raw) for raw in payloads]
        responses.append(io.BytesIO(b"wrong schema\n"))
        with patch.object(canary, "urlopen", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
                with canary.inherited_engine(pin, self.root):
                    self.fail("altered schema entered collector")
        old_pin = copy.deepcopy(pin)
        old_pin["files"] = old_pin["files"][:3]
        with self.assertRaises(ValueError):
            canary.validate_pin(old_pin)

    def test_verified_engine_is_ephemeral_and_rejects_ambient_modules(self):
        pin = make_pin()
        responses = [io.BytesIO(b"VALUE = 1\n") for _ in canary.MODULES]
        responses += [io.BytesIO(b"verified fixture\n") for _ in canary.VERIFIER_PATHS]
        with patch.object(canary, "urlopen", side_effect=responses):
            with canary.inherited_engine(pin, self.root) as engine:
                self.assertEqual(engine.VALUE, 1)
                self.assertTrue(all(name in sys.modules for name in canary.MODULES))
        self.assertTrue(all(name not in sys.modules for name in canary.MODULES))
        with patch.dict(sys.modules, {"bounded_process": object()}):
            with self.assertRaisesRegex(ValueError, "ambient_performance_module_collision"):
                with canary.inherited_engine(pin, self.root):
                    self.fail("ambient module used")

    def test_complete_family_is_required_and_r_byte_identity_is_not_claimed(self):
        self.native_bundle()
        binding = canary.qualified_oracle(self.root, self.oracle)
        self.assertEqual(binding["assays"], 1)
        self.assertEqual(binding["metric_rows"], 5)
        self.assertFalse(binding["native_R_byte_identity_asserted"])
        path = self.oracle.parent / "summary-comparison.tsv"
        path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
        with self.assertRaisesRegex(ValueError, "incomplete_or_reordered"):
            canary.qualified_oracle(self.root, self.oracle)

    def test_passed_summary_cannot_override_any_failed_local_comparison(self):
        self.native_bundle()
        self.assertEqual(canary.qualified_oracle(self.root, self.oracle)["metric_rows"], 5)
        comparison = self.oracle.parent / "summary-comparison.tsv"
        header, *rows = comparison.read_text().splitlines()
        for index, row in enumerate(rows):
            for gate in ("numeric_pass", "flag_pass", "threshold_pass", "count_pass"):
                fields = row.split("\t")
                fields[header.split("\t").index(gate)] = "FALSE"
                changed = rows.copy()
                changed[index] = "\t".join(fields)
                comparison.write_text("\n".join([header, *changed]) + "\n")
                with (
                    self.subTest(metric=fields[1], gate=gate),
                    self.assertRaisesRegex(ValueError, "native_comparison_failed"),
                ):
                    canary.qualified_oracle(self.root, self.oracle)

    def test_changed_oracle_source_and_fixture_fail_closed(self):
        for changed in ("oracle", "source", "fixture", "receipt", "comparison"):
            with self.subTest(changed=changed):
                self.native_bundle()
                if changed == "oracle":
                    self.oracle.write_text(self.oracle.read_text().replace("\t0\t1\t", "\t2\t1\t"))
                elif changed == "source":
                    self.write("scripts/native_cohort_qc.R", b"# changed\n")
                elif changed == "fixture":
                    self.write(canary.FIXTURE, b"assay_id\tinput\ninvented\t2\n")
                elif changed == "receipt":
                    path = self.oracle.parent / "summary-receipt.tsv"
                    path.write_text(path.read_text().replace("status\tpassed", "status\theld"))
                else:
                    path = self.oracle.parent / "summary-comparison.tsv"
                    path.write_text(path.read_text().replace("\tTRUE", "\tFALSE", 1))
                with self.assertRaises(ValueError):
                    canary.qualified_oracle(self.root, self.oracle)

    def test_regenerated_hashes_do_not_authorize_changed_native_sources(self):
        for path in (canary.NATIVE_DRIVER, canary.NATIVE_CONSUMER):
            with self.subTest(path=path):
                self.native_bundle()
                self.write(path, b"# changed native implementation\n")
                self.regenerate_input_hashes()
                # The current helper and oracle hashes agree. The immutable
                # contract must still reject either changed native source.
                with self.assertRaisesRegex(
                    ValueError, "native_source_differs_from_frozen_contract"
                ):
                    canary.qualified_oracle(self.root, self.oracle)

    def test_frozen_native_bindings_require_the_declared_source_paths(self):
        self.native_bundle()
        contract, _ = canary.research.load(self.root / canary.CONTRACT)
        self.assertEqual(
            canary.native_source_bindings(self.root, contract),
            {
                canary.NATIVE_DRIVER: contract["qualification"]["native_driver_git_blob"],
                canary.NATIVE_CONSUMER: contract["source_baseline"]["consumer_git_blob"],
            },
        )
        for section, field in (
            ("qualification", "native_driver"),
            ("source_baseline", "consumer"),
        ):
            changed = copy.deepcopy(contract)
            changed[section][field] = "different/source.R"
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "native_source_differs_from_frozen_contract"),
            ):
                canary.native_source_bindings(self.root, changed)

    def test_dot_directory_workflow_is_external_without_relaxing_artifact_paths(self):
        self.assertEqual(canary.WORKFLOW, ".github/workflows/native-methylaid-qc.yml")
        self.write(canary.WORKFLOW, b"name: invented canary workflow\n")
        with self.assertRaisesRegex(ValueError, "invalid relative path"):
            canary.research.reference(self.root, canary.WORKFLOW, "workflow-pipeline")

        output, run_id = self.research_bundle()
        definition, _ = canary.research.load(output / "research-definition.json")
        pipeline = definition["pipeline"]
        self.assertEqual(pipeline["retention"], "external")
        self.assertEqual(pipeline["revision"], "a" * 40)
        self.assertEqual(
            pipeline["locator"],
            "https://github.com/edithatogo/rare-venomics/blob/"
            + "a" * 40
            + "/.github/workflows/native-methylaid-qc.yml",
        )
        self.assertEqual(
            pipeline["sha256"], canary.digest((self.root / canary.WORKFLOW).read_bytes())
        )
        self.assertEqual(run_id, "sha256:" + canary.digest(canary.canonical(definition)))

    def test_external_workflow_reference_rejects_linked_source(self):
        target = self.write("workflow-source.yml", b"name: invented canary workflow\n")
        workflow = self.root / canary.WORKFLOW
        workflow.parent.mkdir(parents=True)
        workflow.symlink_to(target)
        output = self.root / "linked-source-research"
        output.mkdir()
        with self.assertRaisesRegex(ValueError, "linked_workflow_source"):
            canary.freeze_research_definition(self.root, output, "a" * 40)
        self.assertFalse((output / "research-definition.json").exists())

    def test_research_identity_uses_the_existing_local_api_and_closed_definition(self):
        self.assertIs(canary.canonical, canary.research.canonical)
        self.assertIs(canary.digest, canary.research.digest)
        self.assertIs(canary.write_json, canary.research.write_json)
        self.assertTrue(
            {
                "scripts/experiment_pipeline.py",
                "scripts/model_eval.py",
                "scripts/named_artifact_receiving.py",
                "rust-toolchain.toml",
                canary.WORKFLOW,
            }.issubset(canary.SOURCE_PATHS)
        )
        output, run_id = self.research_bundle()
        definition, _ = canary.research.load(output / "research-definition.json")
        self.assertEqual(
            set(definition),
            {
                "repository",
                "source_revision",
                "protocol",
                "inputs",
                "pipeline",
                "environment",
                "parameters",
            },
        )
        self.assertEqual(
            run_id, "sha256:" + canary.research.digest(canary.research.canonical(definition))
        )
        for key, name, role in (
            ("protocol", "protocol.json", "measurement-protocol"),
            ("environment", "environment.json", "runner-environment"),
            ("parameters", "parameters.json", "paired-parameters"),
        ):
            expected = canary.research.reference(output, name, role)
            expected["retention"] = "ephemeral"
            self.assertEqual(definition[key], expected)
        self.assertEqual(
            definition["pipeline"],
            {
                "role": "workflow-pipeline",
                "locator": (
                    "https://github.com/edithatogo/rare-venomics/blob/"
                    + "a" * 40
                    + "/"
                    + canary.WORKFLOW
                ),
                "revision": "a" * 40,
                "sha256": canary.research.digest((self.root / canary.WORKFLOW).read_bytes()),
                "retention": "external",
            },
        )
        for reference in definition["inputs"]:
            expected = canary.research.reference(output, reference["locator"], reference["role"])
            expected["retention"] = "ephemeral"
            self.assertEqual(reference, expected)

    def test_research_definition_is_shared_across_attempts_without_a_hash_cycle(self):
        envelopes = []
        for index in (1, 2):
            attempt_id = f"github-10-{index}"
            output, run_id = self.research_bundle(f"research-{index}", attempt_id)
            canary.write_json(
                output / "plan.json",
                {
                    "run_id": run_id,
                    "attempt_id": attempt_id,
                    "block_id": str(index),
                },
            )
            canary.write_json(output / "raw-receipt.json", {"observations": []})
            canary.write_json(output / "evaluation.json", {"classification": "inconclusive"})
            canary.retain_research_run(
                output,
                {
                    "status": "completed_inconclusive",
                    "run_id": run_id,
                    "attempt_id": attempt_id,
                },
            )
            record, _ = canary.research.load(output / "research-run.json")
            envelopes.append(record)
            self.assertEqual(
                set(record),
                {
                    "schema_version",
                    "experiment_id",
                    "record_mode",
                    "definition",
                    "run_id",
                    "attempt",
                    "diagrams",
                },
            )
            attempt = record["attempt"]
            self.assertEqual(
                set(attempt),
                {
                    "id",
                    "observed_at",
                    "execution_status",
                    "scientific_status",
                    "publication_status",
                    "evidence",
                    "outputs",
                    "limitations",
                },
            )
            self.assertEqual(canary.research.identifier(attempt["id"]), attempt_id)
            self.assertEqual(attempt["execution_status"], "passed")
            self.assertEqual(attempt["scientific_status"], "not_assessed")
            self.assertEqual(attempt["publication_status"], "not_published")
            self.assertEqual(set(record["diagrams"]), {"bpmn", "mermaid", "erd"})
            self.assertTrue(
                all(
                    ref["retention"] == "held" and ref["reason"]
                    for ref in record["diagrams"].values()
                )
            )
            for reference in attempt["evidence"] + attempt["outputs"]:
                expected = canary.research.reference(
                    output, reference["locator"], reference["role"]
                )
                expected["retention"] = "ephemeral"
                self.assertEqual(reference, expected)
            self.assertTrue(any("14-day retention" in item for item in attempt["limitations"]))
        self.assertEqual(envelopes[0]["definition"], envelopes[1]["definition"])
        self.assertEqual(envelopes[0]["run_id"], envelopes[1]["run_id"])
        self.assertNotEqual(envelopes[0]["attempt"]["id"], envelopes[1]["attempt"]["id"])

    def test_research_run_rejects_changed_collector_identity(self):
        output, run_id = self.research_bundle()
        for changed in (
            {"run_id": "sha256:" + "f" * 64},
            {"attempt_id": "github-10-2"},
        ):
            receipt = {
                "status": "completed_inconclusive",
                "run_id": run_id,
                "attempt_id": "github-10-1",
            }
            receipt.update(changed)
            with (
                self.subTest(changed=changed),
                self.assertRaisesRegex(ValueError, "collector_research_identity_mismatch"),
            ):
                canary.retain_research_run(output, receipt)
            self.assertFalse((output / "research-run.json").exists())

    def test_failed_collection_retains_an_explicit_held_output(self):
        output, _ = self.research_bundle()
        canary.retain_research_run(
            output,
            {
                "status": "held_or_failed",
                "reason": "invented bounded failure",
            },
        )
        record, _ = canary.research.load(output / "research-run.json")
        self.assertEqual(record["attempt"]["execution_status"], "failed")
        self.assertEqual(record["attempt"]["scientific_status"], "not_assessed")
        self.assertEqual(
            record["attempt"]["outputs"],
            [
                {
                    "role": "measurement-output",
                    "retention": "held",
                    "reason": "Collection failed before a measurement artifact was retained.",
                }
            ],
        )
        self.assertTrue(
            any("invented bounded failure" in item for item in record["attempt"]["limitations"])
        )


class UpdateTests(unittest.TestCase):
    """Invented measurements only. No command from a plan may run during a replay."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.bundle = self.root / "artifacts/performance-canary"
        self.bundle.mkdir(parents=True)
        (self.root / "artifacts/meth-qc").mkdir()
        (self.root / "conductor").mkdir()
        self.active = make_pin()
        self.trial = make_pin([b"VALUE = 1\n"] * 2 + [b"VALUE = 2\n"])
        self.trial.update(
            revision="b" * 40, receiving_run_url=self.active["receiving_run_url"] + "2"
        )
        canary.write_json(self.root / canary.PIN_PATH, self.active)
        canary.write_json(self.root / upgrade.TRIAL, self.trial)
        self.env = {
            "RUNNER_TEMP": str(self.root),
            "RUNNER_ENVIRONMENT": "github-hosted",
            "GITHUB_ACTIONS": "true",
            "GITHUB_JOB": "native-methylaid-qc",
            "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
            "GITHUB_RUN_ID": "23",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": "c" * 40,
        }
        self.attempt = "github-23-1"
        self.revision = self.env["GITHUB_SHA"]
        self.verified = {
            "envelope_valid": True,
            "definition_identity_verified": True,
            "attempt_id": self.attempt,
            "run_id": "synthetic",
            "local_artifacts": [],
        }
        self.record = {
            "definition": {
                "repository": self.env["GITHUB_REPOSITORY"],
                "source_revision": self.revision,
            },
            "attempt": {
                "id": self.attempt,
                "execution_status": "passed",
                "scientific_status": "not_assessed",
                "publication_status": "not_published",
            },
            "run_id": "synthetic",
        }
        self.verified["envelope_sha256"] = canary.digest(canary.canonical(self.record))
        arm = {"source_revision": self.revision, "env": copy.deepcopy(canary.PROTOCOL["env"])}
        self.record["attempt"].update(evidence=[], outputs=[])
        self.plan = {
            "run_id": "synthetic",
            "attempt_id": self.attempt,
            "context_sha256": "d" * 64,
            "protocol_sha256": canary.digest(canary.canonical(canary.PROTOCOL)),
            "arms": {"baseline": arm, "candidate": copy.deepcopy(arm)},
            "timeout_seconds": 2,
            "repetitions": 3,
            "warmups": 1,
            "first_arm": "baseline",
            "max_spread_basis_points": 2000,
            "output_limit_bytes": 65536,
        }
        self.receipt = {
            "collector_instrumentation_detected": False,
            "observations": [
                dict(
                    arm=arm, iteration=iteration, wall_ns=i + 1, status="completed", stdout_bytes=1
                )
                for i, (arm, iteration) in enumerate(
                    (arm, iteration)
                    for arm in ("baseline", "candidate")
                    for iteration in range(-1, 3)
                )
            ],
        }
        self.expected = dict(classification="inconclusive", acceptance_authorized=False)
        for name, doc in (
            ("plan.json", self.plan),
            ("producer-pin.json", self.active),
            ("raw-receipt.json", self.receipt),
            ("evaluation.json", self.expected),
        ):
            self.attach(name, doc)
        self.persist()
        root_patch = patch.object(canary, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)

    def persist(self):
        (self.bundle / "research-verification.json").write_bytes(canary.canonical(self.verified))

    def attach(self, name, doc):
        content = canary.canonical(doc)
        (self.bundle / name).write_bytes(content)
        index = self.verified["local_artifacts"]
        index[:] = [r for r in index if r["locator"] != name]
        index.append(dict(locator=name, sha256=canary.digest(content), size_bytes=len(content)))
        refs = self.record["attempt"][
            "outputs" if name in ("raw-receipt.json", "evaluation.json") else "evidence"
        ]
        refs[:] = [r for r in refs if r["locator"] != name]
        refs.append(dict(locator=name, sha256=canary.digest(content)))
        envelope = canary.canonical(self.record)
        self.verified["envelope_sha256"] = canary.digest(envelope)
        (self.bundle / "research-run.json").write_bytes(envelope)

    def test_trial_requires_a_real_receive_and_only_one_permitted_change(self):
        upgrade.verify_update(self.active, self.trial)
        for key in ("revision", "receiving_run_url", "files"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                upgrade.verify_update(self.active, {**self.trial, key: self.active[key]})
        for name in ("scripts/bounded_process.py", "scripts/research_evidence.py"):
            changed = copy.deepcopy(self.trial)
            next(f for f in changed["files"] if f["path"] == name)["sha256"] = "3" * 64
            with self.assertRaises(ValueError):
                upgrade.verify_update(self.active, changed)

    def test_changed_verified_input_or_workflow_context_is_rejected(self):
        def read(source=self.revision, attempt=self.attempt):
            return upgrade.read_observation(self.bundle, self.active, source, attempt)

        self.assertEqual(read()[0], self.plan)
        for argument in ({"source": "d" * 40}, {"attempt": "github-23-2"}):
            with self.assertRaises(ValueError):
                read(**argument)
        for key in ("envelope_valid", "definition_identity_verified", "envelope_sha256"):
            old = self.verified[key]
            self.verified[key] = False
            self.persist()
            with self.assertRaises(ValueError):
                read()
            self.verified[key] = old
        self.verified["local_artifacts"].append(self.verified["local_artifacts"][0])
        self.persist()
        with self.assertRaises(ValueError):
            read()
        self.verified["local_artifacts"].pop()
        self.persist()
        (self.bundle / "plan.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "changed_canary_file"):
            read()
        self.plan["arms"]["candidate"]["source_revision"] = "f" * 40
        self.attach("plan.json", self.plan)
        self.persist()
        with self.assertRaisesRegex(ValueError, "different_source"):
            read()

    @staticmethod
    def validate(stages, observed):
        if sorted(stages) != sorted(observed):
            raise ValueError("missing_required_stages")
        if any(not o["bytes_processed"] for o in observed.values()):
            raise ValueError("zero_work_stage")
        return dict(
            valid=True,
            observed_stages=list(stages),
            total_duration_ns=sum(o["duration_ns"] for o in observed.values()),
            acceptance_authorized=False,
        )

    def test_effective_limits_must_match_even_after_self_consistent_rehash(self):
        for field, wrong in (
            ("timeout_seconds", 60),
            ("max_spread_basis_points", 1000),
            ("repetitions", 4),
            ("warmups", True),
            ("output_limit_bytes", 65537),
            ("first_arm", "candidate"),
            ("env", {}),
        ):
            candidate = copy.deepcopy(self.plan)
            if field == "env":
                for arm in candidate["arms"].values():
                    arm[field] = wrong
            else:
                candidate[field] = wrong
            self.attach("plan.json", candidate)
            self.persist()
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "canary_budget_changed"),
            ):
                upgrade.read_observation(self.bundle, self.active, self.revision, self.attempt)

    def test_rehashed_receipts_cannot_change_producer_or_grant_acceptance(self):
        for filename, wrong, original in (
            ("producer-pin.json", self.trial, self.active),
            ("evaluation.json", {**self.expected, "acceptance_authorized": True}, self.expected),
            ("evaluation.json", {**self.expected, "classification": "accepted"}, self.expected),
        ):
            self.attach(filename, wrong)
            self.persist()
            with (
                self.subTest(file=filename, contents=wrong),
                self.assertRaisesRegex(ValueError, "different_source_or_canary"),
            ):
                upgrade.read_observation(self.bundle, self.active, self.revision, self.attempt)
            self.attach(filename, original)
            self.persist()
            _, _, restored = upgrade.read_observation(
                self.bundle, self.active, self.revision, self.attempt
            )
            self.assertEqual(restored, self.expected)

    def test_fresh_verification_table_does_not_replace_envelope_reference(self):
        envelope = (self.bundle / "research-run.json").read_bytes()
        self.attach("raw-receipt.json", {**self.receipt, "different": True})
        (self.bundle / "research-run.json").write_bytes(envelope)
        self.verified["envelope_sha256"] = canary.digest(envelope)
        self.persist()
        with self.assertRaisesRegex(ValueError, "changed_canary_file"):
            upgrade.read_observation(self.bundle, self.active, self.revision, self.attempt)

    def test_missing_zero_or_ambiguous_observations_never_qualify(self):
        engine = Mock(validate_stage_coverage=self.validate)
        self.assertEqual(upgrade.check_work(engine, self.receipt)["total_duration_ns"], 36)
        for mutate in (
            lambda rows: rows.pop(),
            lambda rows: rows[0].update(arm="bad"),
            lambda rows: rows[1].update(iteration=-1),
            lambda rows: rows[0].update(wall_ns=True),
            lambda rows: rows[0].update(wall_ns=0),
            lambda rows: rows[0].update(stdout_bytes=0),
        ):
            original = copy.deepcopy(self.receipt)
            mutate(original["observations"])
            with self.subTest(control=mutate), self.assertRaises(ValueError):
                upgrade.check_work(engine, original)
        good = self.validate
        for mode in ("wrong-rejection", "accepted", "wrong-sum"):

            def validator(names, records, variant=mode):
                try:
                    result = good(names, records)
                except ValueError:
                    if variant == "accepted":
                        return {}
                    raise ValueError("other") from None
                if variant == "wrong-sum":
                    result["total_duration_ns"] += 1
                return result

            with self.subTest(mode=mode), self.assertRaises(ValueError):
                upgrade.check_work(Mock(validate_stage_coverage=validator), self.receipt)

    def test_failure_always_returns_to_verified_old_code(self):
        for mode in ("changed", "mutated", "mutated_then_raised", "trial_failed", "success"):
            calls = []

            @contextmanager
            def loader(pin, directory, outcome=mode, log=calls):
                log.append(pin["revision"])
                engine = Mock(validate_stage_coverage=self.validate)
                engine.evaluate_blocks.return_value = self.expected
                if pin == self.trial:
                    if outcome == "changed":
                        engine.evaluate_blocks.return_value = {"acceptance_authorized": True}
                    elif outcome == "trial_failed":
                        raise ValueError("failed_to_load")
                    elif outcome in ("mutated", "mutated_then_raised"):

                        def modify(blocks, **kwargs):
                            blocks[0][0]["unexpected"] = True
                            blocks[0][1]["observations"][0]["wall_ns"] += 100
                            if outcome == "mutated_then_raised":
                                raise ValueError("candidate_failed_after_mutation")
                            return self.expected

                        engine.evaluate_blocks.side_effect = modify
                else:

                    def check_original(blocks, **kwargs):
                        self.assertEqual(
                            canary.canonical(blocks), canary.canonical([(self.plan, self.receipt)])
                        )
                        return self.expected

                    engine.evaluate_blocks.side_effect = check_original
                yield engine
                engine.measure_block.assert_not_called()

            with (
                self.subTest(mode=mode),
                patch.object(canary, "verified_engine", loader),
                patch.object(canary, "receive_runtime"),
                patch.dict(os.environ, self.env, clear=True),
            ):
                if mode == "success":
                    upgrade.main()
                    report = upgrade.load(self.root / "artifacts/meth-qc/performance-update.json")
                    self.assertEqual(
                        [o["step"] for o in report["checks"]], ["original", "trial", "restored"]
                    )
                    self.assertFalse(report["default_changed"] or report["scientific_admission"])
                    self.assertEqual(report["additional_blocks"], 0)
                else:
                    with self.assertRaises(ValueError):
                        upgrade.main()
                    self.assertFalse(
                        (self.root / "artifacts/meth-qc/performance-update.json").exists()
                    )
                    failed = self.root / "artifacts/meth-qc/performance-update-failure.json"
                    checks = upgrade.load(failed)["checks"]
                    self.assertEqual(
                        [item["status"] for item in checks], ["passed", "failed", "passed"]
                    )
                    self.assertEqual(checks[0]["evaluation_sha256"], checks[2]["evaluation_sha256"])
                    self.assertEqual(len({c["observation_sha256"] for c in checks}), 1)
                    failed.unlink()
                self.assertEqual(calls, ["a" * 40, "b" * 40, "a" * 40])
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaisesRegex(ValueError, "unexpected_workflow_context"),
        ):
            upgrade.main()

    def test_command_rejects_non_hosted_run_before_fetch(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(canary, "receive_runtime") as receive,
        ):
            with self.assertRaisesRegex(ValueError, "unexpected_workflow_context"):
                runpy.run_path(upgrade.__file__, run_name="__main__")
            receive.assert_not_called()

    def test_prepared_runtime_reverified_on_restoration(self):
        root = self.root / "prepared"
        for row in self.active["files"]:
            path = root / row["path"]
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(
                b"VALUE = 1\n" if row["path"] in canary.MODULE_PATHS else b"verified fixture\n"
            )
        with canary.verified_engine(self.active, root) as engine:
            self.assertEqual(engine.VALUE, 1)
            with self.assertRaisesRegex(ValueError, "ambient_performance_module_collision"):
                with canary.verified_engine(self.active, root):
                    self.fail("nested engine")
        with patch.object(canary.importlib.util, "spec_from_file_location", return_value=None):
            with self.assertRaisesRegex(ValueError, "cannot_load_verified_engine"):
                with canary.verified_engine(self.active, root):
                    self.fail("loader unavailable")
        self.assertTrue(all(name not in sys.modules for name in canary.MODULES))
        (root / "scripts/research_evidence.py").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
            with canary.verified_engine(self.active, root):
                self.fail("invalid fallback")


if __name__ == "__main__":
    unittest.main()
