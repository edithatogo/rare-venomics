"""Assemble private native M/design files and validate them without fitting effects."""

from __future__ import annotations

import argparse
import csv
import gzip
import os
import re
import shutil
import subprocess
import sys
import time
import zlib
from collections.abc import Iterable, Sequence
from contextlib import ExitStack
from pathlib import Path
from typing import Any, TextIO

import cohort_native_qc as qc
import post_qc_design as design

ROOT = Path(__file__).resolve().parents[1]
SCOPE = "private_hm450_candidate_no_inference"
COORDINATE_SHA256 = "e467bbbcd75aed82a41a1de47a8e41f443f8d58ea7ff311b6244bc532faf556f"
COORDINATE_COLUMNS = [
    "probe",
    "build",
    "chr",
    "native_start1",
    "native_end1",
    "strand",
    "start0",
    "end0",
    "region",
    "duplicate_anchor",
    "historical_comparison",
]
BUNDLE_FILES = ("features.tsv", "samples.tsv", "design.tsv", "M.tsv")
Record = dict[str, Any]


def private_stream(path: Path) -> TextIO:
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", newline="")


def write_table(path: Path, header: list[str], rows: Iterable[Sequence[str | int]]) -> None:
    with private_stream(path) as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def assemble(target: Path, rows: list[Record], qc_dir: Path, coordinates: Path, model: str) -> str:
    """Copy native tokens by exact ordered identities; never derive or select M."""
    target.mkdir(mode=0o700)
    keys = [str(row["qc_key"]) for row in rows]
    matrix, columns, _ = design.design_matrix(rows, model)
    write_table(
        target / "samples.tsv",
        ["sample", "case"],
        [[key, int(row["role"] == "case")] for key, row in zip(keys, rows, strict=True)],
    )
    write_table(
        target / "design.tsv",
        ["sample", *columns],
        [[key, *values] for key, values in zip(keys, matrix, strict=True)],
    )
    with ExitStack() as stack:
        reference = stack.enter_context(coordinates.open(encoding="utf-8", newline=""))
        sources = [
            stack.enter_context(
                gzip.open(qc_dir / key / "probe-qc.tsv.gz", "rt", encoding="utf-8", newline="")
            )
            for key in keys
        ]
        feature_file = stack.enter_context(private_stream(target / "features.tsv"))
        m_file = stack.enter_context(private_stream(target / "M.tsv"))
        features = csv.writer(feature_file, delimiter="\t", lineterminator="\n")
        values = csv.writer(m_file, delimiter="\t", lineterminator="\n")
        features.writerow(["probe", "build", "chr", "start0", "end0"])
        values.writerow(["probe", *keys])
        streams = [qc.tsv_rows(source, qc.PROBE_COLUMNS) for source in sources]
        count, previous = 0, ""
        for coordinate, *observations in zip(
            qc.tsv_rows(reference, COORDINATE_COLUMNS), *streams, strict=True
        ):
            probe, build, chromosome = coordinate[:3]
            start, end = int(coordinate[6]), int(coordinate[7])
            if (
                re.fullmatch(r"cg[0-9]{8}", probe) is None
                or probe <= previous
                or build != "hg38"
                or chromosome not in {f"chr{i}" for i in range(1, 23)}
                or start < 0
                or end != start + 2
                or end >= 2**31
                or int(coordinate[3]) != start + 1
                or int(coordinate[4]) != end
                or any(row[0] != probe for row in observations)
            ):
                raise ValueError("native coordinate or M axis differs")
            previous = probe
            features.writerow([probe, build, chromosome, coordinate[6], coordinate[7]])
            values.writerow([probe, *(row[4] for row in observations)])
            count += 1
        if count != qc.DENOMINATOR:
            raise ValueError("native M feature count differs")
    pins = [[name, qc.digest(target / name)] for name in BUNDLE_FILES]
    write_table(
        target / "manifest.tsv",
        ["key", "value"],
        [["scope", SCOPE], ["scale", "M_log2_ratio"], *pins],
    )
    return qc.digest(target / "manifest.tsv")


