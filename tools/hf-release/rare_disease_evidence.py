"""Preserve the reviewed public study-planning profile through the existing publisher.

Only hosted, canonical public dry runs are received. Historical producer code is
never imported or executed; the current trusted verifier reads its Git worktree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import zipfile
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TypeGuard, cast
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import cohort_input_inventory as cohort_inputs  # noqa: E402
import pipeline  # noqa: E402
import publish_limma_replay_evidence as replay  # noqa: E402
import publisher as pub  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402
import rare_disease_batch as batch  # noqa: E402
import studies_orchestrator as orchestration  # noqa: E402

Record = dict[str, Any]
PROFILE = "research/experiments/rare-disease-evidence.json"
PROFILE_ID = "rare_disease_public_planning_v1"
# Each independent catalogue amendment replaces the same historical member.
# Only a single catalogue and its corresponding controls may appear in a run.
CATALOGUE_REVIEWS = {
    "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-supplements.json": (
        "research/qualification/bronze-backup-reconciliation-2026-12-19/catalogue-supplements-profile.json",
        "4b324b76271091832088633808c516d807d5458b4c6e8ec4b390d4090345e28a",
    ),
    "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-storage.json": (
        "research/qualification/bronze-backup-reconciliation-2026-12-19/catalogue-storage-profile.json",
        "6df3f18d48d6971bfa5d667b42242f74e58088a2265c85c752335e2ec1f17182",
    ),
    "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-inventory.json": (
        "research/qualification/bronze-backup-reconciliation-2026-12-19/catalogue-inventory-profile.json",
        "cd5f30b145fb2f225e4b4f621a7d962c6bf1255db15a7887e0527d5d3c919a07",
    ),
    "research/qualification/bronze-backup-reconciliation-2026-12-19/reconciliation-metabolights-raw.json": (
        "research/qualification/bronze-backup-reconciliation-2026-12-19/catalogue-metabolights-raw-profile.json",
        "aa390763f5db0c75e9591c056a853a2cee9aa5eacb5ceb15820f88cf87550bc2",
    ),
}
WORKFLOW_ID = 458961521
WORKFLOW_PATH = ".github/workflows/rare-disease-orchestration.yml"
MAX_ARCHIVE = 4 * 1024 * 1024
MAX_MEMBER = 8 * 1024 * 1024
MAX_UNPACKED = 32 * 1024 * 1024
MAX_SOURCE = 16 * 1024 * 1024
MAX_MEMBERS = 128
WORKERS = 4
OUTER = {
    "rare-disease-hub-inventory.json",
    "rare-disease-hub-inventory.json.whole-release.json",
    "rare-disease-summary-index.json",
}
CODE = (
    "tools/hf-release/rare_disease_evidence.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "scripts/publish_limma_replay_evidence.py",
    "scripts/publisher_strict_gate.py",
    ".github/workflows/publish-hf.yml",
)


class ProviderUnavailable(pub.ReleaseError):
    """No live artifact can currently requalify the provider identity."""

    def __init__(self, message: str, source: Record | None = None) -> None:
        super().__init__(message)
        self.source = source


class PlanningHeld(pub.ReleaseError):
    """A known unsupported producer mode is excluded without scientific promotion."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise pub.ReleaseError(message)


def canonical(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def document(raw: bytes) -> Record:
    require(len(raw) <= MAX_MEMBER, "JSON exceeds planning bound")

    def pairs(items: list[tuple[str, Any]]) -> Record:
        result: Record = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    def constant(_value: str) -> None:
        raise pub.ReleaseError("non-finite JSON value")

    value = json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    require(isinstance(value, dict), "planning JSON is not an object")
    return cast(Record, value)


def read_json(path: Path) -> Record:
    require(path.is_file() and not path.is_symlink(), "missing or linked planning document")
    with path.open("rb") as handle:
        return document(handle.read(MAX_MEMBER + 1))


def is_record(value: object) -> TypeGuard[Record]:
    return isinstance(value, dict)


def bounded_list(value: object, maximum: int, label: str, *, minimum: int = 1) -> list[object]:
    require(isinstance(value, list), label)
    items = cast(list[object], value)
    require(minimum <= len(items) <= maximum, label)
    return items


def path_list(value: object, *, maximum: int = MAX_MEMBERS) -> list[str]:
    items = bounded_list(value, maximum, "invalid path inventory")
    require(all(isinstance(item, str) for item in items), "invalid path")
    paths = cast(list[str], items)
    for path in paths:
        pub.relative_path(path)
    require(len({path.casefold() for path in paths}) == len(paths), "ambiguous path inventory")
    return paths


def read_profile(raw: bytes) -> Record:
    value = document(raw)
    require(
        value.get("schema_version") == 1
        and type(value.get("schema_version")) is int
        and value.get("profile_id") == PROFILE_ID
        and value.get("status") == "approved_public_metadata",
        "public planning profile is not approved",
    )
    require(
        isinstance(value.get("redistribution_basis"), str)
        and bool(value["redistribution_basis"].strip()),
        "planning redistribution basis is missing",
    )
    source_paths = path_list(value["source_paths"])
    controls = value["permitted_control_paths"]
    require(isinstance(controls, list), "invalid control path inventory")
    if controls:
        path_list(controls)
    require(set(controls).issubset(source_paths), "control paths are outside reviewed sources")
    notices = path_list(value["notice_paths"])
    require(
        "LICENSE" in notices
        and all(name == "LICENSE" or name.endswith("NOTICE.md") for name in notices),
        "source attribution inventory differs",
    )
    members = path_list(value["artifact_members"])
    require(
        OUTER.issubset(members)
        and "rare-disease-plan/output-manifest.json" in members
        and all(
            name in OUTER
            or (name.startswith("rare-disease-plan/") and name.endswith((".json", ".tsv")))
            for name in members
        ),
        "profile contains non-planning artifact members",
    )
    discovery = value["discovery"]
    require(
        type(discovery["minimum_run_id"]) is int
        and discovery["minimum_run_id"] > 0
        and type(discovery["max_runs"]) is int
        and 0 < discovery["max_runs"] <= 100
        and isinstance(discovery["created_since"], str)
        and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", discovery["created_since"])),
        "invalid bounded discovery contract",
    )
    seed = value["seed"]
    for key in ("run_id", "run_attempt", "artifact_id", "size_bytes"):
        require(type(seed[key]) is int and seed[key] > 0, "invalid seed identity")
    require(seed["size_bytes"] <= MAX_ARCHIVE, "seed archive exceeds bound")
    require(seed["run_id"] == discovery["minimum_run_id"], "seed discovery boundary differs")
    pipeline.checked_revision(seed["source_revision"])
    for key in ("sha256", "output_manifest_sha256"):
        pipeline.hex_value(seed[key])
    require(
        seed["artifact_name"] == f"rare-disease-plan-{seed['run_id']}-{seed['run_attempt']}",
        "seed artifact name differs",
    )
    pub.relative_path(value["review"]["path"])
    pipeline.hex_value(value["review"]["sha256"], 64)
    return value


def git(root: Path, *arguments: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *arguments], text=True, stderr=subprocess.PIPE, timeout=60
    ).strip()


