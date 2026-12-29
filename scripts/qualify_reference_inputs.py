"""Receive the five pinned inputs shared by the native reference checks."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from acquisition_batch import NoRedirect
from qualify_limma import require
from qualify_preprocessing import checked_file, open_reference

CONTRACTS = Path(__file__).resolve().parents[1] / "research/contracts"
ARRAY = "sesame-hm450-raw-q-v1.json"
REACTOME = "reactome-v98.json"
KEYS = (
    "idats/HM450/3999492009_R01C01_Grn.idat",
    "idats/HM450/3999492009_R01C01_Red.idat",
    "assets/HM450/HM450.ordering.tsv.gz",
    "assets/HM450/HM450.hg38.coord.tsv.gz",
    "NCBI2Reactome_All_Levels.txt",
)


def contract(name: str, expected: str) -> bytes:
    raw = (CONTRACTS / name).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, f"unexpected reference contract: {name}")
    return raw


def fetch(
    opener: urllib.request.OpenerDirector,
    target: Path,
    url: str,
    size: int,
    expected: str,
) -> None:
    """Retry only a refused open. Never append to a partial transfer."""
    deadline = time.monotonic() + 120
    digest = hashlib.sha256()
    total = 0
    with open_reference(opener, url, deadline) as response:
        require(response.status == 200 and response.url == url, "unexpected reference response")
        length = response.headers.get("Content-Length")
        require(length is None or length == str(size), "unexpected reference length")
        with target.open("xb") as output:
            while True:
                require(time.monotonic() < deadline, "reference deadline exceeded")
                chunk = response.read(min(1024 * 1024, size - total + 1))
                require(time.monotonic() < deadline, "reference deadline exceeded")
                if not chunk:
                    break
                total += len(chunk)
                require(total <= size, "reference exceeds its pin")
                digest.update(chunk)
                output.write(chunk)
    require(total == size and digest.hexdigest() == expected, "reference identity differs")


def receive(destination: Path, receipt: Path) -> None:
    """Expose only the complete directory in a fresh, single-writer runner."""
    array = contract(ARRAY, "e049d7f9d1ba1790c4973fd783f74f530fa80fc05ac495bfb370a6f856acc10d")
    reactome = contract(
        REACTOME, "407b395d5fd5e491ee34b1d5dc4afbc82f1915baf77f9bbe2d31a6eb5f0abff3"
    )
    pins = json.loads(array)["inputs"]
    pins[KEYS[-1]] = json.loads(reactome)["input"]
    for path in (destination, receipt):
        require(not path.exists() and not path.is_symlink(), "occupied reference path")
    opener = urllib.request.build_opener(NoRedirect())
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        staged = Path(directory)
        for key in KEYS:
            pin = pins[key]
            fetch(opener, staged / Path(key).name, pin["url"], pin["bytes"], pin["sha256"])
        for key in KEYS:
            pin = pins[key]
            checked_file(staged / Path(key).name, pin)
            print(key, pin["bytes"], pin["sha256"], flush=True)
        staged.rename(destination)
    with receipt.open("xb") as output:
        output.write(reactome)


if __name__ == "__main__":
    receive(Path(sys.argv[1]), Path("artifacts/reference-qualification/reactome-source.json"))
