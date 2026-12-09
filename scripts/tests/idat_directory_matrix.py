"""Enumerate directory orders of the invented five-field IDAT only."""

import argparse
import hashlib
import json
import struct
from collections import Counter
from itertools import permutations
from pathlib import Path


def variants(raw):
    if len(raw) < 66 or struct.unpack_from("<4sqi", raw) != (b"IDAT", 3, 5):
        raise ValueError("expected the five-field invented IDAT v3 header")
    entries = [raw[i : i + 10] for i in range(16, 66, 10)]
    codes = [struct.unpack_from("<H", entry)[0] for entry in entries]
    if set(codes) != {1000, 102, 103, 104, 107}:
        raise ValueError("expected five distinct numeric fields")
    for index, directory in enumerate(permutations(entries)):
        yield f"directory_{index:03d}.idat", raw[:16] + b"".join(directory) + raw[66:]


def main():
    from idat_conformance_cases import Case, cases
    from idat_reader_compare import observe

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("before", "after"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    original = next(case for case in cases() if case.name == "numeric.idat")
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    inputs = root / "inputs"
    inputs.mkdir()
    observations = []
    for name, data in variants(original.payload):
        path = inputs / name
        path.write_bytes(data)
        case = Case(name, data, "accept_numeric", original.rows)
        observations.append(
            observe(case, path, [str(args.binary.resolve())], root / "cases" / name, timeout=5)
        )
    counts = Counter(item["status"] for item in observations)
    statuses = {item["name"]: item["status"] for item in observations}
    observed = len(observations) == 120 and not any(
        counts[name] for name in ("launch_error", "timeout", "signal", "adapter_error")
    )
    # Index 119 is the full reversal in the original independent fixture.
    if args.stage == "before":
        expected = (
            observed
            and counts["numeric_match"] < 120
            and statuses.get("directory_119.idat") == "unexpected_reject"
        )
    else:
        expected = observed and counts["numeric_match"] == 120
    receipt = {
        "schema_version": 1,
        "stage": args.stage,
        "scope": "invented five-field directory-order regression only",
        "original_sha256": hashlib.sha256(original.payload).hexdigest(),
        "binary_sha256": hashlib.sha256(args.binary.read_bytes()).hexdigest(),
        "summary": dict(counts),
        "results": observations,
        "expected_stage_outcome_observed": expected,
        "reader_qualified": False,
        "scientific_admission": False,
    }
    (root / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(counts), sort_keys=True))
    return int(not expected)


if __name__ == "__main__":
    raise SystemExit(main())
