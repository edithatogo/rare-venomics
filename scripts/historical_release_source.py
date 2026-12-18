# SPDX-License-Identifier: Apache-2.0
"""Resolve reviewed historical release inputs without rebinding published manifests."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

# Exact historical sources and independently checked published manifest identities.
REVISION = "d2ebb02f5ca976fc031a822063255a2d9ccc7ff2"
VENOM_SOURCE_REVISION = "8f0fbe9ae27120325a006c78bed83d1f714f1ec6"
PINS: dict[tuple[str, str], tuple[str, str, int, str, str]] = {
    (
        "research/releases/2026-12-13-v02-molecular-reference/manifest.json",
        "scripts/tests/test_v02_molecular_reference.py",
    ): (
        "c61e873bfc7184f308e62f918c7acc8a47c26e8914d52ea3ffd5d5e312444131",
        REVISION,
        21590,
        "1f2289457302b7165e97d0d5cc34393c4f82ef89fe7bb6cbb12f328de594c3e9",
        "cb2b02b7c280737b6e8af7ee9e8e081bdbae4553",
    ),
    (
        "research/releases/2026-12-13-venom-source-contracts/manifest.json",
        "scripts/t06_toxicology_reference_audit.py",
    ): (
        "b328ddfcf32101aed7bc7746a1e487ef4d77cccb5d10af9e9380b45fba2cdc2b",
        VENOM_SOURCE_REVISION,
        15218,
        "65fd28996aee50c96154a763fd47d91cb10c2bda0505dd8c6d36e2c88d87721a",
        "489c3ebc960554b777800631499abe364806fdaa",
    ),
    (
        "research/releases/2026-12-13-venom-source-contracts/manifest.json",
        "scripts/tests/test_t06_toxicology_reference_audit.py",
    ): (
        "b328ddfcf32101aed7bc7746a1e487ef4d77cccb5d10af9e9380b45fba2cdc2b",
        VENOM_SOURCE_REVISION,
        15060,
        "70a2f7a8eed5570e8e11d1a2e495e616a4469b2ca9ae7d1b2c18507a971bfe62",
        "11d6bad9b259b7d4a5682102d818ece5c029788c",
    ),
}


def frozen_release(manifest_path: str) -> bool:
    """Historical releases with migrated inputs may be verified, not republished."""
    return any(path == manifest_path for path, _ in PINS)


def frozen_source(
    root: Path, manifest_path: str, manifest_sha256: str, source_path: str | None
) -> bytes | None:
    """Return exact Git source bytes for a registered object; never a generic fallback."""
    if source_path is None:
        return None
    pin = PINS.get((manifest_path, source_path))
    if pin is None:
        return None
    expected_manifest, revision, size, expected_sha256, expected_blob = pin
    if manifest_sha256 != expected_manifest:
        raise ValueError("historical release manifest identity changed")
    try:
        raw = subprocess.run(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{revision}:{source_path}"],
            cwd=root,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("historical release source unavailable") from exc
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
    if (
        len(raw) != size
        or hashlib.sha256(raw).hexdigest() != expected_sha256
        or blob != expected_blob
    ):
        raise ValueError("historical release source identity mismatch")
    return raw
