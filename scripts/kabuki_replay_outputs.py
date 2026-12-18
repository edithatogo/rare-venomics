"""Seal private accepted-benchmark outputs without admitting another analysis.

The public study manifest and index remain separate from this private receiving
route. Original matrices stay external. Bounded copies of accepted contracts
make complete numerical byte comparisons portable after the original device or
its runtime is unavailable. A preparation graph never becomes the provenance of
historical accepted inference.
"""

from __future__ import annotations

import csv
import io
import math
import os
import re
from pathlib import Path
from typing import Any

import cohort_inference as inference
import cohort_native_qc as qc
import cohort_qc_orchestration as preprocessing
import cohort_transfer as transfer
import experiment_pipeline as ep
import kabuki_benchmark_replay as replay

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = "replay-context"
ROLES = ("discovery", "replication")
FAMILIES = ("primary", "sensitivity")
NUMERICAL = ("primary.tsv", "sensitivity.tsv", "audit.tsv", "session-info.txt")
TRANSFER_COLUMNS = (
    "probe",
    "discovery_effect",
    "discovery_ci_lower",
    "discovery_ci_upper",
    "discovery_whole_family_bh",
    "replication_status",
    "replication_effect",
    "replication_ci_lower",
    "replication_ci_upper",
    "replication_p",
    "replication_whole_family_bh",
    "replication_selected_family_bh",
    "direction",
    "selected_family_bh_le_0_05",
)
Record = dict[str, Any]


def require_private_path(root: Path, path: Path) -> Path:
    """Use the existing private execution and ignored-output path boundary."""
    qc.execution_route()
    return preprocessing.private_path(root, path)


def _tree(output: Path) -> list[Path]:
    paths = [output, *sorted(output.rglob("*"))]
    for path in paths:
        ep.require(
            not path.is_symlink() and (path.is_file() or path.is_dir()),
            "private replay contains a linked or nonregular entry",
        )
        ep.require(
            path.stat().st_mode & 0o777 == (0o700 if path.is_dir() else 0o600),
            "private replay permissions differ",
        )
    return [path for path in paths if path.is_file()]


def _json(output: Path, name: str) -> Record:
    return ep.load(ep.regular(output, name))[0]


def _copy(output: Path, name: str, source: Path, expected: str | None = None) -> str:
    """Copy only bounded metadata, exclusively, and retain its original bytes."""
    source = source.absolute()
    ep.require(source.resolve(strict=True) == source and source.is_file(), "invalid proof source")
    ep.require(source.stat().st_size <= ep.MAX_JSON, "proof metadata exceeds bound")
    raw = source.read_bytes()
    if expected is not None:
        ep.require(ep.digest(raw) == ep.sha(expected), "proof source checksum differs")
    target = output / ep.relative(name)
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(raw)
    ep.require(qc.digest(target) == ep.digest(raw), "copied proof checksum differs")
    return name


def _proof(model: str, name: str) -> str:
    return f"{CONTEXT}/{model}/{name}"


def _proofs(output: Path, document: Record, entries: list[Record]) -> None:
    for item, entry in zip(document["models"], entries, strict=True):
        model = entry["model"]
        admission = inference.read_kv(entry["admission"])
        _copy(output, _proof(model, "admission.tsv"), entry["admission"], entry["admission_sha256"])
        _copy(output, _proof(model, "n1.tsv"), Path(admission["n1_path"]), entry["n1_sha256"])
        _copy(output, _proof(model, "selection.tsv"), entry["selection"])
        for role in ROLES:
            locator = item[f"{role}_execution"]
            _copy(
                output,
                _proof(model, f"{role}.execution.json"),
                Path(locator["path"]),
                locator["sha256"],
            )
            _copy(
                output,
                _proof(model, f"{role}.wrapper.json"),
                entry[f"{role}_root"] / "receipt.local.json",
            )
            review = item[f"{role}_review"]
            _copy(
                output, _proof(model, f"{role}.review.tsv"), Path(review["path"]), review["sha256"]
            )
            # Reuse the actual numerical parser before admitting a passed replay.
            inference.receive_native(
                output / f"{model}-{role}" / role,
                role,
                entry["n1"],
                entry["admission_sha256"],
                entry["n1_sha256"],
            )
        _copy(
            output,
            _proof(model, "transfer.wrapper.json"),
            entry["transfer_root"] / "receipt.local.json",
            item["transfer_receipt_sha256"],
        )


