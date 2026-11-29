"""Bounded NPY/NPZ inspection for the pinned MethylGPT factor artifact.

This is not a model loader, an orthogonality test or scientific acceptance.
"""

from __future__ import annotations

import ast
import math
import struct
import zipfile
from pathlib import Path
from typing import cast

from model_eval import verify_artifact


def _inspect_member(
    archive: zipfile.ZipFile, name: str, shape: tuple[int, ...], descr: str
) -> int:
    info = archive.getinfo(name + ".npy")
    if info.compress_type != zipfile.ZIP_STORED or info.flag_bits & 1:
        raise ValueError("unexpected compressed or encrypted factor member")
    width = 8 if descr == "<f8" else 4
    count = math.prod(shape)
    with archive.open(info) as stream:
        prefix = stream.read(10)
        if len(prefix) != 10 or prefix[:8] != b"\x93NUMPY\x01\x00":
            raise ValueError("unexpected NPY format")
        length = struct.unpack("<H", prefix[8:])[0]
        if not 0 < length <= 1024:
            raise ValueError("unexpected NPY header length")
        raw = stream.read(length)
        if len(raw) != length or not raw.endswith(b"\n"):
            raise ValueError("truncated or malformed NPY header")
        try:
            parsed: object = ast.literal_eval(raw.decode("ascii"))
        except (SyntaxError, ValueError) as exc:
            raise ValueError("invalid NPY header literal") from exc
        if not isinstance(parsed, dict):
            raise ValueError("invalid NPY header mapping")
        header = cast(dict[str, object], parsed)
        actual_shape = header.get("shape")
        if (
            set(header) != {"descr", "fortran_order", "shape"}
            or header.get("descr") != descr
            or header.get("fortran_order") is not False
            or not isinstance(actual_shape, tuple)
            or any(type(n) is not int for n in cast(tuple[object, ...], actual_shape))
            or actual_shape != shape
        ):
            raise ValueError("unexpected NPY shape, order or dtype")
        payload = count * width
        if info.file_size != 10 + length + payload:
            raise ValueError("unexpected NPY payload length")
        for offset in range(0, payload, 1 << 20):
            size = min(1 << 20, payload - offset)
            block = stream.read(size)
            if len(block) != size:
                raise ValueError("truncated NPY payload")
            for (value,) in struct.iter_unpack("<d" if width == 8 else "<f", block):
                if (
                    not math.isfinite(value)
                    or (name == "mu" and not 0 <= value <= 1)
                    or (name in {"lam", "sigma2"} and value <= 0)
                ):
                    raise ValueError("invalid factor parameter domain")
    return count


def inspect_core(
    path: Path, size: int, sha256: str, *, probes: int = 49156, factors: int = 1536
) -> dict[str, int]:
    """Verify the pinned private staging file before a bounded numeric member scan.

    The caller supplies the immutable source receipt's digest and size. Smaller
    shapes are solely for synthetic tests. Only the upstream uncompressed,
    little-endian, C-order, NPY v1.0 release layout is supported here.
    """
    if not 0 < factors < probes:
        raise ValueError("invalid factor dimensions")
    verify_artifact(path, size, sha256)
    expected = {
        "mu": ((probes,), "<f4"),
        "V": ((probes, factors), "<f4"),
        "lam": ((factors,), "<f4"),
        "sigma2": ((), "<f8"),
    }
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != {name + ".npy" for name in expected}:
            raise ValueError("unexpected or duplicate factor members")
        return {
            name: _inspect_member(archive, name, shape, descr)
            for name, (shape, descr) in expected.items()
        }
