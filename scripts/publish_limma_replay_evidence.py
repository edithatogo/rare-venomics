"""Preserve six fixed synthetic artifacts through the existing trusted publisher."""

from __future__ import annotations

import argparse
import os
import selectors
import stat
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any, TypedDict, cast

import pipeline
import publisher as pub
import publisher_strict_gate as gate
from huggingface_hub import HfApi

RELEASE_ID = "2026-12-12-limma-replay-evidence"
RELEASE_DIR = f"research/releases/{RELEASE_ID}"
MANIFEST_PATH = f"{RELEASE_DIR}/manifest.json"
ARTIFACT_IDS = (16599017900, 16599157588, 16314663577, 16313389968, 16315790647, 16313174120)
MAX_ARTIFACT_BYTES = 100 * 1024 * 1024
MAX_UNPACKED_BYTES = 110 * 1024 * 1024
DOWNLOAD_SECONDS = 180
ROOT = Path(__file__).resolve().parents[1]


class Artifact(TypedDict):
    artifact_id: int
    artifact_name: str
    repository: str
    repository_id: int
    run_id: int
    head_revision: str
    checkout_revision: str
    source_path: str
    size_bytes: int
    sha256: str
    zip_members: dict[str, int]


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise pub.ReleaseError(reason)


def read_contract(raw: bytes) -> tuple[pub.Manifest, list[Artifact]]:
    """Bind this one reviewed release, not a general artifact acquisition service."""
    manifest = pub.read_manifest(raw)
    extra = pipeline.load_json(raw)
    require(
        manifest["release_id"] == RELEASE_ID
        and extra.get("scientific_admission") is False
        and extra.get("production_accepted") is False
        and extra.get("consumer_stages") == [],
        "replay preservation boundary differs",
    )
    entries = extra.get("source_artifacts")
    require(isinstance(entries, list), "artifact records are missing")
    sources: list[Artifact] = []
    for entry in cast(list[object], entries):
        require(isinstance(entry, dict), "invalid artifact record")
        record = cast(dict[str, Any], entry)
        for name in ("artifact_id", "run_id", "repository_id", "size_bytes"):
            require(type(record.get(name)) is int and record[name] > 0, "invalid artifact integer")
        require(
            record.get("repository") == gate.REPOSITORY
            and record["repository_id"] == gate.REPOSITORY_ID
            and record["size_bytes"] <= MAX_ARTIFACT_BYTES,
            "artifact repository or size differs",
        )
        for name in ("head_revision", "checkout_revision"):
            pipeline.hex_value(record.get(name), 40)
        pipeline.hex_value(record.get("sha256"))
        name = record.get("artifact_name")
        require(
            isinstance(name, str)
            and name.endswith("-" + record["checkout_revision"])
            and name.startswith(("rust-named-scale-", "blas-rounding-observation-")),
            "artifact name does not bind its checkout",
        )
        relative = pub.relative_path(record.get("source_path"))
        require(
            len(relative.parts) == 2
            and relative.parts[0] == "artifacts"
            and relative.suffix == ".zip",
            "artifact source path differs",
        )
        members = record.get("zip_members")
        require(isinstance(members, dict), "invalid ZIP inventory")
        members = cast(dict[object, object], members)
        require(0 < len(members) <= 40, "invalid ZIP inventory")
        total = 0
        for member, size in members.items():
            pub.relative_path(member)
            require(type(size) is int and size >= 0, "invalid ZIP member size")
            total += cast(int, size)
        require(total <= MAX_UNPACKED_BYTES, "ZIP inventory exceeds its bound")
        sources.append(cast(Artifact, record))
    require(
        tuple(source["artifact_id"] for source in sources) == ARTIFACT_IDS, "artifact set differs"
    )
    by_source = {source["source_path"]: source for source in sources}
    require(len(by_source) == len(sources), "duplicate artifact source path")
    retained: set[str] = set()
    for obj in manifest["objects"]:
        require(
            obj["path_in_repo"].startswith(f"releases/{RELEASE_ID}/")
            and "replace_if_sha256" not in obj
            and "replace_if_size_bytes" not in obj,
            "replay destination or replacement differs",
        )
        if obj["kind"] == "retained_artifact":
            source = by_source.get(obj["source_path"])
            require(source is not None, "unregistered artifact payload")
            source = cast(Artifact, source)
            require(
                obj["source_path"] not in retained
                and obj["size_bytes"] == source["size_bytes"]
                and obj["sha256"] == source["sha256"],
                "artifact payload pin differs",
            )
            retained.add(obj["source_path"])
        else:
            require(obj["kind"] == "metadata", "unexpected replay object kind")
            require(
                cast(pub.MetadataObject, obj)["source_path"].startswith(RELEASE_DIR + "/")
                and obj["size_bytes"] <= pub.SMALL_FILE,
                "replay metadata is outside its reviewed directory or size bound",
            )
    require(retained == set(by_source), "artifact payload set is incomplete")
    return manifest, sources