def _receipt(output: Path, manifest: Record) -> Record:
    receipt = _json(output, "replay.local.json")
    ep.require(
        receipt.get("schema_version") == 1
        and type(receipt["schema_version"]) is int
        and receipt.get("scope") == replay.SCOPE
        and receipt.get("status") in {"passed", "failed", "held"}
        and receipt.get("accepted_completion_sha256") == replay.COMPLETION_SHA256
        and receipt.get("comparison") == "exact_full_numerical_families_audits_and_selections"
        and all(
            receipt.get(key) is False
            for key in ("new_independent_review", "cross_disease_admitted", "publication")
        ),
        "replay receipt scope differs",
    )
    ep.require(
        manifest["replay"]["receipt_sha256"] == qc.digest(output / "replay.local.json")
        and manifest["replay"]["observed_status"] == receipt["status"]
        and manifest["input_inventory_sha256"] == receipt["inventory_sha256"],
        "replay receipt binding differs",
    )
    return receipt


def _accepted(output: Path, inventory_pin: str) -> tuple[Record, Record]:
    completion_path = ep.regular(output, f"{CONTEXT}/accepted-completion.json")
    ep.require(
        qc.digest(completion_path) == replay.COMPLETION_SHA256, "accepted completion changed"
    )
    completion: Record = ep.load(completion_path)[0]
    inventory_path = ep.regular(output, f"{CONTEXT}/inventory.json")
    ep.require(qc.digest(inventory_path) == ep.sha(inventory_pin), "reviewed inventory changed")
    document: Record = ep.mapping(
        ep.load(inventory_path)[0], {"schema_version", "scope", "global_discovery_gate", "models"}
    )
    ep.require(
        type(document["schema_version"]) is int
        and document["schema_version"] == 1
        and document["scope"] == replay.SCOPE
        and [row["model"] for row in document["models"]] == list(replay.MODELS),
        "replay model inventory differs",
    )
    ep.require(
        qc.digest(ep.regular(output, f"{CONTEXT}/global-discovery-gate.json"))
        == document["global_discovery_gate"]["sha256"]
        == completion["all_six_discovery_gate_sha256"],
        "accepted discovery gate differs",
    )
    return completion, document


