"""Preserve fixed qualification evidence through the existing trusted publisher."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pipeline
import publisher as pub

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import publish_limma_replay_evidence as replay  # noqa: E402
import publisher_strict_gate as gate  # noqa: E402

from scripts.tests import performance_harness_canary as canary  # noqa: E402

if TYPE_CHECKING:
    from huggingface_hub import HfApi

PLAN = "research/experiments/performance-evidence.json"
PIN = "conductor/performance-harness.json"
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_MEMBER = 2 * 1024 * 1024
MAX_UNPACKED = 16 * 1024 * 1024
NATIVE_FORMAT = "rv_p1_reference_v1"
NATIVE_PURPOSE = "native_reference_evidence_preservation"
NATIVE_DIRECTORY = "research/qualification/t07-native-reference-attribution-2026-12-20"
NATIVE_COMPANION = NATIVE_DIRECTORY + "/archive-companion.json"
NATIVE_NOTICE = NATIVE_DIRECTORY + "/NOTICE.md"
NATIVE_EXPORTER = "scripts/tests/meth_enrichment_reference.R"
NATIVE_EXPORTER_SHA256 = "b2bd78a79c40f67c871f98959b793129c2a87cd4f57cbd872d0a2cda386ca389"
NATIVE_ORIGINAL_GENERATOR_SHA256 = (
    "b123172103c3a4b7ae98fae187ab4f5e8d941da916b6e627ac37cb8d2496992e"
)
NATIVE_MAX_ARCHIVE = 16 * 1024 * 1024
NATIVE_MAX_UNPACKED = 80 * 1024 * 1024
NATIVE_MAX_MEMBER = 56 * 1024 * 1024
NATIVE_METADATA_MAX = 64 * 1024
NATIVE_SOURCE = {
    "repository": "edithatogo/rare-venomics",
    "repository_id": 1467227964,
    "workflow_path": ".github/workflows/performance-rust-qualification.yml",
    "workflow_id": 460198081,
    "source_revision": "54cb5d777e10d3448d691fe15fff978f0874abef",
    "run_id": 50502417613,
    "run_attempt": 1,
    "event": "push",
    "conclusion": "success",
    "artifact_id": 17315793746,
    "artifact_name": "performance-rust-qualification-54cb5d777e10d3448d691fe15fff978f0874abef",
    "size_bytes": 9739595,
    "sha256": "240462da13233675eea550b81d35a0b5e8bc80b692e03e0ccc94d44ce019fbd7",
}
NATIVE_MEMBER_COUNT = 137
# Canonical sorted JSON identities bind the exact original inventories, including
# its six named empty diagnostics. They cannot expand another format's bounds.
NATIVE_SIZES_SHA256 = "ad3516c0ba935b9d74c49d02e62554262df03393e982f2990288c61a1e40e1b8"
NATIVE_HASHES_SHA256 = "e9553b96d725cd47941d78c5dd8524b91aa3021237d9a6741c3f754db9f452fe"
NATIVE_PREFIX = "reference-qualification/meth-enrichment/"
NATIVE_METADATA = (
    NATIVE_PREFIX + "native-package-missMethyl-DESCRIPTION",
    NATIVE_PREFIX + "native-package-BiasedUrn-DESCRIPTION",
    NATIVE_PREFIX + "native-package-limma-DESCRIPTION",
    NATIVE_PREFIX + "native-package-minfi-DESCRIPTION",
    NATIVE_PREFIX + "native-package-GO.db-DESCRIPTION",
    NATIVE_PREFIX + "native-package-org.Hs.eg.db-DESCRIPTION",
    NATIVE_PREFIX + "native-package-IlluminaHumanMethylation450kanno.ilmn12.hg19-DESCRIPTION",
    NATIVE_PREFIX + "native-database-GO.db-metadata.tsv",
    NATIVE_PREFIX + "native-database-org.Hs.eg.db-metadata.tsv",
    NATIVE_PREFIX + "native-installed-inputs.tsv",
)
NATIVE_LINKAGE = (
    NATIVE_PREFIX + "native-function-estimatePWF.R",
    NATIVE_PREFIX + "native-function-getFlatAnnotation.R",
    NATIVE_PREFIX + "native-function-getMappedEntrezIDs.R",
    NATIVE_PREFIX + "native-function-gometh.R",
    NATIVE_PREFIX + "native-function-gsameth.R",
    NATIVE_PREFIX + "native-function-tricubeMovingAverage.R",
    NATIVE_PREFIX + "native-function-pWNCHypergeo.R",
    NATIVE_PREFIX + "native-function-dWNCHypergeo.R",
    NATIVE_PREFIX + "annotation-aliases.tsv",
    NATIVE_PREFIX + "cpg-universe.tsv",
    NATIVE_PREFIX + "cpg-gene-pairs.tsv",
    NATIVE_PREFIX + "gene-universe.tsv",
    NATIVE_PREFIX + "native-tested-annotation.rds",
    NATIVE_PREFIX + "set-index.tsv",
    NATIVE_PREFIX + "set-membership.tsv",
    NATIVE_PREFIX + "set-intermediates.tsv",
    NATIVE_PREFIX + "independent-GO-native.tsv",
    NATIVE_PREFIX + "independent-Reactome-native.tsv",
    NATIVE_PREFIX + "native-tail-audit.tsv",
    NATIVE_PREFIX + "native-tail-convergence.tsv",
    NATIVE_PREFIX + "pwf-cases.tsv",
    NATIVE_PREFIX + "urn-cases.tsv",
    NATIVE_PREFIX + "packages.tsv",
)
NATIVE_LICENCES = {
    "LICENSES/Apache-2.0.txt": (
        11358,
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    ),
    "LICENSES/GPL-2.0-only.txt": (
        17337,
        "aaf135472f81c5b4a0dca9367e5bb5e9750032b5bebe5442b36e4c0a47430df3",
    ),
    "LICENSES/GPL-2.0-or-later.txt": (
        17337,
        "aaf135472f81c5b4a0dca9367e5bb5e9750032b5bebe5442b36e4c0a47430df3",
    ),
    "LICENSES/GPL-3.0-only.txt": (
        34674,
        "fb981668c18a279e285fc4d83fba1e836cc84dd4daa73c9697d3cfd2d8aca6e0",
    ),
    "LICENSES/Artistic-2.0.txt": (
        8764,
        "bae466ac8d7100c304fe76632ccc627203a3897d3f7166f3cce00fb9df8c2074",
    ),
    "LICENSES/CC-BY-4.0.txt": (
        17023,
        "d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744",
    ),
    "LICENSES/CC0-1.0.txt": (
        7048,
        "a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499",
    ),
}
NATIVE_COMPANION_FILES = (NATIVE_COMPANION, NATIVE_NOTICE, *NATIVE_LICENCES)
NATIVE_TRACKED_FILES = (*NATIVE_COMPANION_FILES, NATIVE_EXPORTER)

RV_FILES = {
    "artifact-hashes.json",
    "attempt.json",
    "environment.json",
    "evaluation.json",
    "oracle-binding.json",
    "parameters.json",
    "plan.json",
    "producer-pin.json",
    "protocol.json",
    "raw-receipt.json",
    "receipt.json",
    "research-definition.json",
    "research-run.json",
    "source-closure.json",
}
LM_COMMON = {
    "block.json",
    "producer-pin.json",
    "protocol.json",
    "source.json",
    "oracle.json",
    "environment.json",
    "workflow.yml",
    "qualification.log",
    "oracle-complete.csv",
    "oracle-missing.csv",
    "controls.json",
}
CASES = ("complete", "missing")
MODES = ("normal", "slowdown", "wrong-output", "skipped-work")

LM_WORKFLOW_ID = 460200785
LM_WINDOW: dict[str, Any] = {
    "schema_version": 1,
    "id": "lm02-performance-observation-20261220-v1",
    "start_inclusive": "2026-12-20T00:00:00Z",
    "end_exclusive": "2027-01-03T00:00:00Z",
    "calendar": "UTC",
    "minimum_distinct_observation_days": 10,
    "maximum_scheduled_cohorts": 14,
    "temporary_artifact_retention_days": 30,
    "expected_blocks_per_cohort": [0, 1, 2, 3, 4, 5],
    "source_anchor": "earliest_provider_assigned_window_run_including_failures",
    "automatic_extension": False,
}
WINDOW_HISTORY = "performance-window-history"
WINDOW_ASSESSMENT = "performance-window-assessment"
WINDOW_CORE = {
    f"{WINDOW_HISTORY}/provider-runs.json",
    f"{WINDOW_HISTORY}/artifact-requests.tsv",
    f"{WINDOW_ASSESSMENT}/window-assessment.json",
}
WINDOW_FAILURES = {
    f"{WINDOW_HISTORY}/failure.json",
    f"{WINDOW_ASSESSMENT}/failure.json",
}
WINDOW_RUN_LEAVES = {
    "download.log",
    "download-exit.txt",
    "cohort.json",
    "provider-jobs.json",
    "provider-jobs.raw.json",
    "failure.json",
}
WINDOW_RUN_MEMBER = re.compile(r"performance-window-history/run-([1-9][0-9]*)/([^/]+)")
MAX_WINDOW_RUNS = 64
MAX_WINDOW_MEMBERS = (
    len(WINDOW_CORE) + len(WINDOW_FAILURES) + MAX_WINDOW_RUNS * len(WINDOW_RUN_LEAVES)
)
CODE = [
    PLAN,
    PIN,
    "tools/hf-release/performance_evidence.py",
    ".github/workflows/publish-hf.yml",
    "scripts/tests/performance_harness_canary.py",
    "scripts/publish_limma_replay_evidence.py",
    "scripts/publisher_strict_gate.py",
    "tools/hf-release/publisher.py",
    "tools/hf-release/pipeline.py",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
]
Record = dict[str, Any]
require = replay.require


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def document(raw: bytes) -> Record:
    require(len(raw) <= MAX_MEMBER, "JSON exceeds evidence bound")
    result = pipeline.load_json(raw)
    canonical(result)
    return result


def utc_timestamp(value: Any) -> datetime:
    require(
        type(value) is str and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value) is not None,
        "invalid provider timestamp",
    )
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def source_event(source: Record) -> str:
    event = source.get("event", "push")
    require(event in ("push", "schedule"), "unreviewed producer event")
    if "created_at" in source:
        utc_timestamp(source["created_at"])
    if event == "schedule":
        require(
            source["repository"] == "edithatogo/limma-rust"
            and source["workflow_id"] == LM_WORKFLOW_ID,
            "scheduled producer differs",
        )
        created = utc_timestamp(source.get("created_at"))
        first = utc_timestamp(LM_WINDOW["start_inclusive"])
        last = utc_timestamp(LM_WINDOW["end_exclusive"])
        if source["format"] == "lm_window_v1":
            require(last <= created < last + timedelta(days=1), "assessment date differs")
        else:
            require(first <= created < last, "scheduled cohort outside frozen window")
    else:
        require(source["format"] != "lm_window_v1", "assessment requires its scheduled run")
    return cast(str, event)


def lm_identity(source: Record) -> Record:
    return {
        "repository": source["repository"],
        "source_revision": source["source_revision"],
        "run_id": str(source["run_id"]),
        "run_attempt": str(source["run_attempt"]),
    }


def window_run_members(source: Record) -> dict[str, tuple[int, str]]:
    result: dict[str, tuple[int, str]] = {}
    for name in cast(dict[str, Any], source["zip_members"]):
        match = WINDOW_RUN_MEMBER.fullmatch(name)
        if match is not None and match[2] in WINDOW_RUN_LEAVES:
            result[name] = (int(match[1]), match[2])
    require(
        len({run_id for run_id, _ in result.values()}) <= MAX_WINDOW_RUNS,
        "window member run count exceeds bound",
    )
    return result


def allowed_members(source: Record) -> set[str]:
    kind = source["format"]
    if kind == "rv_canary_v1":
        return RV_FILES | (
            {"research-verification.json"}
            if source["worker_schema_verification"] == "executed"
            else set()
        )
    if kind == "lm_window_v1":
        return (
            WINDOW_CORE
            | set(window_run_members(source))
            | (WINDOW_FAILURES if source["record_state"] == "failed_partial" else set())
        )
    if kind == "lm_block_v1":
        prefix = f"block-{source['block']}/"
        return (
            {prefix + name for name in LM_COMMON}
            | {
                f"{prefix}{case}-{mode}/{name}"
                for case in CASES
                for mode in MODES
                for name in (
                    "parameters.json",
                    "plan.json",
                    "raw.json",
                    "evaluation.json",
                    "research-run.json",
                    "verification.json",
                )
            }
            | ({prefix + "failure.json"} if source["record_state"] == "failed_partial" else set())
        )
    return {"provider-jobs.raw.json", "provider-jobs.json", "cohort.json"} | (
        {"failure.json"} if source["record_state"] == "failed_partial" else set()
    )


def archive_limits(source: Record) -> tuple[int, int, int]:
    if source.get("format") == NATIVE_FORMAT:
        return NATIVE_MAX_ARCHIVE, NATIVE_MAX_MEMBER, NATIVE_MAX_UNPACKED
    return MAX_ARCHIVE, MAX_MEMBER, MAX_UNPACKED


def require_nonzero_hex(value: Any, size: int) -> str:
    result = pipeline.hex_value(value, size)
    require(bool(result.strip("0")), "zero evidence identity")
    return result


def companion_pin(value: Any, expected_path: str, limit: int) -> Record:
    require(
        type(value) is dict
        and set(value) == {"path", "size_bytes", "sha256"}
        and value["path"] == expected_path
        and type(value["size_bytes"]) is int
        and 0 < value["size_bytes"] <= limit,
        "companion file identity differs",
    )
    require_nonzero_hex(value["sha256"], 64)
    return cast(Record, value)


def companion_bytes(root: Path, item: Record) -> bytes:
    path = pub.local_path(root, item["path"])
    require(path.is_file(), "companion source is not an ordinary file")
    with path.open("rb") as stream:
        raw = stream.read(item["size_bytes"] + 1)
    require(
        len(raw) == item["size_bytes"] and pipeline.digest(raw) == item["sha256"],
        "companion source hash or size differs",
    )
    return raw


def require_companion_tracking(root: Path) -> None:
    # git diff alone cannot reject an untracked file. Every copied sidecar must
    # independently belong to the reviewed source checkout.
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *NATIVE_TRACKED_FILES],
        check=True,
        capture_output=True,
        timeout=30,
    )


def received_metadata_bytes(item: Any, expected_path: str) -> bytes:
    require(
        type(item) is dict
        and set(item) == {"path", "size_bytes", "sha256", "received", "raw_utf8"}
        and item["path"] == expected_path
        and item["received"] is True
        and type(item["size_bytes"]) is int
        and 0 < item["size_bytes"] <= NATIVE_METADATA_MAX
        and type(item["raw_utf8"]) is str
        and "\x00" not in item["raw_utf8"],
        "later source metadata is incomplete or oversized",
    )
    raw = cast(str, item["raw_utf8"]).encode("utf-8")
    require(
        len(raw) == item["size_bytes"]
        and pipeline.digest(raw) == require_nonzero_hex(item["sha256"], 64),
        "later source metadata bytes differ",
    )
    return raw


def native_member_identities(record: Record, source: Record) -> Record:
    entries = pipeline.records(record["member_attribution"])
    identities: Record = {}
    mapping: Record = {}
    components = record["components"]
    changes = record["mechanical_changes"]
    require(type(components) is dict and type(changes) is dict, "missing source attribution map")
    for item in entries:
        name = str(pub.relative_path(item["path"]))
        require(name not in identities, "duplicate native member attribution")
        require(
            item["original_member_unchanged"] is True
            and type(item["size_bytes"]) is int
            and item["size_bytes"] == source["zip_members"].get(name)
            and type(item["crc32"]) is str
            and re.fullmatch(r"[0-9a-f]{8}", item["crc32"]) is not None,
            "native member attribution differs",
        )
        group = item["attribution_group"]
        require(type(group) is str and bool(group), "missing source attribution group")
        for key, allowed in (
            ("content_source_components", components),
            ("method_or_provenance_components", components),
            ("mechanical_change_ids", changes),
        ):
            values = item[key]
            require(
                type(values) is list
                and (bool(values) or key == "method_or_provenance_components")
                and all(type(value) is str and value in allowed for value in values)
                and len(values) == len(set(cast(list[str], values))),
                "missing or unknown source-specific attribution",
            )
        totals = mapping.setdefault(group, {"member_count": 0, "size_bytes": 0})
        totals["member_count"] += 1
        totals["size_bytes"] += item["size_bytes"]
        identities[name] = {
            "size_bytes": item["size_bytes"],
            "sha256": require_nonzero_hex(item["sha256"], 64),
            "crc32": item["crc32"],
        }
    require(
        len(identities) == NATIVE_MEMBER_COUNT
        and mapping == record["mapping_summary"]
        and pipeline.digest(canonical(identities)) == NATIVE_HASHES_SHA256,
        "native member hash inventory differs",
    )
    return identities


def native_companion(root: Path, source: Record) -> tuple[Record, dict[str, bytes]]:
    pin = companion_pin(source["attribution_companion"], NATIVE_COMPANION, MAX_MEMBER)
    raw = companion_bytes(root, pin)
    record = document(raw)
    require(
        type(record.get("schema_version")) is int
        and record["schema_version"] == 1
        and record.get("record_type") == "native_reference_archive_attribution_companion"
        and record.get("owner_work_package") == "WP-T07-PERFORMANCE-RUST-01"
        and type(record.get("companion_author")) is str
        and bool(record["companion_author"].strip())
        and record.get("status") == "source_attribution_reviewed_for_preservation"
        and all(
            record.get(key) is True
            for key in (
                "reviewed_for_publication",
                "redistribution_qualified",
                "publication_eligible",
            )
        )
        and all(
            record.get(key) is False
            for key in (
                "publication_performed",
                "scientific_admission",
                "sample_admission",
                "performance_acceptance",
                "production_default_changed",
            )
        ),
        "native companion remains held or makes an admission claim",
    )
    original = record["original_artifact"]
    require(
        type(original) is dict
        and all(
            type(original.get(key)) is type(value) and original[key] == value
            for key, value in NATIVE_SOURCE.items()
        )
        and original.get("member_count") == NATIVE_MEMBER_COUNT
        and type(original.get("member_count")) is int
        and original.get("zip_members") == source["zip_members"]
        and type(original.get("expanded_size_bytes")) is int
        and original["expanded_size_bytes"] == sum(source["zip_members"].values()),
        "native companion original archive differs",
    )
    identities = native_member_identities(record, source)
    historical = record["historical_database_provenance"]
    historical_change = record["mechanical_changes"]["go_membership_derivation"]
    require(
        historical["status"] == "not_recorded_by_original_worker"
        and set(historical["databases"]) == {"GO.db", "org.Hs.eg.db"}
        and all(
            item["package_version"] == "3.22.0"
            and all(
                item[key] is None
                for key in (
                    "historical_sqlite_sha256",
                    "historical_database_metadata",
                    "historical_upstream_source_dates",
                )
            )
            for item in historical["databases"].values()
        )
        and record["components"]["gene-ontology"]["historical_upstream_release_date"] is None
        and record["components"]["gene-ontology"]["historical_upstream_release_identifier"] is None
        and historical_change["historical_upstream_release_date"] is None,
        "later observations cannot recover historical database identity or dates",
    )
    later = record["later_source_closure"]
    require(
        later["status"] == "received_later_installation_metadata"
        and later["expected_exporter_source_path"] == "scripts/tests/meth_enrichment_reference.R"
        and all(
            type(later.get("received_" + key)) is type(NATIVE_SOURCE[key])
            and later["received_" + key] == NATIVE_SOURCE[key]
            for key in ("repository", "repository_id", "workflow_path", "workflow_id")
        )
        and later["received_event"] == "push"
        and later["received_head_branch"] == "main"
        and later["received_conclusion"] == "success",
        "later installed-source receiving identity differs",
    )
    later_revision = require_nonzero_hex(later["received_source_revision"], 40)
    require_nonzero_hex(later["received_archive_sha256"], 64)
    require(
        later_revision != source["source_revision"]
        and later["received_provider_head_revision"] == later_revision
        and later["received_checkout_revision"] == later_revision
        and later["received_exporter_sha256"] == NATIVE_EXPORTER_SHA256
        and all(
            type(later[key]) is int and later[key] > 0
            for key in ("received_run_id", "received_run_attempt", "received_artifact_id")
        )
        and later["received_run_id"] != source["run_id"]
        and later["received_artifact_id"] != source["artifact_id"],
        "later source receiving cannot be relabelled as the original worker",
    )
    metadata = pipeline.records(later["received_metadata"])
    require(
        [item["path"] for item in metadata] == list(NATIVE_METADATA)
        and later["metadata_roles"]
        == {
            "original_installed_descriptions": list(NATIVE_METADATA[:7]),
            "annotation_database_metadata": list(NATIVE_METADATA[7:9]),
            "installed_input_inventory": NATIVE_METADATA[9],
        },
        "later source metadata inventory differs",
    )
    for item in metadata:
        received_metadata_bytes(item, item["path"])
    generator_raw = received_metadata_bytes(
        later["received_generator_metadata"], NATIVE_PREFIX + "metadata.tsv"
    )
    manifest_raw = received_metadata_bytes(
        later["received_manifest"], NATIVE_PREFIX + "sha256sums.txt"
    )
    generator_lines = generator_raw.decode("utf-8").splitlines()
    require(generator_lines[0] == "key\tvalue", "later generator metadata header differs")
    generator: dict[str, str] = {}
    for line in generator_lines[1:]:
        fields = line.split("\t")
        require(
            len(fields) == 2 and bool(fields[0]) and fields[0] not in generator,
            "later generator metadata row differs",
        )
        generator[fields[0]] = fields[1]
    require(
        generator.get("schema") == "meth-enrichment-exchange-v1"
        and generator.get("generator_sha256") == NATIVE_EXPORTER_SHA256
        and generator.get("scientific_admission") == "false",
        "later generator identity or admission differs",
    )
    exporter = pub.local_path(root, NATIVE_EXPORTER)
    require(exporter.is_file(), "tracked exporter is not an ordinary file")
    with exporter.open("rb") as stream:
        exporter_raw = stream.read(MAX_MEMBER + 1)
    require(
        0 < len(exporter_raw) <= MAX_MEMBER
        and pipeline.digest(exporter_raw) == NATIVE_EXPORTER_SHA256,
        "received exporter differs from the tracked current source",
    )
    declarations = record["source_declaration_basis"]
    require(
        declarations["generator_source_revision"] == source["source_revision"]
        and declarations["generator_source_path"] == NATIVE_EXPORTER
        and declarations["generator_sha256_recorded_by_original_worker"]
        == NATIVE_ORIGINAL_GENERATOR_SHA256,
        "later exporter identity cannot replace the original declaration",
    )
    manifest: dict[str, str] = {}
    for line in manifest_raw.decode("utf-8").splitlines():
        fields = line.split("  ")
        require(len(fields) == 2, "later source manifest row differs")
        digest, name = fields
        path = pub.relative_path(name)
        require(len(path.parts) == 1 and name not in manifest, "later source manifest name differs")
        manifest[name] = require_nonzero_hex(digest, 64)
    require(0 < len(manifest) <= 128, "later source manifest is empty or oversized")
    for item in [*metadata, later["received_generator_metadata"]]:
        require(
            manifest.get(item["path"].removeprefix(NATIVE_PREFIX)) == item["sha256"],
            "later source metadata is not bound by its received manifest",
        )
    linkage = record["original_byte_linkage"]
    require(
        linkage["status"] == "verified_tested_exports_only"
        and linkage["source_package_declarations_match"] is True
        and linkage["all_required_export_bytes_match"] is True
        and linkage["reviewed_source_revision"] == later_revision
        and linkage["source_dates_inferred_from_package_versions"] is False
        and linkage["historical_database_hashes_inferred_from_export_matches"] is False,
        "original export linkage is incomplete or exceeds its scope",
    )
    linked = pipeline.records(linkage["required_original_members"])
    require(
        [item["path"] for item in linked] == list(NATIVE_LINKAGE),
        "original export linkage inventory differs",
    )
    for item in linked:
        identity = identities[item["path"]]
        require(
            type(item["original_size_bytes"]) is int
            and type(item["later_size_bytes"]) is int
            and item["original_size_bytes"] == item["later_size_bytes"] == identity["size_bytes"]
            and item["original_sha256"] == item["later_sha256"] == identity["sha256"]
            and item["byte_identical"] is True
            and manifest.get(item["path"].removeprefix(NATIVE_PREFIX)) == item["later_sha256"],
            "original exported bytes do not match the separately received installation",
        )
    review = record["preservation_licence_review"]
    require(
        review["status"] == "accepted_source_specific_preservation"
        and review["decision"] == "eligible_unchanged_original_archive_with_companion",
        "source-specific preservation review is incomplete",
    )
    require_nonzero_hex(review["evidence_revision"], 40)
    for reviewer in (review["reviewer"], linkage["independent_reviewer"]):
        require(
            type(reviewer) is str
            and bool(reviewer.strip())
            and len(reviewer.encode("utf-8")) <= 256
            and reviewer != record["companion_author"]
            and not any(ord(character) < 32 for character in reviewer),
            "independent source review identity is missing",
        )
    proposal = record["deferred_profile_proposal"]
    require(
        proposal["name"] == NATIVE_FORMAT
        and proposal["implemented"] is True
        and all(
            type(proposal[key]) is int and proposal[key] == value
            for key, value in (
                ("archive_max_bytes", NATIVE_MAX_ARCHIVE),
                ("expanded_max_bytes", NATIVE_MAX_UNPACKED),
                ("member_max_bytes", NATIVE_MAX_MEMBER),
            )
        )
        and proposal["companion_separate_from_original_zip"] is True
        and proposal["existing_rv_canary_caps_unchanged"] is True
        and proposal["research_envelope_validation"] == "not_applicable_native_reference_diagnostic"
        and proposal["measurement_complete"] is False
        and proposal["publisher_path"] == "tools/hf-release/performance_evidence.py",
        "native profile authority or limits differ",
    )
    material = {NATIVE_COMPANION: raw}
    notice = companion_pin(record["companion_notice"], NATIVE_NOTICE, NATIVE_METADATA_MAX)
    material[NATIVE_NOTICE] = companion_bytes(root, notice)
    licences = pipeline.records(record["licence_text_inventory"])
    require(
        [item["path"] for item in licences] == list(NATIVE_LICENCES),
        "native full-licence inventory differs",
    )
    for item in licences:
        name = item["path"]
        size, digest = NATIVE_LICENCES[name]
        require(
            type(item["size_bytes"]) is int
            and (item["size_bytes"], item["sha256"]) == (size, digest)
            and item.get("text_bytes_unchanged", True) is True,
            "native full-licence text identity differs",
        )
        material[name] = companion_bytes(root, item)
    require_companion_tracking(root)
    return record, material


def verify_native_bundle(bundle: Path, source: Record, companion: Record) -> Record:
    # Structural ZIP/CRC verification remains replay.validate_archive's job.
    # This additional pass binds every retained member to the reviewed hashes.
    require(source["format"] == NATIVE_FORMAT, "unexpected native-reference format")
    identities = native_member_identities(companion, source)
    for name, item in identities.items():
        pub.verify_file(
            pub.local_path(bundle, name),
            {
                "path_in_repo": name,
                "size_bytes": item["size_bytes"],
                "sha256": item["sha256"],
                "redistribution_basis": "Reviewed source-specific native-reference companion",
            },
        )
    return {
        "schema_version": 1,
        "stage": "native_reference_preservation_verification",
        "source_artifact": source,
        "attribution_companion": source["attribution_companion"],
        "original_worker_schema_verification": "not_applicable",
        "original_bytes_modified": False,
        "checks": [
            {
                "check": "complete_original_member_hash_inventory",
                "member_count": NATIVE_MEMBER_COUNT,
                "inventory_sha256": NATIVE_HASHES_SHA256,
            }
        ],
        "research_envelope_validation": "not_applicable_native_reference_diagnostic",
        "research_envelope_verifier_executed": False,
        "measurement_complete": False,
        "historical_full_database_identity_recovered": False,
        "scientific_admission": False,
        "sample_admission": False,
        "performance_acceptance": False,
        "production_default_changed": False,
    }


def require_upload_context(revision: str) -> None:
    gate.require_context(revision)
    gate.require_current_source(revision, time.monotonic() + 30)


def read_plan(raw: bytes) -> Record:
    plan = document(raw)
    require(
        set(plan)
        == {
            "schema_version",
            "repo_id",
            "purpose",
            "scientific_admission",
            "performance_acceptance",
            "artifacts",
        }
        and type(plan["schema_version"]) is int
        and plan["schema_version"] == 1
        and plan["repo_id"] == pub.HUB_REPOSITORY
        and plan["purpose"] in ("synthetic_performance_evidence_preservation", NATIVE_PURPOSE)
        and plan["scientific_admission"] is False
        and plan["performance_acceptance"] is False,
        "performance preservation boundary differs",
    )
    sources = pipeline.records(plan["artifacts"])
    require(0 < len(sources) <= 8, "invalid evidence artifact count")
    native_mode = plan["purpose"] == NATIVE_PURPOSE
    require(not native_mode or len(sources) == 1, "native preservation requires its single archive")
    seen: set[tuple[str, int]] = set()
    fields = {
        "repository",
        "repository_id",
        "workflow_path",
        "workflow_id",
        "source_revision",
        "run_id",
        "run_attempt",
        "conclusion",
        "artifact_id",
        "artifact_name",
        "size_bytes",
        "sha256",
        "format",
        "block",
        "record_state",
        "worker_schema_verification",
        "zip_members",
    }
    for source in sources:
        native = source.get("format") == NATIVE_FORMAT
        require(native == native_mode, "native and synthetic evidence purposes cannot be mixed")
        selected_fields = fields | ({"attribution_companion"} if native else set[str]())
        require(
            selected_fields <= set(source) <= selected_fields | {"event", "created_at"},
            "unknown or missing artifact field",
        )
        event = source_event(source)
        for key in (
            "repository_id",
            "workflow_id",
            "run_id",
            "run_attempt",
            "artifact_id",
            "size_bytes",
        ):
            require(type(source[key]) is int and source[key] > 0, "invalid artifact integer")
        archive_limit, member_limit_bytes, unpacked_limit = archive_limits(source)
        require(source["size_bytes"] <= archive_limit, "artifact exceeds preservation bound")
        for key, size in (("source_revision", 40), ("sha256", 64)):
            pipeline.hex_value(source[key], size)
            require(bool(source[key].strip("0")), "zero artifact identity")
        require(
            source["record_state"] in ("complete", "failed_partial")
            and source["worker_schema_verification"]
            in (("not_applicable",) if native else ("not_executed", "executed", "unavailable"))
            and source["conclusion"] in ("success", "failure", "cancelled", "timed_out"),
            "invalid original disposition",
        )
        require(
            source["worker_schema_verification"] != "unavailable"
            or source["record_state"] == "failed_partial",
            "complete evidence cannot lack an original disposition",
        )
        if native:
            require(
                all(
                    type(source.get(key)) is type(value) and source[key] == value
                    for key, value in NATIVE_SOURCE.items()
                )
                and source["block"] is None
                and source["record_state"] == "complete"
                and source["worker_schema_verification"] == "not_applicable",
                "native-reference original producer differs",
            )
            companion_pin(source["attribution_companion"], NATIVE_COMPANION, MAX_MEMBER)
        elif source["format"] == "rv_canary_v1":
            require(
                event == "push"
                and source["repository"] == gate.REPOSITORY
                and source["repository_id"] == gate.REPOSITORY_ID
                and source["workflow_path"] == ".github/workflows/native-methylaid-qc.yml"
                and source["workflow_id"] == 441936482
                and source["block"] is None
                and source["artifact_name"] == "performance-canary-" + source["source_revision"],
                "RV artifact producer differs",
            )
        else:
            require(
                source["repository"] == "edithatogo/limma-rust"
                and source["repository_id"] == 1467383364
                and source["workflow_path"] == ".github/workflows/performance-qualification.yml"
                and source["workflow_id"] == LM_WORKFLOW_ID
                and source["format"] in ("lm_block_v1", "lm_cohort_v1", "lm_window_v1"),
                "LM artifact producer differs",
            )
            suffix = f"{source['run_id']}-{source['run_attempt']}"
            if source["format"] == "lm_block_v1":
                require(type(source["block"]) is int and 0 <= source["block"] < 6, "invalid block")
                expected = f"limma-performance-block-{source['block']}-{suffix}"
            else:
                require(source["block"] is None, "cohort has a block identity")
                role = "window" if source["format"] == "lm_window_v1" else "cohort"
                expected = f"limma-performance-{role}-{suffix}"
            if source["format"] == "lm_window_v1":
                require(
                    source["worker_schema_verification"] != "executed",
                    "a window assessment contains no research envelopes",
                )
            require(source["artifact_name"] == expected, "LM artifact name differs")
        identity = (source["repository"], source["artifact_id"])
        require(identity not in seen, "duplicate artifact identity")
        seen.add(identity)
        raw_members = source["zip_members"]
        member_limit = (
            NATIVE_MEMBER_COUNT
            if native
            else MAX_WINDOW_MEMBERS
            if source["format"] == "lm_window_v1"
            else 128
        )
        require(
            type(raw_members) is dict and 0 < len(raw_members) <= member_limit,
            "invalid member inventory",
        )
        members = cast(dict[str, Any], raw_members)
        if native:
            require(
                len(members) == NATIVE_MEMBER_COUNT
                and pipeline.digest(canonical(members)) == NATIVE_SIZES_SHA256,
                "native-reference original member inventory differs",
            )
        else:
            permitted = allowed_members(source)
            require(set(raw_members) <= permitted, "unreviewed archive filename")
            if source["record_state"] == "complete":
                require(set(members) == permitted, "incomplete original evidence bundle")
            else:
                require(
                    "receipt.json" in members
                    or "failure.json" in members
                    or any(name.endswith("/failure.json") for name in members),
                    "failed original lacks an outcome",
                )
        for name, size in members.items():
            pub.relative_path(name)
            empty_diagnostic = source["format"] == "lm_window_v1" and (
                name == f"{WINDOW_HISTORY}/artifact-requests.tsv" or name.endswith("/download.log")
            )
            minimum = 0 if empty_diagnostic or native else 1
            require(
                type(size) is int and minimum <= size <= member_limit_bytes,
                "invalid member size",
            )
        require(sum(members.values()) <= unpacked_limit, "unpacked evidence exceeds bound")
    return plan


def require_source(root: Path, revision: str, upload: bool) -> None:
    pipeline.hex_value(revision, 40)
    require(
        root.resolve() == ROOT.resolve()
        and Path(__file__).resolve()
        == pub.local_path(root, "tools/hf-release/performance_evidence.py"),
        "performance publisher is outside the source checkout",
    )
    for module, path in (
        (pub, "tools/hf-release/publisher.py"),
        (pipeline, "tools/hf-release/pipeline.py"),
        (canary, "scripts/tests/performance_harness_canary.py"),
        (replay, "scripts/publish_limma_replay_evidence.py"),
        (gate, "scripts/publisher_strict_gate.py"),
    ):
        require(
            module.__file__ is not None
            and Path(module.__file__).resolve() == pub.local_path(root, path),
            "imported publisher code is outside the reviewed checkout",
        )
    actual = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    require(actual == revision, "publisher checkout revision differs")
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
        require_upload_context(revision)


def validate_run(value: Record, source: Record) -> None:
    expected = {
        "id": source["run_id"],
        "run_attempt": source["run_attempt"],
        "workflow_id": source["workflow_id"],
        "path": source["workflow_path"],
        "head_sha": source["source_revision"],
        "head_branch": "main",
        "event": source_event(source),
        "status": "completed",
        "conclusion": source["conclusion"],
    }
    if "created_at" in source:
        expected["created_at"] = source["created_at"]
    require(
        all(
            type(value.get(key)) is type(wanted) and value[key] == wanted
            for key, wanted in expected.items()
        ),
        "producer run identity differs",
    )
    for key in ("repository", "head_repository"):
        repository = value.get(key)
        require(
            type(repository) is dict
            and repository.get("id") == source["repository_id"]
            and repository.get("full_name") == source["repository"],
            "producer repository differs",
        )


def inherited_verifier(root: Path, directory: Path) -> Record:
    pin = canary.validate_pin(document(pub.local_path(root, PIN).read_bytes()))
    expected = {
        "scripts/performance_measurement.py",
        "scripts/bounded_process.py",
        "scripts/paired_performance_budget.py",
        "scripts/research_evidence.py",
        "schemas/research-evidence-run.schema.json",
        "tooling/estate-evidence-requirements.txt",
    }
    require(
        {item["path"] for item in pin["files"]} == expected, "incomplete received verifier closure"
    )
    for item in pin["files"]:
        path = pub.local_path(directory, item["path"])
        canary.verified_bytes(canary.read_bytes(path), item)
    return pin


def archived_source(source: Record) -> replay.Artifact:
    return cast(
        replay.Artifact,
        {
            "artifact_id": source["artifact_id"],
            "artifact_name": source["artifact_name"],
            "repository": source["repository"],
            "repository_id": source["repository_id"],
            "run_id": source["run_id"],
            "head_revision": source["source_revision"],
            "checkout_revision": source["source_revision"],
            "source_path": "artifacts/evidence.zip",
            "size_bytes": source["size_bytes"],
            "sha256": source["sha256"],
            "zip_members": source["zip_members"],
        },
    )


def record_paths(source: Record) -> list[tuple[str, str, str, str]]:
    if source["format"] == "rv_canary_v1":
        return [("research-run.json", "", "plan.json", "raw-receipt.json")]
    if source["format"] == "lm_block_v1":
        prefix = f"block-{source['block']}"
        return [
            (
                f"{prefix}/{case}-{mode}/research-run.json",
                prefix,
                f"{prefix}/{case}-{mode}/plan.json",
                f"{prefix}/{case}-{mode}/raw.json",
            )
            for case in CASES
            for mode in MODES
        ]
    return []


def validate_lm_cohort(cohort: Record, source: Record) -> None:
    require(
        all(
            cohort.get(key) is False
            for key in ("speedup_claim", "scientific_admission", "acceptance_authorized")
        )
        and cohort["identity"] == lm_identity(source),
        "cohort identity or admission differs",
    )
    if source_event(source) == "schedule":
        binding = cohort["maintenance"]
        require(
            canonical(binding["window"]) == canonical(LM_WINDOW) and binding["event"] == "schedule",
            "scheduled observation boundary differs",
        )
        require(
            utc_timestamp(source["created_at"]) <= utc_timestamp(binding["observed_at"]),
            "observation predates its provider run",
        )
        closure = binding["closure"]
        require(
            type(closure) is dict
            and set(closure) == {"producer_pin", "protocol", "oracle", "source"},
            "scheduled observation closure differs",
        )
        for value in cast(dict[str, Any], closure).values():
            pipeline.hex_value(value, 64)


def window_provider_runs(value: Record) -> list[Record]:
    runs = pipeline.records(value["workflow_runs"])
    require(
        type(value["total_count"]) is int and value["total_count"] == len(runs) <= MAX_WINDOW_RUNS,
        "partial or oversized window provider inventory",
    )
    seen: set[int] = set()
    for run in runs:
        require(
            type(run["id"]) is int
            and run["id"] > 0
            and run["id"] not in seen
            and type(run["run_attempt"]) is int
            and run["run_attempt"] > 0
            and run["event"] == "schedule"
            and run["head_branch"] == "main"
            and run["path"] == ".github/workflows/performance-qualification.yml"
            and run["workflow_id"] == LM_WORKFLOW_ID,
            "window provider identity differs",
        )
        seen.add(run["id"])
        pipeline.hex_value(run["head_sha"], 40)
        require(bool(run["head_sha"].strip("0")), "zero window source revision")
        for key in ("repository", "head_repository"):
            require(
                run[key]["id"] == 1467383364 and run[key]["full_name"] == "edithatogo/limma-rust",
                "window provider repository differs",
            )
        require(
            utc_timestamp(LM_WINDOW["start_inclusive"])
            <= utc_timestamp(run["created_at"])
            < utc_timestamp(LM_WINDOW["end_exclusive"]),
            "window provider date differs",
        )
    return sorted(runs, key=lambda run: (run["created_at"], run["id"]))


# Exact canonical protocol of the scheduled LM02 producer. This does not pin a
# future window or promote the original timing claims.
LM_PROTOCOL_SHA256 = "d82611a01b1489a230aed1d2e183c3abf02bfc78a4b74e081b0611b4ee7720c5"
LM_BLOCKS = range(6)
LM_BUDGET = 500


def window_pair_ids(directory: Path, run: Record, cohort: Record) -> set[str]:
    """Rebuild the named block IDs from both recorded views of provider jobs."""
    selected = document((directory / "provider-jobs.json").read_bytes())
    raw = document((directory / "provider-jobs.raw.json").read_bytes())
    jobs = pipeline.records(raw.get("jobs"))
    require(
        type(raw.get("total_count")) is int
        and raw["total_count"] == len(jobs) <= 100
        and sum(str(job.get("name", "")).startswith("Named workload block") for job in jobs)
        == len(LM_BLOCKS)
        and set(selected) == {str(i) for i in LM_BLOCKS},
        "partial window job assignment",
    )
    job_ids: set[int] = set()
    runners: set[int] = set()
    pair_ids: set[str] = set()
    for block in LM_BLOCKS:
        name = f"Named workload block {block}"
        matching = [j for j in jobs if j.get("name") == name]
        require(len(matching) == 1, "missing or repeated provider block")
        job = matching[0]
        fields = (
            "id",
            "runner_id",
            "runner_name",
            "name",
            "run_id",
            "run_attempt",
            "head_sha",
            "started_at",
            "completed_at",
            "html_url",
        )
        require(
            set(fields) <= job.keys()
            and canonical(selected[str(block)]) == canonical({k: job[k] for k in fields})
            and type(job["id"]) is int
            and job["id"] > 0
            and job["id"] not in job_ids
            and type(job["runner_id"]) is int
            and job["runner_id"] > 0
            and job["runner_id"] not in runners
            and type(job["runner_name"]) is str
            and bool(job["runner_name"].strip())
            and type(job["run_id"]) is int
            and job["run_id"] == run["id"]
            and type(job["run_attempt"]) is int
            and job["run_attempt"] == run["run_attempt"]
            and job["head_sha"] == run["head_sha"]
            and job.get("head_branch") == "main"
            and job["html_url"]
            == f"https://github.com/edithatogo/limma-rust/actions/runs/{run['id']}/job/{job['id']}"
            and job.get("status") == "completed"
            and job.get("conclusion") == "success"
            and utc_timestamp(run["created_at"])
            <= utc_timestamp(job["started_at"])
            <= utc_timestamp(job["completed_at"])
            <= utc_timestamp(cohort["maintenance"]["observed_at"]),
            "window provider block identity or execution differs",
        )
        job_ids.add(job["id"])
        runners.add(job["runner_id"])
        assignment = {
            **cohort["identity"],
            "block": block,
            "runner_name": job["runner_name"],
            "job_name": name,
        }
        pair_ids.add(pipeline.digest(canonical(assignment)))
    return pair_ids


def validate_window_control(receipt: Record, mode: str, context: str, pair_ids: set[str]) -> None:
    """Check the fixed six-block signals without inferring independence or speedup."""
    rejected = mode in ("wrong-output", "skipped-work")
    slow = mode == "slowdown"
    expected = {
        "schema_version": 1,
        "budget_basis_points": LM_BUDGET,
        "expected_pairs": 6,
        "attempted_blocks": 6,
        "observed_pairs": 6,
        "usable_pairs": 0 if rejected else 6,
        "at_budget": 0,
        "above_budget": 6 if slow else 0,
        "below_budget": 6 if mode == "normal" else 0,
        "classification": "inconclusive"
        if rejected
        else ("regression_signal" if slow else "within_budget_signal"),
        "acceptance_authorized": False,
        "provenance_verified": False,
    }
    summaries = pipeline.records(receipt.get("block_summaries"))
    require(
        len(summaries) == 6
        and canonical({k: v for k, v in receipt.items() if k != "block_summaries"})
        == canonical(expected),
        "qualified window control result differs",
    )
    disposition = {
        "schema_version": 1,
        "retained_observations": 8,
        "independent_blocks_verified": False,
        "provenance_verified": False,
        "acceptance_authorized": False,
        "rejection_reasons": ["stdout_oracle_mismatch"] if rejected else [],
    }
    seen: set[str] = set()
    for summary in summaries:
        pair = summary.get("pair")
        require(
            type(pair) is dict
            and canonical({k: v for k, v in summary.items() if k != "pair"})
            == canonical(disposition),
            "qualified window block disposition differs",
        )
        pair = cast(Record, pair)
        name = pipeline.hex_value(pair.get("pair_id"))
        require(
            set(pair)
            == {
                "pair_id",
                "baseline_context",
                "candidate_context",
                "stable",
                "oracle_match",
                "baseline_ns",
                "candidate_ns",
            }
            and name in pair_ids
            and name not in seen
            and pair.get("baseline_context") == pair.get("candidate_context") == context
            and pair.get("stable") is True
            and pair.get("oracle_match") is (not rejected)
            and all(
                type(pair.get(k)) is int and 0 < pair[k] <= 10**15
                for k in ("baseline_ns", "candidate_ns")
            ),
            "qualified window pair identity or oracle differs",
        )
        seen.add(name)
        # At n=6 the frozen one-sided sign rule requires all six strict
        # directions. An equality at 5% cannot count for either signal.
        delta = pair["candidate_ns"] * 10000 - pair["baseline_ns"] * (10000 + LM_BUDGET)
        require(
            rejected or (delta > 0 if slow else delta < 0), "qualified window direction differs"
        )


def validate_window_family(directory: Path, run: Record, cohort: Record, anchor: Record) -> None:
    groups = cohort.get("comparisons_by_runtime_stratum")
    original = anchor.get("comparisons_by_runtime_stratum")
    require(
        set(cohort)
        == {
            "schema_version",
            "status",
            "identity",
            "expected_blocks",
            "missing_blocks",
            "distinct_provider_runner_assignments_observed",
            "comparisons_by_runtime_stratum",
            "maintenance",
            "acceptance_authorized",
            "scientific_admission",
            "speedup_claim",
            "producer_authentication_verified",
            "durable_retention_verified",
            "statistical_independence_attested",
        }
        and set(cohort["maintenance"]) == {"closure", "event", "observed_at", "window"}
        and type(cohort.get("schema_version")) is int
        and cohort["schema_version"] == 1
        and cohort.get("status") == "collected"
        and canonical(cohort.get("expected_blocks")) == canonical(list(LM_BLOCKS))
        and cohort.get("missing_blocks") == []
        and cohort.get("distinct_provider_runner_assignments_observed") is True
        and all(
            cohort.get(k) is False
            for k in (
                "statistical_independence_attested",
                "durable_retention_verified",
                "producer_authentication_verified",
            )
        )
        and all(v.strip("0") for v in cohort["maintenance"]["closure"].values())
        and cohort["maintenance"]["closure"]["protocol"] == LM_PROTOCOL_SHA256
        and cohort["maintenance"]["closure"] == anchor["maintenance"]["closure"]
        and type(groups) is dict
        and type(original) is dict
        and set(groups) == set(original)
        and len(groups) == len(CASES) * len(MODES),
        "window source, closure or complete comparison family differs",
    )
    groups = cast(Record, groups)
    context = pipeline.hex_value(next(iter(groups)).split("/")[-1])
    pair_ids = window_pair_ids(directory, run, cohort)
    for case in CASES:
        for mode in MODES:
            item = groups.get(f"{case}/{mode}/{context}")
            require(type(item) is dict, "missing or split window runtime stratum")
            validate_window_control(cast(Record, item), mode, context, pair_ids)


def validate_window(bundle: Path, source: Record) -> None:
    """Bind original diagnostic history without rerunning the maturity assessment."""
    members = cast(dict[str, int], source["zip_members"])
    run_members = window_run_members(source)
    for name in members:
        if name.endswith("/failure.json"):
            failure = document((bundle / name).read_bytes())
            require(
                set(failure) == {"status", "reason", "acceptance_authorized"}
                and failure["status"] == "failed"
                and type(failure["reason"]) is str
                and failure["acceptance_authorized"] is False,
                "window failure disposition differs",
            )
    inventory_name = f"{WINDOW_HISTORY}/provider-runs.json"
    report_name = f"{WINDOW_ASSESSMENT}/window-assessment.json"
    if inventory_name not in members:
        require(
            source["record_state"] == "failed_partial"
            and not run_members
            and report_name not in members,
            "window history lacks its provider inventory",
        )
        return
    runs = window_provider_runs(document((bundle / inventory_name).read_bytes()))
    requested = "".join(f"{run['id']}\t{run['run_attempt']}\n" for run in runs).encode("ascii")
    require(
        (bundle / WINDOW_HISTORY / "artifact-requests.tsv").read_bytes() == requested,
        "window download requests omit or replace a provider observation",
    )
    require(
        {run_id for run_id, _ in run_members.values()} == {run["id"] for run in runs},
        "window history omits or adds a provider run",
    )
    available: set[int] = set()
    for run in runs:
        prefix = f"{WINDOW_HISTORY}/run-{run['id']}"
        leaves = {leaf for run_id, leaf in run_members.values() if run_id == run["id"]}
        require(
            {"download.log", "download-exit.txt"} <= leaves,
            "window download outcome is missing",
        )
        raw_exit = (bundle / prefix / "download-exit.txt").read_bytes()
        require(
            re.fullmatch(rb"(0|[1-9][0-9]{0,2})\n", raw_exit) is not None and int(raw_exit) <= 255,
            "invalid window download exit",
        )
        if (
            int(raw_exit) == 0
            and {"cohort.json", "provider-jobs.json", "provider-jobs.raw.json"} <= leaves
            and "failure.json" not in leaves
        ):
            available.add(run["id"])
    if report_name not in members:
        require(source["record_state"] == "failed_partial", "missing window assessment")
        return
    report = document((bundle / report_name).read_bytes())
    require(
        set(report)
        == {
            "schema_version",
            "window",
            "assessed_at",
            "status",
            "holds",
            "expected_dates",
            "missing_elapsed_dates",
            "pending_dates",
            "same_day_repeats",
            "provider_runs_retained",
            "distinct_observation_days",
            "qualified_distinct_days",
            "observations",
            "source_anchor_run_id",
            "source_anchor_revision",
            "speedup_claim",
            "acceptance_authorized",
            "scientific_admission",
            "durable_retention_verified",
            "frontier_maturity_certified",
            "rollback",
            "identity",
            "event",
        }
        and type(report["schema_version"]) is int
        and report["schema_version"] == 1
        and report["identity"] == lm_identity(source)
        and report["event"] == "schedule"
        and canonical(report["window"]) == canonical(LM_WINDOW)
        and all(
            report[key] is False
            for key in (
                "speedup_claim",
                "acceptance_authorized",
                "scientific_admission",
                "durable_retention_verified",
                "frontier_maturity_certified",
            )
        ),
        "window assessment identity, scope or admission differs",
    )
    assessed = utc_timestamp(report["assessed_at"])
    require(
        utc_timestamp(source["created_at"])
        <= assessed
        < utc_timestamp(LM_WINDOW["end_exclusive"]) + timedelta(days=1),
        "window assessment time differs",
    )
    observations = pipeline.records(report["observations"])
    require(
        type(report["provider_runs_retained"]) is int
        and report["provider_runs_retained"] == len(runs) == len(observations)
        and report["status"] in ("held", "observation_window_complete")
        and type(report["holds"]) is list
        and all(type(reason) is str for reason in cast(list[Any], report["holds"]))
        and bool(report["holds"]) == (report["status"] == "held")
        and (bool(runs) or report["status"] == "held")
        and type(report["rollback"]) is str,
        "window assessment dropped observations or promoted an empty inventory",
    )
    qualified: set[str] = set()
    days: dict[str, list[int]] = {}
    # Even a held first run is the anchor. Never promote a later observation
    # into this role. Fully held histories still retain their partial artifacts.
    anchor: Record = {}
    if any(row.get("holds") == [] for row in observations):
        first_run = runs[0]
        require(first_run["id"] in available, "qualified window lacks original anchor")
        anchor = document(
            (bundle / WINDOW_HISTORY / f"run-{first_run['id']}" / "cohort.json").read_bytes()
        )
        validate_lm_cohort(
            anchor,
            {
                **source,
                "format": "lm_cohort_v1",
                "run_id": first_run["id"],
                "run_attempt": first_run["run_attempt"],
                "source_revision": first_run["head_sha"],
                "created_at": first_run["created_at"],
            },
        )
        require(
            utc_timestamp(anchor["maintenance"]["observed_at"]) <= assessed,
            "anchor postdates its assessment",
        )
    for run, row in zip(runs, observations, strict=True):
        day = run["created_at"][:10]
        days.setdefault(day, []).append(run["id"])
        require(
            set(row) == {"run_id", "run_attempt", "day", "expected_blocks", "holds"}
            and row["run_id"] == str(run["id"])
            and type(row["run_attempt"]) is int
            and row["run_attempt"] == run["run_attempt"]
            and row["day"] == day
            and canonical(row["expected_blocks"]) == canonical([0, 1, 2, 3, 4, 5])
            and type(row["holds"]) is list
            and all(type(reason) is str for reason in cast(list[Any], row["holds"])),
            "window assessment observation identity differs",
        )
        if not row["holds"]:
            require(
                run["status"] == "completed"
                and run["conclusion"] == "success"
                and run["run_attempt"] == 1
                and len(days[day]) == 1
                and run["head_sha"] == runs[0]["head_sha"]
                and run["id"] in available,
                "failed, repeated or missing history became a qualified observation",
            )
            cohort = document(
                (bundle / WINDOW_HISTORY / f"run-{run['id']}" / "cohort.json").read_bytes()
            )
            child_source = {
                **source,
                "format": "lm_cohort_v1",
                "run_id": run["id"],
                "run_attempt": run["run_attempt"],
                "source_revision": run["head_sha"],
                "created_at": run["created_at"],
            }
            validate_lm_cohort(cohort, child_source)
            validate_window_family(
                bundle / WINDOW_HISTORY / f"run-{run['id']}", run, cohort, anchor
            )
            require(
                utc_timestamp(cohort["maintenance"]["observed_at"]) <= assessed,
                "qualified cohort postdates its assessment",
            )
            qualified.add(day)
    first = utc_timestamp(LM_WINDOW["start_inclusive"])
    expected_days = [(first + timedelta(days=index)).date().isoformat() for index in range(14)]
    missing = [day for day in expected_days if day not in days]
    repeats = {day: ids for day, ids in days.items() if len(ids) > 1}
    require(
        report["source_anchor_run_id"] == (str(runs[0]["id"]) if runs else None)
        and report["source_anchor_revision"] == (runs[0]["head_sha"] if runs else None)
        and report["qualified_distinct_days"] == sorted(qualified)
        and type(report["distinct_observation_days"]) is int
        and report["distinct_observation_days"] == len(days)
        and report["expected_dates"] == expected_days
        and report["missing_elapsed_dates"] == missing
        and report["pending_dates"] == []
        and report["same_day_repeats"] == repeats
        and (not (missing or repeats) or report["status"] == "held")
        and (
            report["status"] != "observation_window_complete"
            or (
                len(qualified) >= LM_WINDOW["minimum_distinct_observation_days"]
                and not any(row["holds"] for row in observations)
            )
        ),
        "window source anchor or observation denominator differs",
    )


def validate_contents(bundle: Path, source: Record) -> list[tuple[str, str, str, str]]:
    require(source["format"] != NATIVE_FORMAT, "native references need companion verification")
    records = [row for row in record_paths(source) if row[0] in source["zip_members"]]
    if source["record_state"] == "complete":
        require(len(records) == len(record_paths(source)), "missing research envelope")
    checked_records: list[tuple[str, str, str, str]] = []
    for record_name, prefix, plan_name, raw_name in records:
        complete_measurement = (
            plan_name in source["zip_members"] and raw_name in source["zip_members"]
        )
        require(
            complete_measurement or source["record_state"] == "failed_partial",
            "partial measurement record",
        )
        checked_records.append(
            (record_name, prefix, plan_name, raw_name)
            if complete_measurement
            else (record_name, prefix, "", "")
        )
        record = document((bundle / record_name).read_bytes())
        expected_id = (
            f"github-{source['run_id']}-{source['run_attempt']}"
            if source["format"] == "rv_canary_v1"
            else f"gha-{source['run_id']}-{source['run_attempt']}-block-{source['block']}"
        )
        require(
            record["definition"]["repository"] == source["repository"]
            and record["definition"]["source_revision"] == source["source_revision"]
            and record["attempt"]["id"] == expected_id
            and record["attempt"]["scientific_status"] == "not_assessed"
            and record["attempt"]["publication_status"] == "not_published",
            "measurement source or admission differs",
        )
        if complete_measurement:
            plan = document((bundle / plan_name).read_bytes())
            require(
                plan["run_id"] == record["run_id"]
                and plan["attempt_id"] == expected_id
                and all(
                    arm["source_revision"] == source["source_revision"]
                    for arm in plan["arms"].values()
                ),
                "measurement plan differs",
            )
        if source["worker_schema_verification"] == "executed":
            worker_name = (
                "research-verification.json"
                if source["format"] == "rv_canary_v1"
                else record_name.replace("research-run.json", "verification.json")
            )
            worker = document((bundle / worker_name).read_bytes())
            require(
                worker["attempt_id"] == expected_id
                and worker["run_id"] == record["run_id"]
                and worker["envelope_sha256"] == pipeline.digest(canonical(record))
                and worker["envelope_valid"] is True,
                "stale worker verifier report",
            )
    if source["format"] == "rv_canary_v1":
        receipt = document((bundle / "receipt.json").read_bytes())
        require(
            all(
                receipt.get(key) is False
                for key in ("scientific_admission", "speedup_claim", "acceptance_authorized")
            ),
            "original canary makes an admission claim",
        )
        if (
            source["worker_schema_verification"] == "not_executed"
            and source["record_state"] == "complete"
        ):
            require(
                receipt.get("research_envelope_validation") == "central_verifier_not_executed",
                "historical verifier disposition differs",
            )
        if "oracle-binding.json" in source["zip_members"]:
            oracle = document((bundle / "oracle-binding.json").read_bytes())
            require(
                oracle["scope"] == "invented_HM450_native_intermediate_summary_only",
                "non-synthetic oracle scope",
            )
        inventory = document((bundle / "artifact-hashes.json").read_bytes())
        expected = set(source["zip_members"]) - {
            "artifact-hashes.json",
            "research-verification.json",
        }
        require(set(inventory) == expected, "partial original artifact inventory")
        for name, item in inventory.items():
            raw = (bundle / name).read_bytes()
            require(
                item == {"sha256": pipeline.digest(raw), "size_bytes": len(raw)},
                "original artifact hash differs",
            )
    elif source["format"] == "lm_block_v1":
        folder = bundle / f"block-{source['block']}"
        if (folder / "block.json").is_file():
            identity = document((folder / "block.json").read_bytes())
            require(
                all(
                    identity.get(key) == value
                    for key, value in {
                        "repository": source["repository"],
                        "source_revision": source["source_revision"],
                        "run_id": str(source["run_id"]),
                        "run_attempt": str(source["run_attempt"]),
                        "block": source["block"],
                    }.items()
                ),
                "LM block identity differs",
            )
            if (folder / "oracle.json").is_file():
                oracle = document((folder / "oracle.json").read_bytes())
                require(
                    oracle["fresh_R_execution"] is False and bool(oracle["files"]),
                    "LM reference provenance differs",
                )
    elif source["format"] == "lm_window_v1":
        validate_window(bundle, source)
    elif "cohort.json" in source["zip_members"]:
        validate_lm_cohort(document((bundle / "cohort.json").read_bytes()), source)
    return checked_records


VERIFY = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import research_evidence as research
import performance_measurement as performance
root = Path(sys.argv[2])
results = []
for record_name, prefix, plan_name, raw_name in json.loads(sys.argv[3]):
    record = research.load_json(root / record_name)
    measurement = None
    if plan_name:
        plan = research.load_json(root / plan_name)
        raw = research.load_json(root / raw_name)
        measurement = performance.summarize_block(plan, raw)
    results.append({
        "record": record_name,
        "envelope": research.verify_artifacts(record, root / prefix),
        "measurement": measurement,
    })
print(json.dumps({"records": results}, sort_keys=True))
"""


