"""Replay bounded source-version checks; no network, fitting or functional analysis."""

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

PINS = {
    "pride-files-corrected.json": (
        72163,
        "efe9dc937fef5705ff985afbf4330628ed197f20194050b1a4b79e60fbcb1b90",
    ),
    "morbakka-historical-versions.gb": (
        13531,
        "1074b2c3bd4de4e9b84664ec9eede1608428136b84710696e10fc2d4026336e8",
    ),
    "morbakka-current-versions.gb": (
        13533,
        "ca39176bfff9953a6ce5760ca560b51030c3e0b8e87f2be6876d1bca254e51fe",
    ),
    "morbakka-prior-current.gb": (
        48404,
        "9b4a0c25aca59334f65aa9d032dac6aaa5dd539e6332264280ad5ab8e3cd3910",
    ),
    "morbakka-article.xml": (
        63636,
        "0a271143e128c75d351d862dd0280ddff501f3de5fee5f7a81e580d6a5197dca",
    ),
}
REVISED = ("PV987723", "PV987728", "PV987729")
ALL_CURRENT = (
    "PV987722.1",
    "PV987723.2",
    "PV987724.1",
    "PV987725.1",
    "PV987726.1",
    "PV987727.1",
    "PV987728.2",
    "PV987729.2",
)


def read_pinned(directory, name):
    raw = (directory / name).read_bytes()
    size, digest = PINS[name]
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"source identity differs: {name}")
    return raw


def genbank_projection(raw, expected):
    """Return identity metadata without exporting sequence bases or contact fields."""
    text = raw.decode("utf-8")
    if not text.rstrip().endswith("//"):
        raise ValueError("unterminated GenBank response")
    result = {}
    for record in text.split("//")[:-1]:

        def field(pattern):
            matches = re.findall(pattern, record, re.MULTILINE)
            if len(matches) != 1:
                raise ValueError(f"expected exactly one field: {pattern}")
            return matches[0]

        version = field(r"^VERSION\s+(\S+)")
        if version in result:
            raise ValueError("duplicate accession version")
        declared_length = int(field(r"^LOCUS\s+\S+\s+(\d+) bp\s"))
        definition = field(r"^DEFINITION\s+(.+)")
        organism = field(r"^\s+ORGANISM\s+(.+)")
        if organism != "Morbakka virulenta":
            raise ValueError("unexpected organism")
        parts = record.split("\nORIGIN")
        if len(parts) != 2:
            raise ValueError("expected one sequence section")
        sequence = re.sub(r"[\s0-9]", "", parts[1]).lower()
        if not re.fullmatch(r"[acgtryswkmbdhvn]+", sequence):
            raise ValueError("invalid sequence alphabet")
        if len(sequence) != declared_length:
            raise ValueError("declared and observed sequence lengths differ")
        result[version] = {
            "version": version,
            "chromosome": field(r'/chromosome="([^"]+)"'),
            "length_bp": declared_length,
            "sequence_sha256_lowercase_bases": hashlib.sha256(
                sequence.encode()
            ).hexdigest(),
            "definition": definition,
            "specimen_voucher": field(r'/specimen_voucher="([^"]+)"'),
            "collection_date": field(r'/collection_date="([^"]+)"'),
        }
    if set(result) != set(expected):
        raise ValueError("returned accession versions differ from requested set")
    return result


def qualify(directory):
    originals = {name: read_pinned(directory, name) for name in PINS}
    files = json.loads(originals["pride-files-corrected.json"])
    if not isinstance(files, list) or len({row["fileName"] for row in files}) != len(
        files
    ):
        raise ValueError("PRIDE inventory is not a unique file list")
    historical = genbank_projection(
        originals["morbakka-historical-versions.gb"], [f"{acc}.1" for acc in REVISED]
    )
    current = genbank_projection(
        originals["morbakka-current-versions.gb"], [f"{acc}.2" for acc in REVISED]
    )
    prior = genbank_projection(originals["morbakka-prior-current.gb"], ALL_CURRENT)
    paper = ET.fromstring(originals["morbakka-article.xml"])
    tables = [
        table
        for table in paper.findall(".//table-wrap")
        if table.findtext("label") == "Table 1."
    ]
    if len(tables) != 1:
        raise ValueError("expected one article Table 1")
    lengths = {}
    for row in tables[0].findall(".//tr")[1:]:
        cells = ["".join(cell.itertext()).strip() for cell in row]
        if (
            len(cells) != 4
            or not re.fullmatch(r"Chr[1-8]", cells[0])
            or cells[0] in lengths
        ):
            raise ValueError("unexpected chromosome table row")
        lengths[cells[0]] = int(cells[1])
    if set(lengths) != {f"Chr{i}" for i in range(1, 9)}:
        raise ValueError("incomplete chromosome table")
    return {
        "schema_version": 1,
        "record_type": "derived_source_identity_projection_not_original_response_bytes",
        "inputs": {
            name: {"bytes": size, "sha256": digest}
            for name, (size, digest) in PINS.items()
        },
        "pride": {
            "accession": "PXD043541",
            "files": len(files),
            "categories": dict(
                sorted(Counter(row["fileCategory"]["value"] for row in files).items())
            ),
            "identical_to_previous_response_sha256": PINS["pride-files-corrected.json"][
                1
            ],
        },
        "morbakka": {
            "article_doi": "10.1080/23802359.2026.2657115",
            "article_table1_length_bp": lengths,
            "article_table1_total_bp": sum(lengths.values()),
            "version_pairs": [
                {
                    "accession": acc,
                    "historical": historical[f"{acc}.1"],
                    "current": current[f"{acc}.2"],
                    "current_matches_prior_projection": current[f"{acc}.2"]
                    == prior[f"{acc}.2"],
                    "length_unchanged": historical[f"{acc}.1"]["length_bp"]
                    == current[f"{acc}.2"]["length_bp"],
                    "sequence_hash_unchanged": historical[f"{acc}.1"][
                        "sequence_sha256_lowercase_bases"
                    ]
                    == current[f"{acc}.2"]["sequence_sha256_lowercase_bases"],
                }
                for acc in REVISED
            ],
            "historical_chr8_matches_article_length": historical["PV987729.1"][
                "length_bp"
            ]
            == lengths["Chr8"],
            "current_chr8_matches_article_length": current["PV987729.2"]["length_bp"]
            == lengths["Chr8"],
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(qualify(args.source_directory), indent=2, sort_keys=True))
