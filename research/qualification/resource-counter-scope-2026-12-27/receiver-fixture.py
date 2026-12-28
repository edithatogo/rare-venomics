"""Invented input for a single complete, bounded Python stage comparison.

Run with the inherited short-command collector. The caller prepares the files
once before measuring. Printing the complete result makes the oracle cover all
three pairs, hashes, counts, missing values, masks and numerical errors.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import qualify_technical_arrays as receiver  # noqa: E402

ROWS = 40_000
CASES = ("equal", "mixed", "unequal", "missing")
OPTIONS: receiver.Record = {"absolute_tolerance": 1e-12, "relative_tolerance": 1e-12}
LIMITS: receiver.Record = {"max_stage_bytes": 8_000_000, "max_stage_line_bytes": 200}


def row(case: str, i: int, arm: int) -> list[str]:
    """C, R and Rust are wire labels. No native code or measured arrays are used."""
    base = i % 4096
    values = [str(base), "0.23456789", "0.25", "-0", "1e-9"]
    channel = ("2", "G", "R")[i % 3]
    mask = str(i % 2)
    if case == "mixed":
        if i % 4 == 0:
            values[0] = ("0.5", "0.5000000000001", "0.5001")[arm]
            values[2] = ("NA", "0", "-0")[arm]
        if i % 7 == 0:
            values[4] = "NA"
        if i % 19 == 0:
            channel, mask = ("R", "G", "2")[arm], str(arm % 2)
    elif case == "unequal":
        values = [str(base + arm + j) for j in range(5)]
    elif case == "missing":
        values = ["NA" if (i + j + arm) % 7 else "0" for j in range(5)]
    return [channel, *values, mask, *([str(base)] if arm == 2 else [])]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "compare"))
    parser.add_argument("case", choices=CASES)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    directory = args.directory / args.case
    paths = {engine: directory / (engine + ".tsv") for engine in receiver.ENGINES}
    ids = [f"fixture{i:05d}" for i in range(ROWS)]
    if args.mode == "prepare":
        directory.mkdir()
        for arm, path in enumerate(paths.values()):
            with path.open("x", encoding="ascii", newline="\n") as stream:
                print(*receiver.HEADER, *(["flags"] if arm == 2 else []), sep="\t", file=stream)
                for i, name in enumerate(ids):
                    print(name, *row(args.case, i, arm), sep="\t", file=stream)
        return
    result = receiver.compare_stage(paths, ids, args.case == "equal", OPTIONS, LIMITS)
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