def require_source(root: Path, revision: str, profile: Record, upload: bool) -> None:
    pipeline.checked_revision(revision)
    require(root.resolve() == ROOT.resolve(), "planning receiver root differs")
    for module, path in (
        (sys.modules[__name__], CODE[0]),
        (pub, "tools/hf-release/publisher.py"),
        (pipeline, "tools/hf-release/pipeline.py"),
        (replay, "scripts/publish_limma_replay_evidence.py"),
        (gate, "scripts/publisher_strict_gate.py"),
        (batch, "scripts/rare_disease_batch.py"),
        (cohort_inputs, "scripts/cohort_input_inventory.py"),
        (orchestration, "scripts/studies_orchestrator.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, path),
            "planning receiver imported unreviewed code",
        )
    require(
        os.environ.get("GITHUB_ACTIONS") == "true"
        and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
        and os.environ.get("RUNNER_OS") == "Linux"
        and os.environ.get("GITHUB_REPOSITORY") == gate.REPOSITORY
        and os.environ.get("GITHUB_REPOSITORY_ID") == str(gate.REPOSITORY_ID),
        "planning preservation requires the repository hosted runner",
    )
    repository = read_api("")
    require(
        repository.get("id") == gate.REPOSITORY_ID
        and repository.get("full_name") == gate.REPOSITORY
        and repository.get("private") is False,
        "source repository is not public",
    )
    require(git(root, "rev-parse", "HEAD") == revision, "publisher source differs")
    paths = sorted(
        set(
            (
                *CODE,
                *batch.CODE_PATHS,
                *batch.ENVIRONMENT_PATHS,
                PROFILE,
                *CATALOGUE_REVIEWS,
                *(path for path, _ in CATALOGUE_REVIEWS.values()),
                profile["review"]["path"],
                *profile["source_paths"],
                *profile["notice_paths"],
            )
        )
    )
    git(root, "ls-files", "--error-unmatch", "--", *paths)
    git(root, "diff", "--quiet", "HEAD", "--")
    review_raw = pub.local_path(root, profile["review"]["path"]).read_bytes()
    require(digest(review_raw) == profile["review"]["sha256"], "planning review changed")
    review = document(review_raw)
    require(
        review.get("status") == "approved_public_metadata_profile"
        and review.get("profile_id") == PROFILE_ID
        and review.get("scope") == "public_planning_only"
        and review.get("reviewed_members") == len(profile["artifact_members"]),
        "public planning review is not accepted",
    )
    contract = review["preservation_contract"]
    require(
        set(profile["artifact_members"])
        == set(review["future_run_profile"]["allowed_archive_member_paths"])
        == {row["path"] for row in contract["original_member_records"]}
        and set(profile["source_paths"]) == {row["path"] for row in contract["source_files"]}
        and set(profile["notice_paths"]) == {row["path"] for row in contract["required_notices"]}
        and set(profile["permitted_control_paths"]) == set(review["permitted_control_paths"]),
        "profile differs from independently reviewed finite scope",
    )
    seed = profile["seed"]
    approved = review["seed"]
    require(
        all(
            seed[key] == approved[key]
            for key in ("run_id", "run_attempt", "source_revision", "artifact_id", "artifact_name")
        )
        and seed["size_bytes"] == approved["archive_bytes"]
        and seed["sha256"] == approved["archive_sha256"]
        and seed["output_manifest_sha256"] == approved["output_manifest"]["sha256"],
        "seed differs from independently reviewed identity",
    )
    if upload:
        gate.require_context(revision)
        gate.require_current_source(revision, time.monotonic() + 30)


def read_api(path: str) -> Record:
    endpoint = f"repos/{gate.REPOSITORY}" + ("/" + path if path else "")
    raw = subprocess.check_output(
        ["gh", "api", endpoint],
        stderr=subprocess.PIPE,
        timeout=30,
    )
    return document(raw)


def read_attempt(run_id: int, attempt: int) -> Record:
    row = read_api(f"actions/runs/{run_id}/attempts/{attempt}")
    require(
        type(row.get("id")) is int
        and row["id"] == run_id
        and type(row.get("run_attempt")) is int
        and row["run_attempt"] == attempt,
        "planning run or attempt differs from the request",
    )
    return row


def successful_attempt(value: Record, profile: Record) -> bool:
    """Validate each eligible producer before deciding whether to include it."""
    require(
        type(value.get("id")) is int
        and value["id"] >= profile["discovery"]["minimum_run_id"]
        and type(value.get("run_attempt")) is int
        and 0 < value["run_attempt"] <= 100,
        "invalid planning run identity",
    )
    expected = {
        "workflow_id": WORKFLOW_ID,
        "path": WORKFLOW_PATH,
        "event": "workflow_dispatch",
        "head_branch": "main",
    }
    require(
        type(value.get("workflow_id")) is int
        and all(value.get(key) == wanted for key, wanted in expected.items()),
        "planning producer differs from the trusted workflow",
    )
    pipeline.checked_revision(value.get("head_sha"))
    for key in ("repository", "head_repository"):
        item = value.get(key)
        require(
            is_record(item)
            and type(item.get("id")) is int
            and item["id"] == gate.REPOSITORY_ID
            and item.get("full_name") == gate.REPOSITORY
            and item.get("private") is False,
            "planning producer repository differs",
        )
    return successful_status(value)


def successful_status(value: Record) -> bool:
    """Apply the same outcome contract to discovery and frozen exclusions."""
    status, conclusion = value.get("status"), value.get("conclusion")
    if status == "completed":
        require(
            conclusion
            in (
                "success",
                "failure",
                "timed_out",
                "cancelled",
                "neutral",
                "skipped",
                "stale",
                "action_required",
                "startup_failure",
            ),
            "missing or unknown planning conclusion",
        )
        return conclusion == "success"
    require(
        status in ("queued", "in_progress", "requested", "waiting", "pending")
        and "conclusion" in value
        and conclusion is None,
        "missing or inconsistent planning status",
    )
    return False


def validate_run(value: Record, profile: Record) -> Record:
    require(successful_attempt(value, profile), "planning producer is not a successful trusted run")
    return value


def discover_runs(profile: Record, *, exclusions: list[Record] | None = None) -> list[Record]:
    discovery = profile["discovery"]
    query = urlencode(
        {
            "branch": "main",
            "event": "workflow_dispatch",
            "created": ">=" + discovery["created_since"],
            "per_page": 100,
        }
    )
    listing = read_api(f"actions/workflows/{WORKFLOW_ID}/runs?{query}")
    message = "planning discovery is empty, incomplete or exceeds its reviewed bound"
    rows = pipeline.records(
        bounded_list(listing.get("workflow_runs"), discovery["max_runs"], message)
    )
    count = listing.get("total_count")
    require(type(count) is int and len(rows) == count, message)
    selected: list[Record] = []
    seen: set[int] = set()
    attempts = 0
    for row in rows:
        require(
            type(row.get("id")) is int
            and type(row.get("run_attempt")) is int
            and 0 < row["run_attempt"] <= 100
            and row["id"] not in seen,
            "malformed or duplicate planning discovery record",
        )
        seen.add(row["id"])
        if row["id"] < discovery["minimum_run_id"]:
            continue
        attempts += row["run_attempt"]
        require(attempts <= discovery["max_runs"], "planning attempts exceed the reviewed bound")
        candidates = [
            read_attempt(row["id"], attempt) for attempt in range(1, row["run_attempt"])
        ] + [row]
        for candidate in candidates:
            require(
                candidate.get("head_sha") == row.get("head_sha"),
                "planning attempts disagree on the source revision",
            )
            if successful_attempt(candidate, profile):
                selected.append(candidate)
            elif exclusions is not None:
                exclusions.append(
                    {
                        "run_id": candidate.get("id"),
                        "run_attempt": candidate.get("run_attempt"),
                        "reason": "producer_not_completed_successfully",
                        "status": candidate.get("status"),
                        "conclusion": candidate.get("conclusion"),
                    }
                )
    require(
        any(
            (row["id"], row["run_attempt"])
            == (profile["seed"]["run_id"], profile["seed"]["run_attempt"])
            for row in selected
        ),
        "reviewed seed attempt is absent",
    )
    return sorted(selected, key=lambda row: (row["id"], row["run_attempt"]))


def validate_seed(source: Record, profile: Record) -> None:
    seed = profile["seed"]
    if (source["run_id"], source["run_attempt"]) == (seed["run_id"], seed["run_attempt"]):
        require(
            all(
                source[key] == seed[key]
                for key in (
                    "run_id",
                    "run_attempt",
                    "artifact_id",
                    "artifact_name",
                    "size_bytes",
                    "sha256",
                )
            )
            and source["head_revision"] == seed["source_revision"],
            "reviewed seed artifact changed",
        )


def source_artifact(run: Record, profile: Record) -> Record:
    validate_run(run, profile)
    name = f"rare-disease-plan-{run['id']}-{run['run_attempt']}"
    listing = read_api(f"actions/runs/{run['id']}/artifacts?per_page=100")
    message = "planning artifact inventory is incomplete"
    rows = pipeline.records(bounded_list(listing.get("artifacts"), 100, message, minimum=0))
    count = listing.get("total_count")
    require(
        type(count) is int
        and len(rows) == count
        and all(isinstance(row.get("name"), str) and row["name"].strip() for row in rows),
        message,
    )
    matches = [row for row in rows if row["name"] == name]
    if not matches:
        raise ProviderUnavailable("planning artifact unavailable")
    require(len(matches) == 1, "planning artifact duplicated")
    artifact = matches[0]
    require(
        type(artifact.get("id")) is int
        and artifact["id"] > 0
        and type(artifact.get("size_in_bytes")) is int
        and 0 < artifact["size_in_bytes"] <= MAX_ARCHIVE
        and isinstance(artifact.get("digest"), str)
        and bool(re.fullmatch(r"sha256:[0-9a-f]{64}", artifact["digest"])),
        "planning artifact lacks a bounded immutable identity",
    )
    source: Record = {
        "artifact_id": artifact["id"],
        "artifact_name": name,
        "repository": gate.REPOSITORY,
        "repository_id": gate.REPOSITORY_ID,
        "run_id": run["id"],
        "run_attempt": run["run_attempt"],
        "head_revision": run["head_sha"],
        "checkout_revision": run["head_sha"],
        "source_path": "artifact.zip",
        "size_bytes": artifact["size_in_bytes"],
        "sha256": artifact["digest"][7:],
        "zip_members": {},
    }
    validate_seed(source, profile)
    if artifact.get("expired") is True:
        binding = artifact.get("workflow_run")
        expected = {
            "id": source["run_id"],
            "repository_id": gate.REPOSITORY_ID,
            "head_repository_id": gate.REPOSITORY_ID,
            "head_sha": source["head_revision"],
        }
        require(
            is_record(binding)
            and all(
                type(binding.get(key)) is type(value) and binding[key] == value
                for key, value in expected.items()
            ),
            "expired provider origin differs",
        )
        raise ProviderUnavailable("planning artifact expired", source)
    replay.validate_provider(artifact, cast(replay.Artifact, source))
    return source


def extract_archive(archive: Path, bundle: Path, source: Record, profile: Record) -> None:
    require(not bundle.exists(), "planning extraction already exists")
    with zipfile.ZipFile(archive) as zipped:
        members = zipped.infolist()
        names = [member.filename for member in members]
        require(
            len(members) == len(profile["artifact_members"])
            and len(set(name.casefold() for name in names)) == len(names)
            and set(names) == set(profile["artifact_members"]),
            "planning archive member inventory differs",
        )
        total = 0
        for member in members:
            pub.relative_path(member.filename)
            require(
                member.orig_filename == member.filename
                and not member.is_dir()
                and not member.flag_bits & 1
                and stat.S_IFMT(member.external_attr >> 16) in (0, stat.S_IFREG)
                and 0 <= member.file_size <= MAX_MEMBER,
                "planning archive has an unsupported member",
            )
            total += member.file_size
        require(0 < total <= MAX_UNPACKED, "planning archive expanded size exceeds bound")
        source["zip_members"] = {item.filename: item.file_size for item in members}
        replay.validate_archive(archive, cast(replay.Artifact, source))
        bundle.mkdir()
        for member in members:
            path = pub.local_path(bundle, member.filename)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(zipped.read(member))


def successor_catalogue(paths: set[str], profile: Record) -> str | None:
    candidates = (paths & CATALOGUE_REVIEWS.keys()) - set(profile["source_paths"])
    require(len(candidates) <= 1, "mixed catalogue amendment profiles")
    return next(iter(candidates), None)


def catalogue_amendment(profile: Record, successor: str) -> Record:
    """Bind a reviewed successor without changing the original planning profile."""
    path, checksum = CATALOGUE_REVIEWS[successor]
    raw = pub.local_path(ROOT, path).read_bytes()
    require(digest(raw) == checksum, "catalogue amendment changed")
    review = document(raw)
    require(
        digest(canonical(profile)) == review["base_profile_canonical_sha256"],
        "catalogue amendment belongs to a different profile",
    )
    return review


def source_pins(frozen: Record, manifest: Record, profile: Record) -> dict[str, Record]:
    pins: dict[str, Record] = {}
    for rows, size_key in (
        (frozen["source_files"], "bytes"),
        (manifest["code"]["files"], "size_bytes"),
    ):
        items = bounded_list(rows, MAX_MEMBERS, "invalid frozen source inventory")
        for row in pipeline.records(items):
            name = str(pub.relative_path(row.get("path")))
            checksum = pipeline.hex_value(row.get("sha256"), 64)
            size = row.get(size_key)
            require(
                type(size) is int and 0 <= size <= MAX_MEMBER,
                "frozen source exceeds metadata bound",
            )
            item: Record = {"size_bytes": size, "sha256": checksum}
            require(name not in pins or pins[name] == item, "conflicting frozen source identity")
            pins[name] = item
    expected = set(profile["source_paths"])
    successor = successor_catalogue(set(pins), profile)
    if successor is not None:
        review = catalogue_amendment(profile, successor)
        require(
            all(pins.get(path) == item for path, item in review["required_pins"].items()),
            "catalogue or associated control bytes differ from the amendment",
        )
        expected.remove(review["supersedes_path"])
        expected.add(successor)
    require(set(pins) == expected, "frozen source profile changed")
    require(
        sum(item["size_bytes"] for item in pins.values()) <= MAX_SOURCE,
        "frozen source inventory exceeds bound",
    )
    return dict(sorted(pins.items()))


def validate_bundle(
    bundle: Path, source: Record, profile: Record, *, projection_root: Path = ROOT
) -> tuple[Record, Record]:
    run_dir = bundle / "rare-disease-plan"
    candidate = read_json(pub.local_path(run_dir, "output-manifest.json"))
    require(candidate.get("mode") == "dry-run", "only public dry runs may be preserved")
    manifest = batch.verify_run(run_dir, projection_root=projection_root)
    frozen = read_json(pub.local_path(run_dir, "frozen-inventory.json"))
    graph = read_json(pub.local_path(run_dir, "graph.json"))
    require(
        manifest["run_id"] == f"rd-plan-{source['run_id']}-{source['run_attempt']}"
        and manifest["code"]["revision"] == source["head_revision"]
        and frozen["source_revision"] == source["head_revision"]
        and manifest["code"]["dirty"] is False
        and frozen["source_tree_dirty"] is False
        and graph["scope"] == "public_catalogue_binding"
        and graph["samples"] == []
        and graph["typed_graph"]["scope"] == "public_metadata"
        and frozen["publication_enabled"] is False
        and frozen["scientific_promotion"] is False,
        "planning bundle has different source or non-public scope",
    )
    source_pins(frozen, manifest, profile)
    manifest_raw = pub.local_path(run_dir, "output-manifest.json").read_bytes()
    if (source["run_id"], source["run_attempt"]) == (
        profile["seed"]["run_id"],
        profile["seed"]["run_attempt"],
    ):
        require(
            digest(manifest_raw) == profile["seed"]["output_manifest_sha256"],
            "reviewed seed output manifest changed",
        )
    inventory_path = pub.local_path(bundle, "rare-disease-hub-inventory.json")
    inventory = read_json(inventory_path)
    whole_path = pub.local_path(bundle, "rare-disease-hub-inventory.json.whole-release.json")
    read_json(whole_path)
    require(
        digest(inventory_path.read_bytes()) == frozen["inventory_receipt_sha256"]
        and inventory["whole_release_receipt_sha256"] == digest(whole_path.read_bytes())
        and inventory["source_revision"] == source["head_revision"],
        "planning outer inventory binding differs",
    )
    pipeline.checked_revision(inventory["hub_revision"])
    expected_index: Record = {
        "schema_version": 1,
        "record_type": "rare_disease_batch_index",
        "scope": "derived locator index; held runs cannot supply inference inputs",
        "runs": [
            {
                "run_id": manifest["run_id"],
                "manifest_sha256": digest(manifest_raw),
                "manifest_path": "rare-disease-plan/output-manifest.json",
                "graph_revision": manifest["graph_revision"],
                "status": manifest["status"],
                "eligible_studies": [],
                "held_or_failed_studies": len(manifest["studies"]),
            }
        ],
    }
    require(
        read_json(pub.local_path(bundle, "rare-disease-summary-index.json")) == expected_index,
        "planning outer index differs",
    )
    return manifest, frozen


def validate_inventories(checkout: Path, bundle: Path, frozen: Record) -> Record:
    """Receive closed transport metadata through the existing pure validators."""
    inventory = read_json(bundle / "rare-disease-hub-inventory.json")
    whole = read_json(bundle / "rare-disease-hub-inventory.json.whole-release.json")
    keys = {
        "schema_version",
        "record_type",
        "command",
        "status",
        "source_revision",
        "plan_sha256",
        "hub_revision",
        "releases",
        "known_outputs",
    }
    if "hub_revision_retry" in whole:
        retry = whole["hub_revision_retry"]
        require(
            is_record(retry)
            and set(retry) == {"http_status", "wait_seconds"}
            and type(retry["http_status"]) is int
            and retry["http_status"] == 429
            and type(retry["wait_seconds"]) is int
            and 1 <= retry["wait_seconds"] <= 301,
            "invalid inventory revision retry",
        )
        keys.add("hub_revision_retry")
    require(
        set(whole) == keys
        and whole["schema_version"] == 1
        and whole["record_type"] == "pipeline_inventory"
        and whole["command"] == "inventory-inputs"
        and whole["status"] in {"complete", "failed"},
        "whole-release receipt contains unreviewed fields",
    )
    require(
        canonical(inventory)
        == canonical(
            {
                **whole,
                "cohort_inputs": inventory.get("cohort_inputs"),
                "whole_release_receipt_sha256": digest(
                    (bundle / "rare-disease-hub-inventory.json.whole-release.json").read_bytes()
                ),
            }
        ),
        "combined inventory contains unreviewed fields",
    )
    plan = pipeline.read_plan(checkout, orchestration.PLAN)
    require(
        whole["source_revision"] == frozen["source_revision"]
        and whole["plan_sha256"] == plan.sha256,
        "inventory source differs",
    )
    hub = pipeline.checked_revision(whole["hub_revision"])
    releases = {
        release.id: release for release in plan.releases if release.id in frozen["releases"]
    }
    rows = pipeline.records(whole["releases"])
    require(
        len(rows) == len(releases) and {row.get("release_id") for row in rows} == set(releases),
        "whole-release selection differs",
    )
    for row in rows:
        release = releases[row["release_id"]]
        if row.get("status") == "remote_verified":
            expected = pipeline.input_receipt(
                plan, release, release.revision or hub, frozen["source_revision"]
            )
            require(
                row == {**expected, "remote_objects": row.get("remote_objects")},
                "input receipt has unreviewed fields",
            )
            cohort_inputs.verify_observations(
                row["remote_objects"],
                pipeline.expectations(plan, release, checkout / "unused-source-cache"),
            )
        else:
            require(
                set(row)
                == {"release_id", "status", "failure_type"}
                | ({"http_status"} if "http_status" in row else set())
                and row.get("status") in {"unavailable", "failed"}
                and bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,127}", row.get("failure_type", "")))
                and (
                    "http_status" not in row
                    or type(row["http_status"]) is int
                    and 100 <= row["http_status"] <= 599
                ),
                "invalid whole-release failure",
            )
    outputs = pipeline.records(whole["known_outputs"])
    require(len(outputs) <= 100, "known-output inventory exceeds bound")
    for row in outputs:
        require(
            set(row)
            == {
                "analysis_id",
                "hub_revision",
                "manifest_sha256",
                "source_revision",
                "run_id",
                "status",
                "prefix",
                "plan_sha256",
                "input_receipts_sha256",
                "completion_eligible",
                "outcome",
            }
            and row["status"] == "published_verified"
            and type(row["completion_eligible"]) is bool
            and row["outcome"] == ("complete" if row["completion_eligible"] else "failed")
            and isinstance(row["run_id"], str)
            and bool(re.fullmatch(r"sha256:[0-9a-f]{64}", row["run_id"])),
            "known output contains unreviewed fields",
        )
        for key in ("analysis_id", "manifest_sha256", "plan_sha256", "input_receipts_sha256"):
            pipeline.hex_value(row[key], 64)
        for key in ("hub_revision", "source_revision"):
            pipeline.checked_revision(row[key])
        require(
            row["prefix"] == f"gold/experiments/{plan.value['experiment_id']}/{row['analysis_id']}",
            "known output path differs",
        )
    sources = {
        row["accession"]: row["disposition"]["originals"]["release_id"] for row in frozen["cohorts"]
    }
    selected = cohort_inputs.plan_selections(plan, hub, sources)
    observed = cohort_inputs.verify_selected_receipts(
        selected, hub, inventory["cohort_inputs"], source_revision=frozen["source_revision"]
    )
    for row in observed.values():
        if row["status"] == "cohort_verified":
            provenance = document(row["provenance"]["content"].encode())
            require(
                set(provenance)
                == {
                    "schema_version",
                    "source_repository",
                    "source_revision",
                    "source_commit_url",
                    "release_id",
                    "manifest_sha256",
                    "publisher_sha256",
                    "objects",
                    "note",
                }
                and provenance["note"]
                == (
                    "Original source archives remain byte-identical; this provenance records "
                    "publication, not scientific admission. Its own hash is recorded by the "
                    "external publication receipt."
                ),
                "provenance contains unreviewed fields",
            )
    return observed


