"""Execute the admitted Kabuki CpG contract in the qualified private R environment."""

from __future__ import annotations

import argparse
import csv
import math
import re
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import cohort_m_receive as exchange
import cohort_native_qc as qc
import post_qc_design as design

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = "kabuki-native-cpg-v1"
N1_RULES = {
    "schema_version": "1",
    "contract_id": CONTRACT,
    "status": "frozen_before_effects",
    "R_version": "4.5.2",
    "limma_version": "3.66.0",
    "jsonlite_version": "2.0.0",
    "scale": "M_log2_ratio",
    "families": "primary,sensitivity",
    "primary_rule": "complete_case_full_rank_df_ge_5",
    "sensitivity_rule": "per_arm_valid_ge_0.8_full_rank_df_ge_5",
    "fit": "unweighted_lmFit",
    "moderation": "eBayes_trend_false_robust_false",
    "multiplicity": "BH_complete_family_separately",
    "discovery_selection": "BH_le_0.05",
    "discovery_series": "GSE97362",
    "replication_series": "GSE116300",
    "region_inference": "held_pending_membership_and_discovery_freeze",
    "pathway_inference": "not_admitted",
}
ADMISSION_RULES = {
    "schema_version": "1",
    "contract_id": CONTRACT,
    "scope": "selected_hm450_kabuki_research",
    "status": "admitted_for_research_inference",
    "required_gates": "none_unresolved",
}
INPUTS = ("manifest", "source", "integrity", "qc", "adjudication", "design_receipt", "coordinates")
N1_EVIDENCE = ("protocol", "review", "qualification", "candidate")
ADMISSION_EVIDENCE = ("n1", "review", "independence", "institution", "environment")
SOURCE_NAMES = (
    "native_consumer",
    "native_inference",
    "orchestrator",
    "candidate_receiver",
    "qc_receiver",
    "design_receiver",
    "archive_preflight",
)
FIT_COLUMNS = [
    "id",
    "effect",
    "ordinary_se",
    "moderated_se",
    "residual_df",
    "moderated_df",
    "p",
    "bh",
    "ci_lower",
    "ci_upper",
]
Record = dict[str, Any]


def read_kv(path: Path, keys: set[str] | None = None) -> dict[str, str]:
    if path.resolve() != path.absolute() or not path.is_file():
        raise ValueError("contract must be an ordinary non-symlink file")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(qc.tsv_rows(stream, ["key", "value"]))
    result = dict(rows)
    if len(result) != len(rows) or any(not value for value in result.values()):
        raise ValueError("duplicate or empty contract field")
    if keys is not None and result.keys() != keys:
        raise ValueError("contract field inventory differs")
    return result


def evidence_keys(names: tuple[str, ...]) -> set[str]:
    return {f"{name}_{suffix}" for name in names for suffix in ("path", "sha256")}


def bind_evidence(values: dict[str, str], names: tuple[str, ...]) -> dict[Path, str]:
    pins: dict[Path, str] = {}
    for name in names:
        path, pin = Path(values[f"{name}_path"]), values[f"{name}_sha256"]
        if not path.is_absolute() or not re.fullmatch(r"[0-9a-f]{64}", pin):
            raise ValueError("evidence path or digest differs")
        if path.resolve() != path or not path.is_file() or path.stat().st_size == 0:
            raise ValueError("evidence is missing or not an ordinary file")
        if qc.digest(path) != pin:
            raise ValueError("evidence digest differs")
        pins[path] = pin
    return pins


def source_paths() -> dict[str, Path]:
    return {
        "native_consumer": Path(__file__).with_name("native_named_consumer.R"),
        "native_inference": Path(__file__).with_name("native_cohort_inference.R"),
        "orchestrator": Path(__file__),
        "candidate_receiver": Path(exchange.__file__),
        "qc_receiver": Path(qc.__file__),
        "design_receiver": Path(design.__file__),
        "archive_preflight": Path(qc.preflight.__file__),
    }


