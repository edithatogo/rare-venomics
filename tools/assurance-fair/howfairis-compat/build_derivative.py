"""Build the exact proposed howfairis derivative in the approved locked build environment.

No fetching, installation, publication or FAIR assessment is performed here.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import BytesParser
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
VERSION = "0.14.2+rv.1"
PYTHON_VERSION = "3.12.16"
BACKEND_VERSION = "84.2.1"
REQUIREMENTS = {
    "backoff==1.*",
    "beautifulsoup4==4.*",
    "click==7.*",
    "colorama==0.*",
    "docutils==0.23.1",
    "pygments==2.*",
    "ratelimit==2.*",
    "requests==2.*",
    "ruamel.yaml==0.16.*",
    "voluptuous==0.11.*",
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_digest(path: Path, expected: str) -> str:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Expected a regular file: {path.name}")
    actual = digest(path.read_bytes())
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch: {path.name}")
    return actual


def git_object(kind: str, content: bytes) -> bytes:
    header = f"{kind} {len(content)}\0".encode()
    return hashlib.sha1(header + content, usedforsecurity=False).digest()


def source_tree_sha1(root: Path) -> str:
    """Reconstruct Git's tree identity from actual regular file bytes and modes."""
    entries: list[tuple[bytes, bytes]] = []
    for path in root.iterdir():
        mode = path.lstat().st_mode
        name = os.fsencode(path.name)
        if stat.S_ISDIR(mode):
            key = name + b"/"
            value = b"40000 " + name + b"\0" + bytes.fromhex(source_tree_sha1(path))
        elif stat.S_ISREG(mode):
            key = name
            git_mode = b"100755" if mode & stat.S_IXUSR else b"100644"
            value = git_mode + b" " + name + b"\0" + git_object("blob", path.read_bytes())
        else:
            raise ValueError(f"Unsupported source object: {path.name}")
        entries.append((key, value))
    content = b"".join(value for _, value in sorted(entries))
    return git_object("tree", content).hex()


def verify_distribution_metadata(raw: bytes) -> dict[str, Any]:
    metadata = BytesParser().parsebytes(raw)
    if metadata["Name"] != "howfairis" or metadata["Version"] != VERSION:
        raise ValueError("Derivative distribution name or version mismatch")
    mandatory = set()
    for item in metadata.get_all("Requires-Dist", []):
        requirement, separator, marker = item.partition(";")
        if separator:
            if not marker.strip().startswith("extra =="):
                raise ValueError("Unexpected conditional runtime dependency")
            continue
        mandatory.add("".join(requirement.split()).lower())
    if mandatory != REQUIREMENTS:
        raise ValueError("Runtime dependency declaration differs from the approved target")
    return {
        "name": "howfairis",
        "version": VERSION,
        "mandatory_requires_dist": sorted(mandatory),
    }


def verify_bytes(data: bytes, expected: str, name: str) -> None:
    if digest(data) != expected:
        raise ValueError(f"Packaged member differs: {name}")


def source_overlay(receipt: dict[str, Any], source: Path) -> None:
    if source_tree_sha1(source) != receipt["upstream"]["git_tree_sha1"]:
        raise ValueError("Original source tree mismatch")
    verify_digest(HERE / "howfairis-docutils.patch", receipt["patch"]["sha256"])
    for entry in receipt["files"]:
        target = source / entry["path"]
        overlay = HERE / "source-overlay" / entry["path"]
        verify_digest(target, entry["original_sha256"])
        verify_digest(overlay, entry["derived_sha256"])
        target.write_bytes(overlay.read_bytes())
    for entry in receipt["license_and_notice"]:
        verify_digest(source / entry["path"], entry["sha256"])
    if source_tree_sha1(source) != receipt["derived_upstream_git_tree_sha1"]:
        raise ValueError("Patched source tree mismatch")


def build_one(
    source: Path,
    output: Path,
    kind: str,
    environment: dict[str, str],
) -> Path:
    # Invoke the real installed backend in a fresh source copy.
    methods = {"sdist": "build_sdist", "wheel": "build_wheel"}
    method = methods[kind]
    code = (
        "import sys; from setuptools import build_meta; "
        f"print(build_meta.{method}(sys.argv[1]))"
    )
    subprocess.run(
        [sys.executable, "-I", "-c", code, str(output)],
        cwd=source,
        env=environment,
        check=True,
    )
    files = list(output.iterdir())
    suffix = ".tar.gz" if kind == "sdist" else ".whl"
    if len(files) != 1 or not files[0].is_file() or not files[0].name.endswith(suffix):
        raise ValueError(f"Expected one actual {kind} output")
    return files[0]