def _native(output: Path, completion: Record, item: Record, role: str) -> None:
    model = item["model"]
    accepted = [
        row
        for row in completion["runtime_measurements"]
        if row["model"] == model and row["role"] == role
    ]
    ep.require(len(accepted) == 1, "accepted execution is ambiguous or missing")
    outer_path = ep.regular(output, _proof(model, f"{role}.execution.json"))
    ep.require(
        qc.digest(outer_path)
        == accepted[0]["execution_receipt_sha256"]
        == item[f"{role}_execution"]["sha256"],
        "original execution is not accepted",
    )
    outer: Record = ep.load(outer_path)[0]
    admission_pin, n1_pin = item["admission"]["sha256"], item["n1_sha256"]
    ep.require(
        outer["model"] == model
        and outer["role"] == role
        and outer["source_commit"] == completion["source_commit"]
        and outer["source_tree"] == completion["source_tree"]
        and outer["admission"]["sha256"] == admission_pin
        and outer["n1"]["sha256"] == n1_pin
        and outer["status"] == "completed_pending_independent_receiving"
        and outer["scientific_choices_changed"] is False
        and outer["outer_bindings_rechecked_after_execution"] is True,
        "original execution contract differs",
    )
    original_path = ep.regular(output, _proof(model, f"{role}.wrapper.json"))
    ep.require(
        qc.digest(original_path) == outer["wrapper_receipt_sha256"], "accepted wrapper differs"
    )
    original: Record = ep.load(original_path)[0]
    fresh_root = output / f"{model}-{role}"
    fresh = _json(fresh_root, "receipt.local.json")
    for wrapper in (original, fresh):
        ep.require(
            wrapper["model"] == model
            and wrapper["role"] == role
            and wrapper["status"] == "completed_pending_independent_export_receiving"
            and len(wrapper["studies"]) == 1,
            "native wrapper scope differs",
        )
    expected = original["studies"][0]["output_sha256"]
    received = fresh["studies"][0]["output_sha256"]
    native = fresh_root / role
    ep.require(
        set(received) == set(expected) == {*NUMERICAL, "resources.tsv", "receipt.tsv"},
        "native file family differs",
    )
    ep.require(
        {p.name for p in native.iterdir()} == set(received), "native output inventory differs"
    )
    for name, pin in received.items():
        ep.require(
            qc.digest(ep.regular(native, name)) == ep.sha(pin),
            "fresh native wrapper checksum differs",
        )
    for name in NUMERICAL:
        ep.require(received[name] == expected[name], "full retained numerical bytes differ")
    n1_path = ep.regular(output, _proof(model, "n1.tsv"))
    ep.require(
        qc.digest(n1_path) == n1_pin
        and qc.digest(ep.regular(output, _proof(model, "admission.tsv"))) == admission_pin,
        "original admission or N1 differs",
    )
    n1 = inference.read_kv(n1_path)
    ep.require(
        n1["model"] == model
        and n1["protocol_sha256"] == completion["protocol_sha256"]
        and n1["rscript_sha256"] == item["rscript"]["sha256"],
        "original protocol or runtime differs",
    )
    original_selection = ep.regular(output, _proof(model, "selection.tsv"))
    review_path = ep.regular(output, _proof(model, f"{role}.review.tsv"))
    ep.require(
        qc.digest(review_path) == item[f"{role}_review"]["sha256"],
        "original independent receiving differs",
    )
    review = inference.read_kv(review_path)
    ep.require(
        review["contract_id"] == inference.CONTRACT
        and review["status"] == f"independent_{role}_export_accepted"
        and review["admission_sha256"] == admission_pin
        and review["n1_sha256"] == n1_pin
        and review[f"{role}_receipt_sha256"] == expected["receipt.tsv"]
        and review["selection_sha256"] == qc.digest(original_selection),
        "original independent receiving binding differs",
    )
    receipt = inference.read_kv(native / "receipt.tsv")
    ep.require(
        receipt.keys()
        == {
            "contract_id",
            "status",
            "role",
            "manifest_sha256",
            "admission_sha256",
            "n1_sha256",
            "candidate_sha256",
            "R_version",
            "limma_version",
            "disease_effects_fitted",
            "primary_features",
            "sensitivity_features",
            *(f"{name}_sha256" for name in (*NUMERICAL, "resources.tsv")),
        },
        "native receipt field inventory differs",
    )
    ep.require(
        receipt["contract_id"] == inference.CONTRACT
        and receipt["admission_sha256"] == admission_pin
        and receipt["n1_sha256"] == n1_pin
        and receipt["role"] == role
        and receipt["status"] == "completed"
        and receipt["manifest_sha256"] == n1[f"{role}_manifest_sha256"]
        and receipt["candidate_sha256"] == n1["candidate_sha256"]
        and receipt["R_version"] == n1["R_version"]
        and receipt["limma_version"] == n1["limma_version"]
        and receipt["disease_effects_fitted"] == "true",
        "fresh native admission binding differs",
    )
    for name in (*NUMERICAL, "resources.tsv"):
        ep.require(receipt[f"{name}_sha256"] == received[name], "native receipt checksum differs")
    for family in FAMILIES:
        cells = [
            row
            for row in completion["cells"]
            if row["model"] == model and row["role"] == role and row["observation_family"] == family
        ]
        ep.require(
            len(cells) == 1 and receipt[f"{family}_features"] == str(cells[0]["fitted"]),
            "accepted full-family feature count differs",
        )
    # Preserve the existing native receiver's resource semantics without changing
    # that frozen producer or following its original absolute candidate paths.
    resources = inference.read_kv(
        native / "resources.tsv", {"scope", "peak_rss_kib", "source", "entry_elapsed_seconds"}
    )
    elapsed = float(resources["entry_elapsed_seconds"])
    ep.require(
        resources["scope"] == "native_R_process"
        and resources["source"] == "Linux_proc_self_status_VmHWM"
        and (
            resources["peak_rss_kib"] == "unknown"
            or re.fullmatch(r"[1-9][0-9]*", resources["peak_rss_kib"]) is not None
        )
        and math.isfinite(elapsed)
        and elapsed >= 0,
        "native process resource observation differs",
    )
    if role == "discovery":
        selected = inference.read_kv(original_selection)
        fresh_selection = inference.read_kv(fresh_root / "discovery-selection.tsv")
        ep.require(
            original["discovery_selection_sha256"] == qc.digest(original_selection)
            and fresh["discovery_selection_sha256"]
            == qc.digest(fresh_root / "discovery-selection.tsv")
            and selected["contract_id"] == fresh_selection["contract_id"] == inference.CONTRACT
            and selected["n1_sha256"] == fresh_selection["n1_sha256"] == n1_pin
            and selected["discovery_receipt_sha256"] == expected["receipt.tsv"]
            and fresh_selection["discovery_receipt_sha256"] == received["receipt.tsv"],
            "fresh discovery selection binding differs",
        )
        for family in FAMILIES:
            pin = qc.digest(ep.regular(fresh_root, f"discovery-{family}-selected.tsv"))
            ep.require(
                pin == selected[f"{family}_sha256"] == fresh_selection[f"{family}_sha256"],
                "discovery selected family differs",
            )


