"""Verify the pinned GSE126575 metadata and prepare its explicit local assay design.

This administrative operation does not read counts or admit scientific execution.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import shutil
import sys
from pathlib import Path
from typing import TypedDict, cast

from venomics_metadata import read_source

SOURCE_BYTES = 588248
SOURCE_SHA256 = "5d7c6c616b85e765c545affeca1a2cf0dbd5ade5fb20c945e94843d4cf741bd2"
FIELDS = {
    "!Sample_title = ": "title",
    "!Sample_organism_ch1 = ": "organism",
    "!Sample_characteristics_ch1 = venom treatment: ": "treatment",
    "!Sample_characteristics_ch1 = time post-treatment: ": "time",
    "!Sample_characteristics_ch1 = cell line: ": "cell_line",
}


class Assay(TypedDict):
    assay_id: str
    plate: str
    time_h: int
    treatment: str


def position(value: str) -> tuple[str, str, int]:
    match = re.fullmatch(r"(V[12])([A-H])(0?[1-9]|1[0-2])", value)
    if match is None:
        raise ValueError("Invalid source plate/well coordinate")
    return match[1], match[2], int(match[3])


def canonical_assay(value: str) -> str:
    plate, row, column = position(value)
    return f"{plate}{row}{column}"


def parse_design(raw: bytes) -> list[Assay]:
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in raw.decode("utf-8").splitlines():
        if line.startswith("^SAMPLE = "):
            accession = line.removeprefix("^SAMPLE = ")
            if re.fullmatch(r"GSM[0-9]+", accession) is None:
                raise ValueError("Invalid source assay accession")
            current = {"accession": accession}
            entries.append(current)
        for prefix, field in FIELDS.items():
            if line.startswith(prefix):
                if current is None or field in current:
                    raise ValueError("Missing sample boundary or duplicate selected metadata field")
                current[field] = line.removeprefix(prefix)
    if len(entries) != 192 or len({entry["accession"] for entry in entries}) != 192:
        raise ValueError("Expected 192 unique deposited assay records")
    result: list[Assay] = []
    for entry in entries:
        if set(entry) != {"accession", *FIELDS.values()}:
            raise ValueError("Missing required assay metadata")
        plate, row, column = position(entry["title"])
        slot = ((column - 1) % 4) * 8 + "ABCDEFGH".index(row)
        treatment = str(slot + 1) if slot < 25 else "Water" if slot < 29 else "Untreated"
        time = (6, 24, 36)[(column - 1) // 4]
        if (
            entry["organism"] != "Homo sapiens"
            or entry["cell_line"] != "IMR-32"
            or entry["treatment"] != treatment
            or entry["time"] != str(time)
        ):
            raise ValueError("Source characteristics disagree with the qualified context/layout")
        result.append(
            {
                "assay_id": canonical_assay(entry["title"]),
                "plate": plate,
                "time_h": time,
                "treatment": entry["treatment"],
            }
        )
    if len({row["assay_id"] for row in result}) != 192:
        raise ValueError("Duplicate plate/well coordinate")
    return sorted(result, key=lambda row: position(row["assay_id"]))


def prepare(metadata: Path, output: Path) -> dict[str, object]:
    raw, source = read_source(metadata)
    if len(raw) != SOURCE_BYTES or hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("Metadata differs from the accepted source pin")
    rows = parse_design(raw)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=["assay_id", "plate", "time_h", "treatment"], lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(rows)
    payload = buffer.getvalue().encode("utf-8")
    receipt: dict[str, object] = {
        "schema_version": 1,
        "source": source,
        "assays": len(rows),
        "paired_comparisons": 75,
        "blocks": [
            {"plate": plate, "time_h": time, "venom": 25, "water": 4, "untreated": 3}
            for plate in ("V1", "V2")
            for time in (6, 24, 36)
        ],
        "design_sha256": hashlib.sha256(payload).hexdigest(),
        "analysis_admitted": False,
        "n1_frozen": False,
        "independent_biological_units": None,
        "scope": "Pinned public metadata and plate-layout checks; no counts or outcome analysis",
    }
    # Create before the cleanup scope so an existing directory is never removed.
    output.mkdir()
    try:
        (output / "design.csv").write_bytes(payload)
        (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(output)
        raise
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        prepare(cast(Path, args.metadata), cast(Path, args.output_dir))
    except (OSError, ValueError) as error:
        print(f"VenomSeq design preparation failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
