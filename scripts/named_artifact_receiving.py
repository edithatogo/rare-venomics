"""Verify the existing T07 synthetic named-consumer export; no new fit or admission."""

from __future__ import annotations

import hashlib
from pathlib import Path

from model_eval import verify_artifact

STUDIES = ("accepted", "discovery", "replication")
INPUTS = ("features.tsv", "samples.tsv", "design.tsv", "M.tsv")
OUTPUTS = {
    "frozen-membership.tsv",
    "accepted-probe-audit.tsv",
    "accepted-primary.tsv",
    "accepted-sensitivity.tsv",
    "common-region-audit.tsv",
    "common-region-members.tsv",
    "common-discovery-scores.tsv",
    "common-discovery-fit.tsv",
    "common-replication-scores.tsv",
    "common-replication-fit.tsv",
    "source-hashes.tsv",
}
EXPECTED = OUTPUTS | {f"{study}/{name}" for study in STUDIES for name in (*INPUTS, "manifest.tsv")}


def _table(path: Path, pin: str, header: list[str]) -> list[list[str]]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular receipt table")
    # Hash the exact bytes parsed; these receipt tables are small, not matrices.
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("receipt checksum mismatch")
    rows = [line.split("\t") for line in raw.decode("utf-8").splitlines()]
    if not rows or rows[0] != header or any(len(row) != len(header) for row in rows[1:]):
        raise ValueError("unexpected receipt table schema")
    return rows[1:]


def _keys(path: Path, pin: str) -> dict[str, str]:
    rows = _table(path, pin, ["key", "value"])
    keys = {key: value for key, value in rows}
    if len(keys) != len(rows):
        raise ValueError("duplicate receipt key")
    return keys


def verify_named_artifacts(root: Path, summary_sha256: str) -> dict[str, str | int]:
    """Verify an extracted, stable local native-named directory against an external pin.

    Obtain the summary pin from the observed native workload log, not the same
    untrusted directory. The caller must supply a dedicated snapshot without
    concurrent writers. This is exact-byte and cross-manifest verification, not
    numerical replay, source authenticity, safe archive extraction or admission.
    """
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected artifact directory")
    if {p.name for p in root.iterdir()} != OUTPUTS | set(STUDIES) | {
        "output-hashes.tsv",
        "summary.tsv",
    }:
        raise ValueError("unexpected artifact directory contents")
    for study in STUDIES:
        directory = root / study
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("expected study directory")
        if {p.name for p in directory.iterdir()} != {*INPUTS, "manifest.tsv"}:
            raise ValueError("unexpected study inventory")
    summary = _keys(root / "summary.tsv", summary_sha256)
    required = {
        "scope": "synthetic_only",
        "status": "passed",
        "clinical_inference": "false",
        "scientific_admission": "false",
        "n1_frozen": "false",
    }
    if any(summary.get(k) != v for k, v in required.items()):
        raise ValueError("not a successful synthetic-only export declaration")
    inventory_pin = summary.get("output_inventory_sha256", "")
    rows = _table(root / "output-hashes.tsv", inventory_pin, ["path", "bytes", "sha256"])
    inventory = {name: (size, digest) for name, size, digest in rows}
    if len(inventory) != len(rows) or inventory.keys() != EXPECTED:
        raise ValueError("unexpected output inventory")
    for name, (size, digest) in inventory.items():
        verify_artifact(root / name, int(size), digest)
    for study in STUDIES:
        name = f"{study}/manifest.tsv"
        pin = summary.get(f"{study}_manifest_sha256", "")
        if pin != inventory[name][1]:
            raise ValueError("study manifest pin mismatch")
        expected = {
            "scope": "synthetic_only",
            "scale": "M_log2_ratio",
            **{f: inventory[f"{study}/{f}"][1] for f in INPUTS},
        }
        if _keys(root / name, pin) != expected:
            raise ValueError("study input pins mismatch")
    if summary.get("frozen_membership_sha256") != inventory["frozen-membership.tsv"][1]:
        raise ValueError("frozen membership pin mismatch")
    return {
        "scope": "synthetic_only",
        "verified_files": len(inventory),
        "summary_sha256": summary_sha256,
        "output_inventory_sha256": inventory_pin,
    }