def _transfer(output: Path, model: str, family: str, expected_summary: Record) -> None:
    """Reconstruct the fixed transfer export from already anchored full fits."""
    discovery = output / f"{model}-discovery"
    rows, summary = transfer.transfer_family(
        inference.fit_rows(discovery / "discovery" / f"{family}.tsv"),
        inference.fit_rows(output / f"{model}-replication/replication/{family}.tsv"),
        transfer.selected_ids(discovery / f"discovery-{family}-selected.tsv"),
    )
    ep.require(summary == expected_summary, "reconstructed accepted transfer summary differs")
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(TRANSFER_COLUMNS)
    writer.writerows(rows)
    expected = ep.digest(stream.getvalue().encode("utf-8"))
    ep.require(
        qc.digest(ep.regular(output, f"{model}-transfer/{family}-transfer.tsv")) == expected,
        "reconstructed full transfer bytes differ",
    )


def _complete(output: Path, manifest: Record, receipt: Record) -> None:
    ep.require(
        receipt["status"] == "passed" and receipt["reason"] == "accepted_benchmark_reproduced",
        "passed replay required",
    )
    expected_attempts = [(model, role) for role in (*ROLES, "transfer") for model in replay.MODELS]
    ep.require(
        [(row["model"], row["role"]) for row in receipt["attempts"]] == expected_attempts,
        "complete ordered replay attempts required",
    )
    for attempt in receipt["attempts"]:
        folder = f"{attempt['model']}-{attempt['role']}"
        ep.require(
            attempt["status"] == "retained_full_tables_identical"
            and qc.digest(ep.regular(output, f"{folder}/receipt.local.json"))
            == attempt["receipt_sha256"],
            "fresh attempt receipt differs",
        )
    completion, document = _accepted(output, manifest["input_inventory_sha256"])
    for item in document["models"]:
        ep.mapping(item, replay.MODEL_KEYS)
        for role in ROLES:
            _native(output, completion, item, role)
        model = item["model"]
        original_path = ep.regular(output, _proof(model, "transfer.wrapper.json"))
        ep.require(
            qc.digest(original_path) == item["transfer_receipt_sha256"],
            "retained transfer receipt differs",
        )
        original: Record = ep.load(original_path)[0]
        fresh = _json(output, f"{model}-transfer/receipt.local.json")
        expected = {
            row["observation_family"]: {
                key: value
                for key, value in row.items()
                if key not in {"model", "observation_family"}
            }
            for row in completion["transfer_cells"]
            if row["model"] == model
        }
        ep.require(set(expected) == set(FAMILIES), "complete accepted transfer family required")
        for wrapper in (original, fresh):
            ep.require(
                wrapper["model"] == model
                and wrapper["status"] == "completed_pending_independent_summary_review"
                and wrapper["families"] == expected,
                "accepted transfer summary differs",
            )
        for family in FAMILIES:
            name = f"{family}-transfer.tsv"
            pin = qc.digest(ep.regular(output, f"{model}-transfer/{name}"))
            ep.require(
                pin == original["output_sha256"][name] == fresh["output_sha256"][name],
                "full retained transfer bytes differ",
            )
            _transfer(output, model, family, expected[family])


