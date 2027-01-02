#!/usr/bin/env python3
"""Transport only registered inputs and source-bound experiment evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from http.client import IncompleteRead
from pathlib import Path
from typing import Any, cast
from urllib.error import HTTPError, URLError

import publisher as pub
from huggingface_hub import HfApi
from huggingface_hub.errors import HfHubHTTPError
from huggingface_hub.hf_api import RepoFile, RepoSibling

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import acquisition_batch as acq
import bronze_study_check as study
import experiment_pipeline
from historical_release_source import frozen_release, frozen_source

Record = dict[str, Any]
CacheIdentity = tuple[int, int, int, int, int]
MAX_RECORD = 2 * 1024 * 1024
MAX_BUNDLE = 64 * 1024 * 1024
MAX_OUTPUT_OBJECTS = 600
MAX_COMPLETED_ANALYSES = 100
SOURCE_DISK_RESERVE = 2_000_000_000
SOURCE_FETCH_ATTEMPTS = 3
TOP_OUTPUTS = {
    "config.json",
    "plan.json",
    "graph.json",
    "gates.json",
    "environment.json",
    "arrivals.json",
    "parameters.json",
    "result.json",
    "receipt.json",
    "interpretation.json",
    "report.md",
    "run.json",
    "central-validation.json",
    "pipeline.bpmn",
    "pipeline.mmd",
    "lineage.mmd",
}


class InputUnavailable(pub.ReleaseError):
    """A registered input has not arrived; unrelated consumers can continue."""


def record_http_status(receipt: Record, exc: Exception) -> None:
    status: int | None = None
    if isinstance(exc, HTTPError):
        status = exc.code
    elif isinstance(exc, HfHubHTTPError):
        status = exc.response.status_code
    if type(status) is int and 100 <= status <= 599:
        receipt["http_status"] = status


def transient_source_error(exc: Exception) -> bool:
    """Only known public-download transport failures can consume a retry."""
    if isinstance(exc, HTTPError):
        return exc.code in {429, 500, 502, 503, 504}
    reason = exc.reason if isinstance(exc, URLError) else exc
    if isinstance(reason, ssl.SSLError):
        return False
    if isinstance(reason, socket.gaierror):
        return reason.errno == socket.EAI_AGAIN
    return isinstance(reason, (TimeoutError, ConnectionError, IncompleteRead))


def fetch_source(path: Path, obj: pub.ArchiveObject | pub.ExternalObject, receipt: Record) -> bool:
    """Retry the existing verified downloader; never retry publication or integrity failures."""
    attempts: list[Record] = []
    receipt.setdefault("source_fetches", []).append(
        {"cache_path": obj["cache_path"], "attempts": attempts}
    )
    attempt = 1
    while True:
        entry: Record = {"attempt": attempt}
        attempts.append(entry)
        try:
            created = pub.fetch_archive(path, obj)
        except Exception as exc:
            entry.update(status="failed", failure_type=type(exc).__name__)
            record_http_status(entry, exc)
            reason = exc.reason if isinstance(exc, URLError) else exc
            if reason is not exc:
                entry["reason_type"] = type(reason).__name__
            if isinstance(reason, OSError) and type(reason.errno) is int:
                entry["errno"] = reason.errno
            retry = attempt < SOURCE_FETCH_ATTEMPTS and transient_source_error(exc)
            entry["retry_scheduled"] = retry
            if not retry:
                raise
            entry["retry_delay_seconds"] = attempt
            if isinstance(exc, HTTPError):
                exc.close()
            time.sleep(attempt)
            attempt += 1
        else:
            entry.update(status="verified", created_cache_file=created)
            return created


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(data: bytes) -> Record:
    def unique(pairs: list[tuple[str, Any]]) -> Record:
        result: Record = {}
        for key, value in pairs:
            if key in result:
                raise pub.ReleaseError("duplicate JSON key")
            result[key] = value
        return result

    value: object = json.loads(data, object_pairs_hook=unique)
    if not isinstance(value, dict) or any(
        not isinstance(k, str) for k in cast(dict[object, object], value)
    ):
        raise pub.ReleaseError("expected a JSON object")
    return cast(Record, value)


def hex_value(value: object, length: int = 64) -> str:
    if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise pub.ReleaseError("invalid immutable digest or revision")
    return value


def checked_revision(value: object) -> str:
    revision = hex_value(value, 40)
    if revision == "0" * 40:
        raise pub.ReleaseError("empty immutable revision")
    return revision


def records(value: object) -> list[Record]:
    if not isinstance(value, list) or any(
        not isinstance(v, dict) for v in cast(list[object], value)
    ):
        raise pub.ReleaseError("expected a record list")
    return cast(list[Record], value)


@dataclass(frozen=True)
class Release:
    id: str
    path: str
    content: bytes
    manifest: pub.Manifest
    mode: str
    revision: str | None
    consumers: list[str]
    legacy: bool


@dataclass(frozen=True)
class Plan:
    root: Path
    path: str
    content: bytes
    value: Record
    releases: list[Release]

    @property
    def sha256(self) -> str:
        return digest(self.content)


def local_record(
    root: Path, name: str, maximum: int = experiment_pipeline.MAX_JSON
) -> tuple[Record, bytes]:
    """Use the same bounded JSON reader as the receiving study planner."""
    path = pub.local_path(root, name)
    try:
        return experiment_pipeline.load(path, maximum)
    except ValueError as exc:
        raise pub.ReleaseError("invalid or oversized local record") from exc


def read_plan(root: Path, config: str) -> Plan:
    value, content = local_record(root, config)
    if type(value.get("schema_version")) is not int or value["schema_version"] != 1:
        raise pub.ReleaseError("unsupported pipeline plan")
    if value.get("dataset_repo_id") != pub.HUB_REPOSITORY:
        raise pub.ReleaseError("pipeline targets another dataset")
    experiment = value.get("experiment_id")
    if not isinstance(experiment, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", experiment):
        raise pub.ReleaseError("invalid experiment identity")
    releases: list[Release] = []
    seen: set[str] = set()
    for entry in records(value.get("input_releases")):
        path = str(pub.relative_path(entry.get("manifest")))
        manifest, raw = local_record(root, path)
        if digest(raw) != hex_value(entry.get("manifest_sha256")):
            raise pub.ReleaseError("registered input manifest changed")
        mode = entry.get("mode")
        if mode not in ("publish", "reuse"):
            raise pub.ReleaseError("unknown input release mode")
        legacy = "stage_id" in manifest and "release_id" not in manifest
        if legacy:
            if mode != "reuse" or manifest["stage_id"] != "2026-11-22-metadata-subset":
                raise pub.ReleaseError("legacy inventory is read-only")
            manifest = {**manifest, "release_id": manifest["stage_id"]}
        pub.validate_manifest(manifest)
        identity = manifest["release_id"]
        if entry.get("id") != identity or identity in seen:
            raise pub.ReleaseError("duplicate or mismatched registered release identity")
        seen.add(identity)
        consumers = entry.get("consumer_stages", [])
        if not isinstance(consumers, list) or any(
            not isinstance(c, str) for c in cast(list[object], consumers)
        ):
            raise pub.ReleaseError("invalid consumer selection")
        revision = hex_value(entry.get("revision"), 40) if mode == "reuse" else None
        if mode == "publish" and "revision" in entry:
            raise pub.ReleaseError("publish entry cannot carry a reuse revision")
        consumers = cast(list[str], consumers)
        typed_manifest = cast(pub.Manifest, manifest)
        local_names = [
            str(pub.relative_path(o.get("local_path", o["path_in_repo"])))
            for o in typed_manifest["objects"]
        ]
        if len(set(local_names)) != len(local_names):
            raise pub.ReleaseError("duplicate local input destinations")
        releases.append(
            Release(
                identity, path, raw, cast(pub.Manifest, manifest), mode, revision, consumers, legacy
            )
        )
    return Plan(root.resolve(), config, content, value, releases)


def assert_checkout(plan: Plan, revision: str) -> None:
    checked_revision(revision)
    if Path(__file__).resolve() != plan.root / "tools/hf-release/pipeline.py":
        raise pub.ReleaseError("pipeline must execute from its source checkout")
    paths = [
        plan.path,
        "tools/hf-release/pipeline.py",
        "tools/hf-release/envenomation_archive.py",
        "tools/hf-release/publisher.py",
        "tools/hf-release/pyproject.toml",
        "tools/hf-release/uv.lock",
        "scripts/acquisition_batch.py",
        "scripts/bronze_study_check.py",
        "scripts/pmc_supplement_members.py",
        study.INDEX,
        study.ARTICLE,
        "scripts/experiment_pipeline.py",
        "scripts/named_artifact_receiving.py",
        "scripts/model_eval.py",
        "conductor/dependencies.json",
        "research/experiments/source-dispositions.json",
    ]
    paths += [release.path for release in plan.releases]

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(plan.root), *args], capture_output=True, text=True
        )
        if result.returncode:
            raise pub.ReleaseError("pipeline source checkout verification failed")
        return result.stdout.strip()

    if git("rev-parse", "HEAD") != revision:
        raise pub.ReleaseError("pipeline source revision differs from checkout")
    git("ls-files", "--error-unmatch", "--", *paths)
    if git("status", "--porcelain", "--", *paths):
        raise pub.ReleaseError("pipeline source inputs are not clean")


def expectations(plan: Plan, release: Release, data_root: Path) -> list[pub.Payload]:
    result: list[pub.Payload] = []
    for obj in release.manifest["objects"]:
        if obj["kind"] == "metadata" or obj["kind"] == "retained_artifact":
            try:
                historical = frozen_source(
                    plan.root, release.path, digest(release.content), obj["source_path"]
                )
            except ValueError as exc:
                raise pub.ReleaseError(str(exc)) from exc
            if historical is None:
                result.append(pub.verify_file(pub.local_path(plan.root, obj["source_path"]), obj))
            else:
                result.append(pub.bytes_payload(obj["path_in_repo"], historical))
        else:
            result.append(
                pub.Payload(
                    obj["path_in_repo"],
                    pub.local_path(data_root, obj["cache_path"]),
                    obj["size_bytes"],
                    obj["sha256"],
                    obj.get("git_blob"),
                )
            )
    if not release.legacy:
        result.append(pub.bytes_payload(pub.generated_paths(release.manifest)[0], release.content))
    return result


def remote_bytes(
    api: HfApi,
    revision: str,
    path: str,
    maximum: int = MAX_RECORD,
    *,
    info: RepoFile | None = None,
) -> bytes:
    checked_revision(revision)
    pub.relative_path(path)
    # Reuse metadata obtained at this immutable revision, not a second lookup.
    if info is None:
        infos = api.get_paths_info(
            pub.HUB_REPOSITORY, [path], repo_type="dataset", revision=revision
        )
        if len(infos) != 1 or not isinstance(infos[0], RepoFile):
            raise pub.ReleaseError("missing or oversized remote record")
        info = infos[0]
    if info.path != path or not 0 <= info.size <= maximum:
        raise pub.ReleaseError("missing or oversized remote record")
    cached = pub.public_download(pub.HUB_REPOSITORY, path, revision)
    if cached.stat().st_size != info.size:
        raise pub.ReleaseError("remote record exceeded declared bound or differs from inventory")
    with cached.open("rb") as stream:
        data = stream.read(maximum + 1)
    payload = pub.bytes_payload(path, data)
    if (
        payload.size_bytes != info.size
        or (
            info.lfs is not None
            and (info.lfs.size != payload.size_bytes or info.lfs.sha256 != payload.sha256)
        )
        or (info.lfs is None and info.blob_id != payload.git_blob_sha1)
    ):
        raise pub.ReleaseError("remote record changed during read")
    return data


def existing_provenance(
    api: HfApi, release: Release, revision: str, expected: list[pub.Payload]
) -> pub.Payload:
    path = pub.generated_paths(release.manifest)[1]
    data = remote_bytes(api, revision, path)
    record = load_json(data)
    wanted = [
        {"path_in_repo": p.path_in_repo, "size_bytes": p.size_bytes, "sha256": p.sha256}
        for p in expected
    ]
    if (
        type(record.get("schema_version")) is not int
        or record["schema_version"] != 1
        or record.get("release_id") != release.id
        or record.get("source_repository") != pub.REPOSITORY
        or record.get("manifest_sha256") != digest(release.content)
        or record.get("objects") != wanted
    ):
        raise pub.ReleaseError("existing provenance differs from the registered input")
    old_revision = checked_revision(record.get("source_revision"))
    hex_value(record.get("publisher_sha256"))
    if record.get("source_commit_url") != f"{pub.REPOSITORY}/commit/{old_revision}":
        raise pub.ReleaseError("existing provenance source identity mismatch")
    return pub.bytes_payload(path, data)


def input_receipt(plan: Plan, release: Release, revision: str, source: str) -> Record:
    return {
        "schema_version": 1,
        "record_type": "verified_pipeline_input",
        "role": "input",
        "status": "remote_verified",
        "dataset_repo_id": pub.HUB_REPOSITORY,
        "release_id": release.id,
        "consumer_stages": release.consumers,
        "source_revision": source,
        "plan_sha256": plan.sha256,
        "manifest_sha256": digest(release.content),
        "manifest_path": release.path,
        "source_manifest": {"path": release.path, "sha256": digest(release.content)},
        "hub_revision": revision,
        "objects": [
            {
                "path_in_repo": obj["path_in_repo"],
                "relative_path": obj.get("local_path", obj["path_in_repo"]),
                "size_bytes": obj["size_bytes"],
                "sha256": obj["sha256"],
            }
            for obj in release.manifest["objects"]
        ],
    }


def verify_publication_receipt(
    data: bytes, plan: Plan, source: str, revision: str, checked: Record
) -> None:
    """Match a one-release replay with an independent, immutable readback."""
    if checked.get("status") != "remote_verified" or checked.get("hub_revision") != revision:
        raise pub.ReleaseError("unverified metadata release")
    expected = {
        "schema_version": 1,
        "record_type": "pipeline_publication",
        "status": "complete",
        "command": "publish-inputs",
        "plan_sha256": plan.sha256,
        "source_revision": source,
        "hub_revision": revision,
        "releases": [checked],
    }
    # JSON serialization keeps booleans, integers and floats distinct at every depth.
    observed = json.dumps(load_json(data), sort_keys=True, allow_nan=False)
    if observed != json.dumps(expected, sort_keys=True, allow_nan=False):
        raise pub.ReleaseError("metadata receipt differs from independent immutable readback")


def inspect_input(api: HfApi, plan: Plan, release: Release, revision: str, source: str) -> Record:
    expected = expectations(plan, release, plan.root / "unused-source-cache")
    paths = [p.path_in_repo for p in expected]
    if not release.legacy:
        paths.append(pub.generated_paths(release.manifest)[1])
    infos = api.get_paths_info(pub.HUB_REPOSITORY, paths, repo_type="dataset", revision=revision)
    occupied = {info.path for info in infos if isinstance(info, RepoFile)}
    if len(occupied) != len(infos):
        raise pub.ReleaseError("duplicate or invalid remote input objects")
    present = [p for p in expected if p.path_in_repo in occupied]
    verified = pub.verify_remote(api, pub.HUB_REPOSITORY, revision, present) if present else []
    if occupied != set(paths):
        raise InputUnavailable("registered input is not completely present")
    if not release.legacy:
        expected.append(existing_provenance(api, release, revision, expected))
    result = input_receipt(plan, release, revision, source)
    result["remote_objects"] = verified
    return result


def cache_identity(path: Path) -> CacheIdentity:
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        raise pub.ReleaseError("source cache is no longer a regular file")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def reviewed_study_file(
    obj: pub.ExternalObject, ledger: dict[str, study.StudyFile]
) -> study.StudyFile:
    """Match the exact public original against both the approval and the provider index."""
    url = obj["source_url"]
    pub.validate_external_source(url)
    source = ledger.get(url)
    raw = cast(Record, obj).get("review_binding")
    if not isinstance(raw, dict):
        raise pub.ReleaseError("missing study review")
    binding = cast(Record, raw)
    if (
        source is None
        or not source.name.startswith("FILES/RAW_FILES/")
        or source.expected_bytes != obj["size_bytes"]
        or source.expected_sha256 != obj["sha256"]
        or type(binding.get("provider_revision")) is not int
        or binding.get("provider_revision") != 2
        or binding.get("locator_sha256") != digest(url.encode())
        or binding.get("native_algorithm") != "SHA-256"
        or binding.get("native_checksum") != source.expected_sha256
        or binding.get("decision") != "approved_for_unchanged_public_preservation"
        or binding.get("scientific_admission") is not False
    ):
        raise pub.ReleaseError("study original does not match the reviewed provider identity")
    return source


def recover_study_file(
    data_root: Path, obj: pub.ExternalObject, source: study.StudyFile, log: Record
) -> CacheIdentity:
    """Resume only a prefix created in this private temporary directory."""
    path = pub.local_path(data_root, obj["cache_path"])
    part = path.with_name(path.name + ".part")
    if path.exists() or part.exists() or part.is_symlink():
        raise pub.ReleaseError("study destination or partial already exists")
    batch = acq.Batch(
        "public-study-check",
        "fixed-version",
        study.INDEX,
        study.INDEX_DIGEST,
        study.ARTICLE_DIGEST,
        (source,),
        study.RETRY_LIMITS,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / "original"
        log["stage"] = "transfer"
        effective = acq.download(source, temporary, batch, observations=log["attempts"])
        if effective != source.url:
            raise pub.ReleaseError("study response did not use the exact reviewed address")
        log["stage"] = "verification"
        log["received_bytes"] = temporary.stat().st_size
        pub.verify_file(temporary, obj)
        log["stage"] = "cache"
        pub.local_path(data_root, obj["cache_path"]).hardlink_to(temporary)
    return cache_identity(path)


def fetch_study_files(
    data_root: Path,
    inputs: list[pub.ExternalObject],
    result: Record,
    created: dict[str, CacheIdentity],
    *,
    fetch: bool = True,
) -> None:
    """Use the existing two-reader study budget. Only the caller publishes a release."""
    ledger = {s.url: s for group in study.plan() for s in group}
    if len({obj["cache_path"] for obj in inputs}) != len(inputs):
        raise pub.ReleaseError("study download destinations must be distinct")
    requested: list[tuple[pub.ExternalObject, study.StudyFile]] = []
    for obj in inputs:
        source = reviewed_study_file(obj, ledger)
        path = pub.local_path(data_root, obj["cache_path"])
        if fetch and not path.exists():
            requested.append((obj, source))
        else:
            pub.verify_file(path, obj)
    if not requested:
        return
    active: dict[Future[CacheIdentity], Record] = {}
    pending = iter(requested)
    failure = None
    with ThreadPoolExecutor(max_workers=2) as workers:
        while True:
            # Submit only when a reader is free. Keep the receipt in manifest
            # order even when the transfer that finishes first is a later row.
            while failure is None and len(active) < 2:
                item = next(pending, None)
                if item is None:
                    break
                obj, source = item
                log: Record = {
                    "cache_path": obj["cache_path"],
                    "attempts": [],
                    "transport": "public-study-check",
                    "status": "failed",
                }
                result.setdefault("source_fetches", []).append(log)
                future = workers.submit(recover_study_file, data_root, obj, source, log)
                active[future] = log
            if not active:
                if failure is not None:
                    raise failure
                return
            wait(active, return_when=FIRST_COMPLETED)
            # Drain every observed completion before refilling. On failure,
            # finish the other reader so its cache identity is accounted for.
            for future in tuple(active):
                if not future.done():
                    continue
                entry = active.pop(future)
                try:
                    created[entry["cache_path"]] = future.result()
                    entry["status"] = "verified"
                except Exception as exc:
                    entry["failure_type"] = type(exc).__name__
                    record_http_status(entry, exc)
                    failure = failure or exc


def discard_source_cache(
    data_root: Path, created: dict[str, CacheIdentity], receipt: Record
) -> None:
    receipt["status"] = "complete"
    for relative, identity in created.items():
        try:
            path = pub.local_path(data_root, relative)
            if cache_identity(path) != identity:
                raise pub.ReleaseError("source cache changed after validation")
            path.unlink()
            receipt["removed_files"] += 1
            receipt["removed_bytes"] += identity[2]
        except (OSError, pub.ReleaseError) as exc:
            receipt["status"] = "partial"
            receipt["retained"].append({"cache_path": relative, "failure_type": type(exc).__name__})
    if created:
        try:
            receipt["free_bytes_after_cleanup"] = shutil.disk_usage(data_root).free
        except OSError as exc:
            receipt["measurement_error"] = type(exc).__name__


def publish_input(
    read_api: HfApi,
    write_api: HfApi,
    plan: Plan,
    release: Release,
    revision: str,
    data_root: Path,
    fetch: bool,
    upload: bool,
    receipt: Record | None = None,
    *,
    discard_verified_source_cache: bool = False,
) -> Record:
    result: Record = receipt if receipt is not None else {}
    result.update(release_id=release.id, role="input", status="started")
    if release.mode == "reuse":
        return inspect_input(read_api, plan, release, cast(str, release.revision), revision)
    cleanup: Record | None = None
    if discard_verified_source_cache:
        cleanup = {
            "status": "retained_until_verified",
            "newly_fetched_files": 0,
            "newly_fetched_bytes": 0,
            "removed_files": 0,
            "removed_bytes": 0,
            "retained": [],
        }
        result["source_cache_cleanup"] = cleanup
    pub.assert_source_checkout(plan.root, plan.root / release.path, release.manifest, revision)
    info = read_api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    parent = checked_revision(info.sha)
    if info.private is not False:
        raise pub.ReleaseError("publication target must remain public")
    result["hub_parent_commit"] = parent
    expected = expectations(plan, release, data_root)
    provenance_path = pub.generated_paths(release.manifest)[1]
    requested = {p.path_in_repo for p in expected} | {provenance_path}
    infos = read_api.get_paths_info(
        pub.HUB_REPOSITORY, sorted(requested), repo_type="dataset", revision=parent
    )
    occupied = {item.path for item in infos if isinstance(item, RepoFile)}
    if len(occupied) != len(infos) or not occupied.issubset(requested):
        raise pub.ReleaseError("remote release contains an unexpected object")
    existing = [p for p in expected if p.path_in_repo in occupied]
    replacements: set[str] = set()
    by_path = {obj["path_in_repo"]: obj for obj in release.manifest["objects"]}
    # Ordinary existing objects can be verified in a single immutable batch.
    ordinary = [
        payload
        for payload in existing
        if payload.path_in_repo not in by_path
        or "replace_if_sha256" not in by_path[payload.path_in_repo]
    ]
    if ordinary:
        pub.verify_remote(read_api, pub.HUB_REPOSITORY, parent, ordinary)
    for payload in existing:
        if payload in ordinary:
            continue
        try:
            pub.verify_remote(read_api, pub.HUB_REPOSITORY, parent, [payload])
        except pub.ReleaseError:
            obj = by_path.get(payload.path_in_repo)
            if obj is None or "replace_if_sha256" not in obj:
                raise
            previous = remote_bytes(read_api, parent, payload.path_in_repo, pub.SMALL_FILE)
            if digest(previous) != obj["replace_if_sha256"] or len(previous) != obj.get(
                "replace_if_size_bytes"
            ):
                raise pub.ReleaseError(
                    "notice replacement preimage differs from the reviewed bytes"
                ) from None
            replacements.add(payload.path_in_repo)
    provenance = (
        existing_provenance(read_api, release, parent, expected)
        if provenance_path in occupied
        else None
    )
    if occupied == requested and not replacements:
        result.update(
            status="already_published_verified",
            hub_verified_revision=parent,
            manifest_sha256=digest(release.content),
        )
        if cleanup is not None:
            cleanup["status"] = "complete"
        return result
    if frozen_release(release.path):
        raise pub.ReleaseError(
            "historical release is incomplete; separate receiving review required"
        )
    source_disk_budget: Record | None = None
    study_files = [
        obj
        for obj in release.manifest["objects"]
        if obj["kind"] == "external_source"
        and obj["path_in_repo"] not in occupied
        and obj["source_url"].startswith(study.BASE)
        and obj["source_url"].endswith(".raw")
    ]
    study_paths = {obj["cache_path"] for obj in study_files}
    if fetch:
        pending_sources: dict[Path, int] = {}
        for obj in release.manifest["objects"]:
            if obj["path_in_repo"] not in occupied and (
                obj["kind"] == "source_archive" or obj["kind"] == "external_source"
            ):
                path = pub.local_path(data_root, obj["cache_path"])
                if not path.exists():
                    pending_sources[path] = max(pending_sources.get(path, 0), obj["size_bytes"])
        if pending_sources:
            data_root.mkdir(parents=True, exist_ok=True)
            source_disk_budget = {
                "pending_source_bytes": sum(pending_sources.values()),
                "reserve_bytes": SOURCE_DISK_RESERVE,
            }
            result["source_disk_budget"] = source_disk_budget
            free = shutil.disk_usage(data_root).free
            source_disk_budget["free_bytes_before"] = free
            if free < source_disk_budget["pending_source_bytes"] + SOURCE_DISK_RESERVE:
                raise pub.ReleaseError("insufficient disk space for source download and reserve")
    payloads: list[pub.Payload] = []
    created_sources: dict[str, CacheIdentity] = {}
    if study_files:
        try:
            fetch_study_files(data_root, study_files, result, created_sources, fetch=fetch)
        finally:
            if cleanup is not None:
                cleanup["newly_fetched_files"] = len(created_sources)
                cleanup["newly_fetched_bytes"] = sum(s[2] for s in created_sources.values())
    for obj, expected_object in zip(release.manifest["objects"], expected, strict=False):
        if expected_object.path_in_repo not in occupied and (
            obj["kind"] == "source_archive" or obj["kind"] == "external_source"
        ):
            path = pub.local_path(data_root, obj["cache_path"])
            created = (
                fetch and obj["cache_path"] not in study_paths and fetch_source(path, obj, result)
            )
            expected_object = pub.verify_file(path, obj)
            if created and cleanup is not None:
                created_sources[obj["cache_path"]] = cache_identity(path)
                cleanup["newly_fetched_files"] = len(created_sources)
                cleanup["newly_fetched_bytes"] = sum(s[2] for s in created_sources.values())
        payloads.append(expected_object)
    payloads = pub.release_payloads(release.manifest, release.content, payloads, revision)
    if provenance is not None:
        payloads[-1] = provenance
    if payloads[-1].size_bytes > MAX_RECORD:
        raise pub.ReleaseError("input provenance exceeds the inventory limit")
    additions = [
        p for p in payloads if p.path_in_repo not in occupied or p.path_in_repo in replacements
    ]
    result.update(
        status="dry_run_verified",
        manifest_sha256=digest(release.content),
        missing_paths=[p.path_in_repo for p in additions],
    )
    if upload:
        pub.commit_verified_payloads(
            write_api, pub.HUB_REPOSITORY, release.id, parent, additions, payloads, result
        )
        if source_disk_budget is not None:
            try:
                source_disk_budget["free_bytes_after_publication"] = shutil.disk_usage(
                    data_root
                ).free
            except OSError as exc:
                source_disk_budget["after_measurement_error"] = type(exc).__name__
        if cleanup is not None:
            discard_source_cache(data_root, created_sources, cleanup)
    elif cleanup is not None:
        cleanup["status"] = "retained_dry_run"
    return result


def output_rows(manifest: Record) -> list[Record]:
    if (
        type(manifest.get("schema_version")) is not int
        or manifest["schema_version"] != 1
        or manifest.get("role") != "output"
    ):
        raise pub.ReleaseError("invalid output bundle schema or role")
    hex_value(manifest.get("analysis_id"))
    checked_revision(manifest.get("source_revision"))
    for name in ("plan_sha256", "input_receipts_sha256", "run_sha256"):
        hex_value(manifest.get(name))
    if not isinstance(manifest.get("run_id"), str) or not re.fullmatch(
        r"sha256:[0-9a-f]{64}", manifest["run_id"]
    ):
        raise pub.ReleaseError("invalid canonical run identity")
    rows = records(manifest.get("objects"))
    if len(rows) > MAX_OUTPUT_OBJECTS:
        raise pub.ReleaseError("output file inventory exceeds the bounded bundle")
    seen: set[str] = set()
    total = 0
    for row in rows:
        path = str(pub.relative_path(row.get("relative_path")))
        if path in seen or (
            path not in TOP_OUTPUTS
            and not re.fullmatch(r"cells/[0-9a-f]{64}/(?:result|gold)\.json", path)
        ):
            raise pub.ReleaseError("unregistered or duplicate output path")
        seen.add(path)
        hex_value(row.get("sha256"))
        size = row.get("size_bytes")
        if type(size) is not int or not 0 <= size <= pub.SMALL_FILE:
            raise pub.ReleaseError("invalid or oversized output file")
        total += size
    if total > MAX_BUNDLE or not TOP_OUTPUTS.issubset(seen):
        raise pub.ReleaseError("incomplete or oversized output bundle")
    return rows


def output_prefix(plan: Plan, manifest: Record, manifest_data: bytes, result: Record) -> str:
    counts = result.get("counts")
    failed = cast(Record, counts).get("failed") if isinstance(counts, dict) else None
    if type(failed) is not int or failed < 0:
        raise pub.ReleaseError("output has no verified failure count")
    identity = f"{plan.value['experiment_id']}/{manifest['analysis_id']}"
    if failed:
        return f"gold/experiment-attempts/{identity}/{digest(manifest_data)}"
    return f"gold/experiments/{identity}"


def inspect_output(api: HfApi, plan: Plan, revision: str, prefix: str) -> Record:
    files = [
        item
        for item in api.list_repo_tree(
            pub.HUB_REPOSITORY,
            path_in_repo=prefix,
            recursive=True,
            repo_type="dataset",
            revision=revision,
        )
        if isinstance(item, RepoFile)
    ]
    return _inspect_output_files(api, plan, revision, prefix, files)


def _inspect_output_files(
    api: HfApi, plan: Plan, revision: str, prefix: str, files: list[RepoFile]
) -> Record:
    by_path = {item.path: item for item in files}
    manifest_path = prefix + "/output-manifest.json"
    if len(by_path) != len(files) or manifest_path not in by_path:
        raise pub.ReleaseError("published output inventory has missing or duplicate files")
    manifest_data = remote_bytes(api, revision, manifest_path, info=by_path[manifest_path])
    manifest = load_json(manifest_data)
    rows = output_rows(manifest)
    if set(by_path) != {prefix + "/" + row["relative_path"] for row in rows} | {manifest_path}:
        raise pub.ReleaseError("published output inventory has missing or extra files")
    with tempfile.TemporaryDirectory(prefix="pipeline-evidence-") as temporary:
        bundle = Path(temporary)
        (bundle / "output-manifest.json").write_bytes(manifest_data)
        for row in rows:
            path = prefix + "/" + row["relative_path"]
            data = remote_bytes(api, revision, path, pub.SMALL_FILE, info=by_path[path])
            if len(data) != row["size_bytes"] or digest(data) != row["sha256"]:
                raise pub.ReleaseError("published output hash mismatch")
            target = pub.local_path(bundle, row["relative_path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        validate_semantics(plan.root, bundle, [])
        result = load_json((bundle / "result.json").read_bytes())
        if prefix != output_prefix(plan, manifest, manifest_data, result):
            raise pub.ReleaseError("output identity differs from immutable destination")
        completed = result["counts"]["failed"] == 0
    return {
        "analysis_id": manifest["analysis_id"],
        "hub_revision": revision,
        "manifest_sha256": digest(manifest_data),
        "source_revision": manifest["source_revision"],
        "run_id": manifest["run_id"],
        "status": "published_verified",
        "prefix": prefix,
        "plan_sha256": manifest["plan_sha256"],
        "input_receipts_sha256": manifest["input_receipts_sha256"],
        "completion_eligible": completed,
        "outcome": "complete" if completed else "failed",
    }


def _output_groups(api: HfApi, plan: Plan, revision: str) -> dict[str, list[RepoFile]]:
    """Apply the same bounded listing to the immutable reader and prospective writer."""
    prefix = f"gold/experiments/{plan.value['experiment_id']}"
    if not api.get_paths_info(pub.HUB_REPOSITORY, [prefix], repo_type="dataset", revision=revision):
        return {}
    # The recursive listing already supplies the metadata for each immutable bundle.
    member = re.compile(re.escape(prefix) + r"/([0-9a-f]{64})/.+")
    groups: dict[str, list[RepoFile]] = {}
    for item in api.list_repo_tree(
        pub.HUB_REPOSITORY,
        path_in_repo=prefix,
        recursive=True,
        repo_type="dataset",
        revision=revision,
    ):
        if not isinstance(item, RepoFile):
            continue
        match = member.fullmatch(item.path)
        if not match:
            raise pub.ReleaseError("unregistered output inventory path")
        files = groups.setdefault(match[1], [])
        if len(groups) > MAX_COMPLETED_ANALYSES:
            raise pub.ReleaseError("output inventory exceeds the bounded reconciliation batch")
        files.append(item)
        if len(files) > MAX_OUTPUT_OBJECTS + 1:  # Objects plus the manifest.
            raise pub.ReleaseError("output file inventory exceeds the bounded bundle")
    if not groups:
        raise pub.ReleaseError("existing output inventory is empty")
    return groups


def known_outputs(api: HfApi, plan: Plan, revision: str) -> list[Record]:
    prefix = f"gold/experiments/{plan.value['experiment_id']}"
    groups = _output_groups(api, plan, revision)
    return [
        _inspect_output_files(api, plan, revision, f"{prefix}/{identity}", files)
        for identity, files in sorted(groups.items())
    ]


def download_input(
    api: HfApi, plan: Plan, inventory: Record, release: Release, destination: Path, source: str
) -> Record:
    if inventory.get("plan_sha256") != plan.sha256:
        raise pub.ReleaseError("inventory plan mismatch")
    candidates = [
        r
        for r in records(inventory.get("releases"))
        if r.get("release_id") == release.id and r.get("status") == "remote_verified"
    ]
    if len(candidates) != 1:
        raise pub.ReleaseError("selected input is not remotely verified")
    revision = checked_revision(candidates[0].get("hub_revision"))
    if release.revision is not None and revision != release.revision:
        raise pub.ReleaseError("reuse revision changed")
    consumers = {
        stage.get("adapter")
        for stage in records(plan.value.get("stages"))
        if stage.get("id") in release.consumers and stage.get("input_release") == release.id
    }
    if len(consumers) != 1 or not all(isinstance(c, str) for c in consumers):
        raise pub.ReleaseError("download requires a unique registered consumer adapter")
    result = inspect_input(api, plan, release, revision, source)
    for row in result["objects"]:
        target = pub.local_path(destination, row["relative_path"])
        obj: pub.ObjectFields = {
            "path_in_repo": row["path_in_repo"],
            "size_bytes": row["size_bytes"],
            "sha256": row["sha256"],
            "redistribution_basis": "Registered source release",
        }
        if target.exists() or target.is_symlink():
            pub.verify_file(target, obj)
            continue
        # These are selected consumer inputs, not raw archives without a consumer.
        if row["size_bytes"] > MAX_BUNDLE:
            raise pub.ReleaseError("consumer download exceeds the bounded input size")
        # inspect_input already verified the exact immutable release inventory.
        # Check the downloaded bytes directly against its manifest pin.
        cached = pub.public_download(pub.HUB_REPOSITORY, cast(str, row["path_in_repo"]), revision)
        with cached.open("rb") as stream:
            data = stream.read(cast(int, row["size_bytes"]) + 1)
        if digest(data) != row["sha256"] or len(data) != row["size_bytes"]:
            raise pub.ReleaseError("downloaded input hash mismatch")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
    result.update(
        status="downloaded_verified",
        input_root=str(destination.resolve()),
        consumer=next(iter(consumers)),
    )
    return result


def validate_semantics(
    root: Path, bundle: Path, arrivals: list[Path], *, require_current: bool = False
) -> None:
    experiment_pipeline.validate_transport_bundle(
        root, bundle, arrivals, require_current=require_current
    )


def validate_bundle(
    plan: Plan, bundle: Path, arrivals: list[Path], source: str
) -> tuple[Record, list[pub.Payload]]:
    manifest, manifest_data = local_record(bundle, "output-manifest.json", MAX_RECORD)
    rows = output_rows(manifest)
    if manifest["source_revision"] != source or manifest["plan_sha256"] != plan.sha256:
        raise pub.ReleaseError("runtime output is not bound to this clean source and plan")
    names = {row["relative_path"] for row in rows} | {"output-manifest.json"}
    actual = {
        p.relative_to(bundle).as_posix() for p in bundle.rglob("*") if p.is_file() or p.is_symlink()
    }
    if names != actual:
        raise pub.ReleaseError("runtime output inventory contains missing or extra files")
    result = load_json(pub.local_path(bundle, "result.json").read_bytes())
    prefix = output_prefix(plan, manifest, manifest_data, result)
    payloads: list[pub.Payload] = []
    for row in rows:
        obj: pub.ObjectFields = {
            "path_in_repo": prefix + "/" + row["relative_path"],
            "size_bytes": row["size_bytes"],
            "sha256": row["sha256"],
            "redistribution_basis": "Original bounded experiment evidence; registered source terms retained",
        }
        path = pub.local_path(bundle, row["relative_path"])
        pub.verify_file(path, obj)
        snapshot = pub.bytes_payload(obj["path_in_repo"], path.read_bytes())
        if snapshot.size_bytes != obj["size_bytes"] or snapshot.sha256 != obj["sha256"]:
            raise pub.ReleaseError("output changed after validation")
        payloads.append(snapshot)
    if (
        pub.local_path(bundle, "config.json").read_bytes() != plan.content
        or digest(pub.local_path(bundle, "arrivals.json").read_bytes())
        != manifest["input_receipts_sha256"]
        or digest(pub.local_path(bundle, "run.json").read_bytes()) != manifest["run_sha256"]
    ):
        raise pub.ReleaseError("runtime evidence hash binding mismatch")
    run = load_json(pub.local_path(bundle, "run.json").read_bytes())
    if run.get("run_id") != manifest["run_id"]:
        raise pub.ReleaseError("canonical run identity mismatch")
    validate_semantics(plan.root, bundle, arrivals, require_current=True)
    payloads.append(pub.bytes_payload(prefix + "/output-manifest.json", manifest_data))
    return manifest, payloads


def publish_bundle(
    read_api: HfApi,
    write_api: HfApi,
    plan: Plan,
    bundle: Path,
    arrivals: list[Path],
    source: str,
    upload: bool,
    receipt: Record | None = None,
) -> Record:
    manifest, payloads = validate_bundle(plan, bundle, arrivals, source)
    info = read_api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    parent = checked_revision(info.sha)
    if info.private is not False:
        raise pub.ReleaseError("publication target must remain public")
    prefix = payloads[-1].path_in_repo.removesuffix("/output-manifest.json")
    result_payload = next(p for p in payloads if p.path_in_repo == prefix + "/result.json")
    counts = load_json(cast(bytes, result_payload.content))["counts"]
    occupied = read_api.get_paths_info(
        pub.HUB_REPOSITORY, [prefix], repo_type="dataset", revision=parent
    )
    # The writer uses this same parent as its compare-and-swap condition. Failed
    # attempts have their own namespace. An exact retry consumes no additional slot.
    if not occupied and prefix.startswith("gold/experiments/"):
        if len(_output_groups(read_api, plan, parent)) >= MAX_COMPLETED_ANALYSES:
            raise pub.ReleaseError("completed output inventory is at capacity")
    result: Record = receipt if receipt is not None else {}
    result.update(
        schema_version=1,
        role="output",
        analysis_id=manifest["analysis_id"],
        status="dry_run_verified",
        hub_parent_commit=parent,
        source_revision=source,
        prefix=prefix,
        completion_eligible=prefix.startswith("gold/experiments/"),
        outcome="complete" if counts["failed"] == 0 else "failed",
        result_counts=counts,
    )
    if occupied:
        previous = inspect_output(read_api, plan, parent, prefix)
        if previous["plan_sha256"] != plan.sha256:
            raise pub.ReleaseError("occupied output identity has different input or plan claims")
        result.update(
            status="already_published_verified",
            existing_output=previous,
            hub_verified_revision=parent,
        )
    elif upload:
        pub.commit_verified_payloads(
            write_api,
            pub.HUB_REPOSITORY,
            manifest["analysis_id"],
            parent,
            payloads,
            payloads,
            result,
        )
    return result


def write_input_receipt(path: Path, receipt: Record) -> None:
    """Replace a whole progress snapshot, leaving the previous file until the rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".receipt-") as scratch:
        staged = Path(scratch) / path.name
        pub.write_receipt(staged, receipt)
        staged.replace(pub.local_path(path.absolute().parent, path.name))


