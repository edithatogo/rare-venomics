import gzip
import hashlib
import io
import json
import runpy
import struct
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cohort_archive_preflight import duplicate_counts, inspect_archive, main, run


class ArchivePreflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "fixture.tar"
        self.names = {"first_Grn.idat.gz", "first_Red.idat.gz"}
        self.raw = b"IDAT" + struct.pack("<qI", 3, 19) + b"fixture"

    def archive(self, items):
        with tarfile.open(self.path, "w") as tar:
            for name, data in items:
                member = tarfile.TarInfo(name)
                member.size = len(data)
                tar.addfile(member, io.BytesIO(data))
        return {
            "bytes": self.path.stat().st_size,
            "sha256": hashlib.sha256(self.path.read_bytes()).hexdigest(),
        }

    def test_full_gzip_and_named_receipt(self):
        pin = self.archive([(n, gzip.compress(self.raw + n.encode())) for n in self.names])
        self.assertEqual(set(inspect_archive(self.path, pin, self.names)), self.names)
        with patch("cohort_archive_preflight.MAX_IDAT", 16), self.assertRaises(ValueError):
            inspect_archive(self.path, pin, self.names)

    def test_rejects_corrupt_missing_duplicate_and_unsafe_members(self):
        valid = [(n, gzip.compress(self.raw)) for n in sorted(self.names)]
        bad = bytearray(valid[0][1])
        bad[-8] ^= 1
        for items in (
            valid[:1],
            valid + valid[:1],
            valid + [("../escape", b"x")],
            [(valid[0][0], bytes(bad)), valid[1]],
            [(valid[0][0], gzip.compress(b"not IDAT")), valid[1]],
        ):
            with self.subTest(count=len(items)):
                pin = self.archive(items)
                with self.assertRaises((ValueError, OSError, EOFError)):
                    inspect_archive(self.path, pin, self.names)
        pin = self.archive(valid)
        with self.assertRaises(ValueError):
            inspect_archive(self.path, {**pin, "sha256": "0" * 64}, self.names)
        link = self.root / "link.tar"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            inspect_archive(link, pin, self.names)

    def test_exact_byte_duplicates_are_flags_not_identity_inference(self):
        self.assertEqual(
            duplicate_counts([("a", "b"), ("a", "b"), ("a", "c")]),
            {"duplicate_channel_groups": 2, "duplicate_pair_groups": 1},
        )
        self.assertEqual(
            duplicate_counts([("a", "b"), ("c", "d")]),
            {"duplicate_channel_groups": 0, "duplicate_pair_groups": 0},
        )

    def test_private_receipt_on_exact_fictional_manifest(self):
        q = self.root / "research/qualification"
        q.mkdir(parents=True)
        rows = []
        pins = []
        for series, count in (("GSE97362", 22), ("GSE116300", 18)):
            self.path = self.root / f"{series}_RAW.tar"
            items = []
            for i in range(count):
                assay = f"GSM0000000{i:03}"
                names = [f"{assay}_00000_R01C01_{c}.idat.gz" for c in ("Grn", "Red")]
                rows.append(
                    {
                        "dataset_accession": series,
                        "assay_accession": assay,
                        "status": "held_candidate",
                        "idat_urls": [f"https://example.invalid/{n}" for n in names],
                    }
                )
                items.extend(
                    (n, gzip.compress(self.raw + n.encode() + series.encode())) for n in names
                )
            pin = self.archive(items)
            pins.append(
                {"accession": series, "downloaded_bytes": pin["bytes"], "sha256": pin["sha256"]}
            )
        (q / "initial-source-receipt.json").write_text(json.dumps({"archives": pins}))
        manifest = self.root / "manifest.json"
        source = q / "t01-cohort-resolution-2026-12-08.json"

        def bind(value):
            manifest.write_text(json.dumps(value))
            source.write_text(
                json.dumps(
                    {
                        "candidate-cohort.local.json_sha256": hashlib.sha256(
                            manifest.read_bytes()
                        ).hexdigest()
                    }
                )
            )

        original = {"samples": rows, "analysis_admitted": False}
        bind(original)
        out = self.root / "data/silver/preflight"
        run(self.root, manifest, self.root, out)
        receipt = json.loads((out / "receipt.local.json").read_text())
        self.assertEqual(receipt["selected_channels_crc_checked"], 80)
        self.assertFalse(receipt["scientific_admission"])
        self.assertEqual(receipt["duplicate_pair_groups"], 0)
        self.assertEqual((out / "receipt.local.json").stat().st_mode & 0o777, 0o600)
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(ValueError):
            run(self.root, manifest, self.root, out)
        with self.assertRaises(ValueError):
            run(self.root, manifest, self.root, self.root / "public")
        new = out.with_name("new")
        manifest.write_text("{}")
        with self.assertRaises(ValueError):
            run(self.root, manifest, self.root, new)
        for bad in (
            {**original, "analysis_admitted": True},
            {**original, "samples": rows[:-1]},
            {**original, "samples": [{**rows[0], "idat_urls": []}, *rows[1:]]},
            {
                **original,
                "samples": [{**rows[0], "dataset_accession": "unknown"}, *rows[1:]],
            },
        ):
            bind(bad)
            with self.assertRaises(ValueError):
                run(self.root, manifest, self.root, new)
            self.assertFalse(new.exists())

    def test_member_type_and_unreadable_stream_fail_closed(self):
        valid = [(n, gzip.compress(self.raw)) for n in sorted(self.names)]
        pin = self.archive(valid)
        with patch.object(tarfile.TarFile, "extractfile", return_value=None):
            with self.assertRaisesRegex(ValueError, "unreadable"):
                inspect_archive(self.path, pin, self.names)
        with tarfile.open(self.path, "w") as tar:
            member = tarfile.TarInfo(sorted(self.names)[0])
            member.type = tarfile.DIRTYPE
            tar.addfile(member)
        pin = {
            "bytes": self.path.stat().st_size,
            "sha256": hashlib.sha256(self.path.read_bytes()).hexdigest(),
        }
        with self.assertRaisesRegex(ValueError, "nonregular"):
            inspect_archive(self.path, pin, self.names)

    def test_full_header_validation_and_changed_archive(self):
        names = sorted(self.names)
        for raw in (b"NOPE" + self.raw[4:], b"IDAT" + struct.pack("<qI", 4, 19)):
            pin = self.archive(
                [(names[0], gzip.compress(raw)), (names[1], gzip.compress(self.raw))]
            )
            with self.assertRaisesRegex(ValueError, "invalid IDAT header"):
                inspect_archive(self.path, pin, self.names)
        pin = self.archive([(n, gzip.compress(self.raw)) for n in names])
        before = hashlib.sha256(self.path.read_bytes())
        after = hashlib.sha256(b"changed")
        with patch("cohort_archive_preflight.hashlib.file_digest", side_effect=[before, after]):
            with self.assertRaisesRegex(ValueError, "changed during review"):
                inspect_archive(self.path, pin, self.names)

    def test_cli_dispatch_and_entrypoint(self):
        args = [
            "cohort_archive_preflight",
            "--manifest",
            "manifest.json",
            "--archive-dir",
            "archives",
            "--out",
            "data/silver/review",
        ]
        with patch.object(sys, "argv", args), patch("cohort_archive_preflight.run") as receiver:
            main()
        receiver.assert_called_once()
        self.assertEqual(
            receiver.call_args.args[1:],
            (Path("manifest.json"), Path("archives"), Path("data/silver/review")),
        )
        # Execute the actual __main__ guard without requiring private inputs.
        with patch.object(sys, "argv", [args[0], "--help"]), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                runpy.run_path(
                    str(Path(__file__).resolve().parents[1] / "cohort_archive_preflight.py"),
                    run_name="__main__",
                )
        self.assertEqual(caught.exception.code, 0)