def verify_canonical_run(checkout: Path, work: Path, frozen: Record, manifest: Record) -> None:
    """Regenerate held planning outputs using current code and historical data.

    The no-inventory template uses the original checkout guard unchanged. Only
    already-validated observation fields are then composed with its pure helpers.
    No historical module is loaded, and no native/scientific adapter can run.
    """
    bundle = work / "bundle"
    generated = work / "canonical"
    catalogue = pub.local_path(checkout, frozen["catalogue"]["path"])
    orchestration.run(
        checkout,
        generated,
        mode="dry-run",
        catalogue=catalogue,
        catalogue_sha256=frozen["catalogue"]["sha256"],
    )
    template = batch.finalize_orchestration(checkout, generated, manifest["run_id"])

    def replace_generated(name: str, value: Record) -> None:
        (generated / name).unlink()
        batch.write_json(generated, name, value)

    expected = read_json(generated / "frozen-inventory.json")
    observed = validate_inventories(checkout, bundle, expected)
    inventory_path = bundle / "rare-disease-hub-inventory.json"
    inventory = read_json(inventory_path)
    expected.update(
        arrivals=orchestration.arrival_states(checkout, expected["releases"], inventory_path),
        cohort_inventory={
            key: inventory[key] for key in ("source_revision", "hub_revision", "cohort_inputs")
        },
        cohort_arrivals=observed,
        inventory_receipt_sha256=digest(inventory_path.read_bytes()),
    )
    expected["freeze_id"] = orchestration.pipeline.digest(
        orchestration.pipeline.canonical(
            {key: value for key, value in expected.items() if key != "freeze_id"}
        )
    )
    require(expected == frozen, "frozen content differs from canonical public planning")
    replace_generated("frozen-inventory.json", expected)
    qc = read_json(generated / "preprocessing.json")
    benchmark = read_json(generated / "benchmark.json")
    results: Record = {}
    for track in orchestration.STUDIES:
        inputs = orchestration.study_inputs(expected, track, qc, benchmark)
        replace_generated(f"{track}.inputs.json", inputs)
        results[track] = orchestration.disposition(expected, inputs, results)
        replace_generated(f"{track}.receipt.json", results[track])
    summary = read_json(generated / "run.json")
    summary.update(freeze_id=expected["freeze_id"], studies=results)
    replace_generated("run.json", summary)
    for study in template["studies"]:
        identity = study["study_id"]
        track = next((key for key, ids in orchestration.STUDIES.items() if identity in ids), None)
        reasons = list(expected["evidence_designs"][identity]["reasons"])
        reasons.extend(
            results[track]["reason_codes"]
            if track
            else ["prerequisite_or_optional_stage_without_current_empirical_consumer"]
        )
        study["reasons"] = sorted(set(reasons))
    result = read_json(generated / "result.json")
    result["studies"] = template["studies"]
    replace_generated("result.json", result)
    template["orchestration"]["freeze_id"] = expected["freeze_id"]
    (generated / "output-manifest.json").unlink()
    batch.finish_manifest(
        generated,
        {
            key: value
            for key, value in template.items()
            if key not in {"schema_version", "record_type", "objects"}
        },
        projection_root=checkout,
    )
    actual = bundle / "rare-disease-plan"
    expected_paths = {
        path.relative_to(generated).as_posix() for path in generated.rglob("*") if path.is_file()
    }
    require(
        expected_paths
        == {path.relative_to(actual).as_posix() for path in actual.rglob("*") if path.is_file()},
        "canonical planning member inventory differs",
    )
    require(
        all(
            (generated / name).read_bytes() == (actual / name).read_bytes()
            for name in expected_paths
        ),
        "planning output differs from canonical bytes",
    )


