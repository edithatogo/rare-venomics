#!/usr/bin/env python3
"""Install pinned verification tools; Python 3.11+, git and rustup are prerequisites."""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import platform
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

from repo_context import install_engine

RUST = "1.95.0"
CARGO_TOOLS = {"cargo-llvm-cov": "0.8.7", "cargo-audit": "0.23.0"}
# Reviewed upstream release assets for the hosted Ubuntu x86_64 lane only.
# Bind version, URL, exact archive member, byte length and SHA-256 together.
HOSTED_CARGO_TOOLS = {
    "cargo-llvm-cov": (
        "0.8.7",
        "https://github.com/taiki-e/cargo-llvm-cov/releases/download/v0.8.7/"
        "cargo-llvm-cov-x86_64-unknown-linux-gnu.tar.gz",
        "cargo-llvm-cov",
        1758106,
        "9a75fe29538d3800b3da57f6f6efb64cba5c720a257bf0cb8b51f39d495a9168",
    ),
    "cargo-audit": (
        "0.23.0",
        "https://github.com/rustsec/rustsec/releases/download/cargo-audit/v0.23.0/"
        "cargo-audit-x86_64-unknown-linux-gnu-v0.23.0.tgz",
        "cargo-audit-x86_64-unknown-linux-gnu-v0.23.0/cargo-audit",
        6407948,
        "b77993532b253fcbf550996d7716465ec3d734d4e74e7f87bfb65a19add0fb59",
    ),
}
NATIVE_TOOLS = {
    "gitleaks": (
        "8.30.1",
        "gitleaks/gitleaks",
        "061476c21adaf5441516f96f185c1a4706a83cd6329b9b38762271b3d4a52fae",
    ),
    "actionlint": (
        "1.17.1",
        "kjanat/actionlint",
        "c6c7ddfbcce899c35bfc44a903c76df457c838d3e2a19ab149ee26459f09ed85",
    ),
}


def verified(data: bytes, expected: str) -> bytes:
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Downloaded verification tool failed SHA-256 validation")
    return data


def download(url: str) -> bytes:
    with urlopen(url, timeout=60) as response:
        return response.read()


def extract_binary(archive: bytes, name: str, windows: bool) -> bytes:
    """Read exactly the expected binary; never extract arbitrary archive paths."""
    if windows:
        with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
            return zipped.read(name)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        member = tar.getmember(name)
        if not member.isfile():
            raise ValueError("Expected a regular tool binary")
        stream = tar.extractfile(member)
        if stream is None:
            raise ValueError("Tool binary is missing")
        return stream.read()


def install_native(destination: Path) -> None:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system not in {"linux", "darwin", "windows"} or machine not in {
        "x86_64",
        "amd64",
        "arm64",
        "aarch64",
    }:
        raise ValueError(f"Unsupported verification-tool platform: {system}/{machine}")
    windows = system == "windows"
    arch = "arm64" if machine in {"arm64", "aarch64"} else "amd64"
    destination.mkdir(parents=True, exist_ok=True)
    for name, (version, repository, checksum_digest) in NATIVE_TOOLS.items():
        base = f"https://github.com/{repository}/releases/download/v{version}"
        manifest = verified(
            download(f"{base}/{name}_{version}_checksums.txt"), checksum_digest
        ).decode("utf-8")
        checksums = {
            line.split()[1].lstrip("*"): line.split()[0]
            for line in manifest.splitlines()
            if line.strip()
        }
        tool_arch = "x64" if name == "gitleaks" and arch == "amd64" else arch
        filename = f"{name}_{version}_{system}_{tool_arch}.{'zip' if windows else 'tar.gz'}"
        archive = verified(download(f"{base}/{filename}"), checksums[filename])
        executable = name + (".exe" if windows else "")
        target = destination / executable
        target.write_bytes(extract_binary(archive, executable, windows))
        target.chmod(0o755)
        print(f"Installed {name} {version}", flush=True)


def install_hosted_cargo(destination: Path) -> None:
    """Install the pinned provider archives, not cached or floating executables."""
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("Hosted prebuilt tools require Linux x86_64")
    if {name: pin[0] for name, pin in HOSTED_CARGO_TOOLS.items()} != CARGO_TOOLS:
        raise ValueError("Hosted archive pins must match the required Cargo tool versions")
    destination.mkdir(parents=True, exist_ok=True)
    for name, (version, url, member, size, digest) in HOSTED_CARGO_TOOLS.items():
        archive = download(url)
        if len(archive) != size:
            raise ValueError("Unexpected hosted tool archive size")
        binary = extract_binary(verified(archive, digest), member, False)
        with tempfile.TemporaryDirectory(dir=destination) as folder:
            staged = Path(folder) / name
            staged.write_bytes(binary)
            staged.chmod(0o755)
            staged.replace(destination / name)
        print(f"Installed verified release {name} {version} (archive SHA-256 {digest})", flush=True)


def main() -> None:
    os.environ.setdefault("CARGO_BUILD_JOBS", "2")
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--native-only", action="store_true", help="only install Gitleaks and actionlint"
    )
    mode.add_argument(
        "--hosted-prebuilt", action="store_true", help="use pinned Linux x86_64 Cargo tool archives"
    )
    parser.add_argument(
        "--bin-dir", type=Path, default=Path(__file__).resolve().parents[1] / "artifacts/tools/bin"
    )
    args = parser.parse_args()
    if not args.native_only:
        subprocess.run(
            [
                "rustup",
                "toolchain",
                "install",
                RUST,
                "--profile",
                "minimal",
                "--component",
                "rustfmt",
                "--component",
                "clippy",
                "--component",
                "llvm-tools-preview",
            ],
            check=True,
        )
        if args.hosted_prebuilt:
            cargo_home = Path(os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")))
            install_hosted_cargo(cargo_home / "bin")
        else:
            for tool, version in CARGO_TOOLS.items():
                subprocess.run(
                    ["cargo", f"+{RUST}", "install", tool, "--locked", "--version", version],
                    check=True,
                )
    install_native(args.bin_dir)
    install_engine(Path(__file__).resolve().parents[1])
    print(f"Native tools: {args.bin_dir.resolve()}")


if __name__ == "__main__":
    main()
