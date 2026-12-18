"""Invented contracts and fits exercise receiving; they admit no human analysis."""

import copy
import csv
import io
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
import cohort_inference as inference
import experiment_pipeline as ep
import kabuki_benchmark_replay as replay
import kabuki_replay_outputs as receiving
import rare_disease_batch as batch


class PrivateReplayOutputs(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / "data/silver/replay"
        self.output.mkdir(parents=True, mode=0o700)
        self.inventory = self.root / "inventory.json"
        self.source = {"revision": "a" * 40, "tree": "b" * 40, "files": [], "dirty": False}
        self.enterContext(patch.object(batch, "source_identity", return_value=self.source))
        self.enterContext(patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}))
        self.entries = []
        self.models = []
        self.pins = {}
        self.completion = {
            "source_commit": "c" * 40,
            "source_tree": "d" * 40,
            "protocol_sha256": "1" * 64,
            "runtime_measurements": [],
            "transfer_cells": [],
            "transfer_receipts": [],
            "cells": [],
        }
        for model in replay.MODELS:
            self.make_model(model)
        gate = self.root / "accepted-global-gate.json"
        self.write(gate, {"scope": "invented discovery acceptance fixture"})
        self.completion["all_six_discovery_gate_sha256"] = replay.qc.digest(gate)
        self.document = {
            "schema_version": replay.INVENTORY_VERSION,
            "scope": replay.SCOPE,
            "global_discovery_gate": self.pin(gate),
            "models": self.models,
        }
        self.write(self.inventory, self.document)
        completion_path = self.root / replay.COMPLETION
        self.write(completion_path, self.completion)
        self.enterContext(
            patch.object(replay, "COMPLETION_SHA256", replay.qc.digest(completion_path))
        )
        self.inventory_pin = replay.qc.digest(self.inventory)
        self.pins.update(
            {self.inventory: self.inventory_pin, completion_path: replay.qc.digest(completion_path)}
        )
        self.inventory_receiver = self.enterContext(
            patch.object(replay, "receive_inventory", return_value=(self.entries, self.pins))
        )
        self.receipt = {
            "schema_version": 1,
            "scope": replay.SCOPE,
            "status": "passed",
            "reason": "accepted_benchmark_reproduced",
            "inventory_sha256": self.inventory_pin,
            "accepted_completion_sha256": replay.COMPLETION_SHA256,
            "comparison": "exact_full_numerical_families_audits_and_selections",
            "new_independent_review": False,
            "cross_disease_admitted": False,
            "publication": False,
            "attempts": [
                {
                    "model": model,
                    "role": role,
                    "status": "retained_full_tables_identical",
                    "receipt_sha256": replay.qc.digest(
                        self.output / f"{model}-{role}/receipt.local.json"
                    ),
                }
                for role in (*receiving.ROLES, "transfer")
                for model in replay.MODELS
            ],
        }
        self.write(self.output / "replay.local.json", self.receipt)

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        for parent in (path.parent, *path.parents):
            if parent.name in {"data", "silver", "original", "candidate"}:
                parent.chmod(0o700)
        path.write_text(
            value if isinstance(value, str) else json.dumps(value, sort_keys=True) + "\n"
        )
        path.chmod(0o600)

    @classmethod
    def kv(cls, path, values):
        cls.write(
            path, "key\tvalue\n" + "".join(f"{key}\t{value}\n" for key, value in values.items())
        )

    @staticmethod
    def pin(path):
        return {"path": str(path), "sha256": replay.qc.digest(path)}

    @staticmethod
    def file_pins(folder):
        return {path.name: replay.qc.digest(path) for path in folder.iterdir() if path.is_file()}

    def make_model(self, model):
        folder = self.root / "original" / model
        launcher = folder / "Rscript"
        self.write(launcher, "synthetic launcher; not executable\n")
        candidate = self.root / "candidate" / model / "candidate.json"
        audit = "probe\tprimary\tsensitivity\ncg00000001\tTRUE\tTRUE\n"
        self.write(candidate, {"scope": "invented candidate"})
        n1 = {
            "model": model,
            "protocol_sha256": self.completion["protocol_sha256"],
            "rscript_sha256": replay.qc.digest(launcher),
            "candidate_path": str(candidate),
            "candidate_sha256": replay.qc.digest(candidate),
            "R_version": "4.5.2",
            "limma_version": "3.66.0",
            "discovery_series": "GSE97362",
            "replication_series": "GSE116300",
            "discovery_manifest_sha256": "3" * 64,
            "replication_manifest_sha256": "4" * 64,
        }
        for role in receiving.ROLES:
            self.write(candidate.parent / n1[f"{role}_series"] / "native/audit.tsv", audit)
        n1_path = folder / "n1.tsv"
        self.kv(n1_path, n1)
        admission = folder / "admission.tsv"
        self.kv(admission, {"n1_path": str(n1_path)})
        item = {
            "model": model,
            "admission": self.pin(admission),
            "n1_sha256": replay.qc.digest(n1_path),
            "rscript": self.pin(launcher),
        }
        entry = {
            "model": model,
            "admission": admission,
            "admission_sha256": replay.qc.digest(admission),
            "n1_sha256": replay.qc.digest(n1_path),
            "n1": n1,
        }
        for role in receiving.ROLES:
            native = folder / role / role
            for family in receiving.FAMILIES:
                self.completion["cells"].append(
                    {"model": model, "role": role, "observation_family": family, "fitted": 1}
                )
                self.write(
                    native / f"{family}.tsv",
                    "\t".join(inference.FIT_COLUMNS)
                    + "\ncg00000001\t1\t0.1\t0.1\t10\t12\t0.01\t0.01\t0.8\t1.2\n",
                )
            self.write(native / "audit.tsv", audit)
            self.write(native / "session-info.txt", "invented session\n")
            self.kv(
                native / "resources.tsv",
                {
                    "scope": "native_R_process",
                    "peak_rss_kib": "123",
                    "source": "Linux_proc_self_status_VmHWM",
                    "entry_elapsed_seconds": "1.0",
                },
            )
            receipt = {
                "contract_id": inference.CONTRACT,
                "status": "completed",
                "role": role,
                "manifest_sha256": n1[f"{role}_manifest_sha256"],
                "admission_sha256": entry["admission_sha256"],
                "n1_sha256": entry["n1_sha256"],
                "candidate_sha256": n1["candidate_sha256"],
                "R_version": "4.5.2",
                "limma_version": "3.66.0",
                "disease_effects_fitted": "true",
                "primary_features": "1",
                "sensitivity_features": "1",
                **{f"{name}_sha256": pin for name, pin in self.file_pins(native).items()},
            }
            self.kv(native / "receipt.tsv", receipt)
            wrapper = {
                "model": model,
                "role": role,
                "status": "completed_pending_independent_export_receiving",
                "studies": [{"output_sha256": self.file_pins(native)}],
            }
            self.write(native.parent / "receipt.local.json", wrapper)
            outer = {
                "model": model,
                "role": role,
                "source_commit": self.completion["source_commit"],
                "source_tree": self.completion["source_tree"],
                "admission": item["admission"],
                "n1": {"sha256": entry["n1_sha256"]},
                "status": "completed_pending_independent_receiving",
                "scientific_choices_changed": False,
                "outer_bindings_rechecked_after_execution": True,
                "wrapper_receipt_sha256": replay.qc.digest(native.parent / "receipt.local.json"),
            }
            outer_path = folder / f"{role}.execution.json"
            self.write(outer_path, outer)
            self.completion["runtime_measurements"].append(
                {
                    "model": model,
                    "role": role,
                    "execution_receipt_sha256": replay.qc.digest(outer_path),
                }
            )
            item[f"{role}_execution"] = self.pin(outer_path)
            item[f"{role}_root"] = str(native.parent)
            entry[f"{role}_root"] = native.parent
        selection = folder / "discovery/discovery-selection.tsv"
        selected = {
            "contract_id": inference.CONTRACT,
            "n1_sha256": entry["n1_sha256"],
            "discovery_receipt_sha256": replay.qc.digest(
                folder / "discovery/discovery/receipt.tsv"
            ),
        }
        for family in receiving.FAMILIES:
            path = selection.parent / f"discovery-{family}-selected.tsv"
            self.write(path, "probe\tselected\ncg00000001\tTRUE\n")
            selected.update(
                {f"{family}_path": str(path), f"{family}_sha256": replay.qc.digest(path)}
            )
        self.kv(selection, selected)
        entry["selection"] = selection
        wrapper_path = folder / "discovery/receipt.local.json"
        wrapper = json.loads(wrapper_path.read_text())
        wrapper["discovery_selection_sha256"] = replay.qc.digest(selection)
        self.write(wrapper_path, wrapper)
        outer_path = folder / "discovery.execution.json"
        outer = json.loads(outer_path.read_text())
        outer["wrapper_receipt_sha256"] = replay.qc.digest(wrapper_path)
        self.write(outer_path, outer)
        item["discovery_execution"] = self.pin(outer_path)
        for accepted in self.completion["runtime_measurements"]:
            if accepted["model"] == model and accepted["role"] == "discovery":
                accepted["execution_receipt_sha256"] = replay.qc.digest(outer_path)
        for role in receiving.ROLES:
            review = folder / f"{role}.review.tsv"
            self.kv(
                review,
                {
                    "contract_id": inference.CONTRACT,
                    "status": f"independent_{role}_export_accepted",
                    "n1_sha256": entry["n1_sha256"],
                    "admission_sha256": entry["admission_sha256"],
                    f"{role}_receipt_sha256": replay.qc.digest(
                        folder / role / role / "receipt.tsv"
                    ),
                    "selection_sha256": replay.qc.digest(selection),
                },
            )
            item[f"{role}_review"] = self.pin(review)
            entry[f"{role}_review"] = review
            shutil.copytree(folder / role, self.output / f"{model}-{role}")
        transfer = folder / "transfer"
        families = {}
        for family in receiving.FAMILIES:
            rows, summary = replay.transfer.transfer_family(
                inference.fit_rows(folder / "discovery/discovery" / f"{family}.tsv"),
                inference.fit_rows(folder / "replication/replication" / f"{family}.tsv"),
                ["cg00000001"],
            )
            families[family] = summary
            stream = io.StringIO(newline="")
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(receiving.TRANSFER_COLUMNS)
            writer.writerows(rows)
            self.write(transfer / f"{family}-transfer.tsv", stream.getvalue())
            self.completion["transfer_cells"].append(
                {"model": model, "observation_family": family, **families[family]}
            )
        self.write(
            transfer / "receipt.local.json",
            {
                "model": model,
                "status": "completed_pending_independent_summary_review",
                "families": families,
                "output_sha256": self.file_pins(transfer),
            },
        )
        item.update(
            {
                "transfer_root": str(transfer),
                "transfer_receipt_sha256": replay.qc.digest(transfer / "receipt.local.json"),
            }
        )
        transfer_review = folder / "transfer.review.json"
        self.write(
            transfer_review,
            {
                "schema_version": 1,
                "model": model,
                "source_commit": self.completion["source_commit"],
                "scope": "independent_summary_arithmetic_no_new_models_or_biological_tests",
                "status": "independent_transfer_summary_accepted",
                "absolute_arithmetic_bound": 1e-12,
                "new_models_fitted": False,
                "empirical_bayes_priors_reestimated": False,
                "all_selected_rows_received": True,
                "literal_copied_fields_and_selection_order_exact": True,
                "transfer_receipt_sha256": item["transfer_receipt_sha256"],
                "families": {
                    family: {"status": "passed", "summary": summary}
                    for family, summary in families.items()
                },
            },
        )
        item["transfer_review"] = self.pin(transfer_review)
        self.completion["transfer_receipts"].append(
            {
                "model": model,
                "evidence_name": transfer_review.name,
                "sha256": item["transfer_review"]["sha256"],
            }
        )
        entry["transfer_root"] = transfer
        shutil.copytree(transfer, self.output / f"{model}-transfer")
        self.models.append(item)
        self.entries.append(entry)
        for path in folder.rglob("*"):
            if path.is_file():
                self.pins[path] = replay.qc.digest(path)
        for path in self.output.rglob("*"):
            path.chmod(0o700 if path.is_dir() else 0o600)

    def seal(self, **kwargs):
        return receiving.seal(
            self.root,
            self.output,
            self.inventory,
            inventory_sha256=self.inventory_pin,
            run_id="synthetic-replay",
            **kwargs,
        )

    def read_manifest(self):
        return json.loads((self.output / "output-manifest.json").read_text())

    def rehash(self, manifest):
        manifest["objects"] = [
            batch.file_pin(self.output, path.relative_to(self.output).as_posix())
            for path in sorted(self.output.rglob("*"))
            if path.is_file() and path.name != "output-manifest.json"
        ]
        self.write(self.output / "output-manifest.json", manifest)

    def test_full_manifest_readback_is_portable_private_and_not_new_admission(self):
        result = self.seal()
        self.assertEqual(result["status"], "passed")
        self.assertTrue(result["benchmark_result_eligible"])
        self.assertFalse(result["scientific_admission"])
        self.assertFalse(result["batch_inference_eligible"])
        self.assertIsNone(result["execution_graph_revision"])
        self.assertEqual([len(study["estimates"]) for study in result["studies"]], [6, 6])
        self.assertFalse(any(Path(row["path"]).name == "M.tsv" for row in result["objects"]))
        self.assertTrue(
            all(
                f"replay-context/{model}/transfer.review.json"
                in {row["path"] for row in result["objects"]}
                for model in replay.MODELS
            )
        )
        self.assertEqual((self.output / "output-manifest.json").stat().st_mode & 0o777, 0o600)
        other = self.root / "other/data/silver/copied-replay"
        shutil.copytree(self.output, other)
        shutil.rmtree(self.root / "original")
        self.inventory.unlink()
        self.assertEqual(receiving.verify(other, result, root=self.root / "other"), result)

    def bind_reviewed_representation_fixture(self):
        item = self.models[0]
        review_path = Path(item["transfer_review"]["path"])
        review = json.loads(review_path.read_text())
        summary = review["families"]["primary"]["summary"]
        summary["direction_agreement"] = math.nextafter(summary["direction_agreement"], 0.0)
        self.write(review_path, review)
        item["transfer_review"] = self.pin(review_path)
        self.completion["transfer_receipts"][0]["sha256"] = item["transfer_review"]["sha256"]
        self.completion["transfer_cells"][0].update(summary)
        completion_path = self.root / replay.COMPLETION
        self.write(completion_path, self.completion)
        completion_pin = replay.qc.digest(completion_path)
        self.enterContext(patch.object(replay, "COMPLETION_SHA256", completion_pin))
        self.write(self.inventory, self.document)
        self.inventory_pin = replay.qc.digest(self.inventory)
        self.pins.update(
            {
                review_path: replay.qc.digest(review_path),
                completion_path: completion_pin,
                self.inventory: self.inventory_pin,
            }
        )
        self.receipt.update(
            inventory_sha256=self.inventory_pin, accepted_completion_sha256=completion_pin
        )
        self.write(self.output / "replay.local.json", self.receipt)

    def test_portable_readback_preserves_reviewed_and_producer_summary_representations(self):
        self.bind_reviewed_representation_fixture()
        result = self.seal()
        self.assertEqual(result["status"], "passed")
        shutil.rmtree(self.root / "original")
        self.inventory.unlink()
        self.assertEqual(receiving.verify(self.output, result, root=self.root), result)

    def test_missing_review_cannot_receive_different_producer_summary(self):
        self.bind_reviewed_representation_fixture()
        del self.document["models"][0]["transfer_review"]
        self.write(self.inventory, self.document)
        self.inventory_pin = replay.qc.digest(self.inventory)
        self.pins[self.inventory] = self.inventory_pin
        self.receipt["inventory_sha256"] = self.inventory_pin
        self.write(self.output / "replay.local.json", self.receipt)
        result = self.seal()
        self.assertEqual(result["status"], "failed")
        self.assertIn("complete_replay_receiving_failed", result["replay"]["reason_codes"])

    def test_legacy_v1_exact_summaries_still_receive_and_read_back(self):
        for item in self.document["models"]:
            del item["transfer_review"]
        self.write(self.inventory, self.document)
        self.inventory_pin = replay.qc.digest(self.inventory)
        self.pins[self.inventory] = self.inventory_pin
        self.receipt["inventory_sha256"] = self.inventory_pin
        self.write(self.output / "replay.local.json", self.receipt)
        result = self.seal()
        self.assertEqual(self.document["schema_version"], 1)
        self.assertEqual(result["status"], "passed")
        self.assertFalse(
            any(row["path"].endswith("transfer.review.json") for row in result["objects"])
        )
        shutil.rmtree(self.root / "original")
        self.inventory.unlink()
        self.assertEqual(receiving.verify(self.output, result, root=self.root), result)

    def test_failed_and_held_attempts_are_sealed_without_original_contracts(self):
        for status in ("failed", "held"):
            with self.subTest(status=status):
                output = self.output.with_name(status)
                output.mkdir(mode=0o700)
                receipt = {
                    **self.receipt,
                    "status": status,
                    "reason": "invented_failure",
                    "attempts": [],
                }
                self.write(output / "replay.local.json", receipt)
                self.write(output / "partial.log", "partial private attempt\n")
                result = receiving.seal(
                    self.root,
                    output,
                    self.root / "absent.json",
                    inventory_sha256=self.inventory_pin,
                    run_id=status,
                )
                self.assertEqual(result["status"], status)
                self.assertFalse(result["benchmark_result_eligible"])
                self.assertEqual([row["estimates"] for row in result["studies"]], [[], []])
                self.assertIn("partial.log", {row["path"] for row in result["objects"]})
        self.inventory_receiver.assert_not_called()

    def test_declared_pass_with_missing_native_family_becomes_failed(self):
        (self.output / "primary-discovery/discovery/sensitivity.tsv").unlink()
        result = self.seal()
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["benchmark_result_eligible"])
        self.assertEqual(result["replay"]["observed_status"], "passed")
        self.assertIn("complete_replay_receiving_failed", result["replay"]["reason_codes"])

    def test_changed_complete_family_still_fails_after_all_local_hashes_are_updated(self):
        result = self.seal()
        native = self.output / "primary-discovery/discovery"
        self.write(
            native / "primary.tsv",
            (native / "primary.tsv").read_text().replace("\t1\t0.1", "\t1.1\t0.1"),
        )
        wrapper_path = native.parent / "receipt.local.json"
        wrapper = json.loads(wrapper_path.read_text())
        wrapper["studies"][0]["output_sha256"]["primary.tsv"] = replay.qc.digest(
            native / "primary.tsv"
        )
        self.write(wrapper_path, wrapper)
        receipt = json.loads((self.output / "replay.local.json").read_text())
        receipt["attempts"][0]["receipt_sha256"] = replay.qc.digest(wrapper_path)
        self.write(self.output / "replay.local.json", receipt)
        result["replay"]["receipt_sha256"] = replay.qc.digest(self.output / "replay.local.json")
        self.rehash(result)
        with self.assertRaisesRegex(ValueError, "retained numerical"):
            receiving.verify(self.output, result, root=self.root)

    def test_accepted_anchor_cannot_be_changed_by_rehashing_the_bundle(self):
        result = self.seal()
        target = self.output / "replay-context/accepted-completion.json"
        document = json.loads(target.read_text())
        document["protocol_sha256"] = "5" * 64
        self.write(target, document)
        self.rehash(result)
        with self.assertRaisesRegex(ValueError, "accepted completion"):
            receiving.verify(self.output, result, root=self.root)

    def test_complete_attempt_order_and_all_families_are_required(self):
        self.receipt["attempts"] = self.receipt["attempts"][:-1]
        self.write(self.output / "replay.local.json", self.receipt)
        result = self.seal()
        self.assertEqual(result["status"], "failed")

    def test_no_overwrite_unknown_file_or_permissive_readback(self):
        result = self.seal()
        with self.assertRaisesRegex(ValueError, "already sealed"):
            self.seal()
        extra = self.output / "unexpected.txt"
        self.write(extra, "unexpected\n")
        with self.assertRaisesRegex(ValueError, "inventory differs"):
            receiving.verify(self.output, result, root=self.root)
        extra.unlink()
        (self.output / "replay.local.json").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "permissions"):
            receiving.verify(self.output, result, root=self.root)

    def test_hosted_and_nonprivate_paths_reject_before_receiving(self):
        with patch.dict(
            os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
        ):
            with self.assertRaises(ValueError):
                self.seal()
        with self.assertRaises(ValueError):
            receiving.seal(
                self.root,
                self.root / "public",
                self.inventory,
                inventory_sha256=self.inventory_pin,
                run_id="no-public",
            )
        self.inventory_receiver.assert_not_called()

    def test_private_result_cannot_claim_new_admission_or_graph_execution(self):
        result = self.seal()
        for key, value in (
            ("scientific_admission", True),
            ("batch_inference_eligible", True),
            ("execution_graph_revision", "7" * 64),
        ):
            with self.subTest(key=key):
                changed = copy.deepcopy(result)
                changed[key] = value
                with self.assertRaisesRegex(ValueError, "promote scientific"):
                    receiving.verify(self.output, changed, root=self.root)

    def test_source_change_rejects_before_manifest_is_written(self):
        with patch.object(
            batch,
            "source_identity",
            side_effect=[self.source, {**self.source, "revision": "f" * 40}],
        ):
            with self.assertRaisesRegex(ValueError, "source changed"):
                self.seal()
        self.assertFalse((self.output / "output-manifest.json").exists())

    def test_frozen_graph_is_bound_as_preparation_context_only(self):
        import studies_orchestrator as orchestration

        frozen = {
            "source_revision": self.source["revision"],
            "evidence_graph": {"graph_revision": "9" * 64},
        }
        frozen["freeze_id"] = ep.digest(ep.canonical(frozen))
        path = self.root / "frozen.json"
        self.write(path, frozen)
        with patch.object(orchestration, "verify_freeze") as check:
            result = self.seal(
                frozen_inventory=path, frozen_inventory_sha256=replay.qc.digest(path)
            )
        check.assert_called_once_with(self.root, frozen)
        self.assertEqual(result["graph_revision"], "9" * 64)
        self.assertIsNone(result["execution_graph_revision"])
        self.assertEqual(
            result["replay"]["graph_role"], "preparation_context_only_not_historical_execution"
        )
        altered = copy.deepcopy(result)
        altered["graph_revision"] = "8" * 64
        with self.assertRaisesRegex(ValueError, "graph context"):
            receiving.verify(self.output, altered, root=self.root)

    def test_independent_frozen_inventory_pin_is_required(self):
        path = self.root / "frozen.json"
        self.write(path, {"invented": True})
        with self.assertRaisesRegex(ValueError, "hash required"):
            self.seal(frozen_inventory=path)
        with self.assertRaisesRegex(ValueError, "without inventory"):
            self.seal(frozen_inventory_sha256="9" * 64)
        with self.assertRaisesRegex(ValueError, "checksum differs"):
            self.seal(frozen_inventory=path, frozen_inventory_sha256="9" * 64)

    def test_failed_replay_retains_an_unparsable_inventory_without_promoting_it(self):
        self.receipt.update(status="failed", reason="invalid_input")
        self.write(self.output / "replay.local.json", self.receipt)
        self.write(self.inventory, "unparseable failed input\n")
        result = self.seal()
        self.assertEqual(result["status"], "failed")
        self.assertEqual(
            (self.output / "replay-context/inventory.json").read_text(),
            "unparseable failed input\n",
        )
        self.inventory_receiver.assert_not_called()

    def test_rehashed_independent_review_and_transfer_changes_are_rejected(self):
        result = self.seal()
        for relative, message in (
            ("replay-context/primary/discovery.review.tsv", "independent receiving"),
            ("primary-transfer/primary-transfer.tsv", "retained transfer"),
            ("replay-context/primary/discovery.wrapper.json", "accepted wrapper"),
            ("replay-context/primary/transfer.review.json", "review is not the accepted benchmark"),
        ):
            with self.subTest(relative=relative):
                target = self.output / relative
                original = target.read_text()
                self.write(target, original + "\n")
                self.rehash(result)
                with self.assertRaisesRegex(ValueError, message):
                    receiving.verify(self.output, result, root=self.root)
                self.write(target, original)
                self.rehash(result)

    def test_private_index_requires_explicit_private_root_and_publication_stays_blocked(self):
        result = self.seal()
        private_index = self.root / "data/silver/replay-index.json"
        with self.assertRaises(ValueError):
            batch.build_index([self.output], private_index)
        index = batch.build_index([self.output], private_index, private_root=self.root)
        self.assertEqual(len(index["runs"]), 1)
        self.assertEqual(index["runs"][0]["eligible_studies"], [])
        self.assertTrue(result["benchmark_result_eligible"])
        with self.assertRaises(ValueError):
            batch.build_index(
                [self.output], self.root / "public-index.json", private_root=self.root
            )
        with self.assertRaises(ValueError):
            batch.stage_approved(
                self.output, self.root / "approval.json", self.root / "release.json"
            )

    def test_linked_entry_and_oversize_contract_are_rejected(self):
        link = self.output / "link.txt"
        link.symlink_to(self.inventory)
        with self.assertRaisesRegex(ValueError, "linked"):
            self.seal()
        link.unlink()
        self.write(self.entries[0]["admission"], "x" * (ep.MAX_JSON + 1))
        result = self.seal()
        self.assertEqual(result["status"], "failed")

    def test_original_inventory_and_runtime_proof_cannot_be_replaced(self):
        result = self.seal()
        target = self.output / "replay-context/inventory.json"
        document = json.loads(target.read_text())
        document["models"][0]["rscript"]["sha256"] = "6" * 64
        self.write(target, document)
        self.rehash(result)
        with self.assertRaisesRegex(ValueError, "reviewed inventory"):
            receiving.verify(self.output, result, root=self.root)

    def test_new_resource_measurements_are_retained_without_requiring_old_times(self):
        folder = self.output / "primary-discovery"
        native = folder / "discovery"
        resources = inference.read_kv(native / "resources.tsv")
        resources.update(peak_rss_kib="456", entry_elapsed_seconds="2.5")
        self.kv(native / "resources.tsv", resources)
        receipt = inference.read_kv(native / "receipt.tsv")
        receipt["resources.tsv_sha256"] = replay.qc.digest(native / "resources.tsv")
        self.kv(native / "receipt.tsv", receipt)
        selection = inference.read_kv(folder / "discovery-selection.tsv")
        selection["discovery_receipt_sha256"] = replay.qc.digest(native / "receipt.tsv")
        self.kv(folder / "discovery-selection.tsv", selection)
        wrapper = json.loads((folder / "receipt.local.json").read_text())
        wrapper["studies"][0]["output_sha256"] = self.file_pins(native)
        wrapper["discovery_selection_sha256"] = replay.qc.digest(folder / "discovery-selection.tsv")
        self.write(folder / "receipt.local.json", wrapper)
        self.receipt["attempts"][0]["receipt_sha256"] = replay.qc.digest(
            folder / "receipt.local.json"
        )
        self.write(self.output / "replay.local.json", self.receipt)
        result = self.seal()
        self.assertEqual(result["status"], "passed")
        recorded = next(
            row
            for row in result["objects"]
            if row["path"] == "primary-discovery/discovery/resources.tsv"
        )
        self.assertEqual(recorded["sha256"], replay.qc.digest(native / "resources.tsv"))

    def test_transfer_cannot_be_replaced_even_with_rehashed_inventory_and_receipts(self):
        result = self.seal()
        name = "primary-transfer.tsv"
        target = self.output / "primary-transfer" / name
        self.write(target, target.read_text().replace("same", "opposite"))
        for relative in (
            "primary-transfer/receipt.local.json",
            "replay-context/primary/transfer.wrapper.json",
        ):
            path = self.output / relative
            value = json.loads(path.read_text())
            value["output_sha256"][name] = replay.qc.digest(target)
            self.write(path, value)
        inventory_path = self.output / "replay-context/inventory.json"
        inventory = json.loads(inventory_path.read_text())
        inventory["models"][0]["transfer_receipt_sha256"] = replay.qc.digest(
            self.output / "replay-context/primary/transfer.wrapper.json"
        )
        self.write(inventory_path, inventory)
        result["input_inventory_sha256"] = replay.qc.digest(inventory_path)
        receipt_path = self.output / "replay.local.json"
        receipt = json.loads(receipt_path.read_text())
        receipt["inventory_sha256"] = result["input_inventory_sha256"]
        receipt["attempts"][6]["receipt_sha256"] = replay.qc.digest(
            self.output / "primary-transfer/receipt.local.json"
        )
        self.write(receipt_path, receipt)
        result["replay"]["receipt_sha256"] = replay.qc.digest(receipt_path)
        self.rehash(result)
        with self.assertRaisesRegex(ValueError, "accepted transfer producer receipt differs"):
            receiving.verify(self.output, result, root=self.root)

    def test_missing_optional_graph_is_preserved_as_unexecuted_context(self):
        import studies_orchestrator as orchestration

        frozen = {"source_revision": self.source["revision"], "evidence_graph": None}
        frozen["freeze_id"] = ep.digest(ep.canonical(frozen))
        path = self.root / "frozen.json"
        self.write(path, frozen)
        with patch.object(orchestration, "verify_freeze"):
            result = self.seal(
                frozen_inventory=path, frozen_inventory_sha256=replay.qc.digest(path)
            )
        self.assertIsNone(result["graph_revision"])
        self.assertIsNone(result["execution_graph_revision"])
        self.assertEqual(result["status"], "passed")

    def rebind_native(self, result, folder):
        native = folder / "discovery"
        receipt = inference.read_kv(native / "receipt.tsv")
        for name in (*receiving.NUMERICAL, "resources.tsv"):
            receipt[f"{name}_sha256"] = replay.qc.digest(native / name)
        self.kv(native / "receipt.tsv", receipt)
        selected = inference.read_kv(folder / "discovery-selection.tsv")
        selected["discovery_receipt_sha256"] = replay.qc.digest(native / "receipt.tsv")
        self.kv(folder / "discovery-selection.tsv", selected)
        wrapper = json.loads((folder / "receipt.local.json").read_text())
        wrapper["studies"][0]["output_sha256"] = self.file_pins(native)
        wrapper["discovery_selection_sha256"] = replay.qc.digest(folder / "discovery-selection.tsv")
        self.write(folder / "receipt.local.json", wrapper)
        receipt_path = self.output / "replay.local.json"
        replay_receipt = json.loads(receipt_path.read_text())
        replay_receipt["attempts"][0]["receipt_sha256"] = replay.qc.digest(
            folder / "receipt.local.json"
        )
        self.write(receipt_path, replay_receipt)
        result["replay"]["receipt_sha256"] = replay.qc.digest(receipt_path)
        self.rehash(result)

    def test_rehashed_native_feature_count_cannot_disagree_with_accepted_complete_family(self):
        result = self.seal()
        folder = self.output / "primary-discovery"
        path = folder / "discovery/receipt.tsv"
        receipt = inference.read_kv(path)
        receipt["primary_features"] = "0"
        self.kv(path, receipt)
        self.rebind_native(result, folder)
        with self.assertRaisesRegex(ValueError, "full-family feature count"):
            receiving.verify(self.output, result, root=self.root)

    def test_rehashed_resource_observation_still_requires_original_field_semantics(self):
        result = self.seal()
        folder = self.output / "primary-discovery"
        path = folder / "discovery/resources.tsv"
        original = inference.read_kv(path)
        for field, value in (
            ("scope", "wrong_scope"),
            ("source", "wrong_source"),
            ("peak_rss_kib", "-1"),
            ("entry_elapsed_seconds", "nan"),
            ("entry_elapsed_seconds", "-0.1"),
        ):
            with self.subTest(field=field, value=value):
                self.kv(path, {**original, field: value})
                self.rebind_native(result, folder)
                with self.assertRaisesRegex(ValueError, "resource observation"):
                    receiving.verify(self.output, result, root=self.root)
        self.kv(path, {**original, "peak_rss_kib": "unknown"})
        self.rebind_native(result, folder)
        self.assertEqual(receiving.verify(self.output, result, root=self.root), result)

    def test_oversized_failed_inventory_does_not_block_sealing_the_failed_attempt(self):
        self.receipt.update(status="held", reason="invalid_input")
        self.write(self.output / "replay.local.json", self.receipt)
        self.write(self.inventory, "x" * (ep.MAX_JSON + 1))
        actual_pin = replay.qc.digest(self.inventory)
        result = self.seal()
        self.assertEqual(result["status"], "held")
        self.assertFalse(result["benchmark_result_eligible"])
        self.assertIn("failed_inventory_exceeds_metadata_bound", result["replay"]["reason_codes"])
        self.assertEqual(
            result["replay"]["inventory_observation"],
            {
                "status": "external_reference_only_oversized_failed_input",
                "path": str(self.inventory),
                "size_bytes": ep.MAX_JSON + 1,
                "sha256": actual_pin,
                "copied": False,
            },
        )
        self.assertNotIn(
            "replay-context/inventory.json", {row["path"] for row in result["objects"]}
        )
        self.inventory.unlink()
        self.assertEqual(receiving.verify(self.output, result, root=self.root), result)


if __name__ == "__main__":
    unittest.main()
