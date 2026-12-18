"""Replay the retained private CpG benchmark without creating scientific admission.

The reviewed inventory is a locator for existing private evidence, never a source
of commands or a replacement for the frozen admission/N1 contracts. Resource and
elapsed-time receipts are retained but not expected to be byte-identical. Every
full numerical family, eligibility audit, selected list and native session must
be identical.
The accepted outer execution record binds its separate wrapper receipt, which
binds the native outputs. Each model therefore supplies pinned discovery and
replication execution-record locators as well as the retained output roots.
Runtime/path rebinding still requires independent receiving; this adapter does
not rewrite records or substitute successor admission/N1 pins for old results.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import cohort_inference as inference
import cohort_native_qc as qc
import cohort_transfer as transfer
import experiment_pipeline as strict

Record = dict[str, Any]
MODELS = ("primary", "array_row", "array_row_column")
COMPLETION = "research/qualification/kabuki-cpg-completion-2026-12-10.json"
COMPLETION_SHA256 = "ac79f9c9486bad98ccb956e7e3f1f68529e8ae8dfb6118cfccede987ade6fa89"
SCOPE = "retained_kabuki_cpg_benchmark_replay"
MODEL_KEYS = {
    "model",
    "admission",
    "n1_sha256",
    "rscript",
    "discovery_root",
    "discovery_execution",
    "discovery_review",
    "replication_root",
    "replication_execution",
    "replication_review",
    "transfer_root",
    "transfer_receipt_sha256",
}


def _pin(value: object) -> tuple[Path, str]:
    item = strict.mapping(value, {"path", "sha256"})
    path = Path(strict.text(item["path"]))
    expected = strict.sha(item["sha256"])
    strict.require(path.is_absolute(), "private evidence requires an absolute path")
    strict.require(qc.digest(path) == expected, "private evidence hash differs")
    return path, expected


def _directory(value: object) -> Path:
    path = Path(strict.text(value))
    strict.require(
        path.is_absolute() and path.resolve(strict=True) == path and path.is_dir(),
        "retained directory must be ordinary and absolute",
    )
    return path


def _completion(root: Path) -> Record:
    path = strict.regular(root, COMPLETION)
    strict.require(qc.digest(path) == COMPLETION_SHA256, "accepted benchmark receipt changed")
    return strict.load(path)[0]


def _inventory(root: Path, path: Path, expected: str) -> tuple[list[Record], dict[Path, str]]:
    strict.require(qc.digest(path) == strict.sha(expected), "reviewed replay inventory differs")
    data = strict.mapping(
        strict.load(path)[0], {"schema_version", "scope", "global_discovery_gate", "models"}
    )
    strict.require(
        type(data["schema_version"]) is int
        and data["schema_version"] == 1
        and data["scope"] == SCOPE,
        "unsupported replay inventory",
    )
    models = [strict.mapping(item, MODEL_KEYS) for item in strict.sequence(data["models"])]
    strict.require([item["model"] for item in models] == list(MODELS), "all three models required")
    completion = _completion(root)
    pins = {path: expected, root / COMPLETION: COMPLETION_SHA256}
    global_gate, global_gate_pin = _pin(data["global_discovery_gate"])
    strict.require(
        global_gate_pin == completion["all_six_discovery_gate_sha256"],
        "retained independent all-six discovery gate differs",
    )
    pins[global_gate] = global_gate_pin
    prepared: list[Record] = []
    for item in models:
        model = strict.text(item["model"])
        admission, admission_pin = _pin(item["admission"])
        launcher, launcher_pin = _pin(item["rscript"])
        n1_pin = strict.sha(item["n1_sha256"])
        n1, _, bound = inference.contracts(
            admission, admission_sha256=admission_pin, n1_sha256=n1_pin
        )
        strict.require(
            n1["model"] == model
            and n1["protocol_sha256"] == completion["protocol_sha256"]
            and n1["rscript_sha256"] == launcher_pin,
            "model, protocol or frozen native runtime differs",
        )
        pins.update(bound)
        pins[launcher] = launcher_pin
        entry: Record = {
            "model": model,
            "admission": admission,
            "admission_sha256": admission_pin,
            "n1_sha256": n1_pin,
            "rscript": str(launcher),
            "n1": n1,
        }
        for role in ("discovery", "replication"):
            retained = _directory(item[f"{role}_root"])
            outer, outer_pin = _pin(item[f"{role}_execution"])
            accepted = next(
                row
                for row in completion["runtime_measurements"]
                if row["model"] == model and row["role"] == role
            )
            strict.require(
                outer_pin == accepted["execution_receipt_sha256"],
                "retained execution is not accepted",
            )
            pins[outer] = outer_pin
            execution = strict.load(outer)[0]
            strict.require(
                type(execution.get("schema_version")) is int
                and execution["schema_version"] == 1
                and execution["model"] == model
                and execution["role"] == role
                and execution["status"] == "completed_pending_independent_receiving"
                and execution["source_commit"] == completion["source_commit"]
                and execution["source_tree"] == completion["source_tree"]
                and strict.mapping(execution["admission"])["sha256"] == admission_pin
                and strict.mapping(execution["n1"])["sha256"] == n1_pin
                and execution["scientific_choices_changed"] is False
                and execution["outer_bindings_rechecked_after_execution"] is True
                and execution["wrapper_status"] == "completed_pending_independent_export_receiving",
                "retained execution contract differs",
            )
            wrapper = retained / "receipt.local.json"
            pins[wrapper] = strict.sha(execution["wrapper_receipt_sha256"])
            strict.require(
                qc.digest(wrapper) == pins[wrapper], "accepted execution wrapper differs"
            )
            original = strict.load(wrapper)[0]
            strict.require(
                original["model"] == model
                and original["role"] == role
                and original["status"] == "completed_pending_independent_export_receiving",
                "retained execution scope differs",
            )
            observed = inference.receive_native(retained / role, role, n1, admission_pin, n1_pin)
            pins.update(
                {retained / role / name: pin for name, pin in observed["output_sha256"].items()}
            )
            original_studies = strict.sequence(original["studies"])
            strict.require(
                len(original_studies) == 1
                and strict.mapping(original_studies[0])["output_sha256"]
                == observed["output_sha256"],
                "accepted execution does not bind retained outputs",
            )
            review, review_pin = _pin(item[f"{role}_review"])
            pins[review] = review_pin
            entry[f"{role}_root"], entry[f"{role}_review"] = retained, review
        selection = entry["discovery_root"] / "discovery-selection.tsv"
        pins.update(
            inference.discovery_receiving(
                selection, entry["discovery_review"], n1, n1_pin, admission_pin
            )
        )
        entry["selection"] = selection
        retained_transfer = _directory(item["transfer_root"])
        original_transfer = retained_transfer / "receipt.local.json"
        pins[original_transfer] = strict.sha(item["transfer_receipt_sha256"])
        strict.require(
            qc.digest(original_transfer) == pins[original_transfer],
            "retained transfer receipt differs",
        )
        expected_transfer: Record = strict.load(original_transfer)[0]
        strict.require(
            expected_transfer["model"] == model
            and expected_transfer["status"] == "completed_pending_independent_summary_review",
            "retained transfer scope differs",
        )
        for family in transfer.FAMILIES:
            accepted_family = next(
                row
                for row in completion["transfer_cells"]
                if row["model"] == model and row["observation_family"] == family
            )
            strict.require(
                expected_transfer["families"][family]
                == {
                    key: value
                    for key, value in accepted_family.items()
                    if key not in {"model", "observation_family"}
                },
                "retained transfer summary is not the accepted benchmark",
            )
            name = f"{family}-transfer.tsv"
            pins[retained_transfer / name] = expected_transfer["output_sha256"][name]
        entry["transfer_root"] = retained_transfer
        entry["transfer_families"] = expected_transfer["families"]
        prepared.append(entry)
    _unchanged(pins)
    return prepared, pins


def _unchanged(pins: dict[Path, str]) -> None:
    strict.require(
        all(qc.digest(path) == expected for path, expected in pins.items()),
        "frozen replay evidence changed",
    )


def receive_inventory(
    root: Path, path: Path, expected: str
) -> tuple[list[Record], dict[Path, str]]:
    """Receive original accepted replay bindings without executing native fits."""
    return _inventory(root, path, expected)


def verify_bindings(pins: dict[Path, str]) -> None:
    """Recheck the unchanged inputs shared by replay and private output receiving."""
    _unchanged(pins)


def _identical(actual: Path, retained: Path) -> None:
    strict.require(qc.digest(actual) == qc.digest(retained), "retained benchmark bytes differ")


def _fresh_outputs(output: Path) -> dict[Path, str]:
    """Bind all fresh retained bytes, including receipts, between later stages."""
    return {path: qc.digest(path) for path in output.rglob("*") if path.is_file()}


def _fit(root: Path, entry: Record, role: str, output: Path) -> tuple[Record, dict[Path, str]]:
    kwargs: Record = {}
    if role == "replication":
        kwargs = {
            "discovery_freeze": entry["selection"],
            "independent_receiving": entry["discovery_review"],
        }
    result = inference.run(
        root,
        entry["admission"],
        output,
        entry["rscript"],
        role,
        admission_sha256=entry["admission_sha256"],
        n1_sha256=entry["n1_sha256"],
        **kwargs,
    )
    strict.require(
        result["status"] == "completed_pending_independent_export_receiving",
        "native benchmark replay failed",
    )
    fresh = _fresh_outputs(output)
    retained = entry[f"{role}_root"]
    for name in ("primary.tsv", "sensitivity.tsv", "audit.tsv", "session-info.txt"):
        _identical(output / role / name, retained / role / name)
    if role == "discovery":
        for family in transfer.FAMILIES:
            name = f"discovery-{family}-selected.tsv"
            _identical(output / name, retained / name)
    _unchanged(fresh)
    return (
        {
            "model": entry["model"],
            "role": role,
            "status": "retained_full_tables_identical",
            "receipt_sha256": fresh[output / "receipt.local.json"],
        },
        fresh,
    )


def run(root: Path, inventory: Path, output: Path, *, inventory_sha256: str) -> Record:
    """Run fresh fits, then retained accepted transfer, entirely in the private lane.

    This reuses the original independent acceptance only for byte-identical
    results and unchanged selections. It does not issue new review/admission
    records. Cross-disease execution still needs its own independent gates.
    """
    qc.execution_route()
    root, inventory, output = root.resolve(), inventory.absolute(), output.absolute()
    strict.require(
        output.resolve() == output
        and output.is_relative_to(root / "data/silver")
        and output != root / "data/silver",
        "benchmark output must be below private data/silver",
    )
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    receipt: Record = {
        "schema_version": 1,
        "scope": SCOPE,
        "status": "held",
        "reason": "private_replay_preflight_incomplete",
        "inventory_sha256": inventory_sha256,
        "accepted_completion_sha256": COMPLETION_SHA256,
        "comparison": "exact_full_numerical_families_audits_and_selections",
        "new_independent_review": False,
        "cross_disease_admitted": False,
        "publication": False,
        "attempts": [],
    }
    started = False
    try:
        entries, pins = _inventory(root, inventory, inventory_sha256)
        for role in ("discovery", "replication"):
            # All three complete discovery fits precede every replication fit.
            for entry in entries:
                _unchanged(pins)
                started = True
                receipt.update(status="failed", reason="benchmark_replay_incomplete")
                attempt, fresh = _fit(root, entry, role, output / f"{entry['model']}-{role}")
                pins.update(fresh)
                receipt["attempts"].append(attempt)
        for entry in entries:
            _unchanged(pins)
            target = output / f"{entry['model']}-transfer"
            result = transfer.run(
                root,
                entry["admission"],
                entry["selection"],
                entry["discovery_review"],
                entry["replication_root"] / "replication",
                entry["replication_review"],
                target,
                admission_sha256=entry["admission_sha256"],
                n1_sha256=entry["n1_sha256"],
            )
            fresh = _fresh_outputs(target)
            strict.require(
                result["status"] == "completed_pending_independent_summary_review"
                and result["families"] == entry["transfer_families"],
                "retained transfer replay differs",
            )
            for family in transfer.FAMILIES:
                name = f"{family}-transfer.tsv"
                _identical(target / name, entry["transfer_root"] / name)
            pins.update(fresh)
            receipt["attempts"].append(
                {
                    "model": entry["model"],
                    "role": "transfer",
                    "status": "retained_full_tables_identical",
                    "receipt_sha256": qc.digest(target / "receipt.local.json"),
                }
            )
        _unchanged(pins)
        receipt.update(status="passed", reason="accepted_benchmark_reproduced")
    except (OSError, ValueError, KeyError, TypeError, StopIteration, csv.Error) as error:
        receipt.update(
            status="failed" if started else "held",
            reason="benchmark_replay_mismatch_or_failure"
            if started
            else "private_replay_inputs_held",
            error_type=type(error).__name__,
            error=str(error),
        )
    finally:
        qc.private_json(output / "replay.local.json", receipt)
    return receipt