def publication_order(selected: list[Release], listed: set[str], run_number: str) -> list[Release]:
    """Give independent RAW groups a turn without changing the registered selection."""
    from envenomation_archive import HOSTED_MANIFESTS

    if not re.fullmatch("[1-9][0-9]{0,9}", run_number):
        return selected
    ids = {f"2026-12-27-mtbls5430-raw-batch-{n:02d}" for n in range(3, 17)}
    groups = [r for r in selected if r.id in ids]
    if len(groups) != len(ids) or any(
        r.mode != "publish" or r.consumers or digest(r.content) != HOSTED_MANIFESTS.get(r.id)
        for r in groups
    ):
        return selected

    # The pinned groups have disjoint outputs. If another release shares
    # a destination, preserve the registered order for the entire batch.
    def destinations(r: Release) -> set[str]:
        paths = set(pub.generated_paths(r.manifest))
        for obj in r.manifest["objects"]:
            paths.add(obj["path_in_repo"])
            if "cache_path" in obj:
                paths.add("cache:" + obj["cache_path"])
        return paths

    claimed = {path for r in groups for path in destinations(r)}
    if any(claimed.intersection(destinations(r)) for r in selected if r.id not in ids):
        return selected

    # Five is coprime to fourteen. Every group heads the rotation once
    # over fourteen consecutive workflow numbers. Filtering listed groups
    # or skipping a run can repeat or miss the first pending group.
    start = 5 * int(run_number) % len(groups)
    pending = [
        r
        for r in groups[start:] + groups[:start]
        if pub.generated_paths(r.manifest)[1] not in listed
    ]
    later = {r.id for r in pending}
    return [r for r in selected if r.id not in later] + pending