def _studies(status: str) -> list[Record]:
    studies: list[Record] = []
    for identity, role in (("E2", "discovery"), ("E3", "replication")):
        estimates = (
            [
                {
                    "model": model,
                    "family": family,
                    "path": f"{model}-{role}/{role}/{family}.tsv",
                    "scale": "M_log2_ratio",
                }
                for model in replay.MODELS
                for family in FAMILIES
            ]
            if status == "passed"
            else []
        )
        studies.append(
            {
                "study_id": identity,
                "status": "benchmark_replayed" if status == "passed" else status,
                "result_scope": "accepted_Kabuki_CpG_benchmark_replay_only",
                "execution_graph_revision": None,
                "estimates": estimates,
                "uncertainty": [
                    {
                        "path": row["path"],
                        "columns": [
                            "ordinary_se",
                            "moderated_se",
                            "residual_df",
                            "moderated_df",
                            "ci_lower",
                            "ci_upper",
                        ],
                    }
                    for row in estimates
                ],
                "benchmark_result_eligible": status == "passed",
                "batch_inference_eligible": False,
            }
        )
    return studies


def verify(output: Path, manifest: Record, *, root: Path | None = None) -> Record:
    """Read back a private run offline; never follow original absolute locators."""
    import rare_disease_batch as batch

    output = require_private_path(ROOT if root is None else root, output)
    _tree(output)
    ep.require(
        manifest.get("schema_version") == 1
        and manifest.get("record_type") == "rare_disease_run"
        and manifest.get("mode") == "private-replay",
        "unsupported private replay manifest",
    )
    ep.identifier(manifest["run_id"])
    ep.require(manifest["status"] in {"passed", "failed", "held"}, "invalid replay disposition")
    ep.require(
        manifest.get("scientific_admission") is False
        and manifest.get("batch_inference_eligible") is False
        and manifest.get("execution_graph_revision") is None
        and manifest.get("access") == "private_restricted",
        "private replay cannot promote scientific admission",
    )
    ep.require(
        manifest.get("publication")
        == {
            "status": "private_not_approved",
            "destination": ep.HUB_REPOSITORY,
            "publisher": "tools/hf-release/publisher.py",
            "uploaded": False,
        },
        "private replay cannot authorize publication",
    )
    batch.verify_objects(output, manifest)
    receipt = _receipt(output, manifest)
    ep.require(
        manifest["benchmark_result_eligible"] is (manifest["status"] == "passed")
        and manifest["studies"] == _studies(manifest["status"]),
        "private result eligibility differs",
    )
    context = manifest["replay"]["frozen_inventory"]
    if context is None:
        ep.require(manifest["graph_revision"] is None, "unbound preparation graph")
    else:
        path = ep.regular(output, context["path"])
        ep.require(qc.digest(path) == context["sha256"], "frozen graph context changed")
        frozen: Record = ep.load(path)[0]
        graph = frozen.get("evidence_graph")
        ep.require(
            ep.digest(
                ep.canonical({key: value for key, value in frozen.items() if key != "freeze_id"})
            )
            == frozen["freeze_id"]
            and frozen["source_revision"] == manifest["code"]["revision"]
            and (None if graph is None else graph["graph_revision"]) == manifest["graph_revision"],
            "preparation graph context differs",
        )
    ep.require(
        manifest["replay"]["graph_role"] == "preparation_context_only_not_historical_execution",
        "historical graph provenance claim differs",
    )
    if manifest["status"] == "passed":
        _complete(output, manifest, receipt)
    else:
        ep.require(bool(manifest["replay"]["reason_codes"]), "held or failed replay lacks reason")
    return manifest


