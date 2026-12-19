"""Execution addendum controls use invented fixtures and unchanged public baselines."""

from __future__ import annotations

import copy
import gzip
import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tools/hf-release")]
subject = importlib.import_module("venomics_requalification")
first = importlib.import_module("venomics_first_results")
vit = importlib.import_module("venomics_vit_run")
READERS = {"first-results": first, "vit": vit}


class ExecutionAddendumTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "source"
        self.root.mkdir()
        self.freezes = {}
        self.protocols = {}
        self.original_code = {}
        self.payloads = {}
        self.addendum = {
            "schema_version": 1,
            "status": "reviewed_for_bounded_replay",
            "scope": "execution_only_original_science_unchanged",
            "lanes": {},
            "support_bindings": {},
        }
        freeze_pins = {}
        execution_pins = {}
        for lane, runner in READERS.items():
            spec = subject.LANES[lane]
            review_path = spec["analysis"] + "/reviews/invented.json"
            review_raw = b'{"decision":"accepted_before_execution"}\n'
            self.put(review_path, review_raw)
            code = set(runner.REQUIRED_CODE) | spec["changes"]
            bindings = {}
            for name in code:
                raw = ("original invented code: " + name).encode()
                self.original_code[name] = raw
                self.put(name, raw)
                bindings[name] = subject.sha256(raw)
            bindings[review_path] = subject.sha256(review_raw)
            freeze = {
                "schema_version": 1,
                "status": "frozen_reviewed",
                "n1_revision": ("a" if lane == "first-results" else "b") * 40,
                "hub_revision": runner.HUB_REVISION,
                "code_and_evidence": bindings,
                "independent_reviews": [review_path],
            }
            streams = first.SOURCES if lane == "first-results" else {"t06": vit.SOURCE_MANIFEST}
            protocols = {}
            manifests = {}
            for stream, manifest in streams.items():
                name = spec["analysis"] + f"/{stream}/n1.json"
                raw = self.json_bytes({"invented_protocol": lane + "/" + stream})
                self.put(name, raw)
                self.protocols[name] = raw
                protocols[stream] = subject.sha256(raw)
                raw_manifest = self.json_bytes({"objects": [], "invented_manifest": stream})
                self.put(manifest, raw_manifest)
                manifests[stream] = subject.sha256(raw_manifest)
            if lane == "first-results":
                freeze.update(protocols=protocols, manifests=manifests)
            else:
                freeze.update(protocol_sha256=protocols["t06"], manifest_sha256=manifests["t06"])
            self.freezes[lane] = freeze
            raw = self.json_bytes(freeze)
            self.put(spec["analysis"] + "/freeze.json", raw)
            freeze_pins[lane] = subject.sha256(raw)
            outputs = {}
            execution_outputs = []
            for name in sorted(spec["outputs"]):
                payload = self.json_bytes({"invented_output": lane + "/" + name, "value": 1})
                self.payloads[lane, name] = payload
                compressed = name.endswith(".csv")
                stored = gzip.compress(payload, mtime=0) if compressed else payload
                reference = spec["release"] + "/payloads/" + name + (".gz" if compressed else "")
                self.put(reference, stored)
                outputs[name] = {
                    "reference_path": reference,
                    "stored_sha256": subject.sha256(stored),
                    "sha256": subject.sha256(payload),
                    "size_bytes": len(payload),
                }
                execution_outputs.append(
                    {"path": name, "sha256": subject.sha256(payload), "size_bytes": len(payload)}
                )
            raw_execution = self.json_bytes({"outputs": execution_outputs})
            self.put(spec["release"] + "/execution.json", raw_execution)
            execution_pins[lane] = subject.sha256(raw_execution)
            self.addendum["lanes"][lane] = {
                "original_freeze_sha256": freeze_pins[lane],
                "execution_changes": {},
                "historical_outputs": outputs,
            }
        for spec in subject.LANES.values():
            for name in spec["changes"]:
                self.put(name, ("current invented execution dependency: " + name).encode())
        for lane, spec in subject.LANES.items():
            self.addendum["lanes"][lane]["execution_changes"] = {
                name: {
                    "before": self.freezes[lane]["code_and_evidence"][name],
                    "after": subject.sha256((self.root / name).read_bytes()),
                }
                for name in spec["changes"]
            }
        for name in subject.SUPPORT:
            if not (self.root / name).exists():
                self.put(name, ("invented support: " + name).encode())
        self.review = {
            "decision": "accepted_for_bounded_replay",
            "scope": self.addendum["scope"],
            "reviewers": {
                role: {"decision": "accepted"} for role in ("method", "dependency", "scope")
            },
            "reviewed_sha256": {
                name: subject.sha256((self.root / name).read_bytes())
                for name in subject.REVIEWED_CODE
            },
        }
        self.put(subject.REVIEW, self.json_bytes(self.review))
        self.addendum["support_bindings"] = {
            name: subject.sha256((self.root / name).read_bytes()) for name in subject.SUPPORT
        }
        self.put(subject.ADDENDUM, self.json_bytes(self.addendum))
        # Only fixture-owned immutable identities are patched; no admission logic is replaced.
        for name, pins in (
            ("ORIGINAL_FREEZES", freeze_pins),
            ("ORIGINAL_EXECUTIONS", execution_pins),
        ):
            control = patch.dict(getattr(subject, name), pins, clear=True)
            control.start()
            self.addCleanup(control.stop)

    @staticmethod
    def json_bytes(value):
        return (json.dumps(value, sort_keys=True) + "\n").encode()

    def put(self, name, raw):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

    @contextmanager
    def changed(self, name, value):
        path = self.root / name
        original = path.read_bytes()
        path.write_bytes(value if isinstance(value, bytes) else self.json_bytes(value))
        try:
            yield
        finally:
            path.write_bytes(original)

    def git_history(self, command, **_kwargs):
        self.assertEqual(command[:2], ["git", "show"])
        return self.protocols[command[2].split(":", 1)[1]]

    def read_freeze(self, lane):
        with patch.object(first.subprocess, "check_output", side_effect=self.git_history):
            return READERS[lane].read_freeze(self.root)

    def output(self, lane):
        output = self.base / (lane + "-outputs")
        output.mkdir()
        for name in subject.LANES[lane]["outputs"]:
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.payloads[lane, name])
        return output

    @contextmanager
    def changed_review(self, review):
        raw = self.json_bytes(review)
        addendum = copy.deepcopy(self.addendum)
        addendum["support_bindings"][subject.REVIEW] = subject.sha256(raw)
        with self.changed(subject.REVIEW, raw), self.changed(subject.ADDENDUM, addendum):
            yield

    def test_exact_reviewed_addendum_admits_both_unmodified_scientific_freezes(self):
        for lane in READERS:
            with self.subTest(lane=lane):
                self.assertEqual(self.read_freeze(lane), self.freezes[lane])
                identity = subject.identity(self.root, lane)
                self.assertFalse(identity["new_scientific_freeze"])
                self.assertEqual(
                    identity["execution_addendum_sha256"],
                    subject.sha256((self.root / subject.ADDENDUM).read_bytes()),
                )

    def test_original_exact_code_remains_usable_without_an_addendum(self):
        addendum_path = self.root / subject.ADDENDUM
        addendum_path.unlink()
        for lane, spec in subject.LANES.items():
            originals = {name: (self.root / name).read_bytes() for name in spec["changes"]}
            try:
                for name in spec["changes"]:
                    self.put(name, self.original_code[name])
                self.assertEqual(self.read_freeze(lane), self.freezes[lane])
                self.assertIsNone(subject.identity(self.root, lane)["execution_addendum_sha256"])
            finally:
                for name, raw in originals.items():
                    self.put(name, raw)

    def test_original_freeze_bytes_and_supplied_value_cannot_be_rewritten(self):
        for lane, spec in subject.LANES.items():
            name = spec["analysis"] + "/freeze.json"
            with (
                self.subTest(lane=lane),
                self.changed(name, (self.root / name).read_bytes() + b" "),
            ):
                with self.assertRaisesRegex(subject.QualificationError, "original_freeze_changed"):
                    self.read_freeze(lane)
            with self.assertRaisesRegex(subject.QualificationError, "original_freeze_changed"):
                subject.validate_bindings(self.root, lane, {**self.freezes[lane], "extra": True})

    def test_scientific_code_protocol_and_input_manifest_drift_are_rejected(self):
        for lane, runner in READERS.items():
            names = (
                [first.CONSUMERS["bothrops"], first.ANALYSIS + "/v01/n1.json", first.SOURCES["v01"]]
                if lane == "first-results"
                else [vit.CONSUMER, vit.PROTOCOL, vit.SOURCE_MANIFEST]
            )
            for name in names:
                with self.subTest(lane=lane, path=name), self.changed(name, b"unreviewed mutation"):
                    with self.assertRaises(ValueError):
                        self.read_freeze(lane)
            with patch.object(
                runner.subprocess, "check_output", return_value=b"different N1 history"
            ):
                with self.assertRaisesRegex(ValueError, "protocol changed|N1 changed"):
                    runner.read_freeze(self.root)

    def test_a_missing_expected_dependency_delta_cannot_use_the_addendum(self):
        name = "tools/hf-release/publisher.py"
        with self.changed(name, self.original_code[name]):
            for lane in READERS:
                with (
                    self.subTest(lane=lane),
                    self.assertRaisesRegex(
                        subject.QualificationError, "unreviewed_code_or_evidence_change"
                    ),
                ):
                    self.read_freeze(lane)

    def test_scientific_mutation_cannot_be_admitted_by_a_compensating_delta_entry(self):
        for lane, name in (
            ("first-results", first.CONSUMERS["bothrops"]),
            ("vit", vit.CONSUMER),
        ):
            new_bytes = b"invented unapproved scientific implementation"
            altered = copy.deepcopy(self.addendum)
            altered["lanes"][lane]["execution_changes"][name] = {
                "before": self.freezes[lane]["code_and_evidence"][name],
                "after": subject.sha256(new_bytes),
            }
            with (
                self.subTest(lane=lane),
                self.changed(name, new_bytes),
                self.changed(subject.ADDENDUM, altered),
                self.assertRaisesRegex(
                    subject.QualificationError, "unreviewed_code_or_evidence_change"
                ),
            ):
                self.read_freeze(lane)

    def test_missing_addendum_and_invalid_top_level_contract_fail_closed(self):
        (self.root / subject.ADDENDUM).unlink()
        with self.assertRaises(FileNotFoundError):
            self.read_freeze("vit")
        self.put(subject.ADDENDUM, self.json_bytes(self.addendum))
        mutations = [
            ("schema_version", 2),
            ("status", "pending"),
            ("scope", "new_science"),
            ("lanes", {"vit": self.addendum["lanes"]["vit"]}),
            ("lanes", {**self.addendum["lanes"], "other": {}}),
            ("support_bindings", {}),
            ("support_bindings", {**self.addendum["support_bindings"], "other.txt": "0" * 64}),
            ("extra", True),
        ]
        for key, value in mutations:
            altered = {**self.addendum, key: value}
            with self.subTest(key=key, value=value), self.changed(subject.ADDENDUM, altered):
                with self.assertRaisesRegex(
                    subject.QualificationError, "invalid_execution_addendum"
                ):
                    self.read_freeze("vit")

    def test_omitted_excess_cross_lane_and_stale_delta_bindings_are_rejected(self):
        for lane in READERS:
            original = self.addendum["lanes"][lane]
            name = "tools/hf-release/publisher.py"
            variants = []
            for key in ("before", "after", "extra"):
                value = copy.deepcopy(original)
                value["execution_changes"][name][key] = "0" * 64
                variants.append(value)
            value = copy.deepcopy(original)
            value["execution_changes"].pop(name)
            variants.append(value)
            value = copy.deepcopy(original)
            value["execution_changes"]["scripts/new_consumer.py"] = {"before": "0", "after": "1"}
            variants.append(value)
            value = copy.deepcopy(original)
            value["original_freeze_sha256"] = "0" * 64
            variants.append(value)
            variants.append(
                self.addendum["lanes"]["vit" if lane == "first-results" else "first-results"]
            )
            for index, value in enumerate(variants):
                altered = copy.deepcopy(self.addendum)
                altered["lanes"][lane] = value
                with (
                    self.subTest(lane=lane, variant=index),
                    self.changed(subject.ADDENDUM, altered),
                ):
                    with self.assertRaisesRegex(
                        subject.QualificationError, "lane_binding|delta_changed"
                    ):
                        self.read_freeze(lane)

    def test_support_helper_and_independently_reviewed_code_must_match(self):
        for name in subject.SUPPORT:
            with self.subTest(path=name), self.changed(name, b"unreviewed support mutation"):
                with self.assertRaisesRegex(subject.QualificationError, "support_binding_changed"):
                    self.read_freeze("vit")
        altered = copy.deepcopy(self.addendum)
        name = "scripts/venomics_requalification.py"
        new_bytes = b"mutated helper with a compensating support hash"
        altered["support_bindings"][name] = subject.sha256(new_bytes)
        with self.changed(name, new_bytes), self.changed(subject.ADDENDUM, altered):
            with self.assertRaisesRegex(
                subject.QualificationError, "independent_review_binding_changed"
            ):
                self.read_freeze("vit")

    def test_missing_held_incomplete_and_stale_independent_reviews_are_rejected(self):
        path = self.root / subject.REVIEW
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.read_freeze("vit")
        self.put(subject.REVIEW, self.json_bytes(self.review))
        variants = []
        for key, value in (("decision", "held"), ("scope", "broader_scope"), ("reviewers", {})):
            variants.append({**self.review, key: value})
        for role in self.review["reviewers"]:
            value = copy.deepcopy(self.review)
            value["reviewers"][role]["decision"] = "held"
            variants.append(value)
        for variant in ("omitted", "extra", "stale"):
            value = copy.deepcopy(self.review)
            name = "scripts/venomics_requalification.py"
            if variant == "omitted":
                value["reviewed_sha256"].pop(name)
            elif variant == "extra":
                value["reviewed_sha256"]["scripts/unreviewed.py"] = "0" * 64
            else:
                value["reviewed_sha256"][name] = "0" * 64
            variants.append(value)
        for index, value in enumerate(variants):
            with self.subTest(variant=index), self.changed_review(value):
                with self.assertRaisesRegex(subject.QualificationError, "independent_.*review"):
                    self.read_freeze("vit")

    def test_historical_output_path_schema_size_and_hashes_are_exact(self):
        lane = "first-results"
        name = "t06/feature-response.csv"
        for key, value in (
            ("reference_path", "../elsewhere.csv.gz"),
            (
                "reference_path",
                subject.LANES["vit"]["release"] + "/payloads/feature-response.csv.gz",
            ),
            ("stored_sha256", "0" * 64),
            ("sha256", "0" * 64),
            ("size_bytes", 1),
            ("extra", True),
        ):
            altered = copy.deepcopy(self.addendum)
            altered["lanes"][lane]["historical_outputs"][name][key] = value
            with self.subTest(key=key, value=value), self.changed(subject.ADDENDUM, altered):
                with self.assertRaisesRegex(subject.QualificationError, "historical_output"):
                    self.read_freeze(lane)

    def test_rewritten_historical_payload_with_compensating_hashes_is_rejected(self):
        lane = "vit"
        name = "feature-response.csv"
        altered = copy.deepcopy(self.addendum)
        pin = altered["lanes"][lane]["historical_outputs"][name]
        payload = b"invented replacement result\n"
        stored = gzip.compress(payload, mtime=0)
        pin.update(
            stored_sha256=subject.sha256(stored),
            sha256=subject.sha256(payload),
            size_bytes=len(payload),
        )
        with self.changed(pin["reference_path"], stored), self.changed(subject.ADDENDUM, altered):
            with self.assertRaisesRegex(subject.QualificationError, "historical_output_changed"):
                self.read_freeze(lane)
            output = self.output(lane)
            (output / name).write_bytes(payload)
            with self.assertRaisesRegex(subject.QualificationError, "scientific_output_differs"):
                subject.compare_outputs(self.root, lane, output)
            execution_path = subject.LANES[lane]["release"] + "/execution.json"
            execution = json.loads((self.root / execution_path).read_bytes())
            for entry in execution["outputs"]:
                if entry["path"] == name:
                    entry.update(sha256=pin["sha256"], size_bytes=pin["size_bytes"])
            with self.changed(execution_path, execution):
                with self.assertRaisesRegex(
                    subject.QualificationError, "original_execution_inventory_changed"
                ):
                    self.read_freeze(lane)
                with self.assertRaisesRegex(
                    subject.QualificationError, "original_execution_inventory_changed"
                ):
                    subject.compare_outputs(self.root, lane, output)

    def test_original_execution_inventory_cannot_be_rewritten(self):
        for lane, spec in subject.LANES.items():
            path = spec["release"] + "/execution.json"
            with self.subTest(lane=lane), self.changed(path, b'{"outputs": []}\n'):
                with self.assertRaisesRegex(
                    subject.QualificationError, "original_execution_inventory_changed"
                ):
                    self.read_freeze(lane)
                with self.assertRaisesRegex(
                    subject.QualificationError, "original_execution_inventory_changed"
                ):
                    subject.compare_outputs(self.root, lane, self.output(lane))

    def test_complete_exact_scientific_outputs_are_compared_without_metadata(self):
        compared = 0
        for lane, spec in subject.LANES.items():
            result = subject.compare_outputs(self.root, lane, self.output(lane))
            self.assertEqual(result["status"], "identical")
            self.assertEqual(result["comparison"], "exact_bytes")
            self.assertEqual({item["path"] for item in result["outputs"]}, spec["outputs"])
            compared += len(result["outputs"])
        self.assertEqual(compared, 8)

    def test_missing_extra_and_same_size_changed_outputs_are_rejected(self):
        for lane in READERS:
            output = self.output(lane)
            name = next(iter(subject.LANES[lane]["outputs"]))
            path = output / name
            raw = path.read_bytes()
            path.unlink()
            with self.assertRaisesRegex(subject.QualificationError, "replay_output_family_changed"):
                subject.compare_outputs(self.root, lane, output)
            path.write_bytes(raw)
            extra = output / "execution.json"
            extra.write_text("new metadata cannot enter the scientific comparison")
            with self.assertRaisesRegex(subject.QualificationError, "replay_output_family_changed"):
                subject.compare_outputs(self.root, lane, output)
            extra.unlink()
            changed = raw.replace(b'"value": 1', b'"value": 2')
            self.assertNotEqual(changed, raw)
            self.assertEqual(len(changed), len(raw))
            path.write_bytes(changed)
            with self.assertRaisesRegex(subject.QualificationError, "scientific_output_differs"):
                subject.compare_outputs(self.root, lane, output)

    def test_empty_partial_or_excess_historical_maps_cannot_report_identical(self):
        for lane in READERS:
            output = self.output(lane)
            original = self.addendum["lanes"][lane]["historical_outputs"]
            name = next(iter(original))
            variants = [
                {},
                {k: v for k, v in original.items() if k != name},
                {**original, "extra.csv": original[name]},
            ]
            for index, value in enumerate(variants):
                altered = copy.deepcopy(self.addendum)
                altered["lanes"][lane]["historical_outputs"] = value
                with (
                    self.subTest(lane=lane, variant=index),
                    self.changed(subject.ADDENDUM, altered),
                ):
                    with self.assertRaises(subject.QualificationError):
                        self.read_freeze(lane)
                    with self.assertRaises(subject.QualificationError):
                        subject.compare_outputs(self.root, lane, output)

    def test_owned_paths_and_linked_ancestors_are_rejected(self):
        for name in ("", "/absolute", "../outside", "a/../b", "a//b", "a/./b", "bad name"):
            with (
                self.subTest(path=name),
                self.assertRaisesRegex(subject.QualificationError, "invalid_repository_path"),
            ):
                subject.read_owned(self.root, name)
        target = self.base / "external"
        target.mkdir()
        (target / "file.txt").write_text("invented external content")
        (self.root / "link").symlink_to(target, target_is_directory=True)
        for name in ("link/file.txt", "link"):
            with (
                self.subTest(path=name),
                self.assertRaisesRegex(subject.QualificationError, "linked_repository_path"),
            ):
                subject.read_owned(self.root, name)

    def test_output_file_directory_and_dangling_symlinks_are_rejected(self):
        output = self.output("vit")
        path = output / "receipt.json"
        raw = path.read_bytes()
        target = self.base / "external-receipt.json"
        target.write_bytes(raw)
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises(subject.QualificationError):
            subject.compare_outputs(self.root, "vit", output)
        path.unlink()
        path.write_bytes(raw)
        (output / "dangling").symlink_to(self.base / "absent")
        with self.assertRaisesRegex(subject.QualificationError, "replay_output_family_changed"):
            subject.compare_outputs(self.root, "vit", output)
        (output / "dangling").unlink()
        linked = self.base / "linked-output"
        linked.symlink_to(output, target_is_directory=True)
        with self.assertRaises(subject.QualificationError):
            subject.compare_outputs(self.root, "vit", linked)

    def test_preflight_success_and_external_new_receipt_requirement(self):
        receipt_path = self.base / "preflight.json"
        reader = Mock(return_value=self.freezes["vit"])
        self.assertEqual(
            subject.preflight(self.root, "vit", reader, receipt_path), self.freezes["vit"]
        )
        value = json.loads(receipt_path.read_bytes())
        self.assertEqual(value["status"], "passed")
        self.assertFalse(value["input_acquisition_started"])
        self.assertFalse(value["scientific_execution_started"])
        for path in (receipt_path, self.root / "inside.json"):
            blocked = Mock()
            with self.assertRaisesRegex(subject.QualificationError, "requires_new_external_path"):
                subject.preflight(self.root, "vit", blocked, path)
            blocked.assert_not_called()

    def test_preflight_failure_preserves_type_and_static_diagnostic_without_detail(self):
        secret = "private-provider-content: identifying untrusted text"
        for index, error in enumerate(
            (ValueError(secret), OSError(secret), json.JSONDecodeError(secret, secret, 0))
        ):
            path = self.base / f"failed-{index}.json"
            with self.assertRaises(type(error)):
                subject.preflight(self.root, "vit", Mock(side_effect=error), path)
            raw = path.read_text()
            value = json.loads(raw)
            self.assertEqual(value["error_type"], type(error).__name__)
            self.assertEqual(value["diagnostic"], "frozen_execution_qualification_rejected")
            self.assertEqual(value["status"], "failed")
            self.assertFalse(value["input_acquisition_started"])
            self.assertFalse(value["scientific_execution_started"])
            self.assertNotIn(secret, raw)

    def test_preflight_preserves_the_repository_owned_safe_rejection_code(self):
        path = self.base / "safe-failure.json"
        reader = Mock(side_effect=subject.QualificationError("support_binding_changed"))
        with self.assertRaisesRegex(subject.QualificationError, "support_binding_changed"):
            subject.preflight(self.root, "vit", reader, path)
        value = json.loads(path.read_bytes())
        self.assertEqual(value["error_type"], "QualificationError")
        self.assertEqual(value["diagnostic"], "support_binding_changed")
        self.assertEqual(value["status"], "failed")
        self.assertFalse(value["input_acquisition_started"])
        self.assertFalse(value["scientific_execution_started"])

    def test_both_runners_stop_before_acquisition_when_qualification_rejects(self):
        (self.root / subject.ADDENDUM).unlink()
        for lane, runner in READERS.items():
            work = self.base / (lane + "-inputs")
            output = self.base / (lane + "-results")
            receipt_path = self.base / (lane + "-qualification.json")
            with (
                patch.object(runner.subprocess, "check_output", side_effect=self.git_history),
                patch.object(runner, "receive") as receive,
                patch.object(runner.subprocess, "run") as execute,
                self.assertRaises(FileNotFoundError),
            ):
                runner.run(self.root, work, output, qualification_receipt=receipt_path)
            receive.assert_not_called()
            execute.assert_not_called()
            self.assertFalse(work.exists())
            self.assertFalse(output.exists())
            value = json.loads(receipt_path.read_bytes())
            self.assertEqual(value["status"], "failed")
            self.assertFalse(value["input_acquisition_started"])
            self.assertFalse(value["scientific_execution_started"])


class RepositoryQualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / "reviewed-source"
        self.root.mkdir()
        paths = {subject.ADDENDUM, *subject.SUPPORT, *subject.REVIEWED_CODE}
        addendum = json.loads(subject.read_owned(ROOT, subject.ADDENDUM))
        for lane, spec in subject.LANES.items():
            freeze_path = spec["analysis"] + "/freeze.json"
            freeze = json.loads(subject.read_owned(ROOT, freeze_path))
            paths.update({freeze_path, *freeze["code_and_evidence"]})
            paths.add(spec["release"] + "/execution.json")
            streams = first.SOURCES if lane == "first-results" else {"t06": vit.SOURCE_MANIFEST}
            paths.update(streams.values())
            paths.update(spec["analysis"] + f"/{stream}/n1.json" for stream in streams)
            paths.update(
                item["reference_path"]
                for item in addendum["lanes"][lane]["historical_outputs"].values()
            )
        for name in sorted(paths):
            raw = subject.read_owned(ROOT, name)
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        # Readers only use git show here. Preserve the real immutable protocol
        # history check; this marker introduces no fabricated Git object bytes.
        git_dir = subprocess.check_output(
            ["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, text=True
        ).strip()
        (self.root / ".git").write_text("gitdir: " + git_dir + "\n")

    def test_actual_two_lane_readers_and_complete_reviewed_mismatch_sets(self):
        addendum = subject.read_addendum(self.root)
        for lane, runner in READERS.items():
            with self.subTest(lane=lane):
                freeze = runner.read_freeze(self.root)
                path = self.root / subject.LANES[lane]["analysis"] / "freeze.json"
                self.assertEqual(subject.sha256(path.read_bytes()), subject.ORIGINAL_FREEZES[lane])
                changed = {
                    name
                    for name, pin in freeze["code_and_evidence"].items()
                    if subject.sha256((self.root / name).read_bytes()) != pin
                }
                self.assertEqual(changed, subject.LANES[lane]["changes"])
                self.assertEqual(changed, set(addendum["lanes"][lane]["execution_changes"]))

    def test_all_eight_original_public_outputs_match_the_actual_execution_inventory(self):
        total = 0
        with tempfile.TemporaryDirectory() as temp:
            for lane, runner in READERS.items():
                runner.read_freeze(self.root)
                output = Path(temp) / lane
                output.mkdir()
                spec = subject.LANES[lane]
                for name in spec["outputs"]:
                    suffix = ".gz" if name.endswith(".csv") else ""
                    stored = (
                        self.root / spec["release"] / "payloads" / (name + suffix)
                    ).read_bytes()
                    raw = gzip.decompress(stored) if suffix else stored
                    target = output / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(raw)
                result = subject.compare_outputs(self.root, lane, output)
                self.assertEqual(result["status"], "identical")
                total += len(result["outputs"])
        self.assertEqual(total, 8)

    def test_future_publisher_drift_cannot_inherit_current_execution_approval(self):
        name = "tools/hf-release/publisher.py"
        (self.root / name).write_bytes(subject.read_owned(ROOT, name) + b"\n")
        with self.assertRaisesRegex(
            subject.QualificationError, "independent_review_binding_changed"
        ):
            subject.read_addendum(self.root)
        for runner in READERS.values():
            with self.assertRaisesRegex(
                subject.QualificationError, "independent_review_binding_changed"
            ):
                runner.read_freeze(self.root)

    def test_actual_current_checkout_has_its_own_exact_execution_review(self):
        addendum = subject.read_addendum(ROOT)
        for lane, runner in READERS.items():
            with self.subTest(lane=lane):
                freeze = runner.read_freeze(ROOT)
                self.assertEqual(
                    addendum["lanes"][lane]["original_freeze_sha256"],
                    subject.ORIGINAL_FREEZES[lane],
                )
                self.assertEqual(
                    subject.sha256(
                        subject.read_owned(ROOT, subject.LANES[lane]["analysis"] + "/freeze.json")
                    ),
                    subject.ORIGINAL_FREEZES[lane],
                )
                self.assertEqual(freeze["status"], "frozen_reviewed")

    def test_previous_qualification_and_historical_publisher_remain_unchanged(self):
        historical = "research/qualification/venomics-rerun-2026-12-14"
        evidence = {
            "execution-bindings.json": "aa3bf5f685e923a4da0201b271f8d87540d6fc438851953b8c3923d9ab4a99d9",
            "independent-review.json": "a27592cb73bb5c08d2caabd5215308de6c5fe43a5e5b6ad9ef8f063a305d4688",
        }
        for name, pin in evidence.items():
            with self.subTest(name=name):
                self.assertEqual(
                    subject.sha256(subject.read_owned(ROOT, historical + "/" + name)), pin
                )
        original = (
            "research/qualification/envenomation-omics-intake-2026-12-18/"
            "source-snapshots/venomics-reviewed-2026-12-14/"
            "tools/hf-release/publisher.py.txt"
        )
        self.assertEqual(
            subject.sha256(subject.read_owned(ROOT, original)),
            "de9deceeaa26ad93d324f4f799741f376ddf6f34ba997d8c9483bdd416bc68d1",
        )


if __name__ == "__main__":
    unittest.main()
