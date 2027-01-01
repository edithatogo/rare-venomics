"""Verify a reviewed Linux CPU lock in the interpreter about to use it."""

from __future__ import annotations

import hashlib
import platform
import sys
from pathlib import Path

LOCKS: dict[str, tuple[tuple[int, ...], str]] = {
    "tools/triage-gliner/requirements.txt": (
        (3, 12),
        "244afd121bb75f6e8d94b05faeac1401f9125c2568c5b0ddd0a4a94af28b7967",
    ),
    "tools/triage-reranker/requirements-linux-x64-py312.lock": (
        (3, 12, 16),
        "9ee0ed3e5f0895eb4390ad0d55e7bbc6a3b66e4673286fd4ba91c57ff68c3f52",
    ),
    "tools/biomed-litert/requirements-linux-x64-py312.lock": (
        (3, 12, 16),
        "405fda7361a464aaa8fc54ec42916ed216ea5113b0ba4a5a898aea427a7ec9fc",
    ),
}


def verify(path: str) -> None:
    if path not in LOCKS:
        raise ValueError("Unrecognized CPU lock")
    version, digest = LOCKS[path]
    if (
        sys.implementation.name != "cpython"
        or sys.version_info[: len(version)] != version
        or sys.version_info.releaselevel != "final"
        or sys.platform != "linux"
        or platform.machine() != "x86_64"
    ):
        raise ValueError(f"{path} requires Linux x86_64 CPython {'.'.join(map(str, version))}")
    lock = Path(path)
    if (
        not lock.is_file()
        or lock.is_symlink()
        or hashlib.sha256(lock.read_bytes()).hexdigest() != digest
    ):
        raise ValueError(f"CPU lock does not match its reviewed SHA-256 for {path}")


if __name__ == "__main__":
    [argument] = sys.argv[1:]
    verify(argument)
