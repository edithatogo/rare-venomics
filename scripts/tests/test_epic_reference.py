"""Counterexamples for literal identity, denominator conservation and bounded input."""

import copy
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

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
                response.url = q.BASE_URL + entry["path"]
                response.status = 200
                response.headers = {"Content-Length": str(len(body))}
                payload = body
                current = copy.deepcopy(entry)
                if scenario == "no_length":
                    response.headers = {}
                elif scenario == "redirect":
                    response.url = "https://example.org/elsewhere"
                elif scenario == "status":
                    response.status = 206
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


class ReferenceTransport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name) / "source"
        self.body = b"pinned bytes"
        source.write_bytes(self.body)
        self.entry = {**pin(source), "path": "EPIC/EPIC.ordering.tsv.gz"}
        self.url = q.BASE_URL + self.entry["path"]
        self.target = Path(tmp.name) / "target"
        self.opener = self.enterContext(patch.object(q.urllib.request, "build_opener")).return_value
        self.sleep = self.enterContext(patch.object(q.time, "sleep"))
        self.log = self.enterContext(patch("sys.stderr", io.StringIO()))

    def error(self, status=503, waits=()):
        headers = Message()
        for wait in waits:
            headers["Retry-After"] = wait
        error = HTTPError(self.url, status, "test", headers, io.BytesIO())
        self.addCleanup(error.close)
        return error

    def response(self):
        response = MagicMock()
        response.url = self.url
        response.status = 200
        response.headers = {"Content-Length": str(self.entry["bytes"])}
        response.read.side_effect = io.BytesIO(self.body).read
        return response

    def test_only_503_with_a_bounded_wait_can_retry(self):
        for status, waits in (
            (503, ["31"]),
            (503, ["4.5"]),
            (503, ["2", "2"]),
            (503, ["invalid"]),
            (403, []),
            (302, []),
            (404, []),
        ):
            with self.subTest(status=status, waits=waits):
                self.opener.open.reset_mock()
                error = self.error(status, waits)
                self.opener.open.side_effect = error
                with self.assertRaises(HTTPError) as caught:
                    q.fetch_asset(self.entry, self.target)
                self.assertIs(caught.exception, error)
                self.assertTrue(error.closed)
                self.opener.open.assert_called_once_with(self.url, timeout=30)
                self.sleep.assert_not_called()
                self.assertFalse(self.target.exists())

    def test_persistent_503_preserves_the_last_error(self):
        errors = [self.error() for _ in range(3)]
        self.opener.open.side_effect = errors
        with self.assertRaises(HTTPError) as caught:
            q.fetch_asset(self.entry, self.target)
        self.assertIs(caught.exception, errors[-1])
        self.assertTrue(all(e.closed for e in errors))
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [1, 30])
        self.assertEqual(self.log.getvalue().count("HTTP 503"), 2)
        self.assertFalse(self.target.exists())

    def test_recovery_keeps_pins_and_remaining_timeout(self):
        first, second = self.error(waits=["4"]), self.error()
        self.opener.open.side_effect = [first, second, self.response()]
        # Last open has only 17 seconds left in the original 120-second window.
        ticks = [0, 0, 29, 33, 73, 103, 104, 105, 106, 107]
        with patch.object(q.time, "monotonic", side_effect=ticks):
            self.assertEqual(q.fetch_asset(self.entry, self.target), self.entry["sha256"])
        self.assertEqual(self.target.read_bytes(), self.body)
        self.assertEqual([c.args[0] for c in self.sleep.call_args_list], [4, 30])
        self.assertTrue(first.closed and second.closed)
        self.assertEqual(
            [(c.args, c.kwargs["timeout"]) for c in self.opener.open.call_args_list],
            [((self.url,), 30), ((self.url,), 30), ((self.url,), 17)],
        )

    def test_retry_cannot_extend_the_deadline(self):
        for ticks, error in (([0, 0, 119], HTTPError), ([0, 0, 118, 121], ValueError)):
            with self.subTest(ticks=ticks), patch.object(q.time, "monotonic", side_effect=ticks):
                self.opener.open.reset_mock()
                self.sleep.reset_mock()
                self.opener.open.side_effect = self.error()
                with self.assertRaises(error):
                    q.fetch_asset(self.entry, self.target)
                self.assertFalse(self.target.exists())
                self.opener.open.assert_called_once_with(self.url, timeout=30)
                self.assertEqual(self.sleep.call_count, len(ticks) - 3)

    def test_midstream_503_does_not_restart_a_download(self):
        response = self.response()
        response.read.side_effect = [self.body[:2], self.error()]
        self.opener.open.return_value = response
        with self.assertRaises(HTTPError):
            q.fetch_asset(self.entry, self.target)
        self.sleep.assert_not_called()
        self.assertEqual(self.target.read_bytes(), self.body[:2])
        self.opener.open.assert_called_once_with(self.url, timeout=30)

    def test_recovery_never_waives_digest_verification(self):
        self.opener.open.side_effect = [self.error(), self.response()]
        with self.assertRaisesRegex(ValueError, "input hash differs"):
            q.fetch_asset({**self.entry, "sha256": "0" * 64}, self.target)
        self.assertEqual(self.opener.open.call_count, 2)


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
                qualify.assert_called_once_with(q.CONTRACT, output, None)


