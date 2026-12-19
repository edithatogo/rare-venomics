"""Qualify two fixed reference members and preserve only an independently approved release."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any, cast

import pipeline
import publisher as pub

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import publish_limma_replay_evidence as replay  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402

DIRECTORY = "research/qualification/bronze-backup-reconciliation-2026-12-19"
MANIFEST_PATH = DIRECTORY + "/reference-members.json"
NOTICE_PATH = DIRECTORY + "/reference-members-NOTICE.md"
REVIEW_PATH = DIRECTORY + "/reference-members-review.json"
RELEASE_ID = "2026-12-19-native-reference-members"
PREFIX = "bronze/reference/hm450/" + RELEASE_ID
REVIEW_DESTINATION = f"releases/{RELEASE_ID}/source-review.json"
MAX_UNPACKED = 512 * 1024 * 1024
MAX_MEMBER = 256 * 1024 * 1024
SUPPORT_LIMIT = 64 * 1024
DENOMINATOR = "technical-cohort-qc-denominator.txt"
GENE_PAIRS = "annotation-native-gene-pairs.tsv"
MEMBERS = {
    GENE_PAIRS: (12397886, "53f7f2715bbb34b6dee461c704b51b6e6654454513d5fe6121c37a7383323ac0"),
    DENOMINATOR: (4498626, "1d413041ee2bee0666b42ccb0a50c5180a305a4684f1327559796ec67e5f2366"),
}
ROWS = {GENE_PAIRS: 344498, DENOMINATOR: 408966}
SOURCE = {
    "repository": "edithatogo/rare-venomics",
    "repository_id": 1467227964,
    "artifact_id": 16289190101,
    "artifact_name": "native-reference-dbb85da7dc597812ff1b22da594122394c9297d5",
    "run_id": 48306234909,
    "run_attempt": 1,
    "workflow_path": ".github/workflows/native-reference.yml",
    "source_revision": "dbb85da7dc597812ff1b22da594122394c9297d5",
    "size_bytes": 53089906,
    "sha256": "ab4869476267c102f278465d58c02759590edf5d89e6b43ea191f066c79e0936",
    "member_count": 102,
}
NATIVE_NOTICES = (
    "package\tversion\tlicense\n"
    "sesameData\t1.28.0\tArtistic-2.0\n"
    "IlluminaHumanMethylation450kanno.ilmn12.hg19\t0.6.1\tArtistic-2.0\n"
    "org.Hs.eg.db\t3.22.0\tArtistic-2.0\n"
)
CHECKS = {
    "reference_fields_only",
    "exact_member_identity",
    "resource_redistribution",
    "notices_complete",
}
CODE = [
    MANIFEST_PATH,
    NOTICE_PATH,
    REVIEW_PATH,
    "tools/hf-release/reference_evidence.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "scripts/publish_limma_replay_evidence.py",
    "scripts/publisher_strict_gate.py",
    ".github/workflows/publish-hf.yml",
]
Record = dict[str, Any]
require = replay.require


def read_contract(raw: bytes, review_raw: bytes, notice: bytes) -> tuple[pub.Manifest, Record]:
    manifest = pub.read_manifest(raw)
    record = pipeline.load_json(raw)
    require(
        manifest["release_id"] == RELEASE_ID
        and record.get("source_artifact") == SOURCE
        and all(
            type(record["source_artifact"][key]) is type(value) for key, value in SOURCE.items()
        )
        and record.get("scientific_admission") is False
        and record.get("production_accepted") is False
        and record.get("consumer_stages") == [],
        "reference contract or source differs",
    )
    expected = {f"{PREFIX}/{name}" for name in MEMBERS} | {f"releases/{RELEASE_ID}/NOTICE.md"}
    require(
        {obj["path_in_repo"] for obj in manifest["objects"]} == expected,
        "reference payload selection differs",
    )
    for obj in manifest["objects"]:
        require(
            "replace_if_sha256" not in obj and "replace_if_size_bytes" not in obj,
            "reference replacement is forbidden",
        )
        if obj["kind"] == "retained_artifact":
            name = Path(obj["path_in_repo"]).name
            require(
                name in MEMBERS
                and obj["source_path"] == "selected/" + name
                and (obj["size_bytes"], obj["sha256"]) == MEMBERS[name],
                "reference member identity differs",
            )
        else:
            require(
                obj["kind"] == "metadata"
                and obj["path_in_repo"] == f"releases/{RELEASE_ID}/NOTICE.md"
                and obj["source_path"] == NOTICE_PATH
                and len(notice) <= SUPPORT_LIMIT
                and obj["size_bytes"] == len(notice)
                and obj["sha256"] == pipeline.digest(notice),
                "reference notice differs",
            )
    review = pipeline.load_json(review_raw)
    require(
        type(review.get("schema_version")) is int
        and review["schema_version"] == 1
        and review.get("manifest_sha256") == pipeline.digest(raw)
        and review.get("notice_sha256") == pipeline.digest(notice)
        and review.get("source_artifact_sha256") == SOURCE["sha256"]
        and review.get("member_names") == list(MEMBERS)
        and review.get("decision") in {"pending", "rights_hold", "accepted_exact_members"}
        and isinstance(review.get("checks"), dict)
        and set(review["checks"]) == CHECKS
        and all(type(value) is bool for value in review["checks"].values()),
        "reference review binding differs",
    )
    return manifest, review


def require_approval(review: Record) -> None:
    require(
        review["decision"] == "accepted_exact_members"
        and review.get("execution_mode") == "actual_independent_review"
        and isinstance(review.get("reviewer"), str)
        and bool(review["reviewer"].strip())
        and isinstance(review.get("implementation_owner"), str)
        and bool(review["implementation_owner"].strip())
        and review.get("reviewer") != review.get("implementation_owner")
        and all(review["checks"].values()),
        "exact reference members remain held for public redistribution",
    )


def require_source(root: Path, revision: str, upload: bool) -> None:
    pipeline.hex_value(revision, 40)
    require(root.resolve() == ROOT.resolve(), "reference checkout differs")
    for module, path in (
        (sys.modules[__name__], "tools/hf-release/reference_evidence.py"),
        (pub, "tools/hf-release/publisher.py"),
        (pipeline, "tools/hf-release/pipeline.py"),
        (replay, "scripts/publish_limma_replay_evidence.py"),
        (gate, "scripts/publisher_strict_gate.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, path),
            "reference code is outside the source checkout",
        )
    require(
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and os.environ.get("RUNNER_OS") == "Linux"
        and os.environ.get("GITHUB_REPOSITORY") == gate.REPOSITORY
        and os.environ.get("GITHUB_REPOSITORY_ID") == str(gate.REPOSITORY_ID),
        "reference qualification requires the repository hosted runner",
    )
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=30
    ).strip()
    require(head == revision, "reference checkout revision differs")
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE],
        check=True,
        capture_output=True,
        timeout=30,
    )
    subprocess.run(
        ["git", "-C", str(root), "diff", "--quiet", "HEAD", "--"],
        check=True,
        capture_output=True,
        timeout=30,
    )
    if upload:
        gate.require_context(revision)
        gate.require_current_source(revision, time.monotonic() + 30)


def artifact_source() -> replay.Artifact:
    return cast(
        replay.Artifact,
        {
            **SOURCE,
            "head_revision": SOURCE["source_revision"],
            "checkout_revision": SOURCE["source_revision"],
            "source_path": "private-carrier.zip",
            "zip_members": {},
        },
    )


def validate_run(value: Record) -> None:
    expected = {
        "id": SOURCE["run_id"],
        "run_attempt": SOURCE["run_attempt"],
        "path": SOURCE["workflow_path"],
        "head_sha": SOURCE["source_revision"],
        "head_branch": "main",
        "event": "push",
        "status": "completed",
        "conclusion": "success",
    }
    require(
        all(
            type(value.get(key)) is type(wanted) and value[key] == wanted
            for key, wanted in expected.items()
        ),
        "reference producer run differs",
    )
    for key in ("repository", "head_repository"):
        repository = value.get(key)
        require(
            isinstance(repository, dict)
            and type(repository.get("id")) is int
            and repository["id"] == SOURCE["repository_id"]
            and repository.get("full_name") == SOURCE["repository"],
            "reference producer repository differs",
        )


def validate_fields(directory: Path) -> Record:
    eligible: set[str] = set()
    previous = ""
    with (directory / DENOMINATOR).open(encoding="utf-8", newline="") as stream:
        for line in stream:
            name = line.removesuffix("\n")
            require(
                re.fullmatch(r"cg[0-9]{8}", name) is not None and name > previous,
                "reference denominator schema or ordering differs",
            )
            previous = name
            eligible.add(name)
            require(len(eligible) <= ROWS[DENOMINATOR], "reference denominator row bound exceeded")
    require(len(eligible) == ROWS[DENOMINATOR], "reference denominator row count differs")
    count = 0
    previous_pair = ("", "")
    with (directory / GENE_PAIRS).open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        require(
            next(reader, None) == ["cpg", "entrezid", "symbol", "alias", "group"],
            "reference gene header differs",
        )
        for row in reader:
            require(
                len(row) == 5
                and row[0] in eligible
                and re.fullmatch(r"[0-9]+", row[1]) is not None
                and (row[0], row[1]) > previous_pair
                and all(len(cell) <= 4096 and (not cell or cell.isprintable()) for cell in row),
                "reference gene fields, membership or ordering differ",
            )
            previous_pair = (row[0], row[1])
            count += 1
            require(count <= ROWS[GENE_PAIRS], "reference gene row bound exceeded")
    require(count == ROWS[GENE_PAIRS], "reference gene row count differs")
    return {"denominator_rows": len(eligible), "gene_pair_rows": count, "schema_verified": True}


def qualify(
    archive: Path, directory: Path, manifest: pub.Manifest
) -> tuple[list[pub.Payload], Record]:
    source = artifact_source()
    pub.verify_file(
        archive,
        cast(
            pub.ObjectFields,
            {
                "path_in_repo": "private-carrier.zip",
                "size_bytes": SOURCE["size_bytes"],
                "sha256": SOURCE["sha256"],
                "redistribution_basis": "Private carrier inspection only; no archive publication",
            },
        ),
    )
    with zipfile.ZipFile(archive) as zipped:
        items = zipped.infolist()
        require(
            len(items) == SOURCE["member_count"]
            and all(0 <= item.file_size <= MAX_MEMBER for item in items)
            and sum(item.file_size for item in items) <= MAX_UNPACKED,
            "reference archive resource bound differs",
        )
        source["zip_members"] = {item.filename: item.file_size for item in items}
    replay.validate_archive(archive, source)
    directory.mkdir()
    payloads: list[pub.Payload] = []
    with zipfile.ZipFile(archive) as zipped:
        for obj in manifest["objects"]:
            if obj["kind"] != "retained_artifact":
                continue
            name = Path(obj["path_in_repo"]).name
            require(zipped.getinfo(name).file_size == obj["size_bytes"], "member size differs")
            destination = pub.local_path(directory, name)
            with zipped.open(name) as source_file, destination.open("xb") as output:
                shutil.copyfileobj(source_file, output, pub.CHUNK)
            payloads.append(pub.verify_file(destination, obj))
        support: dict[str, str] = {}
        for name in ("reference-objects.tsv", "annotation-source-notices.tsv"):
            require(
                zipped.getinfo(name).file_size <= SUPPORT_LIMIT, "reference support exceeds bound"
            )
            support[name] = zipped.read(name).decode("utf-8")
    require(support["annotation-source-notices.tsv"] == NATIVE_NOTICES, "native notices differ")
    resources = list(csv.DictReader(support["reference-objects.tsv"].splitlines(), delimiter="\t"))
    require(
        bool(resources)
        and all(
            set(row) == {"EHID", "Title", "serialized_rds_sha256"}
            and isinstance(row["EHID"], str)
            and re.fullmatch(r"EH[0-9]+", row["EHID"]) is not None
            and isinstance(row["Title"], str)
            and re.fullmatch(r"[A-Za-z0-9._-]+", row["Title"]) is not None
            and isinstance(row["serialized_rds_sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", row["serialized_rds_sha256"]) is not None
            for row in resources
        )
        and len({row["EHID"] for row in resources}) == len(resources)
        and len({row["Title"] for row in resources}) == len(resources)
        and {"HM450.address", "HM450.probeInfo", "idatSignature"}.issubset(
            {row["Title"] for row in resources}
        )
        and any(row["Title"].startswith("KYCG.HM450.Mask") for row in resources),
        "reference resource inventory differs",
    )
    return payloads, {
        **validate_fields(directory),
        "source_resources": resources,
        "native_notices_verified": True,
        "whole_archive_publication": False,
    }


def preserve(root: Path, work: Path, revision: str, upload: bool, receipt: Record) -> None:
    from huggingface_hub import HfApi

    require_source(root, revision, upload)
    work = pub.local_path(work.absolute().parent, work.name)
    raw = pub.local_path(root, MANIFEST_PATH).read_bytes()
    review_raw = pub.local_path(root, REVIEW_PATH).read_bytes()
    notice = pub.local_path(root, NOTICE_PATH).read_bytes()
    manifest, review = read_contract(raw, review_raw, notice)
    receipt.update(
        manifest_sha256=pipeline.digest(raw),
        review_decision=review["decision"],
        public_review_checks_passed=review["decision"] == "accepted_exact_members"
        and all(review["checks"].values()),
    )
    if upload:
        require_approval(review)
        receipt["strict_gate"] = gate.wait_for_strict(revision)
    require(
        work.resolve() == work.absolute()
        and not work.resolve().is_relative_to(root.resolve())
        and not work.exists(),
        "reference work requires a new external path",
    )
    public = HfApi(token=False)
    info = public.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "reference target is not the existing public dataset")
    parent = pipeline.hex_value(info.sha, 40)
    expected = [
        pub.Payload(obj["path_in_repo"], b"", obj["size_bytes"], obj["sha256"], None)
        for obj in manifest["objects"]
    ]
    review_payload = pub.bytes_payload(REVIEW_DESTINATION, review_raw)
    expected += [review_payload, pub.bytes_payload(pub.generated_paths(manifest)[0], raw)]
    occupied = public.get_paths_info(
        pub.HUB_REPOSITORY,
        [p.path_in_repo for p in expected] + [pub.generated_paths(manifest)[1]],
        repo_type="dataset",
        revision=parent,
    )
    if occupied:
        checked = pub.verify_remote(public, pub.HUB_REPOSITORY, parent, expected)
        release = pipeline.Release(
            RELEASE_ID, MANIFEST_PATH, raw, manifest, "publish", None, [], False
        )
        prior = pipeline.existing_provenance(public, release, parent, expected)
        checked += pub.verify_remote(public, pub.HUB_REPOSITORY, parent, [prior])
        require_source(root, revision, upload)
        receipt.update(
            status="already_published_verified",
            hub_verified_revision=parent,
            remote_objects=checked,
        )
        return
    work.mkdir(mode=0o700)
    try:
        run = subprocess.run(
            [
                "gh",
                "api",
                f"repos/{gate.REPOSITORY}/actions/runs/{SOURCE['run_id']}"
                f"/attempts/{SOURCE['run_attempt']}",
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
        validate_run(pipeline.load_json(run.stdout))
        archive = work / "private-carrier.zip"
        replay.download_artifact(artifact_source(), archive)
        payloads, checks = qualify(archive, work / "selected", manifest)
        notice_obj = next(obj for obj in manifest["objects"] if obj["kind"] == "metadata")
        payloads += [pub.verify_file(pub.local_path(root, NOTICE_PATH), notice_obj), review_payload]
        payloads = pub.release_payloads(manifest, raw, payloads, revision)
        require_source(root, revision, upload)
        receipt.update(
            status="dry_run_verified",
            source_artifact=SOURCE,
            member_checks=checks,
            hub_parent_commit=parent,
            public_payload_count=len(payloads),
            objects=[
                {"path_in_repo": p.path_in_repo, "size_bytes": p.size_bytes, "sha256": p.sha256}
                for p in payloads
            ],
        )
        if upload:
            require_approval(review)
            pub.commit_verified_payloads(
                HfApi(), pub.HUB_REPOSITORY, RELEASE_ID, parent, payloads, payloads, receipt
            )
    finally:
        shutil.rmtree(work)


def receipt_path(path: Path, work: Path) -> Path:
    destination = pub.local_path(path.absolute().parent, path.name)
    require(
        destination.resolve() == destination
        and not destination.exists()
        and not destination.is_relative_to(ROOT.resolve())
        and not destination.is_relative_to(work.resolve()),
        "reference receipt requires a new external path",
    )
    return destination


def write_receipt(path: Path, work: Path, receipt: Record) -> None:
    data = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    path = receipt_path(path, work)
    path.parent.mkdir(parents=True, exist_ok=True)
    destination = receipt_path(path, work)
    with destination.open("x", encoding="utf-8") as stream:
        stream.write(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    destination = receipt_path(args.receipt, args.work)
    receipt: Record = {
        "schema_version": 1,
        "status": "failed",
        "release_id": RELEASE_ID,
        "source_revision": args.source_revision,
        "scientific_admission": False,
        "production_accepted": False,
        "consumer_stages": [],
        "whole_archive_publication": False,
    }
    try:
        preserve(ROOT, args.work, args.source_revision, args.upload, receipt)
        code = 0
    except Exception as error:
        receipt.update(status="failed", failure_type=type(error).__name__)
        code = 1
    try:
        write_receipt(destination, args.work, receipt)
    except (OSError, ValueError):
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