def native_result(path: Path, manifest_hash: str, samples: int) -> Record:
    names = {"receipt.tsv", "audit.tsv", "session-info.txt"}
    if {entry.name for entry in path.iterdir()} != names:
        raise ValueError("native candidate receipt inventory differs")
    pins = {name: qc.digest(path / name) for name in names}
    with (path / "receipt.tsv").open(encoding="utf-8", newline="") as stream:
        rows = list(qc.tsv_rows(stream, ["key", "value"]))
    values = dict(rows)
    expected = {
        "scope": SCOPE,
        "status": "candidate_input_validated_no_inference",
        "manifest_sha256": manifest_hash,
        "audit_sha256": pins["audit.tsv"],
        "session_sha256": pins["session-info.txt"],
        "features": str(qc.DENOMINATOR),
        "samples": str(samples),
        "family_readiness_report_only": "true",
        "scientific_admission": "false",
        "sample_admission": "false",
        "n1_frozen": "false",
        "disease_effects_fitted": "false",
    }
    if (
        len(values) != len(rows)
        or values.keys() != expected.keys() | {"R_version"}
        or any(values.get(key) != value for key, value in expected.items())
        or re.fullmatch(r"4\.5\.[0-9]+", values.get("R_version", "")) is None
        or not (path / "session-info.txt").read_text().strip()
    ):
        raise ValueError("native candidate receipt or no-inference contract differs")
    if pins != {name: qc.digest(path / name) for name in names}:
        raise ValueError("native candidate outputs changed during receiving")
    return {"output_sha256": pins, "R_version": values["R_version"]}


