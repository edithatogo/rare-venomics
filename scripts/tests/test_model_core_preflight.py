from __future__ import annotations

import hashlib
import struct
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

from model_core_preflight import inspect_core


def npy(shape, values, descr="<f4", fortran=False):
    header = repr({"descr": descr, "fortran_order": fortran, "shape": shape}).encode()
    header += b" " * ((-(10 + len(header) + 1)) % 64) + b"\n"
    payload = struct.pack("<" + ("d" if descr == "<f8" else "f") * len(values), *values)
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + payload


class CorePreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "core.npz"
        self.members = {
            "mu.npy": npy((3,), (0.1, 0.5, 0.9)),
            "V.npy": npy((3, 2), (1, 0, 0, 1, 0, 0)),
            "lam.npy": npy((2,), (0.3, 0.1)),
            "sigma2.npy": npy((), (0.05,), "<f8"),
        }

    def write(self, members=None, compression=zipfile.ZIP_STORED):
        pairs = self.members.items() if members is None else members
        with zipfile.ZipFile(self.path, "w", compression=compression) as z:
            for name, payload in pairs:
                z.writestr(name, payload)

    def inspect(self, probes=3, factors=2, digest=None, size=None):
        return inspect_core(
            self.path,
            self.path.stat().st_size if size is None else size,
            hashlib.sha256(self.path.read_bytes()).hexdigest() if digest is None else digest,
            probes=probes,
            factors=factors,
        )

    def test_exact_source_shape_and_finite_numeric_parameters(self):
        self.write()
        self.assertEqual(self.inspect(), {"mu": 3, "V": 6, "lam": 2, "sigma2": 1})
        with self.assertRaises(ValueError):
            self.inspect(digest="0" * 64)
        with self.assertRaises(ValueError):
            self.inspect(size=1)
        for dims in ((0, 1), (3, 0), (3, 3)):
            with self.subTest(dims=dims), self.assertRaises(ValueError):
                self.inspect(*dims)

    def test_rejects_unknown_missing_duplicate_and_compressed_members(self):
        for pairs in (
            list(self.members.items())[:-1],
            [*self.members.items(), ("../extra.npy", b"x")],
            [*self.members.items(), ("mu.npy", self.members["mu.npy"])],
        ):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                self.write(pairs)
            with self.assertRaises(ValueError):
                self.inspect()
        self.write(compression=zipfile.ZIP_DEFLATED)
        with self.assertRaises(ValueError):
            self.inspect()

    def test_rejects_invalid_header_size_shape_and_dtype(self):
        valid = self.members["mu.npy"]
        malformed_literal = valid.replace(b"'descr'", b"'xxxxx'", 1)
        bad_members = (
            b"short",
            b"\x93NUMPY\x01\x00\x00\x00",
            b"\x93NUMPY\x01\x00\xff\xff",
            b"\x93NUMPY\x01\x00\x10\x00bad",
            valid[:10] + b"!" * (len(valid) - 10),
            valid[:8] + struct.pack("<H", 4) + b"{!!\n",
            valid[:8] + struct.pack("<H", 3) + b"[]\n",
            valid.replace(b"(3,)", b"[3,]", 1),
            malformed_literal,
            npy((2,), (0.1, 0.2)),
            npy((3,), (0.1, 0.2, 0.3), "<f8"),
            npy((3,), (0.1, 0.2, 0.3), fortran=True),
            valid[:-1],
            valid + b"x",
        )
        for bad in bad_members:
            with self.subTest(bad=bad[:16]):
                self.write((self.members | {"mu.npy": bad}).items())
                with self.assertRaises(ValueError):
                    self.inspect()

    def test_rejects_nonfinite_out_of_domain_and_nonpositive_parameters(self):
        for name, bad in (
            ("mu.npy", npy((3,), (0.1, 0.2, 1.1))),
            ("mu.npy", npy((3,), (-0.1, 0.2, 0.3))),
            ("V.npy", npy((3, 2), (1, 0, float("nan"), 1, 0, 0))),
            ("V.npy", npy((3, 2), (1, 0, 0, 1, float("inf"), 0))),
            ("lam.npy", npy((2,), (0.3, 0.0))),
            ("sigma2.npy", npy((), (-0.05,), "<f8")),
        ):
            with self.subTest(name=name):
                self.write((self.members | {name: bad}).items())
                with self.assertRaises(ValueError):
                    self.inspect()

    def test_corrupt_zip_crc_rejected_even_with_current_byte_pin(self):
        self.write()
        payload = bytearray(self.path.read_bytes())
        offset = payload.index(self.members["mu.npy"]) + len(self.members["mu.npy"]) - 1
        payload[offset] ^= 1
        self.path.write_bytes(payload)
        with self.assertRaises(zipfile.BadZipFile):
            self.inspect()
