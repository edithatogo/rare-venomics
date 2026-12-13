"""Counterexamples for literal identity, denominator conservation and bounded input."""

import copy
import gzip
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import epic_reference as q


def pin(path):
    return {
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "git_blob": hashlib.sha1(
            f"blob {path.stat().st_size}\0".encode() + path.read_bytes(), usedforsecurity=False
        ).hexdigest(),
    }


def write_table(path, header, rows):
    body = "\n".join("\t".join(row) for row in [header, *rows]) + "\n"
    path.write_bytes(gzip.compress(body.encode(), mtime=0))


def reference(root, name, rows):
    """Build synthetic companions; the mask body is intentionally not interpreted."""
    ordering = []
    coordinates = []
    extension = []
    for identity, anchor, channel, ext in rows:
        ordering.append([identity, "NA" if channel == "2" else "1", "2", channel])
        coordinates.append([*anchor, "60"] if anchor else ["NA"] * 4)
        extension.append([ext])
    write_table(root / f"{name}.ordering.tsv.gz", ["Probe_ID", "M", "U", "col"], ordering)
    write_table(
        root / f"{name}.hg38.coord.tsv.gz", ["CpG_chrm", "CpG_beg", "strand", "mapQ"], coordinates
    )
    write_table(root / f"{name}.typeI_ext.tsv.gz", ["ext"], extension)
    (root / f"{name}.hg38.mask.cm").write_bytes(
        bytes.fromhex("1f8b08040000000000ff060042430200ffff") + b"x" * 512
    )
    (root / f"{name}.hg38.mask.cm.idx").write_text(
        "".join(f"{name}\t{i << 16}\n" for i, name in enumerate(q.Q_TRACKS))
    )
    return {
        "rows": len(rows),
        **{kind: pin(root / f"{name}.{suffix}") for kind, suffix in q.ASSETS.items()},
    }


class ContractAndInputs(unittest.TestCase):
    def test_checked_in_contract_and_fail_closed_mutations(self):
        original = q.load_contract(q.CONTRACT)
        self.assertEqual(sum(q.PLATFORMS[p][1] for p in q.PLATFORMS), 1804243)
        for location, value in [
            (("schema_version",), True),
            (("source_revision",), "main"),
            (("scientific_admitted",), True),
            (("mask_semantics_qualified",), True),
            (("platforms",), {}),
            (("platforms", "EPIC", "manifest"), "A1"),
            (("platforms", "EPIC", "rows"), 866553.0),
            (("platforms", "EPIC", "ordering", "path"), "../escape"),
            (("platforms", "EPIC", "ordering", "bytes"), q.MAX_OBJECT_BYTES + 1),
            (("platforms", "EPIC", "ordering", "bytes"), True),
            (("platforms", "EPIC", "ordering", "sha256"), "0"),
            (("platforms", "EPIC", "ordering", "git_blob"), "x" * 40),
        ]:
            with (
                self.subTest(location=location, value=value),
                tempfile.TemporaryDirectory() as folder,
            ):
                changed = copy.deepcopy(original)
                target = changed
                for key in location[:-1]:
                    target = target[key]
                target[location[-1]] = value
                path = Path(folder) / "contract.json"
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    q.load_contract(path)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "contract.json"
            path.symlink_to(q.CONTRACT)
            with self.assertRaisesRegex(ValueError, "symlink"):
                q.load_contract(path)
            path.unlink()
            path.write_bytes(b" " * (128 * 1024 + 1))
            with self.assertRaisesRegex(ValueError, "size"):
                q.load_contract(path)

    def test_bounded_download_pins_redirects_and_deadline(self):
        body = b"pinned bytes"
        entry = {
            "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "path": "EPIC/EPIC.ordering.tsv.gz",
            "git_blob": hashlib.sha1(
                f"blob {len(body)}\0".encode() + body, usedforsecurity=False
            ).hexdigest(),
        }
        for scenario in [
            "valid",
            "no_length",
            "redirect",
            "status",
            "length",
            "oversized",
            "truncated",
            "hash",
            "git_blob",
            "deadline",
            "bound",
        ]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                response = MagicMock()
                response.__enter__.return_value = response
                response.geturl.return_value = q.BASE_URL + entry["path"]
                response.getcode.return_value = 200
                response.headers = {"Content-Length": str(len(body))}
                payload = body
                current = copy.deepcopy(entry)
                if scenario == "no_length":
                    response.headers = {}
                elif scenario == "redirect":
                    response.geturl.return_value = "https://example.org/elsewhere"
                elif scenario == "status":
                    response.getcode.return_value = 206
                elif scenario == "length":
                    response.headers["Content-Length"] = "999"
                elif scenario == "oversized":
                    payload += b"!"
                elif scenario == "truncated":
                    payload = payload[:-1]
                elif scenario == "hash":
                    current["sha256"] = "0" * 64
                elif scenario == "git_blob":
                    current["git_blob"] = "0" * 40
                elif scenario == "bound":
                    current["bytes"] = 0
                response.read.side_effect = io.BytesIO(payload).read
                with (
                    patch.object(q.urllib.request, "build_opener") as opener,
                    patch.object(
                        q.time,
                        "monotonic",
                        side_effect=[0, 999] if scenario == "deadline" else None,
                        return_value=0,
                    ),
                ):
                    opener.return_value.open.return_value = response
                    if scenario in {"valid", "no_length"}:
                        self.assertEqual(
                            q.fetch_asset(current, Path(folder) / "input"), entry["sha256"]
                        )
                        self.assertIsInstance(opener.call_args.args[0], q.NoRedirect)
                    else:
                        with self.assertRaises(ValueError):
                            q.fetch_asset(current, Path(folder) / "input")

    def test_decompression_header_width_row_and_byte_bounds(self):
        for scenario, body in {
            "empty": b"",
            "header": b"wrong\na\n",
            "width": b"x\na\tb\n",
            "long": b"x\n" + b"a" * q.MAX_LINE_BYTES + b"\n",
            "unfinished": b"x\na",
            "rows": b"x\na\nb\n",
            "bytes": b"x\na\n",
            "ascii": b"x\n\xff\n",
            "row_bound": b"x\na\n",
        }.items():
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "table.gz"
                path.write_bytes(gzip.compress(body))
                with (
                    patch.object(q, "MAX_TSV_BYTES", 3 if scenario == "bytes" else q.MAX_TSV_BYTES),
                    self.assertRaises((ValueError, UnicodeDecodeError)),
                ):
                    list(q.table_rows(path, ["x"], 0 if scenario == "row_bound" else 1))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "table.gz"
            path.write_bytes(gzip.compress(b"x\r\na\r\n"))
            self.assertEqual(list(q.table_rows(path, ["x"], 1)), [["a"]])


