"""Reconcile the existing native HM450 technical export, not cohort admission."""

from __future__ import annotations

import csv
import gzip
import re
import shutil
import subprocess
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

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


ORIGINAL_REFERENCE: dict[str, object] = {
    "artifact_id": 15303996739,
    "source_revision": "1a91b6568cdc63edfc27141c61b5e72d21571413",
    "bytes": 39441568,
    "sha256": "393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf",
}
# This transport may only supply byte-identical technical or reference files.
# Keep the original archive identity and the four original member pins separate.
CARRIER_REVISION = "4fc3410fc40b36efcd9927cbf5efde0a3d0de1f7"
CARRIER_RUN: dict[str, object] = {
    "id": 50624402656,
    "repository_id": 1467227964,
    "head_repository_id": 1467227964,
    "head_sha": CARRIER_REVISION,
}
CARRIER_TRANSPORT: dict[str, object] = {
    "id": 17368109714,
    "name": f"native-reference-{CARRIER_REVISION}",
    "size_in_bytes": 88441473,
    "digest": "sha256:714a1f6b5816171ae6f3feb487bb3ba27c29d98cef7a0c75e2385590cb838886",
    "expired": False,
}
CARRIER_COUNT = 173
CARRIER_EXPANDED = 876323082
TECHNICAL_MEMBERS: dict[str, dict[str, object]] = {
    "technical-cohort-qc-denominator.txt": {
        "bytes": 4498626,
        "sha256": "1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366",
    },
    "technical-control-correction-probes.tsv.gz": {
        "bytes": 14101677,
        "sha256": "44d41359cfe6fceecb017348938e9e184987ace798b8dd9b59a2756d5aa5b728",
    },
}


def initial_technical_attempt(
    reference: dict[str, object],
    transport: dict[str, object],
    transport_run: dict[str, object],
    members: dict[str, dict[str, object]],
) -> dict[str, object]:
    """Record intended identities before IO without claiming their verification."""
    return {
        "status": "failed",
        "stage": "retrieval",
        "requested_reference": {
            **deepcopy(reference),
            "members": deepcopy(members),
            "status": "requested_unverified",
        },
        "requested_transport": {
            "artifact": deepcopy(transport),
            "workflow_run": deepcopy(transport_run),
            "status": "requested_unverified",
        },
    }


DENOMINATOR_MEMBER = "technical-cohort-qc-denominator.txt"
EXPORT_MEMBER = "technical-control-correction-probes.tsv.gz"


def extract_technical(archive: Path, root: Path, members: dict[str, dict[str, object]]) -> None:
    require(
        members.keys() == {DENOMINATOR_MEMBER, EXPORT_MEMBER},
        "unexpected selected technical members",
    )
    with zipfile.ZipFile(archive) as zipped:
        for name, pin in members.items():
            require(
                zipped.namelist().count(name) == 1
                and not zipped.getinfo(name).is_dir()
                and zipped.getinfo(name).file_size == pin.get("bytes"),
                "missing, duplicate or wrong-size technical member",
            )
            target = root / name
            with target.open("xb") as output:
                output.write(zipped.read(name))
            checked_file(target, pin)


def readback_technical(
    root: Path, members: dict[str, dict[str, object]]
) -> dict[str, dict[str, object]]:
    require(
        members.keys() == {DENOMINATOR_MEMBER, EXPORT_MEMBER},
        "unexpected selected technical members",
    )
    readback: dict[str, dict[str, object]] = {}
    with tempfile.TemporaryDirectory(prefix="technical-readback-", dir=root.parent) as temp:
        clean = Path(temp)
        for name, pin in members.items():
            target = clean / name
            shutil.copyfile(root / name, target)
            readback[name] = {
                "bytes": target.stat().st_size,
                "sha256": checked_file(target, pin),
            }
    return readback


def run_technical(commands: list[list[str]], command: list[str], **options: Any) -> None:
    """Count the attempted invocation even if the binary fails."""
    commands.append(command.copy())
    subprocess.run(command, check=True, **options)


def check_technical_sequence(commands: list[list[str]]) -> None:
    initial = ["preprocess", "describe-probe", "describe-probe"]
    stages = ["preprocess", "describe-probe"] * 5
    expected = ["version", *initial, *stages, *initial, *initial]
    require([argv[1] for argv in commands] == expected, "incomplete C technical comparison")


def disagreement_changes(previous: set[str], current: set[str]) -> dict[str, int]:
    """A disagreement remains while either validity or detection differs."""
    return {
        "previous_disagreements_resolved": len(previous - current),
        "new_disagreements": len(current - previous),
        "persistent_disagreements": len(previous & current),
    }


def _receive_technical_archive(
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
            type(metadata.get(k)) is type(v) and metadata.get(k) == v for k, v in transport.items()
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
    with tempfile.TemporaryDirectory(prefix="technical-members-", dir=archive.parent) as folder:
        root = Path(folder)
        extract_technical(archive, root, members)
        result = reconcile_technical_qc(
            root / DENOMINATOR_MEMBER,
            root / EXPORT_MEMBER,
            members[DENOMINATOR_MEMBER],
            members[EXPORT_MEMBER],
            expected,
        )
        readback = readback_technical(root, members)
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


def receive_technical_archive(
    archive: Path,
    observed: object,
    transport: dict[str, object],
    transport_run: dict[str, object],
    members: dict[str, dict[str, object]],
    expected: dict[str, int],
    *,
    attempt: dict[str, object] | None = None,
) -> dict[str, object]:
    """Retain an attempted identity on failure; add verified outputs only on success."""
    if attempt is not None:
        used_fields = {"native_transport_artifact", "clean_readback", "error_type", "reason"}
        require(
            attempt.get("status") == "failed" and not used_fields & attempt.keys(),
            "a receiving attempt must be fresh",
        )
    try:
        if attempt is not None:
            requested = initial_technical_attempt({}, transport, transport_run, members)
            require(
                attempt.get("requested_transport") == requested["requested_transport"],
                "attempted carrier identity differs",
            )
            reference = attempt.get("requested_reference")
            require(isinstance(reference, dict), "attempted reference identity is absent")
            require(
                cast(dict[str, object], reference).get("members") == members,
                "attempted technical member identities differ",
            )
            attempt["stage"] = "carrier_and_original_members"
        result = _receive_technical_archive(
            archive, observed, transport, transport_run, members, expected
        )
    except Exception as error:
        if attempt is not None:
            attempt.update(status="failed", error_type=type(error).__name__, reason=str(error))
        raise
    if attempt is not None:
        attempt.update(result, status="passed", stage="complete")
    return result