def verify_bundle(
    bundle: Path, source: Record, verifier: Path, python: Path, pin: Record
) -> Record:
    records = validate_contents(bundle, source)
    result = subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            VERIFY,
            str(verifier / "scripts"),
            str(bundle),
            json.dumps(records),
        ],
        check=True,
        capture_output=True,
        timeout=60,
        env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONNOUSERSITE": "1"},
    )
    report = document(result.stdout)
    require(
        set(report) == {"records"} and len(report["records"]) == len(records),
        "incomplete verifier response",
    )
    for row, expected in zip(report["records"], records, strict=True):
        record = document((bundle / expected[0]).read_bytes())
        envelope = row["envelope"]
        require(
            row["record"] == expected[0]
            and envelope["envelope_valid"] is True
            and envelope["attempt_id"] == record["attempt"]["id"]
            and envelope["run_id"] == record["run_id"]
            and envelope["envelope_sha256"] == pipeline.digest(canonical(record))
            and envelope["scientific_status_verified"] is False,
            "stale or partial verifier response",
        )
    result_record: Record = {
        "schema_version": 1,
        "stage": "preservation_verification",
        "source_artifact": source,
        "verifier_repository": pin["repository"],
        "verifier_revision": pin["revision"],
        "original_worker_schema_verification": source["worker_schema_verification"],
        "original_bytes_modified": False,
        "checks": report["records"],
        "scientific_admission": False,
        "performance_acceptance": False,
        "measurement_complete": source["record_state"] == "complete",
    }
    if source["format"] == "lm_window_v1":
        result_record.update(
            measurement_complete=False,
            research_envelope_validation="not_applicable_diagnostic_window",
            window_assessment_recomputed=False,
            frontier_maturity_certified=False,
        )
    return result_record


