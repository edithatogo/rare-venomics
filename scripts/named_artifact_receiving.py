"""Verify the existing T07 synthetic named-consumer export; no new fit or admission."""

from __future__ import annotations

import hashlib
import math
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


FIT_FIELDS = [
    "effect",
    "ordinary_se",
    "moderated_se",
    "residual_df",
    "moderated_df",
    "p",
    "bh",
    "ci_lower",
    "ci_upper",
]


def _members(rows: list[list[str]]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    seen: set[str] = set()
    for region, probe in rows:
        if not region.strip() or not probe.strip() or probe in seen:
            raise ValueError("invalid or duplicate region membership")
        seen.add(probe)
        result.setdefault(region, []).append(probe)
    return result


def _fit_rows(rows: list[list[str]], expected: set[str]) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    for region, *values in rows:
        if region in result or region not in expected:
            raise ValueError("unexpected or duplicate fitted region")
        fit = dict(zip(FIT_FIELDS, map(float, values), strict=True))
        if not all(math.isfinite(v) for v in fit.values()):
            raise ValueError("nonfinite fitted value")
        if not (
            fit["ordinary_se"] >= 0
            and fit["moderated_se"] > 0
            and 5 <= fit["residual_df"] <= fit["moderated_df"]
            and 0 <= fit["p"] <= fit["bh"] <= 1
            and fit["ci_lower"] <= fit["effect"] <= fit["ci_upper"]
        ):
            raise ValueError("invalid fitted effect or uncertainty")
        result[region] = fit
    if result.keys() != expected:
        raise ValueError("incomplete fitted family")
    return result


def project_common_regions(root: Path, summary_sha256: str) -> dict[str, object]:
    """Project a verified synthetic native bundle to a complete Gold-region view.

    Reuse exact native output fields and audited region membership. Do not
    refit, calculate a new test, infer independence, or decide equivalence.
    The caller supplies the independently pinned summary and stable snapshot.
    A held region has unknown common membership and null effects, not zeros.
    """
    receipt = verify_named_artifacts(root, summary_sha256)
    inventory = _table(
        root / "output-hashes.tsv",
        str(receipt["output_inventory_sha256"]),
        ["path", "bytes", "sha256"],
    )
    pins = {name: digest for name, _, digest in inventory}

    def read(name: str, header: list[str]) -> list[list[str]]:
        return _table(root / name, pins[name], header)

    frozen = _members(read("frozen-membership.tsv", ["region", "probe"]))
    common = _members(read("common-region-members.tsv", ["region", "probe"]))
    rows = read(
        "common-region-audit.tsv",
        [
            "region",
            "discovery_count",
            "common_count",
            "absent_count",
            "conflicting_count",
            "status",
        ],
    )
    audit: dict[str, dict[str, object]] = {}
    tested: set[str] = set()
    for region, d, c, a, x, status in rows:
        if region not in frozen or region in audit:
            raise ValueError("unexpected or duplicate audited region")
        discovery, count, absent, conflict = map(int, (d, c, a, x))
        if (
            discovery < 3
            or discovery != len(frozen[region])
            or min(count, absent, conflict) < 0
            or count + absent + conflict > discovery
        ):
            raise ValueError("inconsistent audit counts")
        expected_status = "tested"
        if conflict:
            expected_status = "coordinate_conflict"
        elif count < 3:
            expected_status = "insufficient_common"
        if status != expected_status:
            raise ValueError("inconsistent region status")
        if status == "tested":
            probes = common.get(region, [])
            if len(probes) != count or not set(probes) <= set(frozen[region]):
                raise ValueError("inconsistent common region membership")
            tested.add(region)
        audit[region] = {
            "region": region,
            "status": status,
            "discovery_count": discovery,
            "common_count": count,
            "absent_count": absent,
            "conflicting_count": conflict,
            "frozen_probes": frozen[region],
            "common_probes": common.get(region),
        }
    if not frozen or audit.keys() != frozen.keys() or common.keys() != tested:
        raise ValueError("incomplete or unexpected regional family")
    discovery_fits = _fit_rows(read("common-discovery-fit.tsv", ["id", *FIT_FIELDS]), tested)
    replication_fits = _fit_rows(read("common-replication-fit.tsv", ["id", *FIT_FIELDS]), tested)
    regions = [
        {
            **row,
            "discovery": discovery_fits.get(region),
            "replication": replication_fits.get(region),
        }
        for region, row in sorted(audit.items())
    ]
    return {
        **receipt,
        "schema_version": 1,
        "scale": "M_log2_ratio",
        "contrast": "case_minus_control",
        "independence": "not_assessed",
        "scientific_admission": False,
        "clinical_inference": False,
        "n1_frozen": False,
        "regions": regions,
    }