def require_source(root: Path, source_revision: str, manifest: pub.Manifest) -> None:
    gate.require_context(source_revision)
    gate.require_current_source(source_revision, time.monotonic() + 30)
    paths = [
        MANIFEST_PATH,
        "scripts/publish_limma_replay_evidence.py",
        "scripts/publisher_strict_gate.py",
        ".github/workflows/publish-hf.yml",
        *[
            f"tools/hf-release/{name}"
            for name in ("publisher.py", "pipeline.py", "pyproject.toml", "uv.lock")
        ],
        *[obj["source_path"] for obj in manifest["objects"] if obj["kind"] == "metadata"],
    ]
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *paths],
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


def validate_provider(
    value: object, source: Artifact, *, repository_id: int = gate.REPOSITORY_ID
) -> None:
    require(isinstance(value, dict), "invalid provider artifact response")
    record = cast(dict[str, Any], value)
    expected = {
        "id": source["artifact_id"],
        "name": source["artifact_name"],
        "size_in_bytes": source["size_bytes"],
        "digest": "sha256:" + source["sha256"],
        "expired": False,
    }
    require(
        all(
            type(record.get(name)) is type(wanted) and record[name] == wanted
            for name, wanted in expected.items()
        ),
        "provider artifact identity differs or expired",
    )
    run = record.get("workflow_run")
    require(isinstance(run, dict), "provider run identity missing")
    run = cast(dict[str, Any], run)
    expected_run = {
        "id": source["run_id"],
        "repository_id": repository_id,
        "head_repository_id": repository_id,
        "head_sha": source["head_revision"],
    }
    require(
        all(
            type(run.get(name)) is type(wanted) and run[name] == wanted
            for name, wanted in expected_run.items()
        ),
        "provider run or head identity differs",
    )