def reviewed_contract(root: Path, profile: Record) -> Record:
    raw = pub.local_path(root, profile["review"]["path"]).read_bytes()
    require(digest(raw) == profile["review"]["sha256"], "independent review changed")
    return cast(Record, document(raw)["preservation_contract"])


def mutable_code_path(name: str) -> bool:
    return (name.startswith("scripts/") and name.endswith((".py", ".R"))) or name in {
        ".github/workflows/rare-disease-orchestration.yml",
        "tools/hf-release/pipeline.py",
        "tools/hf-release/publisher.py",
        "tools/hf-release/pyproject.toml",
        "tools/hf-release/uv.lock",
    }


@contextmanager
def producer_checkout(root: Path, work: Path, source: Record) -> Generator[Path, None, None]:
    """Use the verified producer revision as data only, including during readback."""
    revision = pipeline.checked_revision(source["head_revision"])
    git(root, "merge-base", "--is-ancestor", revision, "HEAD")
    checkout = work / "producer-source"
    git(root, "worktree", "add", "--detach", str(checkout), revision)
    try:
        yield checkout
    finally:
        git(root, "worktree", "remove", "--force", str(checkout))


def receive_source(root: Path, work: Path, source: Record, profile: Record) -> list[Record]:
    with producer_checkout(root, work, source) as checkout:
        manifest, frozen = validate_bundle(
            work / "bundle", source, profile, projection_root=checkout
        )
        require(
            batch.source_identity(checkout) == manifest["code"],
            "recorded producer code differs from its canonical Git source",
        )
        pins = source_pins(frozen, manifest, profile)
        contract = reviewed_contract(root, profile)
        approved = {
            row["path"]: {"size_bytes": row["bytes"], "sha256": row["sha256"]}
            for row in contract["source_files"] + contract["required_notices"]
        }

        successor = successor_catalogue(set(pins), profile)
        if successor is not None:
            review = catalogue_amendment(profile, successor)
            require(
                approved.pop(review["supersedes_path"]) == review["previous_identity"],
                "catalogue amendment predecessor changed",
            )
            approved[successor] = review["required_pins"][successor]

        def receive(name: str) -> tuple[str, bytes, Record]:
            path = pub.local_path(checkout, name)
            require(path.is_file() and not path.is_symlink(), "source member is not regular")
            with path.open("rb") as handle:
                raw = handle.read(MAX_MEMBER + 1)
            require(len(raw) <= MAX_MEMBER, "source member exceeds bound")
            item = {"path": name, "size_bytes": len(raw), "sha256": digest(raw)}
            if not mutable_code_path(name) and name not in profile["permitted_control_paths"]:
                require(
                    {"size_bytes": len(raw), "sha256": item["sha256"]} == approved[name],
                    "public data or rights bytes need a new profile review",
                )
            if name in pins:
                require(
                    {"size_bytes": len(raw), "sha256": item["sha256"]} == pins[name],
                    "frozen source bytes differ",
                )
            return name, raw, item

        names = sorted(set(pins) | set(profile["notice_paths"]))
        with ThreadPoolExecutor(max_workers=WORKERS) as executor:
            received = list(executor.map(receive, names))
        require(
            sum(len(raw) for _, raw, _ in received) <= MAX_SOURCE,
            "source and attribution companion exceeds bound",
        )
        verify_canonical_run(checkout, work, frozen, manifest)
        with zipfile.ZipFile(work / "source-context.zip", "x", zipfile.ZIP_STORED) as archive:
            for name, raw, _ in received:
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(info, raw)
        return [item for _, _, item in received]


