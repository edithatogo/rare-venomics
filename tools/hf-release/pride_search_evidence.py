"""Qualify one opaque PRIDE SEARCH object through the existing retained-artifact publisher."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path, PureWindowsPath
from typing import Any, cast
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit

import huggingface_hub.constants as hf_constants
import pipeline
import publisher as pub

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import acquisition_batch as acquisition  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402

DIRECTORY = "research/qualification/bronze-backup-reconciliation-2026-12-19"
CONTRACT_PATH = DIRECTORY + "/pride-search-selector-contract.json"
HISTORICAL_REVIEW = (
    "research/qualification/acquisition-admission-2026-12-08/pride-search-selector-review.json"
)
HISTORICAL_RECEIPT = "research/qualification/t06-input-readiness-2026-12-02.json"
HISTORY = {
    HISTORICAL_REVIEW: "a69afa91429a5a437f56ff935d855b9540059e89addd2ea530ab611cc4bd97c3",
    HISTORICAL_RECEIPT: "ba04466b947118da25594edb529b7a25f3299e661d5f80ce3d8a5e27f3cf992b",
}
PROJECT = "PXD041548"
RELEASE_ID = "2026-12-19-pride-opaque-search"
PREFIX = "bronze/toxinology/pride/PXD041548/" + RELEASE_ID
PAYLOAD_NAME = "selected-search.ctxt"
METADATA_URL = "https://www.ebi.ac.uk/pride/ws/archive/v2/projects/PXD041548/files"
DIRECTORY_URL = "https://ftp.pride.ebi.ac.uk/pride/data/archive/2024/03/PXD041548/"
CHECKSUM_URL = DIRECTORY_URL + "checksum.txt"
SOURCE: dict[str, Any] = {
    "project": PROJECT,
    "metadata_url": METADATA_URL,
    "metadata_size_bytes": 69272,
    "metadata_sha256": "db0c1abc8260a9c767580b6dddde0690e923f055b716515d8d4caef0c3237438",
    "inventory_entries": 61,
    "raw_entries": 60,
    "search_entries": 1,
    "payload_size_bytes": 21493014,
    "payload_sha256": "d6a5ad7eaacb7efb3dec466fc387706cf366d47abb16c07dec889a6645d5a977",
    "payload_computed_sha1": "8a0e0cc403326e7be2e15983053636eefcee0a24",
    "checksum_list_url": CHECKSUM_URL,
    "checksum_list_size_bytes": 6529,
    "checksum_list_sha256": "19f8aafe7119b9e337913a56337004025abc21b59a972ca80e313988c5a0d3fa",
    "provider_checksum_algorithm_explicit": False,
    "source_project_license_label": "CC0",
}
CHECKS = {
    "historical_source_identity",
    "project_redistribution_basis",
    "opaque_transport_qualified",
    "payload_public_disclosure_reviewed",
    "receipt_public_disclosure_reviewed",
    "current_source_receiving_verified",
}
CODE = [
    "tools/hf-release/pride_search_evidence.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "scripts/acquisition_batch.py",
    "scripts/publisher_strict_gate.py",
    CONTRACT_PATH,
    HISTORICAL_REVIEW,
    HISTORICAL_RECEIPT,
    ".github/workflows/publish-hf.yml",
    ".github/workflows/reusable-discovery-intake.yml",
]
NOTICE = (
    b"PXD041548: selected original SEARCH object\n"
    b"PRIDE project: https://www.ebi.ac.uk/pride/archive/projects/PXD041548\n"
    b"Original study: https://doi.org/10.1371/journal.pntd.0012072\n"
    b"The source project declares CC0; article and supplement terms are separate.\n"
    b"This release preserves the original selected bytes under an opaque destination.\n"
    b"The original file name, source locations, machine paths and peptide rows are\n"
    b"not reproduced in this notice or the public transport receipt. The payload\n"
    b"itself is unmodified; its public disclosure needs a separate exact-byte review.\n"
    b"The provider checksum list does not explicitly identify its digest algorithm.\n"
    b"The selected entry is compared with computed SHA-1, in addition to SHA-256.\n"
    b"No RAW object, participant linkage, scientific analysis or clinical admission\n"
    b"is supplied by this preservation contract.\n"
)
Record = dict[str, Any]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise pub.ReleaseError(message)


def encoded(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def decode(raw: bytes) -> Any:
    def unique(pairs: list[tuple[str, Any]]) -> Record:
        result: Record = {}
        for key, value in pairs:
            require(key not in result, "duplicate metadata key")
            result[key] = value
        return result

    def constant(_value: str) -> None:
        raise pub.ReleaseError("nonfinite metadata value")

    return json.loads(raw, object_pairs_hook=unique, parse_constant=constant)


def read_contract(root: Path) -> tuple[Record, bytes]:
    path = pub.local_path(root, CONTRACT_PATH)
    require(path.is_file() and path.stat().st_size <= 65536, "selector contract exceeds bound")
    raw = path.read_bytes()
    value = pipeline.load_json(raw)
    require(
        type(value.get("schema_version")) is int
        and value["schema_version"] == 1
        and encoded(value.get("source")) == encoded(SOURCE)
        and value.get("release_id") == RELEASE_ID
        and value.get("scientific_admission") is False
        and value.get("consumer_stages") == []
        and value.get("filename_and_locations_disclosed") is False
        and value.get("historical_bindings") == HISTORY
        and isinstance(value.get("review"), dict),
        "fixed SEARCH contract differs",
    )
    for historical_path, expected in HISTORY.items():
        require(
            acquisition.digest(pub.local_path(root, historical_path).read_bytes()) == expected,
            "historical source receipt differs",
        )
    review = cast(Record, value["review"])
    require(
        review.get("decision")
        in {"held_pending_actual_qualification_and_disclosure", "accepted_exact_object"}
        and isinstance(review.get("checks"), dict)
        and set(review["checks"]) == CHECKS
        and all(type(item) is bool for item in review["checks"].values()),
        "SEARCH review shape differs",
    )
    return value, raw


def require_approval(root: Path, contract: Record) -> None:
    review = contract["review"]
    require(
        review["decision"] == "accepted_exact_object"
        and all(review["checks"].values())
        and review.get("execution_mode") == "actual_independent_review"
        and isinstance(review.get("reviewer"), str)
        and bool(review["reviewer"].strip())
        and isinstance(review.get("implementation_owner"), str)
        and bool(review["implementation_owner"].strip())
        and review["reviewer"] != review["implementation_owner"]
        and isinstance(review.get("actual_receiving"), dict),
        "SEARCH publication remains held for actual qualification and disclosure",
    )
    receiving = cast(Record, review["actual_receiving"])
    pipeline.hex_value(receiving.get("source_revision"), 40)
    pipeline.hex_value(receiving.get("receipt_sha256"))
    for key in ("run_id", "run_attempt"):
        require(type(receiving.get(key)) is int and receiving[key] > 0, "receiving run differs")
    require(
        receiving.get("payload_sha256") == SOURCE["payload_sha256"]
        and receiving.get("metadata_sha256") == SOURCE["metadata_sha256"],
        "receiving object identity differs",
    )
    for key, path in (
        ("adapter_sha256", "tools/hf-release/pride_search_evidence.py"),
        ("acquisition_sha256", "scripts/acquisition_batch.py"),
        ("publisher_sha256", "tools/hf-release/publisher.py"),
    ):
        require(
            receiving.get(key) == acquisition.digest(pub.local_path(root, path).read_bytes()),
            "reviewed transport source differs",
        )


def require_source(root: Path, revision: str, upload: bool) -> None:
    pipeline.hex_value(revision, 40)
    require(root.resolve() == ROOT.resolve(), "SEARCH checkout differs")
    for module, path in (
        (sys.modules[__name__], "tools/hf-release/pride_search_evidence.py"),
        (pub, "tools/hf-release/publisher.py"),
        (pipeline, "tools/hf-release/pipeline.py"),
        (acquisition, "scripts/acquisition_batch.py"),
        (gate, "scripts/publisher_strict_gate.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, path),
            "SEARCH code is outside the checkout",
        )
    expected = {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": gate.REPOSITORY,
        "GITHUB_REPOSITORY_ID": str(gate.REPOSITORY_ID),
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": revision,
    }
    require(
        all(os.environ.get(key) == value for key, value in expected.items())
        and os.environ.get("GITHUB_WORKFLOW_REF")
        in {
            gate.PUBLISHER_REF,
            f"{gate.REPOSITORY}/.github/workflows/reusable-discovery-intake.yml@refs/heads/main",
        },
        "SEARCH requires a fixed manual main hosted workflow",
    )
    for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        require(
            re.fullmatch(r"[1-9][0-9]*", os.environ.get(key, "")) is not None,
            "SEARCH run identity differs",
        )
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=30
    ).strip()
    require(head == revision, "SEARCH checkout revision differs")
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
    gate.require_current_source(revision, time.monotonic() + 30)
    if upload:
        gate.require_context(revision)


def verify_bytes(raw: bytes, size_key: str, hash_key: str) -> None:
    require(
        len(raw) == SOURCE[size_key] and acquisition.digest(raw) == SOURCE[hash_key],
        "fixed source metadata identity differs",
    )


def select_search(raw: bytes) -> tuple[str, str, Record]:
    verify_bytes(raw, "metadata_size_bytes", "metadata_sha256")
    value = decode(raw)
    require(isinstance(value, list), "file inventory is not a complete array")
    rows = cast(list[Any], value)
    require(len(rows) == SOURCE["inventory_entries"], "file inventory count differs")
    names: set[str] = set()
    selected: list[Record] = []
    raw_count = 0
    for item in rows:
        require(isinstance(item, dict), "invalid file inventory row")
        row = cast(Record, item)
        name = row.get("fileName")
        category = row.get("fileCategory")
        require(
            row.get("projectAccessions") == [PROJECT]
            and isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,1023}", name) is not None
            and name not in names
            and isinstance(category, dict),
            "file membership, name or uniqueness differs",
        )
        names.add(cast(str, name))
        category_value = cast(Record, category).get("value")
        require(category_value in ("RAW", "SEARCH"), "file category differs")
        if category_value == "RAW":
            raw_count += 1
        else:
            selected.append(row)
    require(
        raw_count == SOURCE["raw_entries"] and len(selected) == SOURCE["search_entries"] == 1,
        "SEARCH selection is absent or ambiguous",
    )
    row = selected[0]
    require(
        type(row.get("fileSizeBytes")) is int
        and row["fileSizeBytes"] == SOURCE["payload_size_bytes"],
        "SEARCH declared size differs",
    )
    name = cast(str, row["fileName"])
    locations = row.get("publicFileLocations")
    require(isinstance(locations, list), "SEARCH locations are not an array")
    location_rows = cast(list[Any], locations)
    require(1 <= len(location_rows) <= 8, "SEARCH location count differs")
    expected = DIRECTORY_URL + quote(name, safe="._-")
    source_urls: set[str] = set()
    for item in location_rows:
        require(isinstance(item, dict), "SEARCH location is not an object")
        location_row = cast(Record, item)
        value = location_row.get("value")
        require(
            isinstance(value, str) and len(value) <= 4096,
            "SEARCH location shape differs",
        )
        location = cast(str, value)
        parsed = urlsplit(location)
        if parsed.scheme not in {"ftp", "https"}:
            continue
        require(
            parsed.username is None
            and parsed.password is None
            and parsed.port is None
            and not parsed.query
            and not parsed.fragment
            and parsed.netloc == "ftp.pride.ebi.ac.uk"
            and location in {expected, expected.replace("https://", "ftp://", 1)},
            "SEARCH route is outside the exact provider object",
        )
        source_urls.add(expected)
    require(len(source_urls) == 1, "unique HTTPS SEARCH route is missing")
    return (
        name,
        expected,
        {
            "opaque_selector_sha256": acquisition.digest(encoded(row)),
            "metadata_size_bytes": len(raw),
            "metadata_sha256": acquisition.digest(raw),
            "inventory_entries": len(rows),
            "search_entries": 1,
            "raw_entries_not_downloaded": raw_count,
            "filename_and_locations_disclosed": False,
        },
    )


def provider_digest(raw: bytes, selected_name: str) -> str:
    verify_bytes(raw, "checksum_list_size_bytes", "checksum_list_sha256")
    matches: list[str] = []
    for index, line in enumerate(raw.decode("utf-8").splitlines()):
        if not line.strip():
            continue
        require(len(line) <= 4096, "checksum metadata line exceeds bound")
        if index == 0 and line == "#Checksum File":
            continue
        require(not line.lstrip().startswith("#"), "checksum metadata header differs")
        first = re.fullmatch(r"([0-9a-fA-F]{40})\s+\*?(.+)", line)
        last = re.fullmatch(r"(.+?)\s+([0-9a-fA-F]{40})", line)
        require((first is None) != (last is None), "checksum metadata shape is ambiguous")
        if first is not None:
            digest, name = first.group(1), first.group(2)
        else:
            require(last is not None, "checksum metadata shape differs")
            match = cast(re.Match[str], last)
            name, digest = match.group(1), match.group(2)
        if PureWindowsPath(name).name == selected_name:
            matches.append(digest.lower())
    require(
        matches == [SOURCE["payload_computed_sha1"]],
        "selected provider checksum entry differs",
    )
    return matches[0]


def download(url: str, path: Path, size: int, sha256: str, contract_sha256: str) -> None:
    source = acquisition.Source(PROJECT, path.name, url, size, sha256)
    batch = acquisition.Batch(
        "opaque-pride-search",
        "pride-search",
        CONTRACT_PATH,
        contract_sha256,
        contract_sha256,
        (source,),
        {"max_object_bytes": size, "timeout_seconds": 300, "retries": 1},
    )
    effective = acquisition.download(source, path, batch)
    require(effective == url, "SEARCH transfer route differs")
    pub.verify_file(
        path,
        cast(
            pub.ObjectFields,
            {
                "path_in_repo": path.name,
                "size_bytes": size,
                "sha256": sha256,
                "redistribution_basis": "Ephemeral exact-source qualification only",
            },
        ),
    )


def prepare_release(
    root: Path, work: Path, revision: str, contract: Record, contract_raw: bytes
) -> tuple[pub.Manifest, bytes, list[pub.Payload]]:
    selected = work / "selected"
    selected.mkdir()
    (selected / "NOTICE.txt").write_bytes(NOTICE)
    review = contract["review"]
    public_review: Record = {
        "schema_version": 1,
        "source_identity": SOURCE,
        "selector_contract_sha256": acquisition.digest(contract_raw),
        "review_decision": review["decision"],
        "checks": review["checks"],
        "source_repository": gate.REPOSITORY,
        "filename_and_locations_disclosed": False,
        "payload_unmodified": True,
        "scientific_admission": False,
        "consumer_stages": [],
    }
    if review["decision"] == "accepted_exact_object":
        require_approval(root, contract)
        public_review["receiving_receipt_sha256"] = review["actual_receiving"]["receipt_sha256"]
    safe_review = encoded(public_review)
    (selected / "source-review.json").write_bytes(safe_review)
    shutil.move(str(work / PAYLOAD_NAME), str(selected / PAYLOAD_NAME))
    objects: list[Record] = []
    for name, kind, size, sha in (
        (PAYLOAD_NAME, "retained_artifact", SOURCE["payload_size_bytes"], SOURCE["payload_sha256"]),
        ("NOTICE.txt", "metadata", len(NOTICE), acquisition.digest(NOTICE)),
        ("source-review.json", "metadata", len(safe_review), acquisition.digest(safe_review)),
    ):
        destination = (
            f"{PREFIX}/{name}" if name == PAYLOAD_NAME else f"releases/{RELEASE_ID}/{name}"
        )
        objects.append(
            {
                "kind": kind,
                "source_path": "selected/" + name,
                "path_in_repo": destination,
                "size_bytes": size,
                "sha256": sha,
                "redistribution_basis": (
                    "PRIDE declares CC0. Exact payload disclosure and receiving review "
                    "are additionally required before public publication."
                ),
            }
        )
    raw = encoded(
        {
            "schema_version": 1,
            "repo_id": "edithatogo/rare-omics-atlas",
            "release_id": RELEASE_ID,
            "objects": objects,
            "scientific_admission": False,
            "production_accepted": False,
            "consumer_stages": [],
        }
    )
    manifest = pub.read_manifest(raw)
    return manifest, raw, pub.prepare(manifest, raw, work, work, False, revision)


def require_cache(work: Path) -> None:
    require(
        work.is_absolute()
        and work.resolve() == work
        and not work.is_symlink()
        and not work.is_relative_to(ROOT.resolve()),
        "SEARCH cache work is not canonical and external",
    )
    expected = {
        "HF_HOME": work / "hf",
        "HF_HUB_CACHE": work / "hf/hub",
        "HF_XET_CACHE": work / "hf/xet",
    }
    for key, path in expected.items():
        require(
            os.environ.get(key) == str(path)
            and getattr(hf_constants, key, None) == str(path)
            and path.resolve() == path
            and not path.is_symlink(),
            "SEARCH requires import-time cache isolation inside its owned work",
        )


def verify_search_bytes(api: Any, revision: str, work: Path) -> Record:
    revision = pipeline.hex_value(revision, 40)
    require_cache(work)
    path = f"{PREFIX}/{PAYLOAD_NAME}"
    raw = pipeline.remote_bytes(api, revision, path, maximum=SOURCE["payload_size_bytes"])
    digest = acquisition.digest(raw)
    require(
        len(raw) == SOURCE["payload_size_bytes"] and digest == SOURCE["payload_sha256"],
        "immutable SEARCH byte readback differs",
    )
    return {
        "path_in_repo": path,
        "revision": revision,
        "size_bytes": len(raw),
        "sha256": digest,
        "verification_method": "download_sha256",
        "status": "verified",
    }


def publish(
    root: Path,
    work: Path,
    revision: str,
    contract: Record,
    manifest: pub.Manifest,
    manifest_raw: bytes,
    payloads: list[pub.Payload],
    receipt: Record,
) -> None:
    receipt["publication_verified"] = False
    require_approval(root, contract)
    require_source(root, revision, True)
    require_cache(work)
    from huggingface_hub import HfApi

    public = HfApi(token=False)
    info = public.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "SEARCH target is not the existing public dataset")
    parent = pipeline.hex_value(info.sha, 40)
    receipt["hub_parent_commit"] = parent
    occupied = public.get_paths_info(
        pub.HUB_REPOSITORY,
        [payload.path_in_repo for payload in payloads],
        repo_type="dataset",
        revision=parent,
    )
    if occupied:
        require_cache(work)
        expected = payloads[:-1]
        checked = pub.verify_remote(public, pub.HUB_REPOSITORY, parent, expected)
        release = pipeline.Release(
            RELEASE_ID, CONTRACT_PATH, manifest_raw, manifest, "publish", None, [], False
        )
        prior = pipeline.existing_provenance(public, release, parent, expected)
        checked += pub.verify_remote(public, pub.HUB_REPOSITORY, parent, [prior])
        require_source(root, revision, True)
        receipt.update(
            status="awaiting_original_byte_readback",
            hub_verified_revision=parent,
            remote_objects=checked,
            publication=True,
        )
        receipt["original_byte_readback"] = verify_search_bytes(public, parent, work)
        require_source(root, revision, True)
        receipt.update(status="already_published_verified", publication_verified=True)
        return
    require_approval(root, contract)
    require_source(root, revision, True)
    require_cache(work)
    receipt["publication_attempted"] = True
    pub.commit_verified_payloads(
        HfApi(), pub.HUB_REPOSITORY, RELEASE_ID, parent, payloads, payloads, receipt
    )
    receipt.update(status="awaiting_original_byte_readback", publication=True)
    receipt["original_byte_readback"] = verify_search_bytes(
        public, pipeline.hex_value(receipt.get("hub_commit"), 40), work
    )
    require_source(root, revision, True)
    receipt.update(status="published_verified", publication_verified=True)


def external_path(path: Path) -> Path:
    destination = pub.local_path(path.absolute().parent, path.name)
    require(
        destination.resolve() == destination.absolute()
        and not destination.exists()
        and not destination.is_relative_to(ROOT.resolve()),
        "SEARCH requires a new canonical external path",
    )
    return destination


def preserve(root: Path, work: Path, revision: str, upload: bool, receipt: Record) -> None:
    receipt["stage"] = "source_validation"
    require_source(root, revision, upload)
    receipt["source_bindings"] = {
        path: acquisition.digest(pub.local_path(root, path).read_bytes()) for path in CODE
    }
    receipt["stage"] = "contract_validation"
    contract, contract_raw = read_contract(root)
    receipt["selector_contract_sha256"] = acquisition.digest(contract_raw)
    receipt["review_decision"] = contract["review"]["decision"]
    if upload:
        # The actual held contract stops before auth, Strict wait or source transfer.
        receipt["stage"] = "publication_review"
        require_approval(root, contract)
    receipt["stage"] = "temporary_work"
    work = external_path(work)
    require_cache(work)
    if upload:
        receipt["stage"] = "strict_wait"
        receipt["strict_gate"] = gate.wait_for_strict(revision)
        require_source(root, revision, True)
    receipt["stage"] = "temporary_work"
    work = external_path(work)
    require_cache(work)
    work.mkdir(mode=0o700)
    receipt["temporary_bytes_cleanup_complete"] = False
    try:
        require_cache(work)
        metadata = work / "private-metadata.json"
        receipt["stage"] = "metadata_download"
        download(
            METADATA_URL,
            metadata,
            SOURCE["metadata_size_bytes"],
            SOURCE["metadata_sha256"],
            acquisition.digest(contract_raw),
        )
        receipt["stage"] = "metadata_selection"
        name, url, selection = select_search(metadata.read_bytes())
        checksum = work / "private-checksum-list.txt"
        receipt["stage"] = "checksum_download"
        download(
            CHECKSUM_URL,
            checksum,
            SOURCE["checksum_list_size_bytes"],
            SOURCE["checksum_list_sha256"],
            acquisition.digest(contract_raw),
        )
        receipt["stage"] = "checksum_selection"
        expected_sha1 = provider_digest(checksum.read_bytes(), name)
        payload = work / PAYLOAD_NAME
        receipt["stage"] = "payload_download"
        download(
            url,
            payload,
            SOURCE["payload_size_bytes"],
            SOURCE["payload_sha256"],
            acquisition.digest(contract_raw),
        )
        receipt["stage"] = "payload_digest"
        sha1 = hashlib.sha1(usedforsecurity=False)
        with payload.open("rb") as stream:
            for block in iter(lambda: stream.read(pub.CHUNK), b""):
                sha1.update(block)
        require(sha1.hexdigest() == expected_sha1, "computed selected-object SHA-1 differs")
        receipt["stage"] = "release_preparation"
        manifest, manifest_raw, payloads = prepare_release(
            root, work, revision, contract, contract_raw
        )
        receipt["stage"] = "source_recheck"
        require_source(root, revision, upload)
        receipt.update(
            status="dry_run_verified",
            selection=selection,
            payload_size_bytes=SOURCE["payload_size_bytes"],
            payload_sha256=SOURCE["payload_sha256"],
            computed_sha1=sha1.hexdigest(),
            selected_provider_digest_match=True,
            selected_search_objects_qualified=1,
            provider_checksum_algorithm_explicit=False,
            manifest_sha256=acquisition.digest(manifest_raw),
            prepared_objects=[
                {"path_in_repo": p.path_in_repo, "size_bytes": p.size_bytes, "sha256": p.sha256}
                for p in payloads
            ],
        )
        if upload:
            receipt["stage"] = "publication"
            publish(root, work, revision, contract, manifest, manifest_raw, payloads, receipt)
    finally:
        try:
            shutil.rmtree(work)
        except Exception:
            receipt["stage"] = "cleanup"
            raise
        finally:
            complete = not work.exists() and not work.is_symlink()
            receipt["temporary_bytes_cleanup_complete"] = complete
            if not complete:
                receipt["stage"] = "cleanup"
                receipt["publication_verified"] = False
        require(complete, "SEARCH temporary cleanup is incomplete")


def write_receipt(path: Path, work: Path, receipt: Record) -> None:
    raw = encoded(receipt)
    require(len(raw) <= 65536, "SEARCH receipt exceeds bound")
    path = external_path(path)
    require(not path.is_relative_to(work.absolute()), "SEARCH receipt is inside ephemeral work")
    path.parent.mkdir(parents=True, exist_ok=True)
    path = external_path(path)
    with path.open("xb") as stream:
        stream.write(raw)


def failure_code(error: Exception) -> str:
    """Return only fixed categories, never provider messages or exception names."""
    if isinstance(error, (TimeoutError, subprocess.TimeoutExpired)):
        return "operation_timed_out"
    if isinstance(error, HTTPError):
        return "http_response_rejected"
    if isinstance(error, URLError):
        return "transport_failed"
    if isinstance(error, (gate.GateError, subprocess.SubprocessError)):
        return "source_check_failed"
    if isinstance(error, pub.ReleaseError):
        return "contract_rejected"
    if isinstance(error, OSError):
        return "io_failed"
    if isinstance(error, ValueError):
        return "value_rejected"
    return "unexpected_failure"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    receipt: Record = {
        "schema_version": 1,
        "release_id": RELEASE_ID,
        "source_revision": args.source_revision,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "status": "failed",
        "publication": False,
        "publication_attempted": False,
        "publication_verified": False,
        "scientific_admission": False,
        "production_accepted": False,
        "consumer_stages": [],
        "filename_and_locations_disclosed": False,
        "raw_category_objects_downloaded": 0,
        "temporary_bytes_cleanup_complete": None,
        "stage": "argument_paths",
    }
    try:
        destination = external_path(args.receipt)
        work = external_path(args.work_dir)
        require(not destination.is_relative_to(work), "SEARCH receipt is inside ephemeral work")
        preserve(ROOT, work, args.source_revision, args.upload, receipt)
        receipt["stage"] = "complete"
        code = 0
    except Exception as error:
        # Even third-party exceptions may quote the private source URL or native path.
        receipt.update(
            status="failed",
            failure="opaque_search_boundary_failed",
            failure_code=failure_code(error),
            publication_verified=False,
        )
        if receipt.get("hub_commit") is not None:
            receipt["publication"] = True
        code = 1
    try:
        write_receipt(args.receipt, args.work_dir, receipt)
    except (OSError, ValueError):
        return 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