def batch_revision(api: HfApi, path: Path, record: Record) -> tuple[str, set[str]]:
    """Allow one rate-limit window before the batch starts, never replay a release."""
    try:
        info = api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset", timeout=30)
    except HfHubHTTPError as exc:
        if exc.response.status_code != 429:
            raise
        headers = exc.response.headers
        after = headers.get("retry-after")
        if after is not None and not re.fullmatch("[0-9]{1,3}", after):
            raise
        delay = int(after) if after is not None else None
        if "ratelimit" in headers:
            # Accept one complete Hub hint only. A prefix can mask a longer second wait.
            hint = re.fullmatch(
                r'"[a-zA-Z0-9_]+" *; *r *= *([0-9]{1,10}) *; *t *= *([0-9]{1,10})',
                headers["ratelimit"],
            )
            if hint is None:
                raise
            if int(hint[1]) == 0:
                delay = max(delay or 0, int(hint[2]))
        # One Hub window if there is no hint. Allow a second for rounding.
        seconds = (300 if delay is None else delay) + 1
        if seconds > 301:
            raise
        record["hub_revision_retry"] = {"http_status": 429, "wait_seconds": seconds}
        write_input_receipt(path, record)
        time.sleep(seconds)
        info = api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset", timeout=30)
    # Use the existing response only to prioritize rechecks. This hint
    # never substitutes for publish_input's immutable remote verification.
    siblings: list[RepoSibling] | None = getattr(info, "siblings", None)
    listed = {item.rfilename for item in siblings or ()}
    return checked_revision(info.sha), listed


