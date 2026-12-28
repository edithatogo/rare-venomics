"""Receive full named technical-array stage families without executing producers.

Diagnostic completion and numerical parity are separate outcomes. Only aggregate
counts and artifact hashes are emitted; producer execution binding is separate.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import math
import os
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, cast

from qualify_limma import digest, read_object, require

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "research/qualification/rare-disease-foundations-2026-12-14"
CONTRACT = EVIDENCE / "technical-array-comparison/contract.json"
CONTRACT_SHA256 = "7ab5ae05137517baa75ce3595d76e963141d6c168b5afed79fb1f6c6ca3ee302"
SUPPLEMENT = EVIDENCE / "technical-array-comparison/supplementary-pair-contract.json"
SUPPLEMENT_SHA256 = "a5d04e9d4db01b658d2d5a1f29d64402254519f35b196b322160c59f768c6d3c"
HEADER = [
    "probe_id",
    "channel",
    "methylated",
    "unmethylated",
    "beta",
    "unmasked_beta",
    "detection_p",
    "mask",
]
NUMERIC = HEADER[2:7]
ENGINES = ("C", "R", "Rust")
PAIRS = (("C", "R"), ("C", "Rust"), ("R", "Rust"))
Record = dict[str, object]
Parsed = tuple[str, list[float | None], str, str | None]


def load_contract() -> Record:
    require(digest(CONTRACT) == CONTRACT_SHA256, "frozen technical contract drift")
    require(digest(SUPPLEMENT) == SUPPLEMENT_SHA256, "frozen supplementary contract drift")
    contract = read_object(CONTRACT)
    require(
        digest(EVIDENCE / "platform-fixture-source-audit.json") == contract["source_audit_sha256"],
        "technical source audit drift",
    )
    require(
        digest(ROOT / cast(str, contract["r_source_manifest"]))
        == contract["r_source_manifest_sha256"],
        "R reference source manifest drift",
    )
    return contract


def checked_inputs(root: Path, contract: Record) -> dict[str, str]:
    result: dict[str, str] = {}
    for spec in cast(dict[str, Record], contract["platforms"]).values():
        for category in ("raw_objects", "assets"):
            for pin in cast(dict[str, Record], spec[category]).values():
                name = cast(str, pin["path"])
                relative = Path(name)
                require(
                    not relative.is_absolute() and ".." not in relative.parts, "unsafe input pin"
                )
                path = root / relative
                require(
                    path.is_file() and path.stat().st_size == pin["bytes"], "input size differs"
                )
                result[name] = digest(path)
                require(result[name] == pin["sha256"], "declared input hash differs")
    return result


def bounded_line(stream: BinaryIO | gzip.GzipFile, limit: int) -> bytes:
    line = stream.readline(limit + 1)
    require(len(line) <= limit, "oversized stage or ordering line")
    return line


def fields(line: bytes) -> list[str]:
    try:
        return line.rstrip(b"\r\n").decode("utf-8").split("\t")
    except UnicodeDecodeError:
        raise ValueError("non-UTF8 stage or ordering data") from None


def ordered_ids(path: Path, count: int, line_limit: int) -> list[str]:
    result: list[str] = []
    with gzip.open(path, "rb") as stream:
        require(
            fields(bounded_line(stream, line_limit)) == ["Probe_ID", "M", "U", "col"],
            "ordering header differs",
        )
        for _ in range(count):
            row = fields(bounded_line(stream, line_limit))
            require(len(row) == 4 and bool(row[0]), "incomplete ordering identity")
            result.append(row[0])
        require(not bounded_line(stream, line_limit), "surplus ordering rows")
    require(len(set(result)) == count, "duplicate ordering identity")
    return result


def number(token: str) -> float | None:
    if token == "NA":
        return None
    require(
        token.isascii() and token.strip() == token and "_" not in token,
        "invalid numeric stage encoding",
    )
    try:
        value = float(token)
    except ValueError:
        raise ValueError("invalid numeric stage value") from None
    require(math.isfinite(value), "nonfinite numeric stage value")
    return value


def parse_row(row: list[str], identity: str, rust: bool) -> Parsed:
    require(len(row) == (9 if rust else 8), "stage schema column count differs")
    require(row[0] == identity, "complete ordered stage identity differs")
    require(row[1] in ("2", "G", "R"), "invalid channel")
    require(row[7] in ("0", "1"), "mask is not a literal binary value")
    flag: str | None = None
    if rust:
        flag = row[8]
        require(flag.isascii() and flag.isdigit(), "invalid Rust flag encoding")
        require(0 <= int(flag) <= 0xFFFFFFFF and str(int(flag)) == flag, "invalid Rust flag value")
    return row[1], [number(token) for token in row[2:7]], row[7], flag


@dataclass
class NumericComparison:
    denominator: int = 0
    paired_finite: int = 0
    both_na: int = 0
    left_na: int = 0
    right_na: int = 0
    na_mismatches: int = 0
    over_tolerance: int = 0
    maximum_absolute_error: float = 0.0
    maximum_relative_error: float = 0.0
    absolute_error_overflows: int = 0

    def add(
        self, left: float | None, right: float | None, exact: bool, absolute: float, relative: float
    ) -> None:
        self.denominator += 1
        if left is None or right is None:
            self.left_na += left is None
            self.right_na += right is None
            self.both_na += left is None and right is None
            self.na_mismatches += (left is None) != (right is None)
            return
        self.paired_finite += 1
        # Equal finite values (including signed zero) contribute zero to both
        # maxima. Keep the same acceptance rule even for nonstandard limits.
        if left == right and (exact or absolute >= 0.0 or relative >= 0.0):
            return
        difference = abs(left - right)
        scale = max(abs(left), abs(right))
        if math.isinf(difference):
            # Finite opposite-sign inputs can overflow subtraction. They fail
            # the absolute test; retain an explicit aggregate overflow marker.
            self.absolute_error_overflows += 1
            rel = abs(left / scale - right / scale)
        else:
            self.maximum_absolute_error = max(self.maximum_absolute_error, difference)
            rel = difference / scale if scale else 0.0
        self.maximum_relative_error = max(self.maximum_relative_error, rel)
        passed = left == right if exact else difference <= absolute or rel <= relative
        self.over_tolerance += not passed

    def record(self) -> Record:
        return {
            **vars(self),
            "maximum_absolute_error": None
            if self.absolute_error_overflows
            else self.maximum_absolute_error,
            "parity_passed": self.na_mismatches == 0 and self.over_tolerance == 0,
        }


def state(path: Path) -> tuple[int, int, int, int, int]:
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def compare_stage(
    paths: dict[str, Path], ids: list[str], exact: bool, comparison: Record, limits: Record
) -> Record:
    before = {engine: state(path) for engine, path in paths.items()}
    require(
        all(0 < item[2] <= cast(int, limits["max_stage_bytes"]) for item in before.values()),
        "missing or oversized stage file",
    )
    require(len({item[:2] for item in before.values()}) == 3, "producer outputs alias one file")
    line_limit = cast(int, limits["max_stage_line_bytes"])
    hashes = {engine: hashlib.sha256() for engine in ENGINES}
    metrics = {pair: [NumericComparison() for _ in NUMERIC] for pair in PAIRS}
    discrete = {pair: {"channel_mismatches": 0, "mask_mismatches": 0} for pair in PAIRS}
    absolute = cast(float, comparison["absolute_tolerance"])
    relative = cast(float, comparison["relative_tolerance"])
    flags: dict[str, int] = {}
    with ExitStack() as stack:
        streams = {engine: stack.enter_context(paths[engine].open("rb")) for engine in ENGINES}
        for engine in ENGINES:
            line = bounded_line(streams[engine], line_limit)
            hashes[engine].update(line)
            require(
                fields(line) == HEADER + (["flags"] if engine == "Rust" else []),
                "stage header differs",
            )
        for identity in ids:
            parsed: dict[str, Parsed] = {}
            for engine in ENGINES:
                line = bounded_line(streams[engine], line_limit)
                require(bool(line), "missing complete stage row")
                hashes[engine].update(line)
                parsed[engine] = parse_row(fields(line), identity, engine == "Rust")
            flag = cast(str, parsed["Rust"][3])
            flags[flag] = flags.get(flag, 0) + 1
            for pair in PAIRS:
                a, b = pair
                discrete[pair]["channel_mismatches"] += parsed[a][0] != parsed[b][0]
                discrete[pair]["mask_mismatches"] += parsed[a][2] != parsed[b][2]
                for metric, left, right in zip(
                    metrics[pair], parsed[a][1], parsed[b][1], strict=True
                ):
                    metric.add(left, right, exact, absolute, relative)
        for engine in ENGINES:
            require(not bounded_line(streams[engine], line_limit), "surplus complete stage row")
            require(state(paths[engine]) == before[engine], "stage changed while receiving")
    pairs: dict[str, Record] = {}
    for pair in PAIRS:
        numeric = {
            name: metric.record() for name, metric in zip(NUMERIC, metrics[pair], strict=True)
        }
        pairs["_vs_".join(pair)] = {
            "rows": len(ids),
            "exact_numeric": exact,
            "channel_denominator": len(ids),
            "mask_denominator": len(ids),
            **discrete[pair],
            "numeric_fields": numeric,
            "parity_passed": not any(discrete[pair].values())
            and all(item["parity_passed"] for item in numeric.values()),
        }
    return {
        "rows": len(ids),
        "pairs": {name: pairs[name] for name in ("C_vs_R", "C_vs_Rust")},
        "supplementary_pairs": {"R_vs_Rust": pairs["R_vs_Rust"]},
        "stage_files": {
            engine: {"bytes": before[engine][2], "sha256": hashes[engine].hexdigest()}
            for engine in ENGINES
        },
        "rust_flag_counts": dict(sorted(flags.items(), key=lambda item: int(item[0]))),
        "rust_flag_scope": "retained_status_distribution_not_C_R_flag_parity",
    }


def receive(input_root: Path, roots: dict[str, Path], contract: Record) -> Record:
    require(set(roots) == set(ENGINES), "complete producer roots required")
    inputs = checked_inputs(input_root, contract)
    limits = cast(Record, contract["limits"])
    comparison = cast(Record, contract["comparison"])
    stages = cast(list[str], contract["stages"])
    platforms = cast(dict[str, Record], contract["platforms"])
    stage_paths = [
        root / platform / (stage + ".tsv")
        for root in roots.values()
        for platform in platforms
        for stage in stages
    ]
    require(
        sum(path.stat().st_size for path in stage_paths)
        <= cast(int, limits["max_stage_output_total_bytes"]),
        "total stage output bound exceeded",
    )
    results: dict[str, Record] = {}
    parity: list[bool] = []
    supplementary: list[bool] = []
    for platform, spec in platforms.items():
        count = cast(int, spec["rows"])
        require(0 < count <= cast(int, limits["max_stage_rows"]), "invalid full family count")
        ordering = cast(Record, cast(Record, spec["assets"])["ordering"])
        ids = ordered_ids(
            input_root / cast(str, ordering["path"]),
            count,
            cast(int, limits["max_stage_line_bytes"]),
        )
        results[platform] = {}
        for stage in stages:
            result = compare_stage(
                {engine: roots[engine] / platform / (stage + ".tsv") for engine in ENGINES},
                ids,
                stage in cast(list[str], comparison["exact_stages"]),
                comparison,
                limits,
            )
            results[platform][stage] = result
            parity.extend(
                cast(bool, pair["parity_passed"])
                for pair in cast(dict[str, Record], result["pairs"]).values()
            )
            supplementary.extend(
                cast(bool, pair["parity_passed"])
                for pair in cast(dict[str, Record], result["supplementary_pairs"]).values()
            )
            print(f"Received complete {platform}/{stage}: {count} rows", flush=True)
    require(
        checked_inputs(input_root, contract) == inputs, "source inputs changed during receiving"
    )
    return {
        "status": "diagnostic_complete",
        "full_families_validated": True,
        "all_parity_passed": all(parity),
        "parity_qualification": "passed" if all(parity) else "held",
        "supplementary_all_parity_passed": all(supplementary),
        "supplementary_overrides_primary": False,
        "platforms": results,
        "input_sha256": inputs,
        "producer_execution_binding": "separate_source_bound_execution_receipts_required",
    }


def main(argv: list[str] | None = None) -> int:
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--c-root", type=Path, required=True)
    parser.add_argument("--r-root", type=Path, required=True)
    parser.add_argument("--rust-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output.absolute()
    require(
        output.resolve().is_relative_to(ROOT / "artifacts/verification")
        and not any(path.is_symlink() for path in [output, *output.parents]),
        "unsafe output path",
    )
    require(not output.exists(), "output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    receipt: Record = {
        "schema_version": 1,
        "status": "invalid",
        "contract_sha256": CONTRACT_SHA256,
        "supplementary_contract_sha256": SUPPLEMENT_SHA256,
        "receiver_sha256": digest(Path(__file__)),
        "scientific_admission": False,
        "per_probe_values_retained": False,
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
    }
    try:
        contract = load_contract()
        receipt.update(
            receive(
                args.input_root,
                {"C": args.c_root, "R": args.r_root, "Rust": args.rust_root},
                contract,
            )
        )
        require(load_contract() == contract, "technical contracts changed during receiving")
        require(digest(Path(__file__)) == receipt["receiver_sha256"], "receiver source changed")
    except (OSError, ValueError, EOFError) as error:
        receipt.update(status="invalid", error_type=type(error).__name__, error=str(error))
    with output.open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Technical array receiving {receipt['status']}: {output}")
    return int(receipt["status"] == "invalid")


if __name__ == "__main__":
    raise SystemExit(main())