def preserve(
    root: Path,
    work: Path,
    revision: str,
    verifier: Path,
    python: Path,
    upload: bool,
    receipt: Record,
    api: HfApi | None = None,
) -> None:
    from huggingface_hub import HfApi

    # The first check is local only. A held native companion must fail before
    # Strict/provider queries or construction of any Hub client.
    require_source(root, revision, False)
    raw_plan = pub.local_path(root, PLAN).read_bytes()
    plan = read_plan(raw_plan)
    native = plan["purpose"] == NATIVE_PURPOSE
    companion: Record = {}
    material: dict[str, bytes] = {}
    if native:
        companion, material = native_companion(root, plan["artifacts"][0])
    if upload:
        require_upload_context(revision)
    pin: Record = {} if native else inherited_verifier(root, verifier)
    namespace = "native-reference" if native else "performance"
    require(not work.exists() and not work.is_symlink(), "existing evidence work needs inspection")
    work.mkdir(parents=True, mode=0o700, exist_ok=False)
    api = api if api is not None else HfApi(token=False)
    info = api.repo_info(pub.HUB_REPOSITORY, repo_type="dataset")
    require(info.private is False, "existing evidence target must be public")
    parent = pipeline.hex_value(info.sha, 40)
    payloads: list[pub.Payload] = []
    for source in plan["artifacts"]:
        prefix = (
            f"evidence/{namespace}/{source['repository'].replace('/', '--')}/"
            f"{source['source_revision']}/{source['run_id']}-{source['run_attempt']}/"
            f"{source['artifact_id']}"
        )
        selected = work / str(source["artifact_id"])
        selected.mkdir()
        archive = selected / "artifact.zip"
        artifact = pub.Payload(
            prefix + "/artifact.zip", archive, source["size_bytes"], source["sha256"], None
        )
        provenance = pub.bytes_payload(
            prefix + "/provider.json",
            canonical(
                {
                    "schema_version": 1,
                    "source": source,
                    "artifact_provider_verified": True,
                    "run_provider_verified": True,
                }
            )
            + b"\n",
        )
        occupied = api.get_paths_info(
            pub.HUB_REPOSITORY,
            [artifact.path_in_repo, provenance.path_in_repo],
            repo_type="dataset",
            revision=parent,
        )
        if occupied:
            pub.verify_remote(api, pub.HUB_REPOSITORY, parent, [artifact, provenance])
            cached = pub.public_download(pub.HUB_REPOSITORY, artifact.path_in_repo, parent)
            with cached.open("rb") as handle:
                content = handle.read(source["size_bytes"] + 1)
            require(len(content) == source["size_bytes"], "retained archive size differs")
            archive.write_bytes(content)
        else:
            response = subprocess.run(
                [
                    "gh",
                    "api",
                    f"repos/{source['repository']}/actions/runs/"
                    f"{source['run_id']}/attempts/{source['run_attempt']}",
                ],
                check=True,
                capture_output=True,
                timeout=30,
            )
            validate_run(document(response.stdout), source)
            replay.download_artifact(
                archived_source(source),
                archive,
                repository=source["repository"],
                repository_id=source["repository_id"],
            )
        artifact = pub.verify_file(
            archive,
            {
                "path_in_repo": artifact.path_in_repo,
                "size_bytes": source["size_bytes"],
                "sha256": source["sha256"],
                "redistribution_basis": (
                    "Reviewed source-specific native-reference companion"
                    if native
                    else "Public invented qualification data"
                ),
            },
        )
        replay.validate_archive(archive, archived_source(source))
        bundle = selected / "bundle"
        bundle.mkdir()
        with zipfile.ZipFile(archive) as zipped:
            for name in source["zip_members"]:
                destination = pub.local_path(bundle, name)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as handle:
                    handle.write(zipped.read(name))
        checked = (
            verify_native_bundle(bundle, source, companion)
            if native
            else verify_bundle(bundle, source, verifier, python, pin)
        )
        if native:
            payloads.extend(
                pub.bytes_payload(f"{prefix}/attribution/{revision}/{name}", raw)
                for name, raw in material.items()
            )
        checked["publisher_source_revision"] = revision
        payloads.extend(
            [
                artifact,
                provenance,
                pub.bytes_payload(
                    f"{prefix}/preservation/{revision}/verification.json",
                    canonical(checked) + b"\n",
                ),
            ]
        )
    payloads.append(
        pub.bytes_payload(
            f"evidence/{namespace}/plans/{revision}/performance-evidence.json", raw_plan
        )
    )
    receipt.update(
        status="dry_run_verified",
        source_revision=revision,
        plan_sha256=pipeline.digest(raw_plan),
        hub_parent_commit=parent,
        verifier_revision=None if native else pin["revision"],
        original_artifacts=len(plan["artifacts"]),
        objects=[
            {
                "path_in_repo": item.path_in_repo,
                "size_bytes": item.size_bytes,
                "sha256": item.sha256,
            }
            for item in payloads
        ],
    )
    if not upload:
        return
    occupied = api.get_paths_info(
        pub.HUB_REPOSITORY,
        [item.path_in_repo for item in payloads],
        repo_type="dataset",
        revision=parent,
    )
    present = {item.path for item in occupied}
    existing = [item for item in payloads if item.path_in_repo in present]
    if existing:
        pub.verify_remote(api, pub.HUB_REPOSITORY, parent, existing)
    additions = [item for item in payloads if item.path_in_repo not in present]
    # Recheck the complete tracked sidecar snapshot before the final source and
    # compare-and-swap gates. Embedded metadata remains byte-preserving JSON.
    if native:
        _current_companion, current_material = native_companion(root, plan["artifacts"][0])
        require(current_material == material, "native companion changed before publication")
    require_source(root, revision, True)
    if not native:
        inherited_verifier(root, verifier)
    if additions:
        pub.commit_verified_payloads(
            HfApi(),
            pub.HUB_REPOSITORY,
            namespace + "-evidence-" + revision,
            parent,
            additions,
            payloads,
            receipt,
        )
    else:
        receipt.update(
            status="already_published_verified",
            hub_verified_revision=parent,
            remote_objects=pub.verify_remote(api, pub.HUB_REPOSITORY, parent, payloads),
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--verifier-root", required=True, type=Path)
    parser.add_argument("--verifier-python", required=True, type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    receipt: Record = {
        "schema_version": 1,
        "status": "failed",
        "scientific_admission": False,
        "performance_acceptance": False,
    }
    destination = args.receipt.absolute()
    require(
        destination.resolve() == destination
        and not destination.is_symlink()
        and not destination.is_relative_to(ROOT.resolve())
        and not destination.is_relative_to(args.work.resolve()),
        "receipt must be outside the checkout and evidence work",
    )
    try:
        preserve(
            ROOT,
            args.work,
            args.source_revision,
            args.verifier_root,
            args.verifier_python,
            args.upload,
            receipt,
        )
        return 0
    except Exception as error:
        receipt.update(status="failed", failure_type=type(error).__name__)
        return 1
    finally:
        pub.write_receipt(destination, receipt)


if __name__ == "__main__":
    raise SystemExit(main())