def verify_sdist(path: Path, receipt: dict[str, Any]) -> dict[str, Any]:
    with tarfile.open(path, "r:gz") as archive:
        names = [member.name for member in archive.getmembers()]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate sdist members")
        roots = {name.split("/", 1)[0] for name in names}
        if len(roots) != 1:
            raise ValueError("Unexpected sdist root")
        root = roots.pop()

        def read(name: str) -> bytes:
            member = archive.getmember(f"{root}/{name}")
            if not member.isfile():
                raise ValueError(f"Expected regular sdist member: {name}")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(f"Unreadable sdist member: {name}")
            with stream:
                return stream.read()

        for entry in receipt["files"]:
            verify_bytes(read(entry["path"]), entry["derived_sha256"], entry["path"])
        for entry in receipt["license_and_notice"]:
            verify_bytes(read(entry["path"]), entry["sha256"], entry["path"])
        return verify_distribution_metadata(read("PKG-INFO"))


def verify_wheel(path: Path, receipt: dict[str, Any]) -> dict[str, Any]:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError("Wheel member integrity failure")
        metadata = [name for name in names if name.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise ValueError("Expected exactly one wheel metadata file")
        for entry in receipt["files"]:
            if entry["path"].startswith("howfairis/"):
                verify_bytes(
                    archive.read(entry["path"]), entry["derived_sha256"], entry["path"]
                )
        info_root = metadata[0].rsplit("/", 1)[0]
        for entry in receipt["license_and_notice"]:
            license_names = [
                name
                for name in names
                if name in (
                    f"{info_root}/{entry['path']}",
                    f"{info_root}/licenses/{entry['path']}",
                )
            ]
            if len(license_names) != 1:
                raise ValueError(f"Expected preserved wheel licence: {entry['path']}")
            verify_bytes(
                archive.read(license_names[0]), entry["sha256"], entry["path"]
            )
        return verify_distribution_metadata(archive.read(metadata[0]))


def build(archive: Path, output: Path) -> None:
    if platform.python_version() != PYTHON_VERSION:
        raise ValueError("Use the existing pinned FAIR build interpreter")
    if importlib.metadata.version("setuptools") != BACKEND_VERSION:
        raise ValueError("Use the existing hash-locked setuptools backend")
    if output.exists():
        raise ValueError("Output must not already exist")
    receipt_path = HERE / "source-derivative-receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    original_hash = verify_digest(
        archive, receipt["upstream"]["previously_recorded_archive_sha256"]
    )
    with tempfile.TemporaryDirectory(prefix="fair-derivative-") as directory:
        workspace = Path(directory)
        extracted = workspace / "original"
        extracted.mkdir()
        with tarfile.open(archive, "r:gz") as source_archive:
            members = source_archive.getmembers()
            if any(not (item.isfile() or item.isdir()) for item in members):
                raise ValueError("Unexpected upstream archive member type")
            names = [item.name for item in members]
            if len(names) != len(set(names)):
                raise ValueError("Duplicate upstream archive members")
            source_archive.extractall(extracted, filter="data")
        roots = list(extracted.iterdir())
        if len(roots) != 1 or not roots[0].is_dir():
            raise ValueError("Unexpected upstream source archive root")
        source = roots[0]
        source_overlay(receipt, source)
        home = workspace / "home"
        home.mkdir()
        environment = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "LANG": "C.UTF-8",
            "TZ": "UTC",
            "SOURCE_DATE_EPOCH": "1729077802",
        }
        files = []
        for kind, verifier in (("sdist", verify_sdist), ("wheel", verify_wheel)):
            copy = workspace / f"source-{kind}"
            shutil.copytree(source, copy)
            built = workspace / f"output-{kind}"
            built.mkdir()
            artifact = build_one(copy, built, kind, environment)
            metadata = verifier(artifact, receipt)
            files.append((kind, artifact, metadata))
        output.mkdir(parents=True)
        outputs = {}
        for kind, artifact, metadata in files:
            destination = output / artifact.name
            shutil.copyfile(artifact, destination)
            actual_hash = digest(artifact.read_bytes())
            verify_digest(destination, actual_hash)
            outputs[kind] = {
                "filename": destination.name,
                "size_bytes": destination.stat().st_size,
                "sha256": actual_hash,
                "metadata": metadata,
            }
        result = {
            "schema_version": 1,
            "status": "packages_built_and_readback_verified",
            "upstream_archive_sha256": original_hash,
            "source_receipt_sha256": digest(receipt_path.read_bytes()),
            "derived_upstream_git_tree_sha1": receipt["derived_upstream_git_tree_sha1"],
            "python_version": PYTHON_VERSION,
            "setuptools_version": BACKEND_VERSION,
            "packages": outputs,
            "dependency_install_or_runtime_qualification": False,
            "fair_assessment_executed": False,
        }
        (output / "build-receipt.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    build(args.archive.resolve(), args.out.resolve())


if __name__ == "__main__":
    main()