def target(api: Any) -> str:
    info = api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(
        info.private is False, "planning preservation destination is not the existing public Hub"
    )
    return pipeline.checked_revision(info.sha)


def verify_source_archive(archive: Path, expected: list[Record]) -> None:
    """Read every original source/notice byte, including LFS-backed ZIP contents."""
    require(
        archive.is_file()
        and not archive.is_symlink()
        and archive.stat().st_size <= MAX_SOURCE + 65536,
        "source companion exceeds bound",
    )
    with zipfile.ZipFile(archive) as zipped:
        rows = zipped.infolist()
        require(
            len(rows) == len(expected)
            and {row.filename for row in rows} == {row["path"] for row in expected},
            "retained source inventory differs",
        )
        pins = {row["path"]: row for row in expected}
        for row in rows:
            pin = pins[row.filename]
            require(
                row.orig_filename == row.filename
                and not row.is_dir()
                and not row.flag_bits & 1
                and row.file_size == pin["size_bytes"]
                and 0 <= row.file_size <= MAX_MEMBER
                and stat.S_IFMT(row.external_attr >> 16) == stat.S_IFREG,
                "retained source member differs",
            )
            require(digest(zipped.read(row)) == pin["sha256"], "retained source bytes differ")


def bound_hub_file(
    api: Any, revision: str, path: str, limit: int, *, expected_size: int | None = None
) -> None:
    from huggingface_hub.hf_api import RepoFile

    infos = api.get_paths_info(pub.HUB_REPOSITORY, [path], repo_type="dataset", revision=revision)
    require(
        len(infos) == 1
        and isinstance(infos[0], RepoFile)
        and infos[0].path == path
        and type(infos[0].size) is int
        and 0 <= infos[0].size <= limit
        and (expected_size is None or infos[0].size == expected_size),
        "retained file metadata exceeds its immutable receiving bound",
    )