class Arguments(argparse.Namespace):
    command: str
    config: str
    root: Path
    source_revision: str
    receipt: Path
    data_root: Path
    fetch_sources: bool
    discard_verified_source_cache: bool
    upload: bool
    release: list[str]
    revision: str | None
    inventory: Path | None
    destination: Path | None
    bundle: Path | None
    input_receipt: list[Path]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("publish-inputs", "inventory-inputs", "download-input", "publish-bundle"),
    )
    parser.add_argument("--config", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, default=Path("unused-source-cache"))
    parser.add_argument("--fetch-sources", action="store_true")
    parser.add_argument("--discard-verified-source-cache", action="store_true")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--release", action="append", default=[])
    parser.add_argument("--revision")
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--input-receipt", type=Path, action="append", default=[])
    args = parser.parse_args(namespace=Arguments())
    result: Record = {"schema_version": 1, "status": "failed", "command": args.command}
    batch = args.command in ("publish-inputs", "inventory-inputs")
    safe = False
    try:
        receipt = pub.local_path(args.receipt.absolute().parent, args.receipt.name)
        for protected in (args.root, args.data_root, args.destination, args.bundle):
            if protected is not None and receipt.resolve().is_relative_to(protected.resolve()):
                raise pub.ReleaseError("receipt overlaps source, inputs or outputs")
        if receipt.resolve() in {
            p.resolve() for p in args.input_receipt + ([args.inventory] if args.inventory else [])
        }:
            raise pub.ReleaseError("receipt would overwrite input evidence")
        if batch and receipt.exists():
            # Never expose another invocation's success while staging our first snapshot.
            if not receipt.is_file():
                raise pub.ReleaseError("input receipt must be a regular file")
            receipt.unlink()
        safe = True
        if batch:
            write_input_receipt(receipt, result)
        if args.discard_verified_source_cache and args.command != "publish-inputs":
            raise pub.ReleaseError("source cache cleanup is only supported for publish-inputs")
        plan = read_plan(args.root, args.config)
        assert_checkout(plan, args.source_revision)
        selected = [r for r in plan.releases if not args.release or r.id in args.release]
        if args.release and set(args.release) != {r.id for r in selected}:
            raise pub.ReleaseError("unregistered release selection")
        if args.command != "publish-bundle" and not selected:
            raise pub.ReleaseError("empty registered input selection")
        for release in selected:
            if release.mode == "reuse":
                checked_revision(release.revision)
        pinned = checked_revision(args.revision) if args.revision is not None else None
        read_api, write_api = HfApi(token=False), HfApi()
        if batch:
            result.update(
                record_type="pipeline_publication"
                if args.command == "publish-inputs"
                else "pipeline_inventory",
                plan_sha256=plan.sha256,
                source_revision=args.source_revision,
                releases=[],
            )
            if pinned is not None:
                revision = pinned
            else:
                revision, listed = batch_revision(read_api, receipt, result)
                if args.command == "publish-inputs" and args.upload and args.fetch_sources:
                    selected = publication_order(
                        selected, listed, os.environ.get("GITHUB_RUN_NUMBER", "")
                    )
            result["hub_revision"] = revision
            # A stopped batch stays failed, even when its last finished release verified.
            write_input_receipt(receipt, result)
            failures = False
            for release in selected:
                item: Record = {"release_id": release.id}
                try:
                    if args.command == "publish-inputs":
                        item = publish_input(
                            read_api,
                            write_api,
                            plan,
                            release,
                            args.source_revision,
                            args.data_root,
                            args.fetch_sources,
                            args.upload,
                            item,
                            discard_verified_source_cache=args.discard_verified_source_cache,
                        )
                    else:
                        item = inspect_input(
                            read_api,
                            plan,
                            release,
                            release.revision or revision,
                            args.source_revision,
                        )
                except InputUnavailable:
                    item.update(status="unavailable", failure_type="InputUnavailable")
                    failures = failures or args.command == "publish-inputs"
                except Exception as exc:
                    failures = True
                    item.update(status="failed", failure_type=type(exc).__name__)
                    record_http_status(item, exc)
                result["releases"].append(item)
                write_input_receipt(receipt, result)
            if args.command == "inventory-inputs":
                result["known_outputs"] = known_outputs(read_api, plan, revision)
            result["status"] = "failed" if failures else "complete"
        elif args.command == "download-input":
            if (
                len(selected) != 1
                or not args.release
                or args.inventory is None
                or args.destination is None
            ):
                raise pub.ReleaseError(
                    "download needs one registered release, inventory and destination"
                )
            if not selected[0].consumers:
                raise pub.ReleaseError("no registered consumer for this download")
            result = download_input(
                read_api,
                plan,
                load_json(args.inventory.read_bytes()),
                selected[0],
                args.destination,
                args.source_revision,
            )
        else:
            if args.bundle is None:
                raise pub.ReleaseError("output publication requires a bundle")
            result = publish_bundle(
                read_api,
                write_api,
                plan,
                args.bundle,
                args.input_receipt,
                args.source_revision,
                args.upload,
                result,
            )
    except Exception as exc:
        result.update(
            status="failed",
            failure_type=type(exc).__name__,
            failure_message=str(exc)
            if isinstance(exc, pub.ReleaseError)
            else "Operation failed; exception details withheld",
        )
        record_http_status(result, exc)
    if safe:
        if batch:
            write_input_receipt(args.receipt, result)
        else:
            pub.write_receipt(args.receipt, result)
    return 1 if result["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
