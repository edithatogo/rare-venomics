"""Consumer pin, inherited-code import and native-oracle boundary falsifiers.

These tests use invented receipts to test rejection mechanics only. Actual
MethylAid numerical/flag qualification and the unprofiled collector run remain
separate hosted workflow steps.
"""

import copy
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import performance_harness_canary as canary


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


if __name__ == "__main__":
    unittest.main()