def retained_source(
    api: Any, hub_revision: str, run: Record, profile: Record, profile_raw: bytes
) -> Record | None:
    """Recover an already preserved identity; provider freshness remains held."""
    prefix = f"evidence/rare-disease/{run['id']}-{run['run_attempt']}"
    if not api.get_paths_info(
        pub.HUB_REPOSITORY, [prefix], repo_type="dataset", revision=hub_revision
    ):
        return None
    paths: list[str] = []
    for item in api.list_repo_tree(
        pub.HUB_REPOSITORY,
        path_in_repo=prefix,
        recursive=True,
        repo_type="dataset",
        revision=hub_revision,
    ):
        require(len(paths) < 500, "retained planning inventory exceeds bound")
        paths.append(item.path)
    pattern = re.compile(
        re.escape(prefix) + r"/([0-9a-f]{64})/preservation/([0-9a-f]{40})/verification.json"
    )
    matches = sorted(path for path in paths if pattern.fullmatch(path))
    require(
        bool(matches)
        and len({cast(re.Match[str], pattern.fullmatch(path)).group(1) for path in matches}) == 1,
        "retained planning identity is missing or ambiguous",
    )
    path = matches[-1]
    bound_hub_file(api, hub_revision, path, MAX_MEMBER)
    retained = read_json(pub.public_download(pub.HUB_REPOSITORY, path, hub_revision))
    match = cast(re.Match[str], pattern.fullmatch(path))
    require(
        retained.get("profile_id") == PROFILE_ID
        and retained.get("profile_sha256") == digest(profile_raw)
        and retained.get("scope") == "public_planning_only"
        and retained.get("scientific_admission") is False
        and retained.get("publisher_revision") == match.group(2),
        "retained planning authority differs",
    )
    git(ROOT, "merge-base", "--is-ancestor", retained["publisher_revision"], "HEAD")
    source = retained["source_artifact"]
    require(
        source.get("repository") == gate.REPOSITORY
        and source.get("repository_id") == gate.REPOSITORY_ID
        and source.get("run_id") == run["id"]
        and source.get("run_attempt") == run["run_attempt"]
        and source.get("head_revision") == run["head_sha"]
        and source.get("checkout_revision") == run["head_sha"]
        and source.get("sha256") == match.group(1)
        and source.get("artifact_name") == f"rare-disease-plan-{run['id']}-{run['run_attempt']}"
        and type(source.get("artifact_id")) is int
        and source["artifact_id"] > 0
        and type(source.get("size_bytes")) is int
        and 0 < source["size_bytes"] <= MAX_ARCHIVE,
        "retained provider identity differs",
    )
    require(
        set(source)
        == {
            "repository",
            "repository_id",
            "run_id",
            "run_attempt",
            "head_revision",
            "checkout_revision",
            "sha256",
            "artifact_name",
            "artifact_id",
            "size_bytes",
            "source_path",
            "zip_members",
        }
        and source["source_path"] == "artifact.zip",
        "retained source has unreviewed fields",
    )
    validate_seed(source, profile)
    archived = f"{prefix}/{source['sha256']}"
    bound_hub_file(
        api,
        hub_revision,
        archived + "/artifact.zip",
        MAX_ARCHIVE,
        expected_size=source["size_bytes"],
    )
    bound_hub_file(api, hub_revision, archived + "/source-context.zip", MAX_SOURCE + 65536)
    return cast(Record, source)


def receive_run(
    root: Path,
    work: Path,
    source: Record,
    profile: Record,
    revision: str,
    profile_raw: bytes,
    *,
    retained_revision: str | None = None,
) -> tuple[list[pub.Payload], Record]:
    work.mkdir()
    archive = work / "artifact.zip"
    if retained_revision is None:
        replay.download_artifact(cast(replay.Artifact, source), archive)
    else:
        prefix = (
            f"evidence/rare-disease/{source['run_id']}-{source['run_attempt']}/{source['sha256']}"
        )
        cached = pub.public_download(
            pub.HUB_REPOSITORY, prefix + "/artifact.zip", retained_revision
        )
        require(cached.stat().st_size == source["size_bytes"], "retained archive size differs")
        shutil.copyfile(cached, archive)
    pub.verify_file(
        archive,
        {
            "path_in_repo": "artifact.zip",
            "redistribution_basis": profile["redistribution_basis"],
            "size_bytes": source["size_bytes"],
            "sha256": source["sha256"],
        },
    )
    bundle = work / "bundle"
    extract_archive(archive, bundle, source, profile)
    if read_json(bundle / "rare-disease-plan/output-manifest.json").get("mode") in {
        "private-status",
        "private-replay",
    }:
        raise PlanningHeld("producer_mode_outside_public_planning_profile")
    source_files = receive_source(root, work, source, profile)
    members = [
        {
            "path": name,
            "size_bytes": pub.local_path(bundle, name).stat().st_size,
            "sha256": digest(pub.local_path(bundle, name).read_bytes()),
        }
        for name in sorted(profile["artifact_members"])
    ]
    if (source["run_id"], source["run_attempt"]) == (
        profile["seed"]["run_id"],
        profile["seed"]["run_attempt"],
    ):
        approved_members = [
            {"path": row["path"], "size_bytes": row["bytes"], "sha256": row["sha256"]}
            for row in reviewed_contract(root, profile)["original_member_records"]
        ]
        require(
            members == sorted(approved_members, key=lambda row: row["path"]),
            "reviewed seed member bytes changed",
        )
    prefix = f"evidence/rare-disease/{source['run_id']}-{source['run_attempt']}/{source['sha256']}"
    record: Record = {
        "schema_version": 1,
        "profile_id": PROFILE_ID,
        "profile_sha256": digest(profile_raw),
        "source_artifact": source,
        "producer_revision": source["head_revision"],
        "publisher_revision": revision,
        "output_manifest_sha256": digest(
            (bundle / "rare-disease-plan/output-manifest.json").read_bytes()
        ),
        "members": members,
        "source_files": source_files,
        "scope": "public_planning_only",
        "scientific_admission": False,
        "original_bytes_modified": False,
        "native_analysis_executed": False,
        "external_input_scope": "existing immutable Hub references; no new source acquisition",
        "redistribution_basis": profile["redistribution_basis"],
    }
    successor = successor_catalogue({row["path"] for row in source_files}, profile)
    if successor is not None:
        record["catalogue_amendment"] = catalogue_amendment(profile, successor)
    companion = work / "source-context.zip"
    if retained_revision is not None:
        cached = pub.public_download(
            pub.HUB_REPOSITORY, prefix + "/source-context.zip", retained_revision
        )
        verify_source_archive(cached, source_files)
        require(
            cached.stat().st_size == companion.stat().st_size
            and digest(cached.read_bytes()) == digest(companion.read_bytes()),
            "retained source companion bytes differ",
        )
    payloads = [
        pub.Payload(
            prefix + "/artifact.zip",
            archive,
            archive.stat().st_size,
            digest(archive.read_bytes()),
            None,
        ),
        pub.Payload(
            prefix + "/source-context.zip",
            companion,
            companion.stat().st_size,
            digest(companion.read_bytes()),
            None,
        ),
        pub.bytes_payload(
            prefix + "/preservation/" + revision + "/verification.json", canonical(record)
        ),
        pub.bytes_payload(prefix + "/preservation/" + revision + "/profile.json", profile_raw),
        pub.bytes_payload(
            prefix + "/preservation/" + revision + "/review.json",
            pub.local_path(root, profile["review"]["path"]).read_bytes(),
        ),
    ]
    return payloads, record


