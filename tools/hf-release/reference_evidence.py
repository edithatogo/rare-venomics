"""Qualify two fixed reference members and preserve only an independently approved release."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import stat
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
# Custody check only. This earlier archive is not the source of the selected release.
ORIGINAL = {
    **SOURCE,
    "artifact_id": 15303996739,
    "artifact_name": "native-reference-1a91b6568cdc63edfc27141c61b5e72d21571413",
    "run_id": 46244370477,
    "source_revision": "1a91b6568cdc63edfc27141c61b5e72d21571413",
    "size_bytes": 39441568,
    "sha256": "393dfe4d6574e3c15cc04600f24ba49edbf745ad58fd571c83b1bf9b6a0aaeaf",
    "member_count": 88,
}
# Comparison only. Neither the source contract nor its publication path accepts this ZIP.
COMPARISON = {
    **SOURCE,
    "artifact_id": 17368109714,
    "artifact_name": "native-reference-4fc3410fc40b36efcd9927cbf5efde0a3d0de1f7",
    "run_id": 50624402656,
    "source_revision": "4fc3410fc40b36efcd9927cbf5efde0a3d0de1f7",
    "size_bytes": 88441473,
    "sha256": "714a1f6b5816171ae6f3feb487bb3ba27c29d98cef7a0c75e2385590cb838886",
    "member_count": 173,
    "expanded_bytes": 876323082,
}
# Original reference-objects.tsv, recorded in native-resource-identity-receiving.json.
RESOURCE_SHA256 = "30c587c8407b3de63d1f568b2d9169f9da4f3c24ba037c92abee24d9ae66b52d"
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


def require_checkout(root: Path, revision: str) -> None:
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


def require_source(root: Path, revision: str, upload: bool) -> None:
    require(
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and os.environ.get("RUNNER_OS") == "Linux"
        and os.environ.get("GITHUB_REPOSITORY") == gate.REPOSITORY
        and os.environ.get("GITHUB_REPOSITORY_ID") == str(gate.REPOSITORY_ID),
        "reference qualification requires the repository hosted runner",
    )
    require_checkout(root, revision)
    if upload:
        gate.require_context(revision)
        gate.require_current_source(revision, time.monotonic() + 30)


def artifact_source(record: Record | None = None) -> replay.Artifact:
    record = SOURCE if record is None else record
    return cast(
        replay.Artifact,
        {
            **record,
            "head_revision": record["source_revision"],
            "checkout_revision": record["source_revision"],
            "source_path": "private-carrier.zip",
            "zip_members": {},
        },
    )


def validate_run(value: Record, record: Record | None = None) -> None:
    record = SOURCE if record is None else record
    expected = {
        "id": record["run_id"],
        "run_attempt": record["run_attempt"],
        "path": record["workflow_path"],
        "head_sha": record["source_revision"],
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
        candidate = value.get(key)
        require(isinstance(candidate, dict), "reference producer repository differs")
        repository = cast(Record, candidate)
        require(
            type(repository.get("id")) is int
            and repository["id"] == record["repository_id"]
            and repository.get("full_name") == record["repository"],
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


def verify_carrier(archive: Path, record: Record) -> None:
    pub.verify_file(
        archive,
        cast(
            pub.ObjectFields,
            {
                "path_in_repo": "private-carrier.zip",
                "size_bytes": record["size_bytes"],
                "sha256": record["sha256"],
                "redistribution_basis": "Private carrier inspection only; no archive publication",
            },
        ),
    )


def check_index(archive: Path, record: Record, *, comparison: bool = False) -> None:
    source = artifact_source(record)
    verify_carrier(archive, record)
    with zipfile.ZipFile(archive) as zipped:
        items = zipped.infolist()
        require(
            len(items) == record["member_count"]
            and all(0 <= item.file_size <= MAX_MEMBER for item in items),
            "reference archive resource bound differs",
        )
        require(
            all(item.orig_filename == item.filename for item in items),
            "reference archive member name changed",
        )
        source["zip_members"] = {item.filename: item.file_size for item in items}
    expanded = sum(item.file_size for item in items)
    if comparison:
        # Verify the transport digest and the entire index. Never inflate unrelated files.
        require(
            expanded == record["expanded_bytes"] and len(source["zip_members"]) == len(items),
            "comparison index differs",
        )
        for item in items:
            pub.relative_path(item.filename)
            require(
                not item.is_dir()
                and not stat.S_ISLNK(item.external_attr >> 16)
                and not item.flag_bits & 1,
                "unsafe comparison member",
            )
    else:
        require(expanded <= MAX_UNPACKED, "reference archive expansion exceeds limit")
        replay.validate_archive(archive, source)


def qualify(
    archive: Path, directory: Path, manifest: pub.Manifest, *, comparison: bool = False
) -> tuple[list[pub.Payload], Record]:
    check_index(archive, COMPARISON if comparison else SOURCE, comparison=comparison)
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
    if comparison:
        require(
            pipeline.digest(support["reference-objects.tsv"].encode()) == RESOURCE_SHA256,
            "comparison differs from the historical resource inventory",
        )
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


def require_empty_work(root: Path, work: Path) -> None:
    require(
        work.resolve() == work.absolute()
        and not work.resolve().is_relative_to(root.resolve())
        and not work.exists(),
        "reference work requires a new external path",
    )


def receive_carrier(
    work: Path, manifest: pub.Manifest, *, comparison: bool
) -> tuple[list[pub.Payload], Record]:
    record = COMPARISON if comparison else SOURCE
    run = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{gate.REPOSITORY}/actions/runs/{record['run_id']}"
            f"/attempts/{record['run_attempt']}",
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    validate_run(pipeline.load_json(run.stdout), record)
    archive = work / "private-carrier.zip"
    replay.download_artifact(artifact_source(record), archive)
    return qualify(archive, work / "selected", manifest, comparison=comparison)


def require_comparison(root: Path, revision: str) -> None:
    require_source(root, revision, False)
    require(
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch",
        "reference comparison requires a manual run",
    )
    gate.require_context(revision)
    gate.require_current_source(revision, time.monotonic() + 30)


def inspection_manifest(root: Path, receipt: Record) -> pub.Manifest:
    raw = pub.local_path(root, MANIFEST_PATH).read_bytes()
    manifest, review = read_contract(
        raw,
        pub.local_path(root, REVIEW_PATH).read_bytes(),
        pub.local_path(root, NOTICE_PATH).read_bytes(),
    )
    receipt.update(
        original_artifact_id=SOURCE["artifact_id"],
        review_decision=review["decision"],
        manifest_sha256=pipeline.digest(raw),
    )
    return manifest


def member_records(payloads: list[pub.Payload]) -> list[Record]:
    return [
        {"name": Path(p.path_in_repo).name, "size_bytes": p.size_bytes, "sha256": p.sha256}
        for p in payloads
    ]


def private_readback(
    root: Path, work: Path, revision: str, archive: Path, receipt: Record, *, original: bool = False
) -> None:
    """Read a retained ZIP in place in approved private storage. Never acquire or publish."""
    receipt.update(publication=False, private_archive_verified=False, transfer_credit=0)
    record = ORIGINAL if original else SOURCE
    if original:
        receipt.update(
            artifact_id=record["artifact_id"],
            archive_source_revision=record["source_revision"],
            archive_run_id=record["run_id"],
        )
    require(not os.getenv("GITHUB_ACTIONS") and not os.getenv("CI"), "private readback in CI")
    require_checkout(root, revision)
    archive = pub.local_path(archive.absolute().parent, archive.name)
    require(not archive.resolve().is_relative_to(root.resolve()), "archive inside checkout")
    work = pub.local_path(work.absolute().parent, work.name)
    require_empty_work(root, work)
    payloads: list[pub.Payload] | None = None
    if original:
        check_index(archive, record)
    else:
        manifest = inspection_manifest(root, receipt)
        work.mkdir(mode=0o700)
        try:
            payloads, _ = qualify(archive, work / "selected", manifest)
        finally:
            shutil.rmtree(work)
    verify_carrier(archive, record)
    require_checkout(root, revision)
    receipt.update(
        status="private_original_readback_verified" if original else "private_readback_verified",
        private_archive_verified=True,
        checked_at_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        archive_sha256=record["sha256"],
        archive_size_bytes=record["size_bytes"],
        unique_members_crc_verified=record["member_count"],
    )
    if payloads is not None:
        receipt["members"] = member_records(payloads)


def compare(root: Path, work: Path, revision: str, receipt: Record) -> None:
    """Check public producer evidence only. This route cannot build or commit a release."""
    require_comparison(root, revision)
    work = pub.local_path(work.absolute().parent, work.name)
    require_empty_work(root, work)
    manifest = inspection_manifest(root, receipt)
    receipt.update(publication=False, private_archive_verified=False, compared_artifact=COMPARISON)
    work.mkdir(mode=0o700)
    try:
        payloads, checks = receive_carrier(work, manifest, comparison=True)
        require_comparison(root, revision)
        receipt.update(
            status="comparison_verified",
            member_checks=checks,
            resource_table_sha256=RESOURCE_SHA256,
            members=member_records(payloads),
        )
    finally:
        shutil.rmtree(work)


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
    require_empty_work(root, work)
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
        payloads, checks = receive_carrier(work, manifest, comparison=False)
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--upload", action="store_true")
    mode.add_argument("--compare-run", choices=[str(COMPARISON["run_id"])])
    mode.add_argument(
        "--private-readback",
        type=Path,
        metavar="ZIP",
        help="Offline verification of an owner-retained copy in an approved private environment",
    )
    mode.add_argument(
        "--private-original-readback",
        type=Path,
        metavar="ZIP",
        help="Check the 88-member historical archive in private storage without extraction",
    )
    args = parser.parse_args(argv)
    destination = receipt_path(args.receipt, args.work)
    archive = args.private_readback or args.private_original_readback
    if archive is not None and destination.is_relative_to(archive.resolve()):
        return 1
    receipt: Record = {
        "schema_version": 1,
        "status": "failed",
        "scientific_admission": False,
        "production_accepted": False,
        "consumer_stages": [],
        "whole_archive_publication": False,
    }
    if args.private_original_readback is None:
        receipt["release_id"] = RELEASE_ID
    try:
        receipt["source_revision"] = pipeline.hex_value(args.source_revision, 40)
        if archive is not None:
            private_readback(
                ROOT,
                args.work,
                args.source_revision,
                archive,
                receipt,
                original=args.private_original_readback is not None,
            )
        elif args.compare_run:
            compare(ROOT, args.work, args.source_revision, receipt)
        else:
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
