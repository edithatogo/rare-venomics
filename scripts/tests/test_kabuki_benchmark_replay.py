"""Invented replay boundary records; doubles provide no native/scientific evidence."""

import copy
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kabuki_benchmark_replay as replay


class ReplayBoundary(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.output = self.root / "data/silver/replay"
        self.inventory = self.root / "reviewed.json"
        self.calls = []
        self.entries = {}
        models = []
        completion = {
            "protocol_sha256": "1" * 64,
            "source_commit": "a" * 40,
            "source_tree": "b" * 40,
            "runtime_measurements": [],
            "transfer_cells": [],
            "transfer_receipts": [],
        }
        for model in replay.MODELS:
            folder = self.root / model
            folder.mkdir()
            admission = folder / "admission.tsv"
            admission.write_text(model)
            launcher = folder / "Rscript"
            launcher.write_text("invented native launcher; never executable\n")
            entry = {
                "model": model,
                "admission": self.pin(admission),
                "rscript": self.pin(launcher),
                "n1_sha256": "2" * 64,
            }
            for role in ("discovery", "replication"):
                retained = folder / role
                native = retained / role
                native.mkdir(parents=True)
                for name in (
                    "primary.tsv",
                    "sensitivity.tsv",
                    "audit.tsv",
                    "receipt.tsv",
                    "session-info.txt",
                ):
                    (native / name).write_text(f"invented {model} {role} {name}\n")
                wrapper = {
                    "model": model,
                    "role": role,
                    "status": "completed_pending_independent_export_receiving",
                    "studies": [{"output_sha256": self.output_pins(native)}],
                }
                wrapper_path = retained / "receipt.local.json"
                self.write(wrapper_path, wrapper)
                # The accepted public receipt pins the driver's execution record.
                # That separate record pins the native wrapper, which pins tables.
                outer = {
                    "schema_version": 1,
                    "model": model,
                    "role": role,
                    "status": "completed_pending_independent_receiving",
                    "source_commit": completion["source_commit"],
                    "source_tree": completion["source_tree"],
                    "admission": entry["admission"],
                    "n1": {"sha256": entry["n1_sha256"]},
                    "scientific_choices_changed": False,
                    "outer_bindings_rechecked_after_execution": True,
                    "wrapper_status": wrapper["status"],
                    "wrapper_receipt_sha256": replay.qc.digest(wrapper_path),
                }
                outer_path = folder / f"{role}.execution.json"
                self.write(outer_path, outer)
                completion["runtime_measurements"].append(
                    {
                        "model": model,
                        "role": role,
                        "execution_receipt_sha256": replay.qc.digest(outer_path),
                    }
                )
                review = folder / f"{role}-review.tsv"
                review.write_text(f"invented retained {model} {role} independent review\n")
                entry[f"{role}_root"] = str(retained)
                entry[f"{role}_review"] = self.pin(review)
                entry[f"{role}_execution"] = self.pin(outer_path)
            discovery = Path(entry["discovery_root"])
            (discovery / "discovery-selection.tsv").write_text("invented frozen selection\n")
            for family in replay.transfer.FAMILIES:
                (discovery / f"discovery-{family}-selected.tsv").write_text("probe\tselected\n")
            retained = folder / "transfer"
            retained.mkdir()
            for family in replay.transfer.FAMILIES:
                (retained / f"{family}-transfer.tsv").write_text("invented transfer table\n")
            self.write(
                retained / "receipt.local.json",
                {
                    "status": "completed_pending_independent_summary_review",
                    "model": model,
                    "families": {"primary": {"status": "invented"}, "sensitivity": {}},
                    "output_sha256": self.output_pins(retained),
                },
            )
            completion["transfer_cells"].extend(
                [
                    {"model": model, "observation_family": "primary", "status": "invented"},
                    {"model": model, "observation_family": "sensitivity"},
                ]
            )
            entry["transfer_root"] = str(retained)
            entry["transfer_receipt_sha256"] = replay.qc.digest(retained / "receipt.local.json")
            transfer_review = folder / "transfer.review.json"
            self.write(
                transfer_review,
                {
                    "schema_version": 1,
                    "model": model,
                    "source_commit": completion["source_commit"],
                    "scope": "independent_summary_arithmetic_no_new_models_or_biological_tests",
                    "status": "independent_transfer_summary_accepted",
                    "absolute_arithmetic_bound": 1e-12,
                    "new_models_fitted": False,
                    "empirical_bayes_priors_reestimated": False,
                    "all_selected_rows_received": True,
                    "literal_copied_fields_and_selection_order_exact": True,
                    "transfer_receipt_sha256": entry["transfer_receipt_sha256"],
                    "families": {
                        family: {"status": "passed", "summary": summary}
                        for family, summary in json.loads(
                            (retained / "receipt.local.json").read_text()
                        )["families"].items()
                    },
                },
            )
            entry["transfer_review"] = self.pin(transfer_review)
            completion["transfer_receipts"].append(
                {
                    "model": model,
                    "evidence_name": transfer_review.name,
                    "sha256": entry["transfer_review"]["sha256"],
                }
            )
            self.entries[model] = entry
            models.append(entry)
        global_gate = self.root / "global-gate.json"
        global_gate.write_text("invented all-six discovery acceptance; not scientific evidence\n")
        completion["all_six_discovery_gate_sha256"] = replay.qc.digest(global_gate)
        self.document = {
            "schema_version": replay.INVENTORY_VERSION,
            "scope": replay.SCOPE,
            "global_discovery_gate": self.pin(global_gate),
            "models": models,
        }
        self.write(self.inventory, self.document)
        target = self.root / replay.COMPLETION
        target.parent.mkdir(parents=True)
        self.write(target, completion)
        self.completion = completion
        self.enterContext(patch.object(replay, "COMPLETION_SHA256", replay.qc.digest(target)))
        self.enterContext(patch.object(replay.inference, "contracts", self.contract_double))
        self.enterContext(patch.object(replay.inference, "receive_native", self.receive_double))
        self.discovery_gate = self.enterContext(
            patch.object(replay.inference, "discovery_receiving", self.discovery_double)
        )
        self.enterContext(patch.object(replay.inference, "run", self.fit_double))
        self.enterContext(patch.object(replay.transfer, "run", self.transfer_double))
        self.enterContext(patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}))

    @staticmethod
    def write(path, value):
        path.write_text(json.dumps(value, sort_keys=True) + "\n")

    @staticmethod
    def pin(path):
        return {"path": str(path), "sha256": replay.qc.digest(path)}

    @staticmethod
    def output_pins(path):
        return {p.name: replay.qc.digest(p) for p in path.iterdir() if p.is_file()}

    def contract_double(self, admission, **kwargs):
        model = admission.read_text()
        return (
            {
                "model": model,
                "protocol_sha256": "1" * 64,
                "rscript_sha256": self.entries[model]["rscript"]["sha256"],
            },
            {},
            {admission: replay.qc.digest(admission)},
        )

    def receive_double(self, folder, *args):
        return {"output_sha256": self.output_pins(folder)}

    def discovery_double(self, selection, review, *args):
        return {selection: replay.qc.digest(selection), review: replay.qc.digest(review)}

    def fit_double(self, root, admission, out, launcher, role, **kwargs):
        model = admission.read_text()
        self.calls.append((model, role))
        entry = self.entries[model]
        retained = Path(entry[f"{role}_root"])
        shutil.copytree(retained, out)
        if role == "replication":
            self.assertEqual(
                kwargs["discovery_freeze"],
                Path(entry["discovery_root"]) / "discovery-selection.tsv",
            )
            self.assertEqual(
                kwargs["independent_receiving"], Path(entry["discovery_review"]["path"])
            )
        return {"status": "completed_pending_independent_export_receiving"}

    def transfer_double(self, root, admission, selection, review, replication, rr, out, **kwargs):
        model = admission.read_text()
        self.calls.append((model, "transfer"))
        entry = self.entries[model]
        self.assertEqual(replication, Path(entry["replication_root"]) / "replication")
        shutil.copytree(entry["transfer_root"], out)
        return json.loads((out / "receipt.local.json").read_text())

    def run_replay(self, **kwargs):
        kwargs.setdefault("inventory_sha256", replay.qc.digest(self.inventory))
        return replay.run(self.root, self.inventory, self.output, **kwargs)

    def rebind_fixture_review(self, model, review):
        """Change invented acceptance only; never used with retained human evidence."""
        entry = self.entries[model]
        path = Path(entry["transfer_review"]["path"])
        self.write(path, review)
        entry["transfer_review"] = self.pin(path)
        for accepted in self.completion["transfer_receipts"]:
            if accepted["model"] == model:
                accepted["sha256"] = entry["transfer_review"]["sha256"]
        target = self.root / replay.COMPLETION
        self.write(target, self.completion)
        self.enterContext(patch.object(replay, "COMPLETION_SHA256", replay.qc.digest(target)))
        self.write(self.inventory, self.document)

    def test_reviewed_arithmetic_binds_exact_producer_without_requiring_same_representation(self):
        entry = self.entries["primary"]
        wrapper_path = Path(entry["transfer_root"]) / "receipt.local.json"
        wrapper = json.loads(wrapper_path.read_text())
        wrapper["families"]["primary"]["pearson"] = 0.25
        self.write(wrapper_path, wrapper)
        entry["transfer_receipt_sha256"] = replay.qc.digest(wrapper_path)
        review = json.loads(Path(entry["transfer_review"]["path"]).read_text())
        review["transfer_receipt_sha256"] = entry["transfer_receipt_sha256"]
        reviewed = copy.deepcopy(wrapper["families"]["primary"])
        reviewed["pearson"] = math.nextafter(0.25, math.inf)
        review["families"]["primary"]["summary"] = reviewed
        self.completion["transfer_cells"][0].update(reviewed)
        self.rebind_fixture_review("primary", review)
        self.assertNotEqual(reviewed, wrapper["families"]["primary"])
        result = self.run_replay()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(len(self.calls), 9)

    def test_rehashed_review_or_producer_cannot_replace_completion_bound_chain(self):
        entry = self.entries["primary"]
        review_path = Path(entry["transfer_review"]["path"])
        original_review = review_path.read_bytes()
        review = json.loads(original_review)
        review["absolute_arithmetic_bound"] = 1e-3
        self.write(review_path, review)
        entry["transfer_review"] = self.pin(review_path)
        self.write(self.inventory, self.document)
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("review is not the accepted benchmark", result["error"])
        review_path.write_bytes(original_review)
        entry["transfer_review"] = self.pin(review_path)
        wrapper = Path(entry["transfer_root"]) / "receipt.local.json"
        self.write(wrapper, {**json.loads(wrapper.read_text()), "unaccepted": True})
        entry["transfer_receipt_sha256"] = replay.qc.digest(wrapper)
        self.write(self.inventory, self.document)
        self.output = self.output.with_name("changed-producer")
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("accepted transfer producer receipt differs", result["error"])
        self.assertEqual(self.calls, [])

    def test_legacy_v1_requires_exact_summaries_when_review_locator_is_absent(self):
        for entry in self.document["models"]:
            del entry["transfer_review"]
        self.write(self.inventory, self.document)
        self.assertEqual(self.document["schema_version"], 1)
        self.assertEqual(self.run_replay()["status"], "passed")
        self.calls.clear()
        entry = self.entries["primary"]
        wrapper_path = Path(entry["transfer_root"]) / "receipt.local.json"
        wrapper = json.loads(wrapper_path.read_text())
        wrapper["families"]["primary"]["pearson"] = 0.25
        self.write(wrapper_path, wrapper)
        entry["transfer_receipt_sha256"] = replay.qc.digest(wrapper_path)
        self.write(self.inventory, self.document)
        self.output = self.output.with_name("missing-review")
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("summary is not the accepted benchmark", result["error"])
        self.assertEqual(self.calls, [])

    def test_review_summary_and_original_bound_remain_exact(self):
        entry = self.entries["primary"]
        original = json.loads(Path(entry["transfer_review"]["path"]).read_text())
        for index, field, value, message in (
            (0, "status", "pending", "review contract differs"),
            (1, "absolute_arithmetic_bound", 1e-11, "review contract differs"),
            (
                2,
                "families",
                {**original["families"], "primary": {"status": "passed", "summary": {}}},
                "summary is not the accepted benchmark",
            ),
        ):
            with self.subTest(field=field):
                self.rebind_fixture_review("primary", {**original, field: value})
                self.output = self.output.with_name(f"invalid-review-{index}")
                result = self.run_replay()
                self.assertEqual(result["status"], "held")
                self.assertIn(message, result["error"])
        self.assertEqual(self.calls, [])

    def test_transfer_bytes_still_must_be_identical_when_summary_matches(self):
        def changed(*args, **kwargs):
            result = self.transfer_double(*args, **kwargs)
            (args[6] / "primary-transfer.tsv").write_text("changed full transfer table\n")
            return result

        with patch.object(replay.transfer, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertIn("benchmark bytes differ", result["error"])
        self.assertEqual(len(result["attempts"]), 6)

    def test_transfer_review_remains_pinned_during_replay(self):
        def changed(*args, **kwargs):
            result = self.fit_double(*args, **kwargs)
            Path(self.entries["primary"]["transfer_review"]["path"]).write_text("changed\n")
            return result

        with patch.object(replay.inference, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertIn("frozen replay evidence changed", result["error"])
        self.assertEqual(self.calls, [("primary", "discovery")])

    def test_complete_families_run_all_discoveries_before_replication(self):
        entry = self.entries["primary"]
        self.assertNotEqual(
            entry["discovery_execution"]["sha256"],
            replay.qc.digest(Path(entry["discovery_root"]) / "receipt.local.json"),
        )
        result = self.run_replay()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            self.calls,
            [
                (model, role)
                for role in ("discovery", "replication", "transfer")
                for model in replay.MODELS
            ],
        )
        self.assertEqual(len(result["attempts"]), 9)
        self.assertFalse(result["cross_disease_admitted"])
        self.assertFalse(result["new_independent_review"])
        self.assertFalse(result["publication"])
        self.assertEqual((self.output / "replay.local.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(FileExistsError):
            self.run_replay()

    def test_missing_private_inputs_hold_without_fitting(self):
        Path(self.entries["primary"]["admission"]["path"]).unlink()
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertEqual(result["reason"], "private_replay_inputs_held")
        self.assertEqual(self.calls, [])

    def test_wrong_reviewed_inventory_digest_holds(self):
        result = self.run_replay(inventory_sha256="3" * 64)
        self.assertEqual(result["status"], "held")
        self.assertEqual(self.calls, [])

    def test_partial_or_extra_models_and_duplicate_json_keys_hold(self):
        for index, raw in enumerate(
            (
                json.dumps({**self.document, "models": self.document["models"][:1]}),
                json.dumps({**self.document, "schema_version": True}),
                '{"schema_version":1,"schema_version":1,"scope":"'
                + replay.SCOPE
                + '","models":[]}',
            )
        ):
            with self.subTest(index=index):
                self.inventory.write_text(raw)
                self.output = self.output.with_name(f"replay-{index}")
                self.assertEqual(self.run_replay()["status"], "held")
        self.assertEqual(self.calls, [])

    def test_retained_acceptance_hash_and_full_inventory_are_required(self):
        native = Path(self.entries["primary"]["discovery_root"]) / "discovery"
        (native / "primary.tsv").write_text("replaced numerical table\n")
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("bind retained outputs", result["error"])
        self.assertEqual(self.calls, [])

    def test_original_outer_execution_cannot_be_relabeled_accepted(self):
        outer = Path(self.entries["primary"]["discovery_execution"]["path"])
        self.write(outer, {"status": "passed"})
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("hash differs", result["error"])

    def test_wrapper_cannot_replace_outer_execution_or_change_after_receiving(self):
        entry = self.entries["primary"]
        wrapper = Path(entry["discovery_root"]) / "receipt.local.json"
        original_locator = entry["discovery_execution"]
        entry["discovery_execution"] = self.pin(wrapper)
        self.write(self.inventory, self.document)
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("execution is not accepted", result["error"])
        entry["discovery_execution"] = original_locator
        self.write(self.inventory, self.document)
        self.output = self.output.with_name("changed-wrapper")
        self.write(wrapper, {"status": "completed_pending_independent_export_receiving"})
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("wrapper differs", result["error"])
        self.assertEqual(self.calls, [])

    def test_successor_n1_cannot_relabel_original_retained_execution(self):
        self.entries["primary"]["n1_sha256"] = "3" * 64
        self.write(self.inventory, self.document)
        result = self.run_replay()
        self.assertEqual(result["status"], "held")
        self.assertIn("execution contract differs", result["error"])
        self.assertEqual(self.calls, [])

    def test_session_difference_stops_before_remaining_fits(self):
        def changed(*args, **kwargs):
            result = self.fit_double(*args, **kwargs)
            (args[2] / args[4] / "session-info.txt").write_text("different native session\n")
            return result

        with patch.object(replay.inference, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.calls, [("primary", "discovery")])
        self.assertIn("benchmark bytes differ", result["error"])

    def test_discovery_mismatch_blocks_every_replication(self):
        def changed(*args, **kwargs):
            value = self.fit_double(*args, **kwargs)
            (args[2] / args[4] / "primary.tsv").write_text("changed new fit\n")
            return value

        with patch.object(replay.inference, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.calls, [("primary", "discovery")])
        self.assertIn("benchmark bytes differ", result["error"])

    def test_selection_mismatch_and_native_failure_stop(self):
        original = self.fit_double
        for index, status in enumerate(("failed", "selection")):

            def changed(*args, replay_status=status, **kwargs):
                value = original(*args, **kwargs)
                if replay_status == "selection":
                    (args[2] / "discovery-primary-selected.tsv").write_text("new selection\n")
                    return value
                return {"status": replay_status}

            self.output = self.output.with_name(f"stop-{index}")
            with patch.object(replay.inference, "run", changed):
                self.assertEqual(self.run_replay()["status"], "failed")
        self.assertEqual(self.calls, [("primary", "discovery")] * 2)

    def test_transfer_mismatch_preserves_failed_attempt(self):
        def changed(*args, **kwargs):
            value = self.transfer_double(*args, **kwargs)
            value["families"]["primary"]["status"] = "changed"
            return value

        with patch.object(replay.transfer, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.calls[-1], ("primary", "transfer"))
        self.assertEqual(len(result["attempts"]), 6)

    def test_mutated_inputs_during_fitting_stop_before_next_model(self):
        def changed(*args, **kwargs):
            result = self.fit_double(*args, **kwargs)
            args[1].write_text("changed admission\n")
            return result

        with patch.object(replay.inference, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(self.calls), 1)
        self.assertIn("frozen replay evidence changed", result["error"])

    def test_later_stage_cannot_mutate_an_already_compared_discovery(self):
        def changed(*args, **kwargs):
            result = self.fit_double(*args, **kwargs)
            if args[1].read_text() == "array_row":
                prior = self.output / "primary-discovery/discovery/primary.tsv"
                prior.write_text("changed after the original full-table comparison\n")
            return result

        with patch.object(replay.inference, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(self.calls, [("primary", "discovery"), ("array_row", "discovery")])
        self.assertIn("frozen replay evidence changed", result["error"])

    def test_later_transfer_cannot_mutate_previously_compared_transfer(self):
        def changed(*args, **kwargs):
            result = self.transfer_double(*args, **kwargs)
            if args[1].read_text() == "array_row_column":
                prior = self.output / "primary-transfer/primary-transfer.tsv"
                prior.write_text("changed after its transfer comparison\n")
            return result

        with patch.object(replay.transfer, "run", changed):
            result = self.run_replay()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(self.calls), 9)
        self.assertIn("frozen replay evidence changed", result["error"])

    def test_public_hosted_and_public_output_reject_before_creation(self):
        with patch.dict(
            os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
        ):
            with self.assertRaisesRegex(ValueError, "public hosted"):
                self.run_replay()
        for path in (self.root / "public", self.root / "data/silver"):
            self.output = path
            with self.assertRaisesRegex(ValueError, "private data/silver"):
                self.run_replay()
        self.assertEqual(self.calls, [])

    def test_symlink_and_relative_private_input_paths_hold(self):
        launcher = Path(self.entries["primary"]["rscript"]["path"])
        original = launcher.with_name("real-launcher")
        launcher.rename(original)
        launcher.symlink_to(original)
        self.assertEqual(self.run_replay()["status"], "held")
        self.output = self.output.with_name("relative")
        self.document["models"][0]["rscript"]["path"] = "relative-launcher"
        self.write(self.inventory, self.document)
        self.assertEqual(self.run_replay()["status"], "held")

    def test_wrong_model_runtime_or_protocol_and_independent_gate_hold(self):
        def wrong(*args, **kwargs):
            n1, candidate, pins = self.contract_double(*args, **kwargs)
            n1["protocol_sha256"] = "4" * 64
            return n1, candidate, pins

        with patch.object(replay.inference, "contracts", wrong):
            self.assertEqual(self.run_replay()["status"], "held")
        self.output = self.output.with_name("independent-gate")
        with patch.object(
            replay.inference,
            "discovery_receiving",
            side_effect=ValueError("held independent review"),
        ):
            self.assertEqual(self.run_replay()["status"], "held")
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