class IdentityAndCensus(unittest.TestCase):
    def test_literal_suffix_grammar_and_coordinates(self):
        self.assertEqual(q.canonical_cpg("EPIC", "cg00000001"), "cg00000001")
        self.assertEqual(q.canonical_cpg("EPICv2", "cg00000001_TC212"), "cg00000001")
        for identity in [
            "cg1_TC21",
            "cg00000001_TC20",
            "cg00000001_TC21_extra",
            "cg00000001_XX21",
            "cg00000001_TC21 ",
            "cg00000001",
        ]:
            self.assertIsNone(q.canonical_cpg("EPICv2", identity))
        self.assertIsNone(q.canonical_cpg("EPIC", "cg00000001_TC21"))
        self.assertEqual(
            q.coordinate(["chr1_KI270706v1_random", "0", "-", "0"]),
            ("chr1_KI270706v1_random", 0, "-"),
        )
        self.assertIsNone(q.coordinate(["NA"] * 4))
        for fields in [
            ["NA", "0", "+", "60"],
            ["chr1", "1.5", "+", "60"],
            ["chr1", "2147483646", "+", "60"],
            ["chr1", "0", "NA", "60"],
            ["chr1", "0", "+", "NA"],
            ["chr1", "0", "+", "256"],
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                q.coordinate(fields)

    def test_reference_retains_literal_rows_replicates_unmapped_and_non_cpg(self):
        rows = [
            ("cg00000001_TC21", ("chr1", "0", "+"), "2", "."),
            ("cg00000001_TC22", ("chr1", "0", "+"), "2", "."),
            ("cg00000002_BC11", ("chrX", "10", "-"), "G", "C"),
            ("cg00000002_BC12", ("chrX", "10", "-"), "R", "T"),
            ("cg00000003_TC21", None, "2", "."),
            ("cg00000004_extra", ("chr1", "20", "+"), "2", "."),
            ("ch.1.123F_BC21", ("chr1", "30", "+"), "2", "."),
            ("rs123_BC21", ("chr1", "40", "+"), "2", "."),
            ("nv123_BC21", ("chr1", "50", "+"), "2", "."),
            ("ctl_C01", None, "2", "."),
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pins = reference(root, "EPICv2", rows)
            summary, groups = q.platform_census(root, "EPICv2", pins)
        self.assertEqual(summary["full_probe_rows"], 10)
        self.assertEqual(summary["distinct_full_ids"], 10)
        self.assertEqual(
            summary["ordered_full_ids_sha256"],
            hashlib.sha256("".join(row[0] + "\n" for row in rows).encode()).hexdigest(),
        )
        self.assertEqual(summary["distinct_recognized_cpg_groups"], 3)
        self.assertEqual(summary["replicate_groups"], 2)
        self.assertEqual(summary["replicate_extra_rows"], 2)
        self.assertEqual(
            summary["probe_kinds"],
            {
                "recognized_cpg": 5,
                "unrecognized_cpg_like": 1,
                "ch": 1,
                "rs": 1,
                "nv": 1,
                "other": 1,
            },
        )
        self.assertEqual(summary["mapping"], {"autosomal": 6, "other_contig": 2, "unmapped": 2})
        self.assertEqual(
            summary["group_dispositions"],
            {"consistent": 1, "channel_conflict": 1, "unavailable": 1},
        )
        self.assertEqual(groups["cg00000001"].count, 2)
        self.assertFalse(summary["mask_lineage"]["mask_bits_decoded"])
        self.assertFalse(summary["mask_lineage"]["masks_applied"])

    def test_census_malformed_companions_never_realign_rows(self):
        for scenario in [
            "duplicate",
            "blank",
            "channel",
            "u_address",
            "m_address",
            "extension",
            "type2_extension",
            "companion",
            "row_count",
            "no_cpg",
            "hash",
            "git_blob",
            "unknown",
            "bound",
        ]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                rows = [("cg00000001", ("chr1", "0", "+"), "2", ".")]
                if scenario == "duplicate":
                    rows *= 2
                elif scenario == "blank":
                    rows[0] = (" ", rows[0][1], "2", ".")
                elif scenario == "channel":
                    rows[0] = (rows[0][0], rows[0][1], "bad", ".")
                elif scenario == "extension":
                    rows[0] = (rows[0][0], rows[0][1], "2", "X")
                elif scenario == "type2_extension":
                    rows[0] = (rows[0][0], rows[0][1], "2", "T")
                elif scenario == "no_cpg":
                    rows[0] = ("ctl_C01", rows[0][1], "2", ".")
                pins = reference(root, "EPIC", rows)
                if scenario in {"u_address", "m_address"}:
                    path = root / "EPIC.ordering.tsv.gz"
                    write_table(
                        path,
                        ["Probe_ID", "M", "U", "col"],
                        [
                            [
                                "cg00000001",
                                "0" if scenario == "m_address" else "NA",
                                "0" if scenario == "u_address" else "2",
                                "G" if scenario == "m_address" else "2",
                            ]
                        ],
                    )
                    pins["ordering"] = pin(path)
                elif scenario == "companion":
                    path = root / "EPIC.typeI_ext.tsv.gz"
                    write_table(path, ["ext"], [])
                    pins["extension"] = pin(path)
                elif scenario == "row_count":
                    pins["rows"] = 2
                elif scenario == "bound":
                    pins["rows"] = True
                elif scenario == "hash":
                    pins["coordinates"]["sha256"] = "0" * 64
                elif scenario == "git_blob":
                    pins["coordinates"]["git_blob"] = "0" * 40
                with self.assertRaises(ValueError):
                    q.platform_census(root, "unknown" if scenario == "unknown" else "EPIC", pins)

    def test_group_conflicts_and_cross_platform_denominators(self):
        left = {str(i): q.Group(("chr1", i * 10, "+"), "2") for i in range(10)}
        right = copy.deepcopy(left)
        right["0"].add(("chr1", 0, "+"), "2")
        right["1"].add(("chr1", 11, "+"), "2")
        right["2"] = q.Group(None, "2", unavailable=True)
        right["2"].add(("chr1", 20, "+"), "2")
        right["2"].add(("chr1", 21, "+"), "2")
        right["3"] = q.Group(("chr1", 31, "+"), "2")
        right["4"] = q.Group(("chr1", 40, "-"), "2")
        right["5"] = q.Group(("chr1", 50, "+"), "G")
        left["6"] = q.Group(("chr1", 70, "+"), "2")
        right["6"] = q.Group(("chr1", 70, "+"), "2")
        del right["8"]
        right["right_only"] = q.Group(None, "2", unavailable=True)
        result = q.compare_groups(left, right)
        self.assertEqual(result["common_cpg_groups"], 9)
        self.assertEqual(result["EPIC_only"], 1)
        self.assertEqual(result["EPICv2_only"], 1)
        self.assertEqual(
            result["dispositions"],
            {
                "same_unique_anchor": 2,
                "replicate_conflict": 1,
                "unavailable": 1,
                "coordinate_conflict": 1,
                "strand_conflict": 1,
                "channel_conflict": 1,
                "duplicate_anchor": 2,
            },
        )
        group = q.Group(("chr1", 0, "+"), "G")
        group.add(("chr1", 0, "-"), "R")
        self.assertEqual(group.disposition(), "strand_conflict")
        self.assertTrue(group.channel_conflict)
        group.add(None, "G")
        self.assertEqual(group.disposition(), "unavailable")
        self.assertEqual(list(right["2"].positions()), [("chr1", 20), ("chr1", 21)])
        # A conflicting different group still reserves all of its occupied anchors.
        a = {"x": q.Group(("chr1", 0, "+"), "2"), "y": q.Group(("chr1", 1, "+"), "2")}
        a["y"].add(("chr1", 0, "+"), "2")
        self.assertEqual(q.compare_groups(a, {"x": a["x"]})["dispositions"]["duplicate_anchor"], 1)


class MaskAndReceipt(unittest.TestCase):
    def test_opaque_mask_index_rejects_bad_structure_without_claiming_bits(self):
        for scenario in [
            "size",
            "signature",
            "width",
            "name",
            "duplicate",
            "offset_text",
            "offset_size",
            "offset_first",
            "missing",
        ]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                pins = reference(root, "EPIC", [("cg00000001", ("chr1", "0", "+"), "2", ".")])
                mask = root / "EPIC.hg38.mask.cm"
                index = root / "EPIC.hg38.mask.cm.idx"
                lines = index.read_text().splitlines()
                if scenario == "size":
                    index.write_text("x" * (q.MAX_INDEX_BYTES + 1))
                elif scenario == "signature":
                    mask.write_bytes(b"x" * 100)
                else:
                    lines[0] = {
                        "width": "M_x\t0\t1",
                        "name": "bad\t0",
                        "duplicate": lines[1],
                        "offset_text": "M_x\t-1",
                        "offset_size": f"M_x\t{2**64}",
                        "offset_first": "M_x\t1",
                        "missing": "M_x\t0",
                    }[scenario]
                    index.write_text("\n".join(lines) + "\n")
                pins["mask"], pins["mask_index"] = pin(mask), pin(index)
                with self.assertRaises(ValueError):
                    q.mask_lineage(root, "EPIC", pins)

    def test_aggregate_receipt_success_and_failure_and_temp_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entries = {}
            for name, identity in [("EPIC", "cg00000001"), ("EPICv2", "cg00000001_TC21")]:
                entries[name] = reference(root, name, [(identity, ("chr1", "0", "+"), "2", ".")])
            output = root / "receipt.json"
            targets = []

            def fetch(entry, target):
                targets.append(target)
                shutil.copyfile(root / target.name, target)
                return entry["sha256"]

            with (
                patch.object(q, "load_contract", return_value={"platforms": entries}),
                patch.object(q, "fetch_asset", side_effect=fetch),
                patch.object(q, "git", return_value="a" * 40),
            ):
                self.assertEqual(q.qualify(q.CONTRACT, output), 0)
            receipt = json.loads(output.read_text())
            self.assertEqual(receipt["status"], "passed_reference_structure_only")
            self.assertEqual(receipt["comparison"]["common_cpg_groups"], 1)
            self.assertFalse(receipt["mask_semantics_qualified"])
            self.assertFalse(receipt["real_array_parity_accepted"])
            self.assertFalse(receipt["scientific_admitted"])
            self.assertTrue(all(not target.exists() for target in targets))
            with patch.object(q, "load_contract", side_effect=ValueError("invalid contract")):
                self.assertEqual(q.qualify(q.CONTRACT, output), 1)
            receipt = json.loads(output.read_text())
            self.assertEqual(receipt["status"], "failed")
            self.assertEqual(receipt["error_type"], "ValueError")
            with (
                patch.object(q, "qualify", return_value=1) as qualify,
                patch.object(sys, "argv", ["epic_reference", "--output", str(output)]),
            ):
                self.assertEqual(q.main(), 1)
                qualify.assert_called_once_with(q.CONTRACT, output)


if __name__ == "__main__":
    unittest.main()
