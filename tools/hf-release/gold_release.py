#!/usr/bin/env python3
"""Retain a verified frozen-family Gold export through the existing Hub publisher."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import stat
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import gold_result_index as gold  # noqa: E402
import pipeline  # noqa: E402
import publish_limma_replay_evidence as replay  # noqa: E402
import publisher as pub  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402
import scientific_tranche_pipeline as scientific  # noqa: E402

WORKFLOW_ID = 459390653
WORKFLOW_PATH = ".github/workflows/medallion-graphrag-orchestrator.yml"
MAX_FILES = 512
MAX_TOTAL_BYTES = 128 * 1024 * 1024
MAX_ARCHIVE_BYTES = MAX_TOTAL_BYTES + 8 * 1024 * 1024
MAX_JSON_BYTES = 2 * 1024 * 1024
CODE = (
    "tools/hf-release/gold_release.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/actions/publisher-runtime-sbom/action.yml",
    ".github/actions/publisher-runtime-sbom/inventory.py",
    "scripts/publisher_strict_gate.py",
    "scripts/publish_limma_replay_evidence.py",
    "scripts/gold_result_index.py",
    "scripts/scientific_tranche_pipeline.py",
    WORKFLOW_PATH,
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise pub.ReleaseError(message)


def immutable(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{40}", value))


def require_source(root: Path, revision: str, upload: bool) -> None:
    require(immutable(revision), "invalid Gold source revision")
    require(root.resolve() == ROOT.resolve(), "Gold source root differs")
    for module, name in (
        (pub, "tools/hf-release/publisher.py"),
        (pipeline, "tools/hf-release/pipeline.py"),
        (gate, "scripts/publisher_strict_gate.py"),
        (replay, "scripts/publish_limma_replay_evidence.py"),
        (gold, "scripts/gold_result_index.py"),
        (scientific, "scripts/scientific_tranche_pipeline.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, name),
            "Gold publication code is outside the reviewed checkout",
        )
    current = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    ).stdout.strip()
    require(current == revision, "Gold source revision differs from checkout")
    paths = gold.source_paths(root)
    require(
        isinstance(paths, tuple)
        and 0 < len(paths) <= 1024
        and all(isinstance(path, str) for path in paths),
        "Gold source inventory differs",
    )
    require(paths == tuple(sorted(set(paths))), "Gold source inventory is not canonical")
    for path in (*CODE, *paths):
        pub.relative_path(path)
        pub.local_path(root, path)
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *CODE, *paths],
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


def read_api(path: str) -> dict[str, Any]:
    raw = gate.read_command(["gh", "api", f"repos/{gate.REPOSITORY}/{path}"], time.monotonic() + 30)
    require(0 < len(raw.encode()) <= MAX_JSON_BYTES, "provider response exceeds bound")
    result = pipeline.load_json(raw.encode())
    require(isinstance(result, dict), "provider response is not an object")
    json.dumps(result, allow_nan=False)
    return cast(dict[str, Any], result)


def source_artifact(run_id: int, revision: str) -> tuple[replay.Artifact, int]:
    require(type(run_id) is int and run_id > 0, "invalid Gold run identity")
    require(immutable(revision), "invalid Gold provider source")
    run = read_api(f"actions/runs/{run_id}")
    expected = {
        "id": run_id,
        "workflow_id": WORKFLOW_ID,
        "path": WORKFLOW_PATH,
        "head_branch": "main",
        "head_sha": revision,
        "status": "completed",
        "conclusion": "success",
    }
    require(
        all(
            type(run.get(key)) is type(value) and run[key] == value
            for key, value in expected.items()
        ),
        "Gold provider run identity or qualification differs",
    )
    require(run.get("event") in {"workflow_dispatch", "schedule"}, "Gold run event differs")
    for key in ("repository", "head_repository"):
        repository = run.get(key)
        require(
            isinstance(repository, dict)
            and type(repository.get("id")) is int
            and repository["id"] == gate.REPOSITORY_ID
            and repository.get("full_name") == gate.REPOSITORY,
            "Gold provider repository differs",
        )
    attempt = run.get("run_attempt")
    require(type(attempt) is int and attempt > 0, "Gold provider attempt differs")
    attempt = cast(int, attempt)
    name = f"medallion-scientific-gold-{run_id}-{attempt}"
    listing = read_api(f"actions/runs/{run_id}/artifacts?per_page=100")
    artifacts = listing.get("artifacts")
    count = listing.get("total_count")
    require(
        isinstance(artifacts, list)
        and type(count) is int
        and 0 <= count <= 100
        and len(artifacts) == count,
        "Gold artifact inventory is incomplete or exceeds bound",
    )
    matches = [
        item
        for item in cast(list[Any], artifacts)
        if isinstance(item, dict) and item.get("name") == name
    ]
    require(len(matches) == 1, "Gold artifact is missing or duplicated")
    artifact = cast(dict[str, Any], matches[0])
    artifact_id = artifact.get("id")
    size = artifact.get("size_in_bytes")
    digest = artifact.get("digest")
    require(type(artifact_id) is int and artifact_id > 0, "Gold artifact ID differs")
    require(
        type(size) is int and 0 < size <= MAX_ARCHIVE_BYTES,
        "Gold artifact exceeds byte bound",
    )
    require(
        isinstance(digest, str) and bool(re.fullmatch(r"sha256:[0-9a-f]{64}", digest)),
        "Gold artifact lacks an exact provider digest",
    )
    source: replay.Artifact = {
        "artifact_id": cast(int, artifact_id),
        "artifact_name": name,
        "repository": gate.REPOSITORY,
        "repository_id": gate.REPOSITORY_ID,
        "run_id": run_id,
        "head_revision": revision,
        "checkout_revision": revision,
        "source_path": "gold-artifact.zip",
        "size_bytes": cast(int, size),
        "sha256": cast(str, digest)[7:],
        "zip_members": {},
    }
    replay.validate_provider(artifact, source)
    return source, attempt


def extract_export(archive: Path, bundle: Path) -> None:
    require(not bundle.exists() and not bundle.is_symlink(), "Gold bundle already exists")
    pub.local_path(bundle.absolute().parent, bundle.name)
    deadline = time.monotonic() + 120
    with zipfile.ZipFile(archive) as source:
        members = source.infolist()
        require(0 < len(members) <= MAX_FILES * 3, "Gold ZIP member count exceeds bound")
        names: set[str] = set()
        files: list[zipfile.ZipInfo] = []
        total = 0
        for member in members:
            require(time.monotonic() < deadline, "Gold ZIP inspection timed out")
            name = member.filename[:-1] if member.is_dir() else member.filename
            pub.relative_path(name)
            require(
                member.orig_filename == member.filename
                and name.casefold() not in names
                and not (member.flag_bits & 1),
                "Gold ZIP has ambiguous or encrypted members",
            )
            names.add(name.casefold())
            kind = stat.S_IFMT(member.external_attr >> 16)
            allowed = {0, stat.S_IFDIR} if member.is_dir() else {0, stat.S_IFREG}
            require(kind in allowed, "Gold ZIP contains a non-regular member")
            if member.is_dir():
                require(member.file_size == 0, "Gold ZIP directory contains bytes")
                continue
            require(0 <= member.file_size <= MAX_TOTAL_BYTES, "Gold ZIP file exceeds bound")
            total += member.file_size
            files.append(member)
        require(
            0 < len(files) <= MAX_FILES and 0 < total <= MAX_TOTAL_BYTES,
            "Gold ZIP expanded inventory exceeds bound",
        )
        bundle.mkdir()
        for member in files:
            destination = pub.local_path(bundle, member.filename)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination = pub.local_path(bundle, member.filename)
            received = 0
            with source.open(member) as incoming, destination.open("xb") as outgoing:
                while True:
                    require(time.monotonic() < deadline, "Gold ZIP extraction timed out")
                    block = incoming.read(min(pub.CHUNK, member.file_size - received + 1))
                    if not block:
                        break
                    received += len(block)
                    require(received <= member.file_size, "Gold ZIP member exceeds declared size")
                    outgoing.write(block)
            require(received == member.file_size, "Gold ZIP member is incomplete")


def provider_receipt(bundle: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    result = scientific.verify_export_providers(bundle, manifest)
    counts = manifest["index"]["status_counts"]
    expected = counts["passed"] + counts["cached"]
    require(
        isinstance(result, dict)
        and type(result.get("schema_version")) is int
        and result.get("schema_version") == 1
        and result.get("content_id") == manifest["content_id"]
        and result.get("source_revision") == manifest["source_revision"]
        and result.get("orchestration_run_id") == manifest["orchestration_run_id"]
        and result.get("orchestration_run_attempt") == manifest["orchestration_run_attempt"]
        and type(result.get("actual_provider_receipts_verified")) is int
        and result.get("actual_provider_receipts_verified") == expected
        and type(result.get("unique_provider_runs_verified")) is int
        and 0 <= result["unique_provider_runs_verified"] <= expected <= 256
        and result.get("cache_authority") is False,
        "Gold provider verification is incomplete",
    )
    require(
        expected == 0 or result["unique_provider_runs_verified"] > 0,
        "Gold provider verification has no actual run",
    )
    return cast(dict[str, Any], result)


def bundle_payloads(bundle: Path, manifest: dict[str, Any]) -> list[pub.Payload]:
    identity = manifest["content_id"]
    require(
        isinstance(identity, str) and bool(re.fullmatch(r"[0-9a-f]{64}", identity)),
        "Gold content identity differs",
    )
    prefix = f"gold/scientific-results/v1/{identity}/"
    payloads = [
        pub.verify_file(
            pub.local_path(bundle, row["path"]),
            {
                "path_in_repo": prefix + row["path"],
                "size_bytes": row["size_bytes"],
                "sha256": row["sha256"],
            },
        )
        for row in manifest["objects"]
    ]
    path = pub.local_path(bundle, "output-manifest.json")
    require(0 < path.stat().st_size <= MAX_JSON_BYTES, "Gold output manifest exceeds bound")
    with path.open("rb") as stream:
        raw = stream.read(MAX_JSON_BYTES + 1)
    require(len(raw) <= MAX_JSON_BYTES, "Gold output manifest changed beyond bound")
    payloads.append(pub.bytes_payload(prefix + "output-manifest.json", raw))
    require(
        len(payloads) <= MAX_FILES and sum(item.size_bytes for item in payloads) <= MAX_TOTAL_BYTES,
        "Gold publication inventory exceeds bound",
    )
    return sorted(payloads, key=lambda item: item.path_in_repo)


def verify_immutable_export(
    payloads: list[pub.Payload],
    manifest: dict[str, Any],
    revision: str,
    output: Path,
) -> dict[str, Any]:
    require(immutable(revision), "Gold readback revision is not immutable")
    require(not output.exists() and not output.is_symlink(), "Gold readback directory exists")
    prefix = f"gold/scientific-results/v1/{manifest['content_id']}/"
    pub.local_path(output.absolute().parent, output.name)
    output.mkdir()
    pub.local_path(output.absolute().parent, output.name)
    for payload in payloads:
        require(payload.path_in_repo.startswith(prefix), "Gold readback namespace differs")
        name = payload.path_in_repo[len(prefix) :]
        cached = pub.public_download(pub.HUB_REPOSITORY, payload.path_in_repo, revision).resolve(
            strict=True
        )
        require(cached.is_file(), "Gold public readback is not a file")
        require(cached.stat().st_size == payload.size_bytes, "Gold public readback size differs")
        destination = pub.local_path(output, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination = pub.local_path(output, name)
        received = 0
        with cached.open("rb") as source, destination.open("xb") as target:
            while True:
                block = source.read(min(pub.CHUNK, payload.size_bytes - received + 1))
                if not block:
                    break
                received += len(block)
                require(received <= payload.size_bytes, "Gold readback exceeds expected bytes")
                target.write(block)
        pub.verify_file(
            destination,
            {
                "path_in_repo": payload.path_in_repo,
                "size_bytes": payload.size_bytes,
                "sha256": payload.sha256,
            },
        )
    observed = gold.validate_export(output, source_revision=manifest["source_revision"])
    require(observed == manifest, "Gold immutable typed export differs from reviewed export")
    providers = provider_receipt(output, observed)
    return {
        "schema_version": 1,
        "hub_revision": revision,
        "content_id": manifest["content_id"],
        "actual_object_bytes_verified": len(payloads),
        "typed_index_rows": manifest["index"]["rows"],
        "typed_index_status_counts": manifest["index"]["status_counts"],
        "provider_verification": providers,
        "scientific_admission": False,
        "result_scope": "existing_frozen_families_only",
    }


def target(api: HfApi) -> str:
    info = api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "Gold destination must remain the existing public dataset")
    require(immutable(info.sha), "Gold Hub parent revision is not immutable")
    return cast(str, info.sha)


def occupied(api: HfApi, revision: str, payloads: list[pub.Payload]) -> bool:
    return bool(
        api.get_paths_info(
            pub.HUB_REPOSITORY,
            [item.path_in_repo for item in payloads],
            repo_type="dataset",
            revision=revision,
        )
    )


def preserve(
    root: Path,
    work: Path,
    revision: str,
    run_id: int,
    upload: bool,
    receipt: dict[str, Any],
    *,
    read_client: HfApi | None = None,
    write_client: HfApi | None = None,
) -> None:
    from huggingface_hub import HfApi

    require_source(root, revision, upload)
    require(not work.exists() and not work.is_symlink(), "Gold work directory already exists")
    require(not work.resolve().is_relative_to(root.resolve()), "Gold work overlaps source")
    pub.local_path(work.absolute().parent, work.name)
    require(
        shutil.disk_usage(work.parent).free >= 4 * MAX_TOTAL_BYTES,
        "Gold work has insufficient free space",
    )
    source, attempt = source_artifact(run_id, revision)
    work.mkdir()
    try:
        archive = work / "gold-artifact.zip"
        bundle = work / "bundle"
        replay.download_artifact(source, archive)
        pub.verify_file(
            archive,
            {
                "path_in_repo": "gold-artifact.zip",
                "size_bytes": source["size_bytes"],
                "sha256": source["sha256"],
            },
        )
        extract_export(archive, bundle)
        manifest = gold.validate_export(bundle, source_revision=revision)
        require(
            manifest["orchestration_run_id"] == run_id
            and manifest["orchestration_run_attempt"] == attempt,
            "Gold export belongs to a different provider run attempt",
        )
        providers = provider_receipt(bundle, manifest)
        payloads = bundle_payloads(bundle, manifest)
        reader = read_client if read_client is not None else HfApi(token=False)
        parent = target(reader)
        receipt.update(
            schema_version=1,
            status="dry_run_verified",
            source_revision=revision,
            source_artifact=source,
            source_run_attempt=attempt,
            content_id=manifest["content_id"],
            hub_parent_commit=parent,
            result_scope="existing_frozen_families_only",
            scientific_admission=False,
            typed_index_rows=manifest["index"]["rows"],
            typed_index_status_counts=manifest["index"]["status_counts"],
            provider_verification=providers,
            objects=[
                {"path_in_repo": p.path_in_repo, "size_bytes": p.size_bytes, "sha256": p.sha256}
                for p in payloads
            ],
        )
        if occupied(reader, parent, payloads):
            receipt["remote_objects"] = pub.verify_remote(
                reader, pub.HUB_REPOSITORY, parent, payloads
            )
            receipt.update(status="already_published_verified", hub_verified_revision=parent)
        elif not upload:
            return
        else:
            receipt["strict_gate"] = gate.wait_for_strict(revision)
            require_source(root, revision, True)
            again, again_attempt = source_artifact(run_id, revision)
            require(
                again == source and again_attempt == attempt,
                "Gold provider artifact changed before publication",
            )
            receipt["provider_verification"] = provider_receipt(bundle, manifest)
            writer = write_client if write_client is not None else HfApi()
            parent = target(writer)
            receipt["hub_parent_commit"] = parent
            if occupied(writer, parent, payloads):
                receipt["remote_objects"] = pub.verify_remote(
                    writer, pub.HUB_REPOSITORY, parent, payloads
                )
                receipt.update(status="already_published_verified", hub_verified_revision=parent)
            else:
                pub.commit_verified_payloads(
                    writer,
                    pub.HUB_REPOSITORY,
                    "scientific-gold-" + manifest["content_id"][:32],
                    parent,
                    payloads,
                    payloads,
                    receipt,
                )
        remote_revision = receipt.get("hub_commit") or receipt.get("hub_verified_revision")
        require(immutable(remote_revision), "Gold publication lacks immutable readback")
        receipt["remote_qualification"] = verify_immutable_export(
            payloads, manifest, cast(str, remote_revision), work / "remote"
        )
    finally:
        shutil.rmtree(work)


def receipt_path(path: Path, work: Path) -> Path:
    safe = pub.local_path(path.absolute().parent, path.name)
    require(
        not safe.resolve().is_relative_to(ROOT.resolve())
        and not safe.resolve().is_relative_to(work.resolve()),
        "Gold receipt overlaps source or temporary export",
    )
    require(not safe.exists(), "Gold receipt already exists")
    return safe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--run-id", required=True, type=int)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    receipt: dict[str, Any] = {
        "schema_version": 1,
        "status": "failed",
        "scientific_admission": False,
        "result_scope": "existing_frozen_families_only",
    }
    safe = False
    try:
        receipt_path(args.receipt, args.work)
        safe = True
        preserve(ROOT, args.work, args.source_revision, args.run_id, args.upload, receipt)
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__)
        if isinstance(exc, (pub.ReleaseError, gate.GateError)):
            receipt["reason"] = str(exc)
    if safe:
        try:
            raw = json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n"
            require(len(raw.encode()) <= MAX_JSON_BYTES, "Gold receipt exceeds bound")
            destination = receipt_path(args.receipt, args.work)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination = receipt_path(args.receipt, args.work)
            with destination.open("x", encoding="utf-8") as stream:
                stream.write(raw)
        except (OSError, TypeError, ValueError, pub.ReleaseError):
            return 1
    return 1 if receipt["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