def receive(
    root: Path,
    manifest: Path,
    qc_dir: Path,
    decisions: Path,
    design_receipt: Path,
    coordinates: Path,
    out: Path,
    rscript: str = "Rscript",
    model: str = "primary",
) -> Record:
    qc.execution_route()
    root, out = root.resolve(), out.absolute()
    silver = root / "data/silver"
    if out.resolve() != out or out == silver or not out.is_relative_to(silver):
        raise ValueError("candidate output must be below private data/silver")
    runtime = shutil.which(rscript)
    if runtime is None or model not in design.MODELS:
        raise ValueError("qualified Rscript or declared model unavailable")
    m, integrity, native, declared, bound = design.read_inputs(root, manifest, qc_dir, decisions)
    producer_paths = {
        "native_qc": Path(qc.__file__).with_name("native_cohort_qc.R"),
        "binding": Path(qc.__file__),
        "archive_preflight": Path(qc.preflight.__file__),
    }
    if any(
        native["source_sha256"].get(name) != qc.digest(path)
        for name, path in producer_paths.items()
    ):
        raise ValueError("native QC producer identity differs from the qualified source")
    reviewed, design_hash = design.read_json(design_receipt)
    expected = design.audit(m, integrity, native, declared)
    if (
        expected["status"] != "design_ready_for_review"
        or any(reviewed.get(key) != value for key, value in expected.items())
        or reviewed.get("input_sha256") != bound
        or reviewed.get("receiver", {}).get("script_sha256") != qc.digest(Path(design.__file__))
        or qc.digest(coordinates) != COORDINATE_SHA256
    ):
        raise ValueError("candidate source, adjudication, design or reference is held or differs")
    for study in expected["studies"]:
        selected_model = next(row for row in study["designs"] if row["model"] == model)
        if (
            not selected_model["ready"]
            or min(selected_model["cases"], selected_model["controls"]) < 2
        ):
            raise ValueError("retained design is outside the existing named consumer domain")
    source_paths = {
        "manifest": manifest,
        "source": root / "research/qualification/t01-cohort-resolution-2026-12-08.json",
        "integrity": qc_dir / "integrity/receipt.local.json",
        "qc": qc_dir / "receipt.local.json",
        "adjudication": decisions,
        "design_receipt": design_receipt,
        "coordinates": coordinates,
    }
    input_pins = {name: qc.digest(path) for name, path in source_paths.items()}
    if (
        any(input_pins[key] != value for key, value in bound.items())
        or input_pins["design_receipt"] != design_hash
    ):
        raise ValueError("candidate input changed during receipt binding")
    receiver_paths = {
        "assembly": Path(__file__),
        "design": Path(design.__file__),
        "qc_receiver": Path(qc.__file__),
        "native": Path(__file__).with_name("native_named_consumer.R"),
        "rscript": Path(runtime).resolve(),
        **{f"producer_{name}": path for name, path in producer_paths.items()},
    }
    receiver_pins = {name: qc.digest(path) for name, path in receiver_paths.items()}
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    result: Record = {
        "schema_version": 1,
        "scope": SCOPE,
        "status": "failed",
        "model": model,
        "scientific_admission": False,
        "sample_admission": False,
        "n1_frozen": False,
        "disease_effects_fitted": False,
        "family_readiness_report_only": True,
        "input_sha256": input_pins,
        "receiver_sha256": receiver_pins,
        "python_version": sys.version.split()[0],
        "studies": [],
    }
    started = time.monotonic()
    try:
        for attempt in native["assays"]:
            actual = qc.native_outputs(qc_dir / attempt["qc_key"])
            if any(attempt.get(key) != value for key, value in actual.items()):
                raise ValueError("native QC bytes or summary differs from the adjudicated receipt")
        source = {
            (row["dataset_accession"], row["assay_accession"]): row
            for row in m["samples"]
            if row["status"] == "held_candidate"
        }
        choices = {row["qc_key"]: row["decision"] for row in declared}
        retained = [
            {**source[(row["series"], row["assay"])], "qc_key": f"qc-{i:04d}"}
            for i, row in enumerate(integrity["assays"], 1)
            if choices[f"qc-{i:04d}"] == "retain"
        ]
        for series in design.SERIES:
            rows = [row for row in retained if row["dataset_accession"] == series]
            target = out / series
            manifest_hash = assemble(target, rows, qc_dir, coordinates, model)
            entry: Record = {
                "series": series,
                "samples": len(rows),
                "features": qc.DENOMINATOR,
                "manifest_sha256": manifest_hash,
                "status": "failed",
            }
            result["studies"].append(entry)
            command = [
                runtime,
                "--vanilla",
                str(receiver_paths["native"]),
                "candidate-preflight",
                str(target),
                manifest_hash,
                str(target / "native"),
            ]
            entry["command"] = command
            with private_stream(target / "native.log") as log:
                completed = subprocess.run(
                    command, stdout=log, stderr=subprocess.STDOUT, timeout=1800, check=False
                )
            entry["exit_code"] = completed.returncode
            entry["log_sha256"] = qc.digest(target / "native.log")
            if completed.returncode != 0:
                raise ValueError("native candidate receiving failed")
            entry.update(
                native_result(target / "native", manifest_hash, len(rows)),
                status="candidate_input_validated_no_inference",
            )
            expected_bundle = {"scope": SCOPE, "scale": "M_log2_ratio"}
            with (target / "manifest.tsv").open(newline="") as stream:
                bundle = dict(qc.tsv_rows(stream, ["key", "value"]))
            expected_bundle.update({name: qc.digest(target / name) for name in BUNDLE_FILES})
            if bundle != expected_bundle or qc.digest(target / "manifest.tsv") != manifest_hash:
                raise ValueError("named bundle changed during native receiving")
            entry["bundle_sha256"] = {
                name: qc.digest(target / name) for name in (*BUNDLE_FILES, "manifest.tsv")
            }
        for attempt in native["assays"]:
            if attempt["output_sha256"] != {
                name: qc.digest(qc_dir / attempt["qc_key"] / name) for name in qc.NATIVE_FILES
            }:
                raise ValueError("native QC outputs changed during assembly")
        for paths, pins in ((source_paths, input_pins), (receiver_paths, receiver_pins)):
            if any(qc.digest(path) != pins[name] for name, path in paths.items()):
                raise ValueError("bound candidate input or receiver changed during execution")
        for entry in result["studies"]:
            target = out / entry["series"]
            if (
                any(qc.digest(target / name) != pin for name, pin in entry["bundle_sha256"].items())
                or any(
                    qc.digest(target / "native" / name) != pin
                    for name, pin in entry["output_sha256"].items()
                )
                or qc.digest(target / "native.log") != entry["log_sha256"]
            ):
                raise ValueError("candidate output changed before final receipt")
        result["status"] = "candidate_input_validated_no_inference"
    except (
        OSError,
        EOFError,
        ValueError,
        KeyError,
        csv.Error,
        zlib.error,
        subprocess.TimeoutExpired,
    ) as error:
        result["error_type"] = type(error).__name__
    except BaseException as error:
        result["error_type"] = type(error).__name__
        raise
    finally:
        result["elapsed_seconds"] = time.monotonic() - started
        qc.private_json(out / "receipt.local.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "qc-dir", "decisions", "design-receipt", "coordinates", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--rscript", default="Rscript")
    parser.add_argument("--model", choices=tuple(design.MODELS), default="primary")
    args = parser.parse_args()
    result = receive(
        ROOT,
        args.manifest,
        args.qc_dir,
        args.decisions,
        args.design_receipt,
        args.coordinates,
        args.out,
        args.rscript,
        args.model,
    )
    raise SystemExit(0 if result["status"] == "candidate_input_validated_no_inference" else 1)


if __name__ == "__main__":
    main()
