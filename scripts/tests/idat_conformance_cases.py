"""Invented IDAT v3 inputs for SRS-01; not an IDAT reader or scientific data.

Numeric layout documented by the pinned C and R readers. Expected rows are
chosen independently of any parser. The stricter prospective reject policy
is not a claim that either predecessor already rejects every malformed input.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import struct
from dataclasses import dataclass
from pathlib import Path

Row = tuple[int, int, int, int]  # address, mean, SD, bead count
RunInfo = tuple[tuple[str, ...], ...]
ROWS: tuple[Row, ...] = ((11, 0, 1, 0), (23, 32768, 256, 3), (41, 65535, 65535, 255))
RUN_INFO: RunInfo = (("t1", "scan", "p1", "c1", "v1"), ("t2", "scan", "p2", "c2", "v2"))


@dataclass(frozen=True)
class Case:
    name: str
    payload: bytes
    disposition: str
    rows: tuple[Row, ...] | None = None
    reason: str | None = None
    barcode: str | None = None
    run_info: RunInfo | None = None


def string_field(value: str) -> bytes:
    data = value.encode("ascii")
    size = len(data)
    prefix = bytearray()
    while size >= 128:
        prefix.append((size & 127) | 128)
        size >>= 7
    prefix.append(size)
    return bytes(prefix) + data


def numeric_fields(rows: tuple[Row, ...]) -> list[tuple[int, bytes]]:
    return [
        (1000, struct.pack("<i", len(rows))),
        (102, b"".join(struct.pack("<I", row[0]) for row in rows)),
        (103, b"".join(struct.pack("<H", row[2]) for row in rows)),
        (104, b"".join(struct.pack("<H", row[1]) for row in rows)),
        (107, bytes(row[3] for row in rows)),
    ]


def encode(fields: list[tuple[int, bytes]], *, permute: bool = False) -> bytes:
    offset = 16 + 10 * len(fields)
    directory = []
    for code, payload in fields:
        directory.append(struct.pack("<Hq", code, offset))
        offset += len(payload)
    if permute:
        directory.reverse()  # physical payload order is unchanged
    return (
        struct.pack("<4sqi", b"IDAT", 3, len(fields))
        + b"".join(directory)
        + b"".join(payload for _, payload in fields)
    )


def cases() -> tuple[Case, ...]:
    fields = numeric_fields(ROWS)
    raw = encode(fields)
    valid = [
        Case("numeric.idat", raw, "accept_numeric", ROWS),
        Case("directory_permuted.idat", encode(fields, permute=True), "accept_numeric", ROWS),
        Case(
            "numeric.idat.gz", gzip.compress(raw, compresslevel=0, mtime=0), "accept_numeric", ROWS
        ),
    ]
    for length in (127, 128, 255, 256):
        barcode = "A" * length
        run = struct.pack("<i", len(RUN_INFO)) + b"".join(
            string_field(value) for record in RUN_INFO for value in record
        )
        payload = encode([*fields, (402, string_field(barcode)), (300, run)])
        valid.append(
            Case(
                f"metadata_{length}.idat",
                payload,
                "accept_numeric",
                ROWS,
                barcode=barcode,
                run_info=RUN_INFO,
            )
        )
    red = ((11, 10, 2, 1), (23, 500, 10, 4), (41, 1000, 15, 5))
    wrong = ((11, 10, 2, 1), (23, 500, 10, 4), (42, 1000, 15, 5))
    for name, rows in (
        ("pair_green.idat", ROWS),
        ("pair_red.idat", red),
        ("pair_red_reordered.idat", tuple(reversed(red))),
        ("pair_red_wrong.idat", wrong),
    ):
        valid.append(Case(name, encode(numeric_fields(rows)), "accept_numeric", rows))

    # Mutations deliberately challenge the selected contract; no parser is run here.
    sd_offset = struct.unpack_from("<q", raw, 38)[0]
    malformed = (
        ("bad_magic.idat", b"FAIL" + raw[4:], "magic"),
        ("short_header.idat", raw[:12], "truncated header"),
        ("version2.idat", raw[:4] + struct.pack("<q", 2) + raw[12:], "unsupported version"),
        ("missing_sd.idat", encode([f for f in fields if f[0] != 103]), "required field"),
        ("duplicate_mean.idat", encode([*fields, fields[3]]), "duplicate field"),
        (
            "offset_negative.idat",
            raw[:18] + struct.pack("<q", -1) + raw[26:],
            "negative offset",
        ),
        (
            "offset_past_eof.idat",
            raw[:18] + struct.pack("<q", len(raw) + 1) + raw[26:],
            "out of range",
        ),
        (
            "offset_into_header.idat",
            raw[:18] + struct.pack("<q", 4) + raw[26:],
            "header overlap",
        ),
        (
            "overlap_fields.idat",
            raw[:48] + struct.pack("<q", sd_offset) + raw[56:],
            "field overlap",
        ),
        ("truncated_beads.idat", raw[:-1], "truncated required payload"),
        ("zero_count.idat", encode([(1000, struct.pack("<i", 0)), *fields[1:]]), "zero count"),
        (
            "implausible_count.idat",
            encode([(1000, struct.pack("<i", 2147483647)), *fields[1:]]),
            "bounded count",
        ),
        (
            "duplicate_address.idat",
            encode(numeric_fields((ROWS[0], ROWS[0], ROWS[2]))),
            "duplicate address",
        ),
    )
    return (
        *valid,
        *(Case(name, payload, "reject", reason=reason) for name, payload, reason in malformed),
    )


def write_corpus(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=False)
    records = []
    for case in cases():
        (output / case.name).write_bytes(case.payload)
        records.append(
            {
                "name": case.name,
                "bytes": len(case.payload),
                "sha256": hashlib.sha256(case.payload).hexdigest(),
                "expected": case.disposition,
                "rows": case.rows,
                "reason": case.reason,
                "barcode": case.barcode,
                "run_info": case.run_info,
            }
        )
    manifest = {
        "schema_version": 1,
        "scope": "invented SRS-01 IDAT v3 conformance; not native reader acceptance",
        "scientific_admission": False,
        "cases": records,
        "pairs": [
            {"green": "pair_green.idat", "red": "pair_red.idat", "expected": "accept"},
            {"green": "pair_green.idat", "red": "pair_red_reordered.idat", "expected": "reject"},
            {"green": "pair_green.idat", "red": "pair_red_wrong.idat", "expected": "reject"},
        ],
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    write_corpus(parser.parse_args().output)