def payload_inventory(payloads: list[pub.Payload]) -> list[Record]:
    return [
        {"path_in_repo": item.path_in_repo, "size_bytes": item.size_bytes, "sha256": item.sha256}
        for item in payloads
    ]


def frozen_holds(
    expected: Record, selected: set[tuple[int, int]], discovery: Record
) -> tuple[Record, list[Record]]:
    """Retained bytes require an exact provider hold at the dry receipt's parent."""
    parent = pipeline.checked_revision(expected.get("hub_parent_commit"))
    message = "inconsistent dry selection, recoveries or exclusions"
    limit = discovery["max_runs"]
    exclusions = pipeline.records(
        bounded_list(expected.get("exclusions"), limit, message, minimum=0)
    )
    seen: set[tuple[int, int]] = set()
    required: Record = {}
    for row in exclusions:
        run_id, attempt = row.get("run_id"), row.get("run_attempt")
        require(
            type(run_id) is int
            and run_id >= discovery["minimum_run_id"]
            and type(attempt) is int
            and 0 < attempt <= 100,
            message,
        )
        identity = (row["run_id"], row["run_attempt"])
        require(identity not in seen, message)
        seen.add(identity)
        reason = row.get("reason")
        if reason == "producer_not_completed_successfully":
            require(identity not in selected and not successful_status(row), message)
        elif reason == "producer_mode_outside_public_planning_profile":
            require(
                identity not in selected and row.get("retention") == "not_permitted_by_profile",
                message,
            )
        else:
            require(
                reason == "provider_requalification_required"
                and row.get("failure_type")
                in ("ProviderUnavailable", "CalledProcessError", "TimeoutExpired"),
                message,
            )
            if identity in selected:
                require(row.get("retention") == "immutable_copy_available", message)
                required[f"{run_id}-{attempt}"] = {
                    "hub_revision": parent,
                    "provider_status": "requalification_required",
                }
            else:
                require(row.get("retention") == "unavailable", message)
    # Discovery enumerates every prior attempt, even for a successful retry.
    attempts = seen | selected
    require(
        len(attempts) <= limit
        and all(n == 1 or (run, n - 1) in attempts for run, n in attempts)
        and expected.get("retained_recoveries") == required
        and expected.get("coverage_complete") is (not exclusions),
        message,
    )
    return required, exclusions


