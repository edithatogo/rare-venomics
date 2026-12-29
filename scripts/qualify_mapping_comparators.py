"""Execute unchanged pinned C/R mapping on one invented, complete fixture.

The legacy Rust first-finite policy remains an explicitly observed divergence
from first-source-row mLiftOver. This is not real-array or genome-map admission.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import shlex
import subprocess
import tempfile
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path
from typing import cast

from acquisition_batch import NoRedirect
from bootstrap import RUST
from qualify_limma import digest, git, read_object, require
from qualify_preprocessing import check_source, open_reference

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "research/qualification/rare-disease-foundations-2026-12-14/mapping-comparison"
CONTRACT_SHA256 = "8adca2e76794f9f3d70aaf956e2617ca9e8d8e581e1e52ab1710b6b5ef8d1a44"
SOURCE_PATHS = (
    "rust-toolchain.toml",
    "scripts/acquisition_batch.py",
    "scripts/bootstrap.py",
    "scripts/qualify_limma.py",
    "scripts/qualify_mapping_comparators.py",
    "scripts/qualify_preprocessing.py",
    "scripts/tests/mapping_reference.c",
    "scripts/tests/mapping_reference.R",
    "scripts/tests/test_qualify_mapping_comparators.py",
    "tools/sesame-rs/Cargo.toml",
    "tools/sesame-rs/Cargo.lock",
    "tools/sesame-rs/crates/meth-preprocess/Cargo.toml",
    "tools/sesame-rs/crates/meth-preprocess/src/lib.rs",
    "tools/sesame-rs/crates/meth-preprocess/src/mapping.rs",
    "tools/sesame-rs/crates/meth-preprocess/src/platform.rs",
    "tools/sesame-rs/crates/meth-preprocess/examples/qualify_mapping.rs",
    "tools/sesame-rs/crates/meth-types/Cargo.toml",
    "tools/sesame-rs/crates/meth-types/src/lib.rs",
    "tools/sesame-rs/crates/meth-types/src/observed.rs",
)
METHODS = ("first_source_row", "first_finite", "mean_observed")
HEADER = ["method", "target_id", "assay_id", "value"]
RUST_HEADER = [*HEADER, "flags", "contributing_count", "source_indices"]
Key = tuple[str, str, str]
Record = dict[str, object]


def load_inputs() -> tuple[Record, Record]:
    require(digest(EVIDENCE / "contract.json") == CONTRACT_SHA256, "mapping contract drift")
    contract = read_object(EVIDENCE / "contract.json")
    require(
        digest(EVIDENCE / "fixture.json") == contract["fixture_sha256"], "mapping fixture drift"
    )
    return contract, read_object(EVIDENCE / "fixture.json")


def write_fixture(fixture: Record, output: Path) -> None:
    """Materialize declared inputs, without deriving any mapping or fit."""
    output.mkdir()
    source = cast(list[str], fixture["source_ids"])
    targets = cast(list[str], fixture["target_ids"])
    mapped = cast(list[str], fixture["source_targets"])
    values = cast(list[list[float | None]], fixture["source_values"])

    def table(name: str, columns: list[str], rows: list[list[object]]) -> None:
        with (output / name).open("x", newline="") as handle:
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(rows)

    for name, ids in (("source", source), ("target", targets)):
        table(
            name + ".ordering.tsv",
            ["Probe_ID", "M", "U", "col"],
            [[identity, "NA", 100 + n, "2"] for n, identity in enumerate(ids)],
        )
    table(
        "values.tsv",
        ["Probe_ID", "A", "B"],
        [
            [identity, *["NA" if v is None else v for v in row]]
            for identity, row in zip(source, values, strict=True)
        ],
    )
    mapping: list[list[object]] = []
    for target in targets:
        matches = [
            identity for identity, name in zip(source, mapped, strict=True) if name == target
        ]
        mapping.extend([[identity, target] for identity in matches] or [["NA", target]])
    table("mapping.tsv", ["ID_source", "ID_target"], mapping)


def read_table(path: Path, header: list[str]) -> list[dict[str, str]]:
    require(path.is_file() and path.stat().st_size < 64 * 1024, "missing or oversized result")
    with path.open(newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        require(reader.fieldnames == header, "unexpected result header")
        result = list(reader)
    require(
        all(None not in row and all(isinstance(v, str) for v in row.values()) for row in result),
        "malformed result row",
    )
    return result


def value(text: str) -> float | None:
    if text == "NA":
        return None
    number = float(text)
    require(math.isfinite(number) and 0 <= number <= 1, "invalid synthetic beta")
    return number


def read_results(
    path: Path, rust: bool = False
) -> tuple[dict[Key, float | None], dict[Key, dict[str, str]]]:
    results: dict[Key, float | None] = {}
    lineage: dict[Key, dict[str, str]] = {}
    for row in read_table(path, RUST_HEADER if rust else HEADER):
        key = (row["method"], row["target_id"], row["assay_id"])
        require(key not in results, "duplicate result identity")
        results[key] = value(row["value"])
        lineage[key] = row
    return results, lineage


def check_input_audit(path: Path, fixture: Record) -> None:
    source = cast(list[str], fixture["source_ids"])
    assays = cast(list[str], fixture["assays"])
    values = cast(list[list[float | None]], fixture["source_values"])
    rows = read_table(path, ["feature_id", "assay_id", "value", "flags"])
    expected = [
        (s, a, v)
        for s, vs in zip(source, values, strict=True)
        for a, v in zip(assays, vs, strict=True)
    ]
    require(len(rows) == len(expected), "incomplete Rust input audit")
    for row, (source_id, assay, observed) in zip(rows, expected, strict=True):
        require(
            row["feature_id"] == source_id
            and row["assay_id"] == assay
            and value(row["value"]) == observed
            and row["flags"] == ("4" if observed is None else "1"),
            "Rust input audit differs from identical declared inputs",
        )


def compare(fixture: Record, c_path: Path, r_path: Path, rust_path: Path, audit: Path) -> Record:
    """Check full named families against predeclared exact teaching answers."""
    check_input_audit(audit, fixture)
    targets = cast(list[str], fixture["target_ids"])
    assays = cast(list[str], fixture["assays"])
    mappings = cast(list[str], fixture["source_targets"])
    source_values = cast(list[list[float | None]], fixture["source_values"])
    expected = cast(dict[str, list[list[float | None]]], fixture["expected_values"])
    rust_expected: dict[Key, float | None] = {
        (method, target, assay): expected[method][i][j]
        for method in METHODS
        for i, target in enumerate(targets)
        for j, assay in enumerate(assays)
    }
    reference_expected = {
        key: observed
        for key, observed in rust_expected.items()
        if key[0] != "first_finite" and (key[0] != "mean_observed" or key[1] in mappings)
    }
    c, _ = read_results(c_path)
    r, _ = read_results(r_path)
    rust, lineage = read_results(rust_path, rust=True)
    require(c == reference_expected, "C full family, identity, missingness or value differs")
    require(r == reference_expected, "R full family, identity, missingness or value differs")
    require(rust == rust_expected, "Rust full family, identity, missingness or value differs")
    for key, row in lineage.items():
        method, target, assay = key
        members = [i for i, name in enumerate(mappings) if name == target]
        available = sum(source_values[i][assays.index(assay)] is not None for i in members)
        observed = rust[key]
        count = 0 if observed is None else available if method == "mean_observed" else 1
        # A selected missing first row keeps the source-status union: a later
        # measured replicate is recorded but cannot rescue this policy's value.
        flag = 1 if observed is not None else (4 | (1 if available else 0)) if members else 8
        require(
            row["source_indices"] == ",".join(map(str, members))
            and row["contributing_count"] == str(count)
            and row["flags"] == str(flag),
            "Rust source lineage, contributor count or missingness flag differs",
        )
    differences = [
        {
            "target_id": target,
            "assay_id": assay,
            "reference": c[("first_source_row", target, assay)],
            "first_finite": rust[("first_finite", target, assay)],
        }
        for target in targets
        for assay in assays
        if c[("first_source_row", target, assay)] != rust[("first_finite", target, assay)]
    ]
    require(
        differences == fixture["expected_first_finite_divergences"], "legacy divergence differs"
    )
    return {
        "full_source_ids": fixture["source_ids"],
        "full_target_ids": targets,
        "assay_ids": assays,
        "source_cells": 16,
        "rust_result_cells": 36,
        "reference_result_cells_each": 22,
        "matched_first_row_cells": 12,
        "matched_native_mean_cells": 10,
        "receiving_mean_unmeasured_target_cells": 2,
        "reference_collapse_prefix_groups": 5,
        "full_receiving_target_groups": 6,
        "comparison": "exact_binary64_and_NA_on_fixed_dyadic_inputs",
        "legacy_first_finite_divergences": differences,
        "reference_status_scope": "numeric_NA_only; no_C_R_mask_or_protected_status_parity",
        "scientific_admission": False,
        "production_mapping_qualified": False,
    }


def download_r(contract: Record, destination: Path) -> dict[str, str]:
    destination.mkdir()
    pins = cast(dict[str, dict[str, object]], contract["r_files"])
    hashes: dict[str, str] = {}
    opener = urllib.request.build_opener(NoRedirect())
    # Both fixed R sources share one budget, even across retries.
    deadline = time.monotonic() + 60
    for name, pin in pins.items():
        url = f"https://raw.githubusercontent.com/bioc/sesame/{contract['r_source_revision']}/R/{name}"
        with open_reference(opener, url, deadline) as response:
            require(response.url == url and response.status == 200, "R source redirect/status")
            require(time.monotonic() < deadline, "R source deadline exceeded")
            raw = response.read(cast(int, pin["bytes"]) + 1)
            require(time.monotonic() < deadline, "R source deadline exceeded")
        require(
            len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
            "R source pin differs",
        )
        path = destination / name
        with path.open("xb") as output:
            output.write(raw)
        hashes[name] = digest(path)
        require(hashes[name] == pin["sha256"], "stored R source pin differs")
    return hashes


VIEW_STAGES = (
    "source.axes",
    "source.view",
    "source.audit",
    "mapping.plan",
    "output.header",
    *(
        f"{method}.{part}"
        for method in ("first_finite", "first_source_row", "mean_observed")
        for part in ("apply", "view", "rows")
    ),
    "output.flush",
)


def view_intervals(path: Path, command_ns: int) -> dict[str, int]:
    """Convert cumulative Rust clocks into disjoint intervals inside the Cargo invocation."""
    require(type(command_ns) is int and command_ns > 0, "invalid command clock")
    require(
        not path.is_symlink() and path.is_file() and path.stat().st_size <= 2048,
        "missing or oversized view clocks",
    )
    header, *rows = path.read_bytes().decode("ascii").split("\n")
    require(
        header == "stage\telapsed_ns" and len(rows) == len(VIEW_STAGES) + 1 and rows[-1] == "",
        "incomplete view clocks",
    )
    previous = 0
    intervals: dict[str, int] = {}
    for expected, row in zip(VIEW_STAGES, rows[:-1], strict=True):
        label, _, raw = row.partition("\t")
        require(
            label == expected and raw.isdecimal() and len(raw) <= 19 and str(int(raw)) == raw,
            "invalid view stage or time",
        )
        elapsed = int(raw)
        require(previous <= elapsed <= command_ns, "view clocks outside the command")
        intervals[label] = elapsed - previous
        previous = elapsed
    require(previous > 0, "view clock did not advance")
    return intervals


def run(command: list[str], output: Path, *, stderr: Path | None = None) -> int:
    with (
        output.open("x") as stdout,
        (stderr or output.with_suffix(".stderr.log")).open("x") as errors,
    ):
        start = time.monotonic_ns()
        subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=errors, check=True, timeout=300)
        elapsed = time.monotonic_ns() - start
    require(elapsed > 0, "command clock did not advance")
    return elapsed


def execute(native: Path, rscript: Path, output: Path, contract: Record, fixture: Record) -> Record:
    sanitizers = os.environ.get("RARE_C_SANITIZERS") == "1"
    require(not sanitizers or platform.system() == "Linux", "sanitizer route requires Linux")
    sanitizer_flags = (
        ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer"]
        if sanitizers
        else []
    )
    check_source(native, contract)
    sources = {name: digest(ROOT / name) for name in SOURCE_PATHS}
    write_fixture(fixture, output / "input")
    objects = sorted((native / "src").glob("*.o"))
    require(bool(objects), "shared native objects are not built")
    linked = [*objects, native / "YAME/libyame.a", native / "YAME/htslib/libhts.a"]
    native_objects = {p.relative_to(native).as_posix(): digest(p) for p in linked}
    linker = subprocess.check_output([str(native / "YAME/yame-config"), "--libs"], text=True)
    with tempfile.TemporaryDirectory(prefix="mapping-comparators-") as folder:
        temporary = Path(folder)
        r_pins = download_r(contract, temporary / "R")
        binary = temporary / "mapping-reference"
        compile_command = [
            "cc",
            "-std=c11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            *sanitizer_flags,
            "-I" + str(native / "include"),
            str(ROOT / "scripts/tests/mapping_reference.c"),
            *map(str, objects),
            *shlex.split(linker),
            "-o",
            str(binary),
        ]
        c_compile_ns = run(compile_command, output / "c-build.log")
        binary_hash = digest(binary)
        c_ns = run(
            [
                str(binary),
                str(output / "input/source.ordering.tsv"),
                str(output / "input/target.ordering.tsv"),
                str(output / "input/values.tsv"),
                str(output / "c.tsv"),
            ],
            output / "c.log",
        )
        r_ns = run(
            [
                str(rscript),
                "--vanilla",
                str(ROOT / "scripts/tests/mapping_reference.R"),
                str(temporary / "R"),
                str(output / "input"),
                str(output / "r.tsv"),
            ],
            output / "r-session.log",
        )
    cargo_run_ns = run(
        [
            "cargo",
            f"+{RUST}",
            "run",
            "--quiet",
            "--locked",
            "--manifest-path",
            str(ROOT / "tools/sesame-rs/Cargo.toml"),
            "-p",
            "meth-preprocess",
            "--example",
            "qualify_mapping",
            "--",
            "--input-audit",
            str(output / "rust-input.tsv"),
            "--stage-times",
            str(output / "view-stages.tsv"),
        ],
        output / "rust.tsv",
        stderr=output / "rust.log",
    )
    intervals = view_intervals(output / "view-stages.tsv", cargo_run_ns)
    result = compare(
        fixture, output / "c.tsv", output / "r.tsv", output / "rust.tsv", output / "rust-input.tsv"
    )
    check_source(native, contract)
    require(
        sources == {name: digest(ROOT / name) for name in SOURCE_PATHS}, "candidate source changed"
    )
    require(
        native_objects == {p.relative_to(native).as_posix(): digest(p) for p in linked},
        "native objects changed",
    )
    result.update(
        {
            "command_elapsed_ns": {
                "c_compile": c_compile_ns,
                "c": c_ns,
                "r": r_ns,
                "cargo_run": cargo_run_ns,
            },
            "rust_intervals_ns": intervals,
            "source_sha256": sources,
            "r_source_sha256": r_pins,
            "c_adapter_binary_sha256": binary_hash,
            "c_object_sha256": native_objects,
            "reference_binaries_retained": False,
            "c_compile_command": compile_command,
            "artifacts": {
                p.relative_to(output).as_posix(): digest(p)
                for p in sorted(output.rglob("*"))
                if p.is_file()
            },
        }
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-source", type=Path, required=True)
    parser.add_argument("--rscript", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    selected = args.output.absolute()
    output = selected.resolve()
    require(
        output.is_relative_to(ROOT / "artifacts/verification")
        and not any(p.is_symlink() for p in [selected, *selected.parents]),
        "unsafe output path",
    )
    output.mkdir(parents=True, exist_ok=False)
    receipt: Record = {
        "schema_version": 1,
        "scope": "invented_mapping_fixture_only",
        "status": "failed",
        "candidate_revision": git(ROOT, "rev-parse", "HEAD"),
        "contract_sha256": digest(EVIDENCE / "contract.json"),
        "fixture_sha256": digest(EVIDENCE / "fixture.json"),
        "runtime_lock_sha256": digest(EVIDENCE / "runtime-explicit.txt"),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "scientific_admission": False,
        "production_mapping_qualified": False,
        "raw_array_parity": False,
    }
    try:
        contract, fixture = load_inputs()
        receipt["observations"] = execute(
            args.native_source.resolve(), args.rscript.resolve(), output, contract, fixture
        )
        receipt["status"] = "passed_matched_rules_with_declared_legacy_divergence"
    except HTTPException as error:
        receipt.update(error_type=type(error).__name__, error="HTTP reference transfer failed")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        receipt.update(error_type=type(error).__name__, error=str(error))
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(f"Mapping comparison {receipt['status']}: {output / 'receipt.json'}")
    return int(receipt["status"] == "failed")


if __name__ == "__main__":
    raise SystemExit(main())