class NativeReferenceReceiving(unittest.TestCase):
    def fixture(self, root):
        rows = [
            ("cg00000001_TC21", ("chr1", "0", "+"), "2", "."),
            ("cg00000001_TC22", ("chr1", "0", "+"), "G", "C"),
            ("cg00000002_BC11", None, "R", "."),
            ("ch.1.1_BC11", ("chrX", "10", "-"), "G", "T"),
        ]
        pins = reference(root, "EPICv2", rows)
        tracks = ["M_general", *q.Q_TRACKS, "M_other"]
        bits = [
            ["1", "1", "0", "0", "0", "0", "0"],
            ["0", "0", "1", "0", "0", "0", "0"],
            ["1", "0", "0", "0", "0", "0", "1"],
            ["0"] * 7,
        ]
        ordering = list(q.table_rows(root / "EPICv2.ordering.tsv.gz", q.ORDER_HEADER, 4))
        coords = list(q.table_rows(root / "EPICv2.hg38.coord.tsv.gz", q.COORD_HEADER, 4))
        tables = {
            "yame": (tracks, bits),
            "named_mask": (
                [*q.ORDER_HEADER, *tracks],
                [a + b for a, b in zip(ordering, bits, strict=True)],
            ),
            "named_coordinates": (
                [*q.ORDER_HEADER, *q.COORD_HEADER],
                [a + b for a, b in zip(ordering, coords, strict=True)],
            ),
            "api": (
                ["Probe_ID", "Q", "ext_code"],
                [
                    [row[0], "1" if i < 2 else "0", ["0", "1", "0", "2"][i]]
                    for i, row in enumerate(ordering)
                ],
            ),
        }
        paths = {key: root / f"{key}.tsv" for key in tables}
        for key, (header, values) in tables.items():
            paths[key].write_text("".join("\t".join(row) + "\n" for row in [header, *values]))
        return pins, tracks, paths

    def test_all_tracks_literal_identity_native_q_and_extension_denominators(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            _, tracks, paths = self.fixture(root)
            result = q.receive_native_rows(root, "EPICv2", 4, tracks, paths)
        self.assertEqual(result["full_probe_rows"], 4)
        self.assertEqual(result["native_Q"]["set_rows"], 2)
        self.assertEqual(
            result["Q_vs_M_general"], {"both": 1, "Q_only": 1, "M_general_only": 1, "neither": 1}
        )
        self.assertFalse(result["Q_equals_M_general"])
        self.assertEqual(
            result["tracks"]["M_general"]["ordered_bits_sha256"],
            hashlib.sha256(b"1\n0\n1\n0\n").hexdigest(),
        )
        self.assertEqual(result["extension_codes"], {"0": 2, "1": 1, "2": 1})
        self.assertTrue(result["extension_mask_exclusion_recomputed"])
        self.assertFalse(result["real_array_parity_accepted"])

    def test_native_missing_extra_reordered_nonbinary_q_and_coordinate_rows_fail(self):
        for scenario in [
            "missing",
            "extra",
            "header",
            "nonbinary",
            "identity",
            "coordinate",
            "q",
            "ext_code",
            "extension_exclusion",
            "short_all",
        ]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                _, tracks, paths = self.fixture(root)
                key = {
                    "identity": "named_mask",
                    "coordinate": "named_coordinates",
                    "q": "api",
                    "ext_code": "api",
                }.get(scenario, "yame")
                lines = paths[key].read_text().splitlines()
                if scenario == "missing":
                    lines.pop()
                elif scenario == "extra":
                    lines.append(lines[-1])
                elif scenario == "header":
                    lines[0] = "wrong"
                elif scenario == "nonbinary":
                    lines[1] = "2" + lines[1][1:]
                elif scenario == "identity":
                    lines[1] = lines[1].replace("cg00000001_TC21", "cg00000001")
                elif scenario == "coordinate":
                    lines[1] = lines[1].replace("chr1\t0", "chr1\t1")
                elif scenario == "q":
                    lines[1] = "cg00000001_TC21\t0\t0"
                elif scenario == "ext_code":
                    lines[2] = "cg00000001_TC22\t1\t2"
                elif scenario == "extension_exclusion":
                    write_table(
                        root / "EPICv2.typeI_ext.tsv.gz", ["ext"], [["C"], ["C"], ["."], ["T"]]
                    )
                    api = (
                        paths["api"]
                        .read_text()
                        .replace("cg00000001_TC21\t1\t0", "cg00000001_TC21\t1\t1")
                    )
                    paths["api"].write_text(api)
                elif scenario == "short_all":
                    for path in paths.values():
                        path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
                    write_table(
                        root / "EPICv2.ordering.tsv.gz",
                        q.ORDER_HEADER,
                        list(q.table_rows(root / "EPICv2.ordering.tsv.gz", q.ORDER_HEADER, 4))[:3],
                    )
                    write_table(
                        root / "EPICv2.hg38.coord.tsv.gz",
                        q.COORD_HEADER,
                        list(q.table_rows(root / "EPICv2.hg38.coord.tsv.gz", q.COORD_HEADER, 4))[
                            :3
                        ],
                    )
                    write_table(root / "EPICv2.typeI_ext.tsv.gz", ["ext"], [["."], ["C"], ["."]])
                    lines.pop()
                paths[key].write_text("\n".join(lines) + "\n")
                with self.assertRaises(ValueError):
                    q.receive_native_rows(root, "EPICv2", 4, tracks, paths)

    def test_native_process_limits_failure_timeout_and_bounded_outputs(self):
        with patch.object(q.resource, "setrlimit") as limit:
            q.native_limits()
            self.assertEqual(limit.call_count, 4)
            limit.assert_any_call(q.resource.RLIMIT_FSIZE, (q.MAX_TSV_BYTES, q.MAX_TSV_BYTES))
        for scenario in ["valid", "exit", "timeout", "stderr", "stdout"]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                commands = []

                def run(command, scenario=scenario, **kwargs):
                    self.assertEqual(kwargs["preexec_fn"], q.native_limits)
                    self.assertEqual(kwargs["timeout"], q.NATIVE_TIMEOUT_SECONDS)
                    self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
                    kwargs["stdout"].write(b"output")
                    kwargs["stderr"].write(b"error")
                    if scenario == "timeout":
                        raise subprocess.TimeoutExpired(command, 180)
                    return subprocess.CompletedProcess(command, 1 if scenario == "exit" else 0)

                with (
                    patch.object(q.subprocess, "run", side_effect=run),
                    patch.object(q, "CHUNK", 1 if scenario == "stderr" else q.CHUNK),
                    patch.object(
                        q, "MAX_TSV_BYTES", 1 if scenario == "stdout" else q.MAX_TSV_BYTES
                    ),
                ):
                    if scenario == "valid":
                        q.native_command(["reader"], root, root / "out", commands)
                    else:
                        with self.assertRaises((ValueError, subprocess.TimeoutExpired)):
                            q.native_command(["reader"], root, root / "out", commands)
                self.assertEqual(
                    commands[0]["status"], "passed" if scenario == "valid" else "failed"
                )
                self.assertEqual(
                    commands[0]["stdout_sha256"], hashlib.sha256(b"output").hexdigest()
                )

    def test_native_export_commands_use_explicit_pins_and_receive_all_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pins, tracks, paths = self.fixture(root)
            calls = []

            def run(command, work, output, commands):
                calls.append(command)
                key = next(key for key in paths if output.name == f"EPICv2.native-{key}.tsv")
                shutil.copyfile(paths[key], output)

            with (
                patch.object(q, "mask_lineage", return_value={"tracks": tracks}),
                patch.object(q, "native_command", side_effect=run),
            ):
                result = q.native_census(root, "EPICv2", pins, root / "source", root / "driver", [])
            self.assertEqual(len(calls), 4)
            self.assertEqual(
                calls[0][1:7],
                ["unpack", "-C", "-c", "-s", "65536", str(root / "EPICv2.hg38.mask.cm")],
            )
            self.assertEqual(result["full_probe_rows"], 4)
            with (
                patch.object(q, "mask_lineage", return_value={"tracks": list(q.Q_TRACKS)}),
                self.assertRaisesRegex(ValueError, "M_general"),
            ):
                q.native_census(root, "EPICv2", pins, root, root / "driver", [])

    def test_sanitizers_preserve_physical_and_process_limits_without_shadow_address_cap(self):
        for executable in ("epic-native-reference", "sesame", "yame"):
            with self.subTest(executable=executable), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                commands = []

                def run(command, executable=executable, **kwargs):
                    with patch.object(q.resource, "setrlimit") as limits:
                        kwargs["preexec_fn"]()
                    resources = [call.args[0] for call in limits.call_args_list]
                    self.assertIn(q.resource.RLIMIT_CPU, resources)
                    self.assertIn(q.resource.RLIMIT_FSIZE, resources)
                    self.assertIn(q.resource.RLIMIT_CORE, resources)
                    self.assertEqual(q.resource.RLIMIT_AS in resources, executable == "yame")
                    if executable != "yame":
                        self.assertIn("hard_rss_limit_mb=1024", kwargs["env"]["ASAN_OPTIONS"])
                        self.assertIn("exitcode=86", kwargs["env"]["ASAN_OPTIONS"])
                        self.assertIn("halt_on_error=1", kwargs["env"]["UBSAN_OPTIONS"])
                    return subprocess.CompletedProcess(command, 0)

                with (
                    patch.dict(os.environ, RARE_C_SANITIZERS="1"),
                    patch.object(q.platform, "system", return_value="Linux"),
                    patch.object(q.subprocess, "run", side_effect=run),
                ):
                    q.native_command([executable], root, root / "out", commands)
                self.assertEqual(commands[0]["status"], "passed")
        with (
            patch.dict(os.environ, RARE_C_SANITIZERS="1"),
            patch.object(q.platform, "system", return_value="Darwin"),
            self.assertRaisesRegex(ValueError, "requires Linux"),
        ):
            q.native_command(["sesame"], Path("unused"), Path("unused"), [])

    def test_native_preparation_checks_source_licenses_objects_and_compiler(self):
        for scenario in [
            "valid",
            "sanitizers",
            "unsupported",
            "revision",
            "license",
            "objects",
            "binary",
            "compiler",
            "config",
        ]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                checkout = root / "source"
                files = [
                    "LICENSE",
                    "YAME/LICENSE",
                    "Makefile",
                    "include/sesame.h",
                    "src/mask.c",
                    "src/index.c",
                    "src/describe.c",
                    "src/qc.c",
                    "YAME/Makefile",
                    "YAME/src/unpack.c",
                    "YAME/src/cdata.h",
                    "sesame",
                    "YAME/yame",
                ]
                for name in files:
                    path = checkout / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(b"synthetic pinned source")
                for path in checkout.glob("src/*.c"):
                    path.with_suffix(".o").write_bytes(b"synthetic object")
                entry = {
                    "source_repository": "https://github.com/zhou-lab/sesame.git",
                    "source_revision": q.NATIVE_REVISION,
                    "yame_revision": q.YAME_REVISION,
                    "license": "synthetic license for test only",
                    **{name: pin(checkout / name) for name in ["LICENSE", "YAME/LICENSE"]},
                }
                if scenario == "revision":
                    entry["source_revision"] = "a" * 40
                elif scenario == "license":
                    (checkout / "LICENSE").write_bytes(b"changed")
                elif scenario == "objects":
                    (checkout / "src/mask.o").unlink()
                elif scenario == "binary":
                    (checkout / "sesame").unlink()
                evidence = {}
                calls = []

                def run(command, work, output, commands, scenario=scenario, calls=calls):
                    calls.append(command)
                    if command[-1] == "--libs":
                        output.write_text("x" * 8193 if scenario == "config" else "-lz -lm\n")
                    else:
                        Path(command[-1]).write_bytes(b"synthetic adapter")

                with (
                    patch.dict(
                        os.environ,
                        RARE_C_SANITIZERS="1" if scenario in {"sanitizers", "unsupported"} else "0",
                    ),
                    patch.object(
                        q.platform,
                        "system",
                        return_value="Darwin" if scenario == "unsupported" else "Linux",
                    ),
                    patch.object(q, "check_source") as source,
                    patch.object(q, "native_command", side_effect=run),
                    patch.object(
                        q.shutil,
                        "which",
                        return_value=None if scenario == "compiler" else "/usr/bin/cc",
                    ),
                ):
                    if scenario in {"valid", "sanitizers"}:
                        driver = q.prepare_native(
                            checkout, {"native_reference": entry}, root, evidence
                        )
                        self.assertEqual(evidence["adapter_binary_sha256"], q.digest(driver))
                        source.assert_called_once_with(checkout, entry)
                        self.assertEqual(calls[-1][-4:-2], ["-lz", "-lm"])
                        self.assertEqual(len(evidence["linked_object_sha256"]), 4)
                        self.assertEqual(
                            "-fsanitize=address,undefined" in calls[-1], scenario == "sanitizers"
                        )
                        if scenario == "sanitizers":
                            self.assertFalse(evidence["leak_detection"])
                    else:
                        with self.assertRaises(ValueError):
                            q.prepare_native(checkout, {"native_reference": entry}, root, evidence)

    def test_optional_native_receipt_cannot_pass_after_binary_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entries = {}
            for name, identity in [("EPIC", "cg00000001"), ("EPICv2", "cg00000001_TC21")]:
                entries[name] = reference(root, name, [(identity, ("chr1", "0", "+"), "2", ".")])
            checkout = root / "source"
            (checkout / "YAME").mkdir(parents=True)
            for path in (checkout / "sesame", checkout / "YAME/yame"):
                path.write_bytes(b"native binary")
            output = root / "receipt.json"
            for drift in [False, True]:

                def prepare(checkout, contract, work, evidence, drift=drift):
                    evidence["commands"] = []
                    evidence["binary_sha256"] = {
                        "sesame": "0" * 64 if drift else q.digest(checkout / "sesame"),
                        "yame": q.digest(checkout / "YAME/yame"),
                    }
                    return work / "adapter"

                def fetch(entry, target):
                    shutil.copyfile(root / target.name, target)
                    return entry["sha256"]

                with (
                    patch.object(
                        q,
                        "load_contract",
                        return_value={"platforms": entries, "native_reference": {}},
                    ),
                    patch.object(q, "fetch_asset", side_effect=fetch),
                    patch.object(q, "prepare_native", side_effect=prepare),
                    patch.object(
                        q, "native_census", return_value={"status": "synthetic-test-only"}
                    ) as census,
                    patch.object(q, "check_source"),
                    patch.object(q, "git", return_value="a" * 40),
                ):
                    self.assertEqual(q.qualify(q.CONTRACT, output, checkout), 1 if drift else 0)
                    self.assertEqual(census.call_count, 2)
                receipt = json.loads(output.read_text())
                self.assertEqual(receipt["native_mask_receiving_qualified"], not drift)
                self.assertEqual(
                    receipt["status"],
                    "failed" if drift else "passed_native_reference_receiving_only",
                )
            with (
                patch.object(q, "qualify", return_value=0) as qualify,
                patch.object(
                    sys,
                    "argv",
                    ["epic_reference", "--output", str(output), "--native-checkout", str(checkout)],
                ),
            ):
                self.assertEqual(q.main(), 0)
                qualify.assert_called_once_with(q.CONTRACT, output, checkout)


if __name__ == "__main__":
    unittest.main()