def contracts(
    admission_path: Path, *, admission_sha256: str, n1_sha256: str
) -> tuple[dict[str, str], Record, dict[Path, str]]:
    if (
        re.fullmatch(r"[0-9a-f]{64}", admission_sha256) is None
        or re.fullmatch(r"[0-9a-f]{64}", n1_sha256) is None
        or qc.digest(admission_path) != admission_sha256
    ):
        raise ValueError("independently expected admission or N1 digest differs")
    admission = read_kv(
        admission_path,
        set(ADMISSION_RULES)
        | evidence_keys(ADMISSION_EVIDENCE)
        | {f"{key}_sha256" for key in INPUTS}
        | {"candidate_sha256"},
    )
    if any(admission[key] != value for key, value in ADMISSION_RULES.items()):
        raise ValueError("cohort admission is held or outside this contract")
    if admission["n1_sha256"] != n1_sha256:
        raise ValueError("N1 differs from the independently expected digest")
    pins = bind_evidence(admission, ADMISSION_EVIDENCE)
    n1_path = Path(admission["n1_path"])
    n1 = read_kv(
        n1_path,
        set(N1_RULES)
        | evidence_keys(N1_EVIDENCE)
        | {f"{name}_sha256" for name in SOURCE_NAMES}
        | {
            "analysis_id",
            "frozen_at_utc",
            "model",
            "discovery_manifest_sha256",
            "replication_manifest_sha256",
            "rscript_sha256",
        },
    )
    if any(n1[key] != value for key, value in N1_RULES.items()):
        raise ValueError("N1 is unfrozen or its method differs")
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{2,79}", n1["analysis_id"]) is None:
        raise ValueError("invalid analysis identifier")
    frozen = datetime.strptime(n1["frozen_at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    if (
        frozen > datetime.now(UTC)
        or n1["model"] not in design.MODELS
        or re.fullmatch(r"[0-9a-f]{64}", n1["rscript_sha256"]) is None
    ):
        raise ValueError("N1 time, declared model or qualified launcher identity differs")
    pins.update(bind_evidence(n1, N1_EVIDENCE))
    for name, path in source_paths().items():
        pin = n1[f"{name}_sha256"]
        if qc.digest(path) != pin:
            raise ValueError("production source differs from frozen qualification")
        pins[path] = pin
    candidate, candidate_pin = design.read_json(Path(n1["candidate_path"]))
    if (
        candidate_pin != admission["candidate_sha256"]
        or candidate["scope"] != exchange.SCOPE
        or candidate["status"] != "candidate_input_validated_no_inference"
        or candidate["model"] != n1["model"]
        or candidate["family_readiness_report_only"] is not True
        or any(
            candidate[key] is not False
            for key in (
                "scientific_admission",
                "sample_admission",
                "n1_frozen",
                "disease_effects_fitted",
            )
        )
        or candidate["input_sha256"].keys() != set(INPUTS)
        or any(candidate["input_sha256"][key] != admission[f"{key}_sha256"] for key in INPUTS)
        or len(candidate["studies"]) != 2
        or {row["series"] for row in candidate["studies"]} != set(design.SERIES)
    ):
        raise ValueError("admission does not bind the unchanged no-inference receipt")
    for role in ("discovery", "replication"):
        series = n1[f"{role}_series"]
        entry = next(row for row in candidate["studies"] if row["series"] == series)
        folder = Path(n1["candidate_path"]).parent / series
        if entry["manifest_sha256"] != n1[f"{role}_manifest_sha256"]:
            raise ValueError("N1 cohort bundle differs")
        actual = exchange.native_result(
            folder / "native", entry["manifest_sha256"], entry["samples"]
        )
        if (
            entry["status"] != "candidate_input_validated_no_inference"
            or entry["features"] != qc.DENOMINATOR
            or any(entry[key] != value for key, value in actual.items())
            or entry["bundle_sha256"].keys() != set((*exchange.BUNDLE_FILES, "manifest.tsv"))
        ):
            raise ValueError("native no-inference receiving differs")
        for name, pin in entry["bundle_sha256"].items():
            path = folder / name
            if qc.digest(path) != pin:
                raise ValueError("candidate bundle changed")
            pins[path] = pin
        for name, pin in entry["output_sha256"].items():
            pins[folder / "native" / name] = pin
    pins[admission_path] = admission_sha256
    if any(qc.digest(path) != pin for path, pin in pins.items()):
        raise ValueError("admission evidence or source changed during preflight")
    return n1, candidate, pins


def fit_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != FIT_COLUMNS:
            raise ValueError("native result columns differ")
        rows = list(reader)
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("duplicate result feature")
    for row in rows:
        if row.keys() != set(FIT_COLUMNS) or re.fullmatch(r"cg[0-9]{8}", row["id"]) is None:
            raise ValueError("native result identity differs")
        v = {key: float(row[key]) for key in FIT_COLUMNS[1:]}
        if (
            not all(math.isfinite(value) for value in v.values())
            or not 0 <= v["p"] <= 1
            or not 0 <= v["bh"] <= 1
            or v["ordinary_se"] < 0
            or v["moderated_se"] <= 0
            or v["residual_df"] < 5
            or v["moderated_df"] < v["residual_df"]
            or not v["ci_lower"] <= v["effect"] <= v["ci_upper"]
        ):
            raise ValueError("native result numerical domain differs")
    order = sorted(range(len(rows)), key=lambda i: float(rows[i]["p"]))
    previous = 1.0
    for rank, i in reversed(list(enumerate(order, 1))):
        previous = min(previous, float(rows[i]["p"]) * len(rows) / rank)
        if abs(previous - float(rows[i]["bh"])) > 1e-12:
            raise ValueError("whole-family BH differs")
    return rows


def receive_native(
    folder: Path, role: str, n1: dict[str, str], admission_pin: str, n1_pin: str
) -> Record:
    receipt = read_kv(folder / "receipt.tsv")
    expected = {
        "contract_id": CONTRACT,
        "status": "completed",
        "role": role,
        "manifest_sha256": n1[f"{role}_manifest_sha256"],
        "admission_sha256": admission_pin,
        "n1_sha256": n1_pin,
        "candidate_sha256": n1["candidate_sha256"],
        "R_version": n1["R_version"],
        "limma_version": n1["limma_version"],
        "disease_effects_fitted": "true",
    }
    files = ("primary.tsv", "sensitivity.tsv", "audit.tsv", "session-info.txt", "resources.tsv")
    if any(
        receipt.get(key) != value for key, value in expected.items()
    ) or receipt.keys() != expected.keys() | {"primary_features", "sensitivity_features"} | {
        f"{name}_sha256" for name in files
    }:
        raise ValueError("native inference receipt differs")
    if {p.name for p in folder.iterdir()} != {*files, "receipt.tsv"}:
        raise ValueError("native inference output inventory differs")
    for name in files:
        if qc.digest(folder / name) != receipt.get(f"{name}_sha256"):
            raise ValueError("native inference output changed")
    resources = read_kv(
        folder / "resources.tsv", {"scope", "peak_rss_kib", "source", "entry_elapsed_seconds"}
    )
    if (
        resources["scope"] != "native_R_process"
        or resources["source"] != "Linux_proc_self_status_VmHWM"
        or (
            resources["peak_rss_kib"] != "unknown"
            and re.fullmatch(r"[1-9][0-9]*", resources["peak_rss_kib"]) is None
        )
        or not math.isfinite(float(resources["entry_elapsed_seconds"]))
        or float(resources["entry_elapsed_seconds"]) < 0
    ):
        raise ValueError("native process resource observation differs")
    audit = Path(n1["candidate_path"]).parent / n1[f"{role}_series"] / "native/audit.tsv"
    if (folder / "audit.tsv").read_bytes() != audit.read_bytes():
        raise ValueError("fitted feature eligibility differs from no-inference receiving")
    families: Record = {}
    with audit.open(encoding="utf-8", newline="") as stream:
        eligibility = list(csv.DictReader(stream, delimiter="\t"))
    for family in ("primary", "sensitivity"):
        rows = fit_rows(folder / f"{family}.tsv")
        expected_ids = [row["probe"] for row in eligibility if row[family] == "TRUE"]
        if [row["id"] for row in rows] != expected_ids or len(rows) != int(
            receipt[f"{family}_features"]
        ):
            raise ValueError("complete result family differs")
        families[family] = {
            "features": len(rows),
            "selected": [row["id"] for row in rows if float(row["bh"]) <= 0.05],
        }
    return {
        "families": families,
        "resources": resources,
        "output_sha256": {name: qc.digest(folder / name) for name in (*files, "receipt.tsv")},
    }


def discovery_receiving(
    selection: Path, receiving: Path, n1: dict[str, str], n1_pin: str, admission_pin: str
) -> dict[Path, str]:
    selection_pin, receiving_pin = qc.digest(selection), qc.digest(receiving)
    values = read_kv(
        receiving,
        {
            "contract_id",
            "status",
            "n1_sha256",
            "admission_sha256",
            "discovery_receipt_sha256",
            "selection_sha256",
            "review_path",
            "review_sha256",
        },
    )
    frozen = read_kv(
        selection,
        {
            "contract_id",
            "n1_sha256",
            "discovery_receipt_sha256",
            "primary_path",
            "primary_sha256",
            "sensitivity_path",
            "sensitivity_sha256",
        },
    )
    if (
        values["contract_id"] != CONTRACT
        or frozen["contract_id"] != CONTRACT
        or values["status"] != "independent_discovery_export_accepted"
        or values["n1_sha256"] != n1_pin
        or frozen["n1_sha256"] != n1_pin
        or values["admission_sha256"] != admission_pin
        or values["selection_sha256"] != selection_pin
        or values["discovery_receipt_sha256"] != frozen["discovery_receipt_sha256"]
    ):
        raise ValueError("independent discovery numerical receiving is held or differs")
    pins = bind_evidence(values, ("review",)) | bind_evidence(frozen, ("primary", "sensitivity"))
    receipt_path = selection.parent / "discovery/receipt.tsv"
    received = read_kv(receipt_path)
    if (
        qc.digest(receipt_path) != frozen["discovery_receipt_sha256"]
        or received["status"] != "completed"
        or received["role"] != "discovery"
        or received["n1_sha256"] != n1_pin
        or received["admission_sha256"] != admission_pin
    ):
        raise ValueError("discovery export differs from independent receiving")
    observed = receive_native(
        selection.parent / "discovery", "discovery", n1, admission_pin, n1_pin
    )
    pins.update(
        {
            selection.parent / "discovery" / name: pin
            for name, pin in observed["output_sha256"].items()
        }
    )
    return pins | {
        selection: selection_pin,
        receiving: receiving_pin,
        receipt_path: frozen["discovery_receipt_sha256"],
    }


def run(
    root: Path,
    admission: Path,
    out: Path,
    rscript: str = "Rscript",
    role: str = "discovery",
    discovery_freeze: Path | None = None,
    independent_receiving: Path | None = None,
    *,
    admission_sha256: str,
    n1_sha256: str,
) -> Record:
    qc.execution_route()
    root, out, admission = root.resolve(), out.absolute(), admission.absolute()
    if (
        out.resolve() != out
        or out == root / "data/silver"
        or not out.is_relative_to(root / "data/silver")
    ):
        raise ValueError("inference output must be below private data/silver")
    runtime = shutil.which(rscript)
    if runtime is None:
        raise ValueError("qualified Rscript unavailable")
    n1, _, pins = contracts(admission, admission_sha256=admission_sha256, n1_sha256=n1_sha256)
    n1_pin = n1_sha256
    launcher = Path(runtime).resolve(strict=True)
    if qc.digest(launcher) != n1["rscript_sha256"]:
        raise ValueError("selected launcher differs from the frozen qualified identity")
    if role not in ("discovery", "replication") or (
        role == "discovery" and (discovery_freeze is not None or independent_receiving is not None)
    ):
        raise ValueError("unsupported execution role or premature replication evidence")
    selection = out / "discovery-selection.tsv"
    selection_pin, receiving_path, receiving_pin = "none", "none", "none"
    if role == "replication":
        if discovery_freeze is None or independent_receiving is None:
            raise ValueError(
                "replication requires frozen selection and independent numerical receiving"
            )
        selection = discovery_freeze.absolute()
        receiving = independent_receiving.absolute()
        pins.update(discovery_receiving(selection, receiving, n1, n1_pin, pins[admission]))
        selection_pin, receiving_path, receiving_pin = (
            pins[selection],
            str(receiving),
            pins[receiving],
        )
    pins[launcher] = n1["rscript_sha256"]
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    result: Record = {
        "schema_version": 1,
        "contract_id": CONTRACT,
        "status": "failed",
        "analysis_id": n1["analysis_id"],
        "model": n1["model"],
        "role": role,
        "n1_frozen": True,
        "scientific_admission": True,
        "sample_admission": True,
        "disease_effects_fitted": False,
        "region_inference": False,
        "pathway_inference": False,
        "independent_export_acceptance": False,
        "input_and_source_sha256": {str(path): pin for path, pin in pins.items()},
        "studies": [],
        "python_version": sys.version.split()[0],
    }
    started = time.monotonic()
    try:
        series, folder = n1[f"{role}_series"], out / role
        command = [
            str(launcher),
            "--vanilla",
            str(source_paths()["native_inference"]),
            str(admission),
            role,
            str(folder),
            str(selection),
            selection_pin,
            receiving_path,
            receiving_pin,
            admission_sha256,
            n1_sha256,
        ]
        entry: Record = {"role": role, "series": series, "command": command, "status": "failed"}
        result["studies"].append(entry)
        result["disease_effects_fitted"] = (
            None  # A failed subprocess may have fitted partial results.
        )
        with exchange.private_stream(out / f"{role}.log") as log:
            process = subprocess.run(
                command, stdout=log, stderr=subprocess.STDOUT, timeout=3600, check=False
            )
        entry["exit_code"] = process.returncode
        entry["log_sha256"] = qc.digest(out / f"{role}.log")
        if process.returncode != 0:
            raise ValueError("native inference failed; retain the failed attempt")
        observed = receive_native(folder, role, n1, pins[admission], n1_pin)
        entry.update(observed, status="completed")
        result["disease_effects_fitted"] = True
        if role == "discovery":
            rows = [
                ["contract_id", CONTRACT],
                ["n1_sha256", n1_pin],
                ["discovery_receipt_sha256", observed["output_sha256"]["receipt.tsv"]],
            ]
            for family in ("primary", "sensitivity"):
                chosen = out / f"discovery-{family}-selected.tsv"
                exchange.write_table(
                    chosen,
                    ["probe", "selected"],
                    [[probe, "TRUE"] for probe in observed["families"][family]["selected"]],
                )
                rows.extend(
                    [[f"{family}_path", str(chosen)], [f"{family}_sha256", qc.digest(chosen)]]
                )
                pins[chosen] = qc.digest(chosen)
            exchange.write_table(selection, ["key", "value"], rows)
            selection_pin = qc.digest(selection)
            result["discovery_selection_sha256"] = selection_pin
        if (
            any(qc.digest(path) != pin for path, pin in pins.items())
            or qc.digest(selection) != selection_pin
        ):
            raise ValueError("bound input, source or discovery freeze changed during inference")
        for entry in result["studies"]:
            folder = out / entry["role"]
            if any(qc.digest(folder / name) != pin for name, pin in entry["output_sha256"].items()):
                raise ValueError("native result changed before final receipt")
        result["status"] = "completed_pending_independent_export_receiving"
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        csv.Error,
        subprocess.TimeoutExpired,
    ) as error:
        result["error_type"] = type(error).__name__
    finally:
        result["elapsed_seconds"] = time.monotonic() - started
        qc.private_json(out / "receipt.local.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admission", type=Path, required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--n1-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rscript", default="Rscript")
    parser.add_argument("--role", choices=("discovery", "replication"), default="discovery")
    parser.add_argument("--discovery-freeze", type=Path)
    parser.add_argument("--independent-receiving", type=Path)
    args = parser.parse_args()
    result = run(
        ROOT,
        args.admission,
        args.out,
        args.rscript,
        args.role,
        args.discovery_freeze,
        args.independent_receiving,
        admission_sha256=args.admission_sha256,
        n1_sha256=args.n1_sha256,
    )
    raise SystemExit(
        0 if result["status"] == "completed_pending_independent_export_receiving" else 1
    )


if __name__ == "__main__":
    main()
