#!/usr/bin/env python3
"""Receive pinned private CpG inputs; project recorded families without inference."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any, NoReturn, cast
from urllib.parse import urlsplit

import acquisition_batch as acquisition
import cohort_inference as inference
import cohort_m_receive as exchange
import cohort_native_qc as qc
from cohort_qc_orchestration import private_path
from qualify_preprocessing import checked_file

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_FILE = "research/contracts/kabuki-enrichment-inputs-v1.json"
PROTOCOL_FILE = "research/qualification/first-science-2026-12-10/protocol.md"
SOURCE_FILES = (
    "scripts/kabuki_enrichment_inputs.py",
    "scripts/acquisition_batch.py",
    "scripts/cohort_inference.py",
    "scripts/cohort_m_receive.py",
    "scripts/cohort_native_qc.py",
    "scripts/cohort_qc_orchestration.py",
    "scripts/qualify_preprocessing.py",
    "scripts/qualify_limma.py",
    CONTRACT_FILE,
    PROTOCOL_FILE,
)
MEMBERS = {
    "discovery/primary.tsv": "primary.tsv",
    "discovery/sensitivity.tsv": "sensitivity.tsv",
    "discovery/audit.tsv": "audit.tsv",
    "discovery/receipt.tsv": "native-receipt.tsv",
    "discovery-primary-selected.tsv": "primary-selected.tsv",
    "discovery-sensitivity-selected.tsv": "sensitivity-selected.tsv",
    "discovery-selection.tsv": "selection.tsv",
}
FAMILIES = ("primary", "sensitivity")
OUTPUT_NAMES = frozenset(
    {"eligibility.tsv"}
    | {f"{family}-{kind}.tsv" for family in FAMILIES for kind in ("universe", "foreground")}
)
AUDIT_COLUMNS = [
    "probe",
    "eligible",
    "control_valid",
    "case_valid",
    "rank",
    "residual_df",
    "primary",
    "sensitivity",
]
PUBLIC_KEYS = {
    "schema",
    "scope",
    "status",
    "failure_stage",
    "source_revision",
    "source_tree",
    "run_id",
    "run_attempt",
    "contract_sha256",
    "archive_sha256",
    "archive_verified",
    "members_verified",
    "families",
    "outputs",
    "input_projection_validated",
    "inputs_reverified",
    "scientific_admission",
    "replacement",
    "publication",
}
FAILURE_STAGES = {
    "guard",
    "source",
    "contract",
    "output",
    "download",
    "archive",
    "projection",
    "recheck",
    "receipt",
}
TRANSFER_SECONDS = 180
VALIDATION_SECONDS = 300
Record = dict[str, Any]


def check(condition: bool) -> None:
    if not condition:
        raise ValueError("private input validation failed")


def matches(value: object, pattern: str) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def positive(value: object) -> bool:
    return type(value) is int and value > 0


def pin(value: object) -> None:
    check(isinstance(value, dict))
    item = cast(Record, value)
    check(item.keys() == {"bytes", "sha256"})
    check(positive(item["bytes"]) and matches(item["sha256"], r"[0-9a-f]{64}"))


def failure_receipt(stage: str = "guard", identity: Record | None = None) -> Record:
    """Only this fixed shape may cross the private job boundary."""
    check(stage in FAILURE_STAGES)
    result: Record = {
        "schema": "kabuki-enrichment-inputs-receipt-v1",
        "scope": "primary_model_discovery",
        "status": "failed",
        "failure_stage": stage,
        "source_revision": None,
        "source_tree": None,
        "run_id": None,
        "run_attempt": None,
        "contract_sha256": None,
        "archive_sha256": None,
        "archive_verified": False,
        "members_verified": 0,
        "families": {},
        "outputs": {},
        "input_projection_validated": False,
        "inputs_reverified": False,
        "scientific_admission": False,
        "replacement": False,
        "publication": False,
    }
    if identity is not None:
        for key in (
            "source_revision",
            "source_tree",
            "run_id",
            "run_attempt",
            "contract_sha256",
            "archive_sha256",
        ):
            if key in identity:
                result[key] = identity[key]
    return result


def validate_public_receipt(value: object) -> None:
    """Reject every unrecognised key, value type and free-text disclosure."""
    check(isinstance(value, dict))
    receipt = cast(Record, value)
    check(receipt.keys() == PUBLIC_KEYS)
    check(receipt["schema"] == "kabuki-enrichment-inputs-receipt-v1")
    check(receipt["scope"] == "primary_model_discovery")
    check(receipt["status"] in ("received", "failed"))
    for key in ("source_revision", "source_tree"):
        check(receipt[key] is None or matches(receipt[key], r"[0-9a-f]{40}"))
    for key in ("contract_sha256", "archive_sha256"):
        check(receipt[key] is None or matches(receipt[key], r"[0-9a-f]{64}"))
    for key in ("run_id", "run_attempt"):
        check(receipt[key] is None or matches(receipt[key], r"[1-9][0-9]{0,19}"))
    for key in ("scientific_admission", "replacement", "publication"):
        check(receipt[key] is False)
    for key in ("archive_verified", "input_projection_validated", "inputs_reverified"):
        check(type(receipt[key]) is bool)
    check(type(receipt["members_verified"]) is int)
    check(isinstance(receipt["families"], dict) and isinstance(receipt["outputs"], dict))
    families = cast(Record, receipt["families"])
    outputs = cast(Record, receipt["outputs"])
    if receipt["status"] == "failed":
        check(
            isinstance(receipt["failure_stage"], str) and receipt["failure_stage"] in FAILURE_STAGES
        )
        check(families == {} and outputs == {})
        check(receipt["members_verified"] == 0)
        check(
            not any(
                receipt[key]
                for key in (
                    "archive_verified",
                    "input_projection_validated",
                    "inputs_reverified",
                )
            )
        )
        return
    check(receipt["failure_stage"] is None)
    check(
        all(
            receipt[key] is not None
            for key in (
                "source_revision",
                "source_tree",
                "run_id",
                "run_attempt",
                "contract_sha256",
                "archive_sha256",
            )
        )
    )
    check(
        all(
            receipt[key] is True
            for key in (
                "archive_verified",
                "input_projection_validated",
                "inputs_reverified",
            )
        )
    )
    check(receipt["members_verified"] == len(MEMBERS))
    check(families.keys() == set(FAMILIES))
    for family in FAMILIES:
        counts = families[family]
        check(isinstance(counts, dict) and counts.keys() == {"tested", "selected"})
        counts = cast(Record, counts)
        check(positive(counts["tested"]) and positive(counts["selected"]))
        check(counts["selected"] <= counts["tested"])
    check(outputs.keys() == OUTPUT_NAMES)
    for value in outputs.values():
        pin(value)


def execution_guard() -> Record:
    """Require this approved hosted route before reading a secret or input."""
    expected = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
        "GITHUB_REPOSITORY_ID": "1467227964",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_WORKFLOW_REF": (
            "edithatogo/rare-venomics/.github/workflows/kabuki-private-inputs.yml@refs/heads/main"
        ),
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "RUNNER_ARCH": "X64",
    }
    check(all(os.environ.get(key) == value for key, value in expected.items()))
    revision = os.environ.get("GITHUB_SHA")
    check(matches(revision, r"[0-9a-f]{40}"))
    check(os.environ.get("GITHUB_WORKFLOW_SHA") == revision)
    identity: Record = {}
    for key, environment in (("run_id", "GITHUB_RUN_ID"), ("run_attempt", "GITHUB_RUN_ATTEMPT")):
        value = os.environ.get(environment)
        check(matches(value, r"[1-9][0-9]{0,19}"))
        identity[key] = value
    return identity


def git_value(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL, timeout=30
    ).strip()


def source_identity(root: Path) -> Record:
    revision = git_value(root, "rev-parse", "HEAD")
    tree = git_value(root, "rev-parse", "HEAD^{tree}")
    check(revision == os.environ.get("GITHUB_SHA"))
    check(matches(revision, r"[0-9a-f]{40}") and matches(tree, r"[0-9a-f]{40}"))
    check(
        not git_value(
            root,
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            "scripts",
            CONTRACT_FILE,
            PROTOCOL_FILE,
        )
    )
    check(
        git_value(root, "check-ignore", "--", "data/silver/kabuki-input-projection")
        == "data/silver/kabuki-input-projection"
    )
    return {
        "source_revision": revision,
        "source_tree": tree,
        "files": {name: qc.digest(root / name) for name in SOURCE_FILES},
    }


def load_contract(root: Path) -> Record:
    value = acquisition.record(root / CONTRACT_FILE)
    check(
        value.keys()
        == {
            "schema",
            "accepted_source_revision",
            "protocol_sha256",
            "n1_sha256",
            "admission_sha256",
            "archive",
            "members",
            "families",
            "audit_rows",
        }
    )
    check(value["schema"] == "kabuki-enrichment-inputs-v1")
    check(matches(value["accepted_source_revision"], r"[0-9a-f]{40}"))
    for key in ("protocol_sha256", "n1_sha256", "admission_sha256"):
        check(matches(value[key], r"[0-9a-f]{64}"))
    check(qc.digest(root / PROTOCOL_FILE) == value["protocol_sha256"])
    archive = value["archive"]
    check(
        isinstance(archive, dict)
        and archive.keys()
        == {
            "bytes",
            "sha256",
            "members",
            "uncompressed_bytes",
        }
    )
    archive = cast(Record, archive)
    pin({key: archive[key] for key in ("bytes", "sha256")})
    check(positive(archive["members"]) and positive(archive["uncompressed_bytes"]))
    check(isinstance(value["members"], dict) and value["members"].keys() == MEMBERS.keys())
    members = cast(Record, value["members"])
    for member_pin in members.values():
        pin(member_pin)
    check(archive["uncompressed_bytes"] >= sum(p["bytes"] for p in members.values()))
    check(archive["members"] >= len(MEMBERS))
    check(isinstance(value["families"], dict) and value["families"].keys() == set(FAMILIES))
    families = cast(Record, value["families"])
    for counts in families.values():
        check(isinstance(counts, dict) and counts.keys() == {"tested", "selected"})
        counts = cast(Record, counts)
        check(positive(counts["tested"]) and positive(counts["selected"]))
        check(counts["selected"] <= counts["tested"] <= value["audit_rows"])
    check(positive(value["audit_rows"]))
    return value


def archive_url() -> str:
    value = os.environ.get("KABUKI_CPG_ARCHIVE_URL", "")
    check(0 < len(value) <= 8192 and not any(ord(c) <= 32 or ord(c) == 127 for c in value))
    parsed = urlsplit(value)
    check(parsed.scheme == "https" and bool(parsed.netloc) and bool(parsed.hostname))
    check(parsed.username is None and parsed.password is None and not parsed.fragment)
    check("\\" not in parsed.netloc and "%" not in parsed.netloc)
    check(parsed.port is None or 1 <= parsed.port <= 65535)
    return value


def download_archive(out: Path, contract: Record, contract_pin: str) -> Path:
    archive = contract["archive"]
    check(shutil.disk_usage(out).free >= archive["bytes"] + archive["uncompressed_bytes"])
    source = acquisition.Source(
        "kabuki-frozen-cpg", "accepted.zip", archive_url(), archive["bytes"], archive["sha256"]
    )
    batch = acquisition.Batch(
        "kabuki-enrichment-inputs-v1",
        "private-kabuki",
        CONTRACT_FILE,
        contract_pin,
        contract_pin,
        (source,),
        {
            "max_object_bytes": archive["bytes"],
            "min_free_bytes": archive["bytes"] + archive["uncompressed_bytes"],
            "max_uncompressed_bytes": archive["uncompressed_bytes"],
            "max_members": archive["members"],
            "timeout_seconds": TRANSFER_SECONDS,
            "retries": 0,
        },
    )
    target = out / "accepted.zip"
    # The enclosing exclusive attempt and restrictive umask also protect partial bytes.
    acquisition.download(source, target, batch)
    os.chmod(target, 0o600)
    checked_file(target, archive)
    return target


def deadline_check(deadline: float) -> None:
    check(time.monotonic() <= deadline)


def receive_members(archive: Path, out: Path, contract: Record, deadline: float) -> dict[str, Path]:
    """Stream the bounded ZIP; never resolve or extract an archive-provided path."""
    folder = out / "members"
    folder.mkdir(mode=0o700)
    paths = {suffix: folder / name for suffix, name in MEMBERS.items()}
    with zipfile.ZipFile(archive) as zipped:
        inventory = zipped.infolist()
        check(len(inventory) == contract["archive"]["members"])
        check(
            sum(info.file_size for info in inventory) == contract["archive"]["uncompressed_bytes"]
        )
        seen: set[str] = set()
        selected: dict[str, str] = {}
        for info in inventory:
            name = info.filename
            parts = name.rstrip("/").split("/")
            check(bool(name) and not name.startswith("/") and "\\" not in name)
            check(not any(ord(c) < 32 or ord(c) == 127 for c in name))
            check(all(part not in {"", ".", ".."} for part in parts))
            check(name.rstrip("/") not in seen)
            seen.add(name.rstrip("/"))
            kind = stat.S_IFMT(info.external_attr >> 16)
            check(kind in ({0, stat.S_IFDIR} if info.is_dir() else {0, stat.S_IFREG}))
            check(not info.flag_bits & 1)
            check(info.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
            check(info.file_size >= 0 and (not info.is_dir() or info.file_size == 0))
            for suffix in MEMBERS:
                if name == suffix or name.endswith("/" + suffix):
                    check(suffix not in selected and not info.is_dir())
                    check(info.file_size == contract["members"][suffix]["bytes"])
                    selected[suffix] = name
        check(selected.keys() == MEMBERS.keys())
        reverse = {name: suffix for suffix, name in selected.items()}
        for info in inventory:
            deadline_check(deadline)
            suffix = reverse.get(info.filename)
            target = None
            size = 0
            digest = hashlib.sha256()
            try:
                if suffix is not None:
                    target = os.fdopen(
                        os.open(paths[suffix], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
                    )
                with zipped.open(info) as stream:
                    while block := stream.read(acquisition.CHUNK):
                        deadline_check(deadline)
                        size += len(block)
                        check(size <= info.file_size)
                        if target is not None:
                            target.write(block)
                            digest.update(block)
                check(size == info.file_size)
                if suffix is not None:
                    check(digest.hexdigest() == contract["members"][suffix]["sha256"])
            finally:
                if target is not None:
                    target.close()
    return paths


def verify_receipts(paths: dict[str, Path], contract: Record) -> None:
    receipt = inference.read_kv(paths["discovery/receipt.tsv"])
    expected = {
        "contract_id": inference.CONTRACT,
        "status": "completed",
        "role": "discovery",
        "n1_sha256": contract["n1_sha256"],
        "admission_sha256": contract["admission_sha256"],
        "R_version": "4.5.2",
        "limma_version": "3.66.0",
        "disease_effects_fitted": "true",
        **{
            f"{family}_features": str(contract["families"][family]["tested"]) for family in FAMILIES
        },
        **{
            f"{name}_sha256": contract["members"][f"discovery/{name}"]["sha256"]
            for name in ("primary.tsv", "sensitivity.tsv", "audit.tsv")
        },
    }
    other_pins = {
        "manifest_sha256",
        "candidate_sha256",
        "session-info.txt_sha256",
        "resources.tsv_sha256",
    }
    check(receipt.keys() == expected.keys() | other_pins)
    check(all(receipt[key] == value for key, value in expected.items()))
    check(all(matches(receipt[key], r"[0-9a-f]{64}") for key in other_pins))
    frozen = inference.read_kv(
        paths["discovery-selection.tsv"],
        {
            "contract_id",
            "n1_sha256",
            "discovery_receipt_sha256",
            "primary_path",
            "primary_sha256",
            "sensitivity_path",
            "sensitivity_sha256",
        },
    )
    check(frozen["contract_id"] == inference.CONTRACT)
    check(frozen["n1_sha256"] == contract["n1_sha256"])
    check(
        frozen["discovery_receipt_sha256"] == contract["members"]["discovery/receipt.tsv"]["sha256"]
    )
    for family in FAMILIES:
        check(
            frozen[f"{family}_sha256"]
            == contract["members"][f"discovery-{family}-selected.tsv"]["sha256"]
        )
    # Historical *_path values are locators only. Never open or recreate them.


def audit_families(
    path: Path, out: Path, contract: Record, deadline: float
) -> dict[str, list[str]]:
    families: dict[str, list[str]] = {family: [] for family in FAMILIES}
    seen: set[str] = set()
    with (
        path.open(encoding="utf-8", newline="") as stream,
        exchange.private_stream(out / "eligibility.tsv") as projected,
    ):
        writer = csv.writer(projected, delimiter="\t", lineterminator="\n")
        writer.writerow(AUDIT_COLUMNS)
        for row in qc.tsv_rows(stream, AUDIT_COLUMNS):
            deadline_check(deadline)
            check(matches(row[0], r"cg[0-9]{8}") and row[0] not in seen)
            seen.add(row[0])
            check(len(seen) <= contract["audit_rows"])
            check(all(row[i] in {"TRUE", "FALSE"} for i in (1, 6, 7)))
            check(all(matches(row[i], r"0|[1-9][0-9]*") for i in (2, 3, 4, 5)))
            check(row[6] != "TRUE" or row[7] == "TRUE")
            check(row[1] == "TRUE" or row[6:8] == ["FALSE", "FALSE"])
            for index, family in enumerate(FAMILIES, 6):
                if row[index] == "TRUE":
                    families[family].append(row[0])
            writer.writerow(row)
    check(len(seen) == contract["audit_rows"])
    for family in FAMILIES:
        check(len(families[family]) == contract["families"][family]["tested"])
    return families


def project_family(
    family: str,
    paths: dict[str, Path],
    ids: list[str],
    out: Path,
    contract: Record,
    deadline: float,
) -> None:
    selected: list[str] = []
    with paths[f"discovery-{family}-selected.tsv"].open(encoding="utf-8", newline="") as stream:
        for row in qc.tsv_rows(stream, ["probe", "selected"]):
            deadline_check(deadline)
            check(matches(row[0], r"cg[0-9]{8}") and row[1] == "TRUE")
            selected.append(row[0])
            check(len(selected) <= contract["families"][family]["selected"])
    check(len(selected) == contract["families"][family]["selected"])
    check(len(set(selected)) == len(selected))
    observed: list[str] = []
    count = 0
    with (
        paths[f"discovery/{family}.tsv"].open(encoding="utf-8", newline="") as stream,
        exchange.private_stream(out / f"{family}-universe.tsv") as projected,
    ):
        writer = csv.writer(projected, delimiter="\t", lineterminator="\n")
        writer.writerow(["probe"])
        for row in qc.tsv_rows(stream, inference.FIT_COLUMNS):
            deadline_check(deadline)
            check(count < len(ids) and row[0] == ids[count])
            values = dict(zip(inference.FIT_COLUMNS[1:], map(float, row[1:]), strict=True))
            check(all(math.isfinite(value) for value in values.values()))
            check(0 <= values["p"] <= 1 and 0 <= values["bh"] <= 1)
            check(values["ordinary_se"] >= 0 and values["moderated_se"] > 0)
            check(values["moderated_df"] >= values["residual_df"] >= 5)
            check(values["ci_lower"] <= values["effect"] <= values["ci_upper"])
            if values["bh"] <= 0.05:
                observed.append(row[0])
            writer.writerow([row[0]])
            count += 1
    check(count == len(ids) and observed == selected)
    exchange.write_table(
        out / f"{family}-foreground.tsv",
        ["probe", "selected"],
        ([identifier, "TRUE"] for identifier in selected),
    )


def file_pin(path: Path) -> Record:
    return {"bytes": path.stat().st_size, "sha256": qc.digest(path)}


def recheck(
    root: Path,
    source: Record,
    archive: Path,
    contract: Record,
    paths: dict[str, Path],
    out: Path,
    outputs: Record,
    deadline: float,
) -> None:
    checked_file(archive, contract["archive"])
    for suffix, path in paths.items():
        deadline_check(deadline)
        check(file_pin(path) == contract["members"][suffix])
    for name, output_pin in outputs.items():
        deadline_check(deadline)
        check(file_pin(out / name) == output_pin)
    check(source_identity(root) == source)
    deadline_check(deadline)


def run(root: Path, requested_out: Path) -> Record:
    """Retain partial attempts privately; a failure never claims available inputs."""
    stage = "guard"
    identity: Record = {}
    out: Path | None = None
    created = False
    previous_umask: int | None = None
    try:
        identity.update(execution_guard())
        stage = "source"
        root = root.resolve(strict=True)
        source = source_identity(root)
        identity.update({key: source[key] for key in ("source_revision", "source_tree")})
        stage = "contract"
        contract = load_contract(root)
        identity.update(
            {
                "contract_sha256": source["files"][CONTRACT_FILE],
                "archive_sha256": contract["archive"]["sha256"],
            }
        )
        check(qc.digest(root / CONTRACT_FILE) == identity["contract_sha256"])
        stage = "output"
        out = private_path(
            root, requested_out if requested_out.is_absolute() else root / requested_out
        )
        previous_umask = os.umask(0o077)
        out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        out.mkdir(mode=0o700)
        created = True
        stage = "download"
        archive = download_archive(out, contract, identity["contract_sha256"])
        stage = "archive"
        deadline = time.monotonic() + VALIDATION_SECONDS
        paths = receive_members(archive, out, contract, deadline)
        stage = "projection"
        verify_receipts(paths, contract)
        families = audit_families(paths["discovery/audit.tsv"], out, contract, deadline)
        for family in FAMILIES:
            project_family(family, paths, families.pop(family), out, contract, deadline)
        outputs = {name: file_pin(out / name) for name in sorted(OUTPUT_NAMES)}
        stage = "recheck"
        recheck(root, source, archive, contract, paths, out, outputs, deadline)
        receipt = failure_receipt(identity=identity)
        receipt.update(
            {
                "status": "received",
                "failure_stage": None,
                "archive_verified": True,
                "members_verified": len(MEMBERS),
                "families": contract["families"],
                "outputs": outputs,
                "input_projection_validated": True,
                "inputs_reverified": True,
            }
        )
        stage = "receipt"
        validate_public_receipt(receipt)
        qc.private_json(
            out / "receipt.json",
            {
                "public": receipt,
                "source_sha256": source["files"],
                "member_pins": contract["members"],
                **{
                    key: contract[key]
                    for key in (
                        "accepted_source_revision",
                        "protocol_sha256",
                        "n1_sha256",
                        "admission_sha256",
                    )
                },
            },
        )
        return receipt
    except Exception:
        # Provider exceptions can embed the signed URL, identifiers or private paths.
        receipt = failure_receipt(stage, identity)
        if created and out is not None:
            try:
                qc.private_json(out / "failure.json", {"public": receipt})
            except OSError:
                pass
        return receipt
    finally:
        if previous_umask is not None:
            os.umask(previous_umask)


class PrivateParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ValueError("invalid private input arguments")


def main(argv: list[str] | None = None) -> int:
    parser = PrivateParser(add_help=False)
    parser.add_argument("--out", required=True, type=Path)
    try:
        args = parser.parse_args(argv)
        receipt = run(ROOT, args.out)
        validate_public_receipt(receipt)
    except Exception:
        receipt = failure_receipt("output")
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
    return 0 if receipt["status"] == "received" else 1


if __name__ == "__main__":
    raise SystemExit(main())
