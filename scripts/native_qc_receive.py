"""Reconcile the existing native HM450 technical export, not cohort admission."""

from __future__ import annotations

import csv
import gzip
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import cast

from qualify_limma import require
from qualify_preprocessing import beta_value, checked_file

COLUMNS = [
    "Probe_ID",
    "legacy_p",
    "corrected_p",
    "legacy_beta",
    "corrected_beta",
    "legacy_mask",
    "corrected_mask",
]


def _valid(p: str, beta: str, mask: str) -> bool:
    require(mask in {"TRUE", "FALSE"}, "invalid native mask token")
    detection = beta_value(p)
    value = beta_value(beta)
    require(mask == "FALSE" or value is None, "masked native beta is not NA")
    return (
        mask == "FALSE"
        and detection is not None
        and detection <= 0.05
        and value is not None
        and 0 < value < 1
    )


def reconcile_technical_qc(
    denominator: Path,
    export: Path,
    denominator_pin: dict[str, object],
    export_pin: dict[str, object],
    expected: dict[str, int],
) -> dict[str, object]:
    """Receive named, hash-pinned technical outputs and an independent count oracle.

    Read the existing native corrected/legacy export, not raw signals. Inputs
    must be stable materialized files. This is a technical receipt only: the
    candidate threshold is reported, not accepted or used to admit samples.
    """
    require(all(type(n) is int and n >= 0 for n in expected.values()), "invalid count oracle")
    reference_hash = checked_file(denominator, denominator_pin)
    export_hash = checked_file(export, export_pin)
    ids = denominator.read_text(encoding="utf-8").splitlines()
    require(
        bool(ids) and ids == sorted(set(ids)) and all(re.fullmatch(r"cg[0-9]{8}", p) for p in ids),
        "invalid fixed denominator",
    )
    eligible = set(ids)
    seen: set[str] = set()
    legacy_valid = corrected_valid = gained = lost = 0
    with gzip.open(export, "rt", encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t", strict=True)
        require(next(rows, None) == COLUMNS, "native QC export schema differs")
        for row in rows:
            require(len(row) == len(COLUMNS), "malformed native QC row")
            probe, lp, cp, lb, cb, lm, cm = row
            require(
                bool(probe) and probe == probe.strip() and probe not in seen, "invalid probe ID"
            )
            seen.add(probe)
            old = _valid(lp, lb, lm)
            new = _valid(cp, cb, cm)
            if probe in eligible:
                legacy_valid += int(old)
                corrected_valid += int(new)
                gained += int(new and not old)
                lost += int(old and not new)
    require(eligible <= seen, "fixed denominator is incomplete in export")
    checked_file(denominator, denominator_pin)
    checked_file(export, export_pin)
    counts = {
        "manifest_probes": len(seen),
        "fixed_denominator": len(ids),
        "legacy_valid": legacy_valid,
        "corrected_valid": corrected_valid,
        "eligible_gained": gained,
        "eligible_lost": lost,
    }
    require(counts == expected, "native QC counts differ from independent receipt")
    return {
        "scope": "native_technical_export_only",
        "denominator_sha256": reference_hash,
        "export_sha256": export_hash,
        "counts": counts,
        "corrected_valid_fraction": corrected_valid / len(ids),
        "candidate_95pct_met": 100 * corrected_valid >= 95 * len(ids),
        "sample_policy_accepted": False,
        "scientific_admitted": False,
    }


DENOMINATOR_MEMBER = "technical-cohort-qc-denominator.txt"
EXPORT_MEMBER = "technical-control-correction-probes.tsv.gz"


def receive_technical_archive(
    archive: Path,
    observed: object,
    transport: dict[str, object],
    transport_run: dict[str, object],
    members: dict[str, dict[str, object]],
    expected: dict[str, int],
) -> dict[str, object]:
    """Receive exact technical members from a separately pinned carrier.

    The caller supplies reviewed original member pins and independently observed
    provider metadata. Additional carrier members are neither read nor admitted.
    No alternative compressed representation or regenerated output is accepted.
    """
    require(isinstance(observed, dict), "missing native carrier metadata")
    metadata = cast(dict[str, object], observed)
    require(
        all(
            type(metadata.get(k)) is type(v) and metadata.get(k) == v
            for k, v in transport.items()
        ),
        "native carrier identity differs",
    )
    require(isinstance(metadata.get("workflow_run"), dict), "missing native carrier run")
    run = cast(dict[str, object], metadata["workflow_run"])
    require(
        all(type(run.get(k)) is type(v) and run.get(k) == v for k, v in transport_run.items()),
        "native carrier run identity differs",
    )
    require(transport.get("expired") is False, "native carrier is expired")
    archive_digest = transport.get("digest")
    require(
        isinstance(archive_digest, str)
        and bool(re.fullmatch(r"sha256:[a-f0-9]{64}", archive_digest)),
        "invalid native carrier digest",
    )
    archive_pin = {
        "bytes": transport.get("size_in_bytes"),
        "sha256": cast(str, archive_digest).removeprefix("sha256:"),
    }
    archive_hash = checked_file(archive, archive_pin)
    require(
        members.keys() == {DENOMINATOR_MEMBER, EXPORT_MEMBER},
        "unexpected selected technical members",
    )
    with tempfile.TemporaryDirectory(prefix="technical-members-", dir=archive.parent) as folder:
        root = Path(folder)
        with zipfile.ZipFile(archive) as zipped:
            for name, pin in members.items():
                require(
                    zipped.namelist().count(name) == 1
                    and not zipped.getinfo(name).is_dir()
                    and zipped.getinfo(name).file_size == pin.get("bytes"),
                    "missing, duplicate or wrong-size technical member",
                )
                target = root / name
                target.write_bytes(zipped.read(name))
                checked_file(target, pin)
        result = reconcile_technical_qc(
            root / DENOMINATOR_MEMBER,
            root / EXPORT_MEMBER,
            members[DENOMINATOR_MEMBER],
            members[EXPORT_MEMBER],
            expected,
        )
        readback: dict[str, dict[str, object]] = {}
        with tempfile.TemporaryDirectory(
            prefix="technical-readback-", dir=archive.parent
        ) as folder:
            clean = Path(folder)
            for name, pin in members.items():
                target = clean / name
                shutil.copyfile(root / name, target)
                readback[name] = {
                    "bytes": target.stat().st_size,
                    "sha256": checked_file(target, pin),
                }
        checked_file(archive, archive_pin)
    return {
        **result,
        "native_transport_artifact": {
            "artifact_id": transport["id"],
            "artifact_name": transport["name"],
            "run_id": transport_run["id"],
            "source_revision": transport_run["head_sha"],
            "bytes": archive_pin["bytes"],
            "sha256": archive_hash,
            "role": "replacement_carrier_only",
            "expires_at": metadata.get("expires_at"),
        },
        "clean_readback": readback,
        "reference_members_match_pins": True,
        "reference_members_retained": False,
    }