def preserve(
    root: Path,
    work: Path,
    revision: str,
    upload: bool,
    receipt: Record,
    *,
    expected_dry_run: Path | None = None,
    read_client: Any = None,
    write_client: Any = None,
) -> None:
    receipt["failure_stage"] = "profile_validation"
    from huggingface_hub import HfApi

    raw_profile = pub.local_path(root, PROFILE).read_bytes()
    profile = read_profile(raw_profile)
    receipt["failure_stage"] = "source_validation"
    require_source(root, revision, profile, upload)
    receipt["failure_stage"] = "workspace_preflight"
    require(not work.exists() and not work.is_symlink(), "planning work already exists")
    require(not work.resolve().is_relative_to(root.resolve()), "planning work overlaps source")
    pub.local_path(work.absolute().parent, work.name)
    require(
        shutil.disk_usage(work.parent).free >= 4 * (MAX_UNPACKED + MAX_SOURCE),
        "insufficient temporary planning space",
    )
    receipt["failure_stage"] = "destination_preflight"
    reader = read_client if read_client is not None else HfApi(token=False)
    parent = target(reader)
    receipt["failure_stage"] = "run_selection"
    expected: Record | None = None
    exclusions: list[Record] = []
    recoveries: Record = {}
    if upload:
        require(expected_dry_run is not None, "upload requires exact successful dry receiving")
        expected = read_json(cast(Path, expected_dry_run))
        require(
            expected.get("status") == "dry_run_verified"
            and expected.get("source_revision") == revision
            and expected.get("profile_sha256") == digest(raw_profile),
            "dry receiving belongs to different source or profile",
        )
        discovery = profile["discovery"]
        sources = pipeline.records(
            bounded_list(expected.get("selection"), discovery["max_runs"], "invalid dry selection")
        )
        # Validate the complete frozen selection before reading any provider run.
        attempts: set[tuple[int, int]] = set()
        for item in sources:
            run_id, attempt = item.get("run_id"), item.get("run_attempt")
            require(
                type(run_id) is int
                and run_id >= discovery["minimum_run_id"]
                and type(attempt) is int
                and 0 < attempt <= 100
                and (run_id, attempt) not in attempts,
                "invalid dry selection",
            )
            attempts.add((item["run_id"], item["run_attempt"]))
        recoveries, exclusions = frozen_holds(expected, attempts, discovery)
        runs = [
            validate_run(
                read_attempt(source["run_id"], source["run_attempt"]),
                profile,
            )
            for source in sources
        ]
    else:
        runs = discover_runs(profile, exclusions=exclusions)
    receipt["failure_stage"] = "artifact_selection"
    selection: list[Record] = []
    for run in runs:
        key = f"{run['id']}-{run['run_attempt']}"
        if expected is not None and key in recoveries:
            source = retained_source(
                reader, recoveries[key]["hub_revision"], run, profile, raw_profile
            )
            require(source is not None, "frozen retained selection disappeared")
        else:
            try:
                source = source_artifact(run, profile)
            except (
                ProviderUnavailable,
                subprocess.CalledProcessError,
                subprocess.TimeoutExpired,
            ) as exc:
                if expected is not None:
                    raise
                source = retained_source(reader, parent, run, profile, raw_profile)
                if (
                    source is not None
                    and isinstance(exc, ProviderUnavailable)
                    and exc.source is not None
                ):
                    require(
                        {key: value for key, value in source.items() if key != "zip_members"}
                        == {
                            key: value for key, value in exc.source.items() if key != "zip_members"
                        },
                        "expired provider identity differs from immutable retention",
                    )
                exclusions.append(
                    {
                        "run_id": run["id"],
                        "run_attempt": run["run_attempt"],
                        "reason": "provider_requalification_required",
                        "failure_type": type(exc).__name__,
                        "retention": "immutable_copy_available" if source else "unavailable",
                    }
                )
                if source is None:
                    continue
                recoveries[key] = {
                    "hub_revision": parent,
                    "provider_status": "requalification_required",
                }
        selection.append(cast(Record, source))
    if expected is not None:
        require(
            [
                {key: value for key, value in row.items() if key != "zip_members"}
                for row in selection
            ]
            == [
                {key: value for key, value in row.items() if key != "zip_members"}
                for row in expected["selection"]
            ],
            "provider changed since dry receiving",
        )
    receipt["failure_stage"] = "workspace_preparation"
    work.mkdir(mode=0o700)
    payloads: list[pub.Payload] = []
    records: list[Record] = []
    completed = False
    try:
        receipt["failure_stage"] = "bundle_validation"
        received: list[Record] = []
        for source in selection:
            key = f"{source['run_id']}-{source['run_attempt']}"
            try:
                items, record = receive_run(
                    root,
                    work / str(source["artifact_id"]),
                    source,
                    profile,
                    revision,
                    raw_profile,
                    retained_revision=recoveries.get(key, {}).get("hub_revision"),
                )
            except PlanningHeld as exc:
                require(expected is None, "dry receiving changed producer mode")
                exclusions.append(
                    {
                        "run_id": source["run_id"],
                        "run_attempt": source["run_attempt"],
                        "reason": str(exc),
                        "retention": "not_permitted_by_profile",
                    }
                )
                continue
            payloads.extend(items)
            records.append(record)
            received.append(source)
        receipt["failure_stage"] = "selection_reconciliation"
        selection = received
        require(
            any(
                (row["run_id"], row["run_attempt"])
                == (profile["seed"]["run_id"], profile["seed"]["run_attempt"])
                for row in selection
            ),
            "reviewed seed lacks verified eligible retention",
        )
        objects = payload_inventory(payloads)
        receipt.update(
            schema_version=1,
            status="dry_run_verified",
            source_revision=revision,
            profile_sha256=digest(raw_profile),
            selection=selection,
            objects=objects,
            verified_runs=len(records),
            scientific_admission=False,
            scope="public_planning_only",
            original_bytes_modified=False,
            exclusions=exclusions,
            retained_recoveries=recoveries,
            coverage_complete=not exclusions,
            hub_parent_commit=parent,
        )
        if expected is not None:
            require(
                objects == expected["objects"] and selection == expected["selection"],
                "payloads changed since dry receiving",
            )
        if not upload or not payloads:
            completed = True
            return
        receipt["failure_stage"] = "publication_preflight"
        receipt["strict_gate"] = gate.wait_for_strict(revision)
        require_source(root, revision, profile, True)
        for source in selection:
            key = f"{source['run_id']}-{source['run_attempt']}"
            if key in recoveries:
                continue
            again_run = validate_run(
                read_attempt(source["run_id"], source["run_attempt"]),
                profile,
            )
            again = source_artifact(again_run, profile)
            require(
                {key: value for key, value in again.items() if key != "zip_members"}
                == {key: value for key, value in source.items() if key != "zip_members"},
                "provider changed before preservation",
            )
        receipt["failure_stage"] = "destination_reconciliation"
        writer = write_client if write_client is not None else HfApi()
        parent = target(writer)
        present = writer.get_paths_info(
            pub.HUB_REPOSITORY,
            [item.path_in_repo for item in payloads],
            repo_type="dataset",
            revision=parent,
        )
        present_paths = {item.path for item in present}
        existing = [item for item in payloads if item.path_in_repo in present_paths]
        if existing:
            pub.verify_remote(writer, pub.HUB_REPOSITORY, parent, existing)
        additions = [item for item in payloads if item.path_in_repo not in present_paths]
        receipt["failure_stage"] = "publication"
        if additions:
            receipt["strict_gate"] = gate.wait_for_strict(revision)
            require_source(root, revision, profile, True)
            pub.commit_verified_payloads(
                writer,
                pub.HUB_REPOSITORY,
                "rare-disease-planning-" + revision,
                parent,
                additions,
                payloads,
                receipt,
            )
        else:
            receipt.update(
                status="already_published_verified",
                hub_verified_revision=parent,
                remote_objects=pub.verify_remote(writer, pub.HUB_REPOSITORY, parent, payloads),
            )
        receipt["failure_stage"] = "immutable_readback"
        remote_revision = pipeline.checked_revision(
            receipt.get("hub_commit") or receipt.get("hub_verified_revision")
        )
        remote = work / "remote"
        remote.mkdir()
        downloaded: dict[str, Path] = {}
        for payload in payloads:
            cached = pub.public_download(pub.HUB_REPOSITORY, payload.path_in_repo, remote_revision)
            pub.verify_file(
                cached,
                {
                    "path_in_repo": payload.path_in_repo,
                    "redistribution_basis": profile["redistribution_basis"],
                    "size_bytes": payload.size_bytes,
                    "sha256": payload.sha256,
                },
            )
            downloaded[payload.path_in_repo] = cached
        for number, record in enumerate(records):
            source = record["source_artifact"]
            prefix = f"evidence/rare-disease/{source['run_id']}-{source['run_attempt']}/{source['sha256']}"
            cached = downloaded[prefix + "/artifact.zip"]
            require(
                cached.stat().st_size == source["size_bytes"]
                and digest(cached.read_bytes()) == source["sha256"],
                "preserved planning archive differs",
            )
            destination = remote / str(number)
            extract_archive(cached, destination, dict(source), profile)
            with producer_checkout(root, remote, source) as checkout:
                validate_bundle(destination, source, profile, projection_root=checkout)
            companion = downloaded[prefix + "/source-context.zip"]
            verify_source_archive(companion, record["source_files"])
        receipt["immutable_planning_readback"] = {
            "status": "verified",
            "hub_revision": remote_revision,
            "verified_runs": len(records),
            "scientific_admission": False,
            "verified_objects": len(downloaded),
        }
        completed = True
    finally:
        try:
            shutil.rmtree(work)
        except Exception:
            if not completed:
                receipt["prior_failure_stage"] = receipt["failure_stage"]
            receipt["failure_stage"] = "workspace_cleanup"
            raise
        if completed:
            receipt.pop("failure_stage", None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--expected-dry-run", type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    receipt: Record = {
        "schema_version": 1,
        "status": "failed",
        "source_revision": args.source_revision,
        "scientific_admission": False,
    }
    path = args.receipt.absolute()
    require(path.resolve() == path and not path.exists(), "receipt must be a new regular path")
    require(
        not path.is_relative_to(args.work.absolute()) and not path.is_relative_to(ROOT),
        "receipt overlaps source or ephemeral data",
    )
    try:
        preserve(
            ROOT,
            args.work.absolute(),
            args.source_revision,
            args.upload,
            receipt,
            expected_dry_run=args.expected_dry_run,
        )
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__)
        receipt.setdefault("failure_stage", "unclassified")
        return 1
    finally:
        pub.write_receipt(path, receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