def seal(
    root: Path,
    replay_dir: Path,
    inventory: Path,
    *,
    inventory_sha256: str,
    run_id: str,
    frozen_inventory: Path | None = None,
    frozen_inventory_sha256: str | None = None,
) -> Record:
    """Seal successful or incomplete replay files in the existing private run."""
    import rare_disease_batch as batch

    output = require_private_path(root, replay_dir)
    _tree(output)
    ep.require(
        not (output / "output-manifest.json").exists() and not (output / CONTEXT).exists(),
        "private replay already sealed or receiving started",
    )
    ep.identifier(run_id)
    ep.sha(inventory_sha256)
    source = batch.source_identity(root)
    observed = _json(output, "replay.local.json")
    ep.require(
        observed["inventory_sha256"] == inventory_sha256, "replay inventory identity differs"
    )
    status = observed["status"]
    ep.require(status in {"passed", "failed", "held"}, "invalid replay status")
    evidence: Record = {
        "receipt_sha256": qc.digest(output / "replay.local.json"),
        "observed_status": status,
        "reason_codes": [],
        "graph_role": "preparation_context_only_not_historical_execution",
        "frozen_inventory": None,
        "input_references": [],
    }
    graph_revision = None
    if frozen_inventory is not None:
        import studies_orchestrator as orchestration

        ep.require(frozen_inventory_sha256 is not None, "frozen inventory hash required")
        name = _copy(
            output, f"{CONTEXT}/frozen-inventory.json", frozen_inventory, frozen_inventory_sha256
        )
        frozen = _json(output, name)
        orchestration.verify_freeze(root, frozen)
        graph = frozen.get("evidence_graph")
        graph_revision = None if graph is None else graph["graph_revision"]
        evidence["frozen_inventory"] = {"path": name, "sha256": frozen_inventory_sha256}
    else:
        ep.require(frozen_inventory_sha256 is None, "frozen hash without inventory")
    if status == "passed":
        try:
            entries, pins = replay.receive_inventory(root, inventory, inventory_sha256)
            _copy(
                output,
                f"{CONTEXT}/accepted-completion.json",
                root / replay.COMPLETION,
                replay.COMPLETION_SHA256,
            )
            _copy(output, f"{CONTEXT}/inventory.json", inventory, inventory_sha256)
            document = _json(output, f"{CONTEXT}/inventory.json")
            gate = document["global_discovery_gate"]
            _copy(
                output, f"{CONTEXT}/global-discovery-gate.json", Path(gate["path"]), gate["sha256"]
            )
            _proofs(output, document, entries)
            replay.verify_bindings(pins)
            evidence["input_references"] = [
                {"path": str(path), "sha256": pin, "size_bytes": path.stat().st_size}
                for path, pin in sorted(pins.items())
            ]
            draft = {"input_inventory_sha256": inventory_sha256}
            _complete(output, draft, observed)
        except (OSError, ValueError, KeyError, TypeError, StopIteration, csv.Error) as error:
            status = "failed"
            evidence["reason_codes"] = ["complete_replay_receiving_failed"]
            evidence["receiving_error_type"] = type(error).__name__
    else:
        evidence["reason_codes"] = ["retained_private_replay_" + status]
        # A failed input check must not prevent preserving the failed attempt.
        if inventory.is_file() and inventory.resolve() == inventory.absolute():
            if inventory.stat().st_size <= ep.MAX_JSON:
                _copy(output, f"{CONTEXT}/inventory.json", inventory)
            else:
                evidence["reason_codes"].append("failed_inventory_exceeds_metadata_bound")
                evidence["inventory_observation"] = {
                    "status": "external_reference_only_oversized_failed_input",
                    "path": str(inventory.absolute()),
                    "size_bytes": inventory.stat().st_size,
                    "sha256": qc.digest(inventory),
                    "copied": False,
                }
    ep.require(batch.source_identity(root) == source, "source changed during replay receiving")
    return batch.finish_manifest(
        output,
        {
            "run_id": run_id,
            "mode": "private-replay",
            "status": status,
            "access": "private_restricted",
            "input_inventory_sha256": inventory_sha256,
            "graph_revision": graph_revision,
            "execution_graph_revision": None,
            "code": source,
            "studies": _studies(status),
            "scientific_admission": False,
            "benchmark_result_eligible": status == "passed",
            "batch_inference_eligible": False,
            "replay": evidence,
            "publication": {
                "status": "private_not_approved",
                "destination": ep.HUB_REPOSITORY,
                "publisher": "tools/hf-release/publisher.py",
                "uploaded": False,
            },
        },
        private_root=root,
    )
