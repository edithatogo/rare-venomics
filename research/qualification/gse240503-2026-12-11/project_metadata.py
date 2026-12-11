"""Preserve scientific GEO lines while omitting unnecessary submitter contacts."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gsm", required=True, type=Path)
    parser.add_argument("--series", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    specs = (
        (args.gsm, "GSE240503-gsm-scientific.txt", b"!Sample_contact_", 858179,
         "35e1c7a19d4b0457245aa9e4c75e6ab1b3c005a5c7d286ed0a1e875173201749"),
        (args.series, "GSE240503-series-scientific.txt", b"!Series_contact_", 12956,
         "e6ce2cc45a94928b405493284878493f5cccb1a16595aca928beef34d2f1e6fc"),
    )
    args.output.mkdir(parents=True, exist_ok=True)
    receipts = []
    for source, name, prefix, size, expected in specs:
        original = source.read_bytes()
        if len(original) != size or hashlib.sha256(original).hexdigest() != expected:
            raise ValueError("source differs from the reviewed original")
        lines = original.splitlines(keepends=True)
        removed = Counter()
        kept = []
        for line in lines:
            if line.startswith(prefix):
                removed[line.split(b" = ", 1)[0].decode("ascii")] += 1
            else:
                kept.append(line)
        if len(removed) != 8:
            raise ValueError("unexpected contact-header family")
        projected = b"".join(kept)
        if any(line.startswith(prefix) for line in projected.splitlines()):
            raise ValueError("contact header survived projection")
        target = args.output / name
        target.write_bytes(projected)
        receipts.append({
            "original_file": source.name,
            "original_bytes": size,
            "original_sha256": expected,
            "projection_file": name,
            "projection_bytes": len(projected),
            "projection_sha256": hashlib.sha256(projected).hexdigest(),
            "original_line_count": len(lines),
            "retained_line_count": len(kept),
            "removed_header_counts": dict(sorted(removed.items())),
            "all_other_lines_and_line_endings_byte_exact": True,
        })
    receipt = {
        "schema_version": 1,
        "date": "2026-12-11",
        "source": "GSE240503",
        "representation": "Derived scientific metadata projections; not original response bytes.",
        "omission": "Eight unnecessary submitter contact headers per GEO record; no scientific values changed.",
        "originals_retained_privately_unchanged": True,
        "participant_linkage_inferred": False,
        "new_person_labelled_response_table": False,
        "projector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "objects": receipts,
    }
    (args.output / "projection-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