def download_artifact(
    source: Artifact,
    destination: Path,
    *,
    repository: str = gate.REPOSITORY,
    repository_id: int = gate.REPOSITORY_ID,
) -> None:
    """Reuse the bounded transport; callers must freeze and validate their own contract."""
    require(
        repository == source["repository"]
        and repository_id == source["repository_id"]
        and type(repository_id) is int
        and repository_id > 0
        and len(repository.split("/")) == 2
        and all(
            part and all(c.isalnum() or c in "._-" for c in part) for part in repository.split("/")
        ),
        "download repository differs from reviewed source",
    )
    endpoint = f"repos/{repository}/actions/artifacts/{source['artifact_id']}"
    metadata = subprocess.run(
        ["gh", "api", endpoint],
        check=True,
        capture_output=True,
        timeout=30,
    ).stdout
    validate_provider(pipeline.load_json(metadata), source, repository_id=repository_id)
    destination.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + DOWNLOAD_SECONDS
    with (
        destination.open("xb") as output,
        subprocess.Popen(
            ["gh", "api", endpoint + "/zip"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process,
    ):
        require(process.stdout is not None, "artifact download pipe missing")
        stream = cast(Any, process.stdout)
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(stream, selectors.EVENT_READ)
                received = 0
                while True:
                    remaining = deadline - time.monotonic()
                    require(
                        remaining > 0 and bool(selector.select(max(0, remaining))),
                        "artifact download timed out",
                    )
                    block = os.read(
                        stream.fileno(), min(pub.CHUNK, source["size_bytes"] - received + 1)
                    )
                    if not block:
                        break
                    received += len(block)
                    require(
                        received <= source["size_bytes"], "artifact download exceeds expected bytes"
                    )
                    output.write(block)
            require(received == source["size_bytes"], "artifact download is incomplete")
            process.wait(timeout=max(0.001, deadline - time.monotonic()))
            require(process.returncode == 0, "artifact download failed")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)


def validate_archive(path: Path, source: Artifact) -> None:
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        require(
            len(names) == len(set(names)) and set(names) == set(source["zip_members"]),
            "ZIP member set differs",
        )
        for member in members:
            pub.relative_path(member.filename)
            require(
                not member.is_dir()
                and not stat.S_ISLNK(member.external_attr >> 16)
                and not member.flag_bits & 1
                and member.file_size == source["zip_members"][member.filename],
                "ZIP member type, encryption or size differs",
            )
        require(archive.testzip() is None, "ZIP CRC differs")


def preserve(root: Path, work: Path, source_revision: str, receipt: dict[str, object]) -> None:
    raw = pub.local_path(root, MANIFEST_PATH).read_bytes()
    manifest, sources = read_contract(raw)
    require_source(root, source_revision, manifest)
    receipt.update(source_artifacts=sources, manifest_sha256=pipeline.digest(raw))
    expected = [
        pub.Payload(obj["path_in_repo"], b"", obj["size_bytes"], obj["sha256"], obj.get("git_blob"))
        for obj in manifest["objects"]
    ]
    expected.append(pub.bytes_payload(pub.generated_paths(manifest)[0], raw))
    provenance_path = pub.generated_paths(manifest)[1]
    public = HfApi(token=False)
    info = public.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "unexpected replay target visibility")
    parent = pipeline.hex_value(info.sha, 40)
    receipt["hub_parent_commit"] = parent
    occupied = public.get_paths_info(
        pub.HUB_REPOSITORY,
        [item.path_in_repo for item in expected] + [provenance_path],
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
        require_source(root, source_revision, manifest)
        receipt.update(
            status="already_published_verified",
            hub_verified_revision=parent,
            remote_objects=checked,
        )
        return
    require(
        not work.exists() and not work.is_symlink(),
        "existing replay work directory requires inspection",
    )
    work.mkdir(parents=True, mode=0o700, exist_ok=False)
    by_source = {source["source_path"]: source for source in sources}
    for obj in manifest["objects"]:
        obj = cast(pub.MetadataObject | pub.RetainedObject, obj)
        destination = pub.local_path(work, obj["source_path"])
        if obj["kind"] == "retained_artifact":
            download_artifact(by_source[obj["source_path"]], destination)
            pub.verify_file(destination, obj)
            validate_archive(destination, by_source[obj["source_path"]])
        else:
            selected = pub.local_path(root, obj["source_path"])
            pub.verify_file(selected, obj)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as output:
                output.write(selected.read_bytes())
    payloads = pub.prepare(manifest, raw, work, work, False, source_revision)
    require_source(root, source_revision, manifest)
    pub.commit_verified_payloads(
        HfApi(),
        pub.HUB_REPOSITORY,
        RELEASE_ID,
        parent,
        payloads,
        payloads,
        receipt,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args(argv)
    receipt: dict[str, object] = {
        "schema_version": 1,
        "status": "failed",
        "release_id": RELEASE_ID,
        "source_revision": args.source_revision,
        "scientific_admission": False,
        "production_accepted": False,
        "consumer_stages": [],
    }
    try:
        preserve(ROOT, args.work, args.source_revision, receipt)
        return 0
    except Exception as exc:
        receipt["status"] = "failed"
        receipt["failure_type"] = type(exc).__name__
        # Preserve controlled outcome only; commands and API messages can carry request details.
        return 1
    finally:
        pub.write_receipt(args.receipt, receipt)


if __name__ == "__main__":
    raise SystemExit(main())
