"""An independent source-coordinate oracle using invented labels at all registered widths."""

import gzip
import hashlib
import tempfile
import unittest
from pathlib import Path

import matrix
import pyarrow.parquet as pq
from inspect_tables import ms

MARKERS = {
    "other": "",
    "array": "",
    "detection": ".detP",
    "beta": ".beta",
    "unmeth": ".unmethylated",
    "meth": ".methylated",
    "signal_a": ".signal_A",
    "signal_b": ".signal_B",
}


def fixture(profile):
    roles = [role.split("|")[0] for role in profile["header_classes"]]
    aux = profile.get("auxiliary_columns", 0)
    fields = (["ID_REF"] if profile["corner"] else []) + [f"Aux{j}" for j in range(aux)]
    width = profile["columns"] - len(fields)
    count = width // len(roles)
    expected = {}
    for col in range(width):
        if profile["layout"] == "blocked":
            channel, sample = divmod(col, count)
        else:
            sample, channel = divmod(col, len(roles))
        prefix = "R01C01_" if "array" in roles else "T"
        label = f"{prefix}{sample}" + MARKERS[roles[channel]]
        name = profile["channels"][channel]
        if sample == 0 and channel == profile.get("neutral_exception", {}).get("channel"):
            label, name = "unclassified", "reported_value"
        fields.append(label)
        expected[2 + aux + col] = (name, [])
    sep = {"comma": ",", "tab": "\t"}[profile["delimiter"]]
    lines = [sep.join(fields)]
    for row in range(3):
        cells = [f"cg{row:08}", *(["test"] * aux)]
        for col, (_, values) in expected.items():
            value = None if (row + col) % 13 == 0 else (row * 10000 + col) / 32768
            cells.append("NA" if value is None else str(value))
            values.append(value)
        lines.append(sep.join(cells))
    return gzip.compress(("\n".join(lines) + "\n").encode(), mtime=0), expected


class TestSourcePositions(unittest.TestCase):
    def test_all_reviewed_shapes_preserve_source_coordinates(self):
        matrices = [s for s in ms.plan()["objects"] if s["format"] == "array_matrix"]
        self.assertEqual(len(matrices), 24)
        measured = 0
        for item in matrices:
            with self.subTest(file=item["filename"]), tempfile.TemporaryDirectory() as tmp:
                profile = item["profile"].copy()
                profile.pop("expanded_bytes", None)
                profile.pop("expanded_sha256", None)
                raw, expected = fixture(profile)
                source, out = Path(tmp) / "invented.gz", Path(tmp) / "out"
                source.write_bytes(raw)
                invented = {
                    "accession": "TEST",
                    "profile": profile,
                    "size_bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
                stats = matrix.convert(source, out, invented, ["TEST"])
                features = pq.read_table(out / "features.parquet")
                samples = pq.read_table(out / "sample_metadata.parquet").to_pylist()
                self.assertEqual(stats["measurement_cells"], 3 * len(expected))
                measured += stats["measurement_cells"]
                names = profile["channels"] + (
                    ["reported_value"] if "neutral_exception" in profile else []
                )
                for index, sample in enumerate(samples):
                    part = features.slice(index * 3, 3)
                    self.assertEqual(part["sample_id"].to_pylist(), [sample["sample_id"]] * 3)
                    for name, col in zip(names, sample["source_columns"], strict=True):
                        if col is None:
                            self.assertEqual(part[name].null_count, 3)
                        else:
                            self.assertEqual((name, part[name].to_pylist()), expected.pop(col))
                self.assertFalse(expected)
        self.assertEqual(measured, 17595)
