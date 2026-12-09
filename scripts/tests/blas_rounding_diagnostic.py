#!/usr/bin/env python3
"""Prepare and receive bounded actual R/BLAS observations on invented inputs only."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import struct
import subprocess
from fractions import Fraction
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
RETAINED = ROOT / "research/releases/2026-12-09-native-method-diagnostics/payloads"
REFERENCE_SHA = "fca29f73e45225691bf3a4de2a2c598b6382896915b388bf62e0e07846736506"
FAILURE_SHA = {
    18: "0493e0e82b2478232b41ac28aaeef38fd8404b791bfe928144dbcd1d1345279f",
    22: "7cbb54ec775e32c414b914c790863472a2beeb226dd90d3d20cd0b26853db7cc",
}
# Additional observed IDs in actual PR188 artifacts16306638651/16306923343.
ADDED = {18: [359645, 396535], 22: [190169, 335621, 389902, 406766]}
CURRENT_ARTIFACT = {
    18: {
        "id": 16306923343,
        "sha256": "59541497f7d08f7cd06ac7518f14cf7063f8a65f6cd88d704833b86c0140684e",
    },
    22: {
        "id": 16306638651,
        "sha256": "dc331363a0f4911fa0bc75e3ed52d70a6cbd6e99f49be56cbd74d7c225935b58",
    },
}
SOURCE_PATHS = (
    ".github/workflows/native-method-qualification.yml",
    "scripts/tests/blas_rounding_diagnostic.py",
    "scripts/tests/qualify_blas_rounding.R",
    "scripts/tests/blas_rounding_state.c",
    "scripts/tests/qualify_rust_scale_oracle.R",
    "scripts/qualify_limma.py",
)
CONTROLS = [1, 2, 3, 4, 15, 16, 31, 32, 101, 102, 103, 10000, 204483, 408966]
CORE_FLAGS = {
    "Haswell": {"sse2", "avx", "avx2", "fma"},
    "Cooperlake": {
        "sse2",
        "avx",
        "avx2",
        "fma",
        "avx512f",
        "avx512cd",
        "avx512dq",
        "avx512bw",
        "avx512vl",
        "avx512_bf16",
    },
}
SYMBOLS = {
    "configuration_library": "openblas_get_config",
    "core_library": "openblas_get_corename",
    "threads_library": "openblas_get_num_threads",
    "ddot_library": "ddot_",
    "dnrm2_library": "dnrm2_",
    "daxpy_library": "daxpy_",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n")


def read_observation(profile: Path, suffix: str = "") -> tuple[dict, dict]:
    with (profile / f"blas-state{suffix}.tsv").open() as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        rows = list(reader)
        if any(set(row) != {"key", "value"} or None in row.values() for row in rows):
            raise ValueError("Actual BLAS state row is malformed")
        if reader.fieldnames != ["key", "value"] or [row["key"] for row in rows] != [
            "configuration",
            "core",
            "threads",
            *SYMBOLS,
        ]:
            raise ValueError("Actual BLAS state schema differs")
    state = {row["key"]: row["value"] for row in rows}
    with (profile / f"symbol-libraries{suffix}.tsv").open() as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        rows = list(reader)
        if any(
            set(row) != {"state_key", "symbol", "reported_path", "path", "sha256"}
            or None in row.values()
            for row in rows
        ):
            raise ValueError("Actual symbol-library row is malformed")
        if reader.fieldnames != ["state_key", "symbol", "reported_path", "path", "sha256"] or [
            row["state_key"] for row in rows
        ] != list(SYMBOLS):
            raise ValueError("Actual symbol-library schema differs")
    libraries = {}
    for row in rows:
        path = PurePosixPath(row["path"])
        digest = row["sha256"]
        if (
            row["symbol"] != SYMBOLS[row["state_key"]]
            or row["reported_path"] != state[row["state_key"]]
            or not path.is_absolute()
            or str(path) != row["path"]
            or ".." in path.parts
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ValueError("Actual symbol-library identity is invalid")
        if any(p["path"] == row["path"] and p["sha256"] != digest for p in libraries.values()):
            raise ValueError("One actual library path has inconsistent SHA256 values")
        libraries[row["symbol"]] = row
    if len({libraries[symbol]["path"] for symbol in list(SYMBOLS.values())[:3]}) != 1:
        raise ValueError("Actual OpenBLAS query APIs use different libraries")
    return state, libraries


def prepare(n: int, out: Path) -> None:
    reference = ROOT / "scripts/tests/qualify_rust_scale_oracle.R"
    retained = RETAINED / f"rust-{n}" / "t-failures.json"
    if sha(reference) != REFERENCE_SHA or sha(retained) != FAILURE_SHA[n]:
        raise ValueError("Preserved reference/diagnostic source identity differs")
    failures = json.loads(retained.read_text())
    previous = {int(row["feature_id"].removeprefix("synthetic-f")) for row in failures}
    selected = sorted(previous | set(ADDED[n]) | set(CONTROLS))
    if len(previous) != (18 if n == 18 else 762) or not all(1 <= i <= 408966 for i in selected):
        raise ValueError("Unexpected selected diagnostic family")
    out.mkdir(parents=True, exist_ok=False)
    fixture = out / "fixture"
    fixture.mkdir()
    samples = [f"synthetic-s{j:02d}" for j in range(1, n + 1)]
    chips = 5 if n == 22 else 4
    columns = ["intercept", "case", "sex", *[f"chip{k}" for k in range(2, chips + 1)]]
    design = []
    for j in range(1, n + 1):
        chip = ((j - 1) // 2) % chips + 1
        design.append(
            [1, (j - 1) % 2, (j // 3) % 2, *[int(chip == k) for k in range(2, chips + 1)]]
        )
    with (fixture / "design.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["row", *columns])
        writer.writerows([name, *row] for name, row in zip(samples, design, strict=True))
    with (fixture / "contrasts.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["row", "case"])
        writer.writerows([name, int(name == "case")] for name in columns)
    with (fixture / "input_log2.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["row", *samples])
        for i in selected:
            values = []
            for j, row in enumerate(design, 1):
                chip = ((j - 1) // 2) % chips + 1
                value = (
                    Fraction(i % 23 - 11, 16)
                    + Fraction(i % 31 - 15, 16) * row[1]
                    + Fraction(row[2], 8)
                    + Fraction(chip, 16)
                    + Fraction((i % 7 + 1) * ((i % 97 + 13 * j + (i % 17) * j * j) % 29 - 14), 128)
                )
                if Fraction(float(value)) != value:
                    raise ValueError("Synthetic value is not exactly binary64 representable")
                values.append("NA" if i % 101 == 2 and j == 1 else format(float(value), ".17g"))
            writer.writerow([f"synthetic-f{i:06d}", *values])
    (out / "feature-numbers.txt").write_text("\n".join(map(str, selected)) + "\n")
    cpuinfo = Path("/proc/cpuinfo").read_text()
    flag_sets = [
        set(line.split(":", 1)[1].split())
        for line in cpuinfo.splitlines()
        if line.startswith("flags") and ":" in line
    ]
    flags = set.intersection(*flag_sets) if flag_sets else set()
    cores = {
        name: {"supported": required <= flags, "missing_flags": sorted(required - flags)}
        for name, required in CORE_FLAGS.items()
    }
    write_json(
        out / "capabilities.json",
        {
            "required_isa_policy": "conservative full core capability",
            "observed_common_flags": sorted(flags),
            "cores": cores,
        },
    )
    (out / "run-cores.txt").write_text(
        "".join(name + "\n" for name, entry in cores.items() if entry["supported"])
    )
    write_json(
        out / "selection.json",
        {
            "samples": n,
            "feature_numbers": selected,
            "retained_failure_sha256": sha(retained),
            "retained_failure_count": len(previous),
            "additional_PR188_failure_ids": ADDED[n],
            "current_PR188_artifact": CURRENT_ARTIFACT[n],
            "fixed_controls": CONTROLS,
            "original_generator_sha256": sha(reference),
            "source_sha256": {name: sha(ROOT / name) for name in SOURCE_PATHS},
            "fixture_sha256": {p.name: sha(p) for p in fixture.iterdir()},
            "scope": "Invented subset; coefficients and ordinary uncertainty only, no eBayes/BH family",
            "scientific_admission": False,
            "production_accepted": False,
        },
    )


def receive(n: int, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    receipt = {
        "observation_schema": "blas-symbol-map-v1",
        "samples": n,
        "source_revision": os.environ.get("GITHUB_SHA")
        or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "scope": "Bounded actual R coefficient observation, not full-family t acceptance",
        "status": "failed",
        "scientific_admission": False,
        "production_accepted": False,
        "original_scale_acceptance_changed": False,
        "symbol_resolution_scope": "RTLD_DEFAULT public symbol origins; internal kernels not traced",
        "profiles": {name: {"status": "unverified"} for name in CORE_FLAGS},
    }
    try:
        selection = json.loads((out / "selection.json").read_text())
        capabilities = json.loads((out / "capabilities.json").read_text())
        ids = [f"synthetic-f{i:06d}" for i in selection["feature_numbers"]]
        if selection["samples"] != n or any(
            sha(out / "fixture" / name) != value
            for name, value in selection["fixture_sha256"].items()
        ):
            raise ValueError("Selected input identity changed")
        observed = {}
        for core in CORE_FLAGS:
            capability = capabilities["cores"][core]
            if not capability["supported"]:
                receipt["profiles"][core] = {
                    "status": "not_run",
                    "reason": "unsupported_isa",
                    "missing_flags": capability["missing_flags"],
                }
                continue
            try:
                profile = out / core
                exit_code = int((profile / "exit.txt").read_text().strip())
                details = {"actual_exit_code": exit_code}
                receipt["profiles"][core] = details
                # Failed actual R runs retain any complete early observation too.
                if (profile / "symbol-libraries.tsv").exists():
                    state, libraries = read_observation(profile)
                    details.update(actual_state=state, symbol_libraries=libraries)
                if exit_code != 0:
                    raise ValueError(f"Actual R exited {exit_code} for {core}; log retained")
                state, libraries = read_observation(profile)
                details.update(actual_state=state, symbol_libraries=libraries)
                after_state, after_libraries = read_observation(profile, "-after")
                details.update(after_state=after_state, after_symbol_libraries=after_libraries)
                if state != after_state or libraries != after_libraries:
                    raise ValueError(
                        "Actual BLAS state or symbol-library map changed during fitting"
                    )
                if (
                    state["core"] != core
                    or state["threads"] != "1"
                    or not state["configuration"].startswith("OpenBLAS 0.3.26 ")
                ):
                    raise ValueError("Actual BLAS version/core/thread state differs")
                if (profile / "verification.txt").read_text().splitlines() != [
                    "input_binary64_identical=true",
                    "design_identical=true",
                    "contrast_identical=true",
                    "blas_state_unchanged=true",
                    "symbol_library_map_unchanged=true",
                ]:
                    raise ValueError("Actual R input verification incomplete")
                with (profile / "coefficients.csv").open() as stream:
                    rows = list(csv.DictReader(stream))
                if [row["feature_id"] for row in rows] != ids:
                    raise ValueError("Actual R coefficient family differs")
                for row in rows:
                    value = float(row["estimate"])
                    if (
                        not math.isfinite(value)
                        or struct.pack(">d", value).hex() != row["estimate_hex"]
                    ):
                        raise ValueError("Exact binary64 coefficient serialization differs")
                    if any(
                        not math.isfinite(float(row[field]))
                        for field in ("stdev_unscaled", "sigma", "ordinary_se", "df_residual")
                    ):
                        raise ValueError("Actual ordinary uncertainty is nonfinite")
                observed[core] = rows
                details.update(status="observed", rows=len(rows))
            except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
                receipt["profiles"][core].update(
                    status="failed",
                    error_type=type(error).__name__,
                    error=str(error),
                    log=f"{core}/run.log",
                )
        if len(observed) == 2:
            if (
                receipt["profiles"]["Haswell"]["symbol_libraries"]
                != receipt["profiles"]["Cooperlake"]["symbol_libraries"]
            ):
                raise ValueError("The two actual processes used different symbol-library maps")
            differences = [
                {"feature_id": a["feature_id"], "Haswell": a, "Cooperlake": b}
                for a, b in zip(observed["Haswell"], observed["Cooperlake"], strict=True)
                if a["estimate_hex"] != b["estimate_hex"]
            ]
            write_json(out / "coefficient-differences.json", differences)
            receipt["changed_coefficient_rows"] = len(differences)
        if any(profile["status"] == "failed" for profile in receipt["profiles"].values()):
            receipt["status"] = "failed"
        else:
            receipt["status"] = "observed" if len(observed) == 2 else "incomplete_observation"
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        receipt["error_type"] = type(error).__name__
        receipt["error"] = str(error)
    receipt["files"] = {
        str(p.relative_to(out)): {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.name != "receipt.json"
    }
    write_json(out / "receipt.json", receipt)
    print(json.dumps({key: receipt[key] for key in ("samples", "status", "profiles")}, indent=2))
    return int(receipt["status"] == "failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "receive"))
    parser.add_argument("samples", type=int, choices=(18, 22))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.samples, args.output)
    else:
        raise SystemExit(receive(args.samples, args.output))
