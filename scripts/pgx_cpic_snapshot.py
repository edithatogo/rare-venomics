#!/usr/bin/env python3
"""Check the two dated CPIC references without consulting the mutable catalogue."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

import cpic_silver as silver

PROFILE = "research/qualification/silver-multimodality-2026-12-26/cpic-normalization.json"
PROFILE_SHA = "4230724892b80497c25e3a475dd725c1048c6121cb6882a8eaa65b414bef73f1"
PINS = {
    "2026-10-26": (
        "research/registries/t06-cpic-corpus-pins-2026-12-06.json",
        "849a9f953f2ff4d17e9772bfcff4bcf65ebfe0d2d56e4dc5447a5801dbf4e777",
    ),
    "2026-12-11": (
        "research/registries/t06-cpic-corpus-pins-2026-12-19.json",
        "07ffecc69d57adce360d7c0d496149efd5373bb5e66e217e08590dab6f5725b5",
    ),
}
SELECTED = "reference_bytes_observed_not_admitted"
HELD = "held_reference_identity"
Row = dict[str, Any]


def checked(root: Path, name: str, digest: str) -> bytes:
    path = root / name
    if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_size > 2097152:
        raise ValueError("unsafe snapshot input")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("snapshot input changed")
    return raw


def reconcile(edition: str, register: Row, sources: list[Row]) -> Row:
    """The first register predates the edition field. Its dated URLs remain binding."""
    selected = {
        (item["id"], item["gene"], item["url"], item["size_bytes"], item["sha256"])
        for item in register["files"]
        if item["status"] == SELECTED
    }
    archived = {
        (s["source_record_id"], s["gene_symbol"], s["source_url"], s["size_bytes"], s["sha256"])
        for s in sources
        if s["manifest_path"] != silver.MANIFEST_PATHS[2]
    }
    storage = [
        (s["source_record_id"], s["gene_symbol"])
        for s in sources
        if s["manifest_path"] == silver.MANIFEST_PATHS[2]
    ]
    if (
        register.get("edition", "2026-10-26") != edition
        or register["catalogue_count"] != 785
        or register["status_counts"] != {SELECTED: 15, HELD: 1, "metadata_only_other_type": 769}
        or len(register["files"]) != 16
        or [r["id"] for r in register["files"] if r["status"] == HELD] != [1405723]
        or len(sources) != 16
        or len(selected) != 15
        or selected != archived
        or storage != [(1405723, "MT-RNR1")]
    ):
        raise ValueError("catalogue and Bronze identities disagree")
    return {
        "edition": edition,
        "pin_register_sha256": PINS[edition][1],
        "selected": len(selected),
        "storage_only": len(storage),
        "metadata_only": register["status_counts"]["metadata_only_other_type"],
        "archived_bytes": sum(s["size_bytes"] for s in sources),
    }


def verify(root: Path = silver.ROOT) -> Row:
    profile = json.loads(checked(root, PROFILE, PROFILE_SHA))
    for name, digest in profile["derivation_sha256"].items():
        checked(root, name, digest)
    specs = silver.load_inputs(root)
    if (
        profile["hub_revision"] != silver.HUB_REVISION
        or profile["hub_repository"] != silver.HUB_REPOSITORY
        or profile["source_manifest_set_sha256"] != silver.source_digest(specs)
    ):
        raise ValueError("unreviewed source set")
    editions = [
        reconcile(
            edition,
            json.loads(checked(root, name, digest)),
            [s for s in specs if s["edition"] == edition],
        )
        for edition, (name, digest) in PINS.items()
    ]

    with tempfile.TemporaryDirectory() as tmp:
        result = silver.generate(Path(tmp) / "tables", root=root)
    expected = {
        "files": {name: profile["files"][name] for name in silver.TABLES},
        "query": profile["query"],
        "stats": profile["output_counts"],
        "source_manifest_set_sha256": profile["source_manifest_set_sha256"],
    }
    observed = {name: result[name] for name in expected}
    if json.dumps(observed, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("pinned projection changed")
    return {
        "schema_version": 1,
        "status": "archived_reference_reproduced",
        "hub_revision": silver.HUB_REVISION,
        "profile_sha256": PROFILE_SHA,
        "editions": editions,
        **observed,
        "live_comparison": False,
        "native_support_admitted": False,
        "scientific_acceptance": False,
        "publication": False,
    }


def main() -> None:
    revision = os.environ["GITHUB_SHA"]
    event = os.environ["GITHUB_EVENT_NAME"]
    ref = os.environ["GITHUB_REF"]
    run = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    if (
        os.environ["GITHUB_REPOSITORY"] != "edithatogo/rare-venomics"
        or not re.fullmatch("[0-9a-f]{40}", revision)
        or not all(re.fullmatch("[1-9][0-9]{0,19}", number) for number in (run, attempt))
        or not (
            (event == "workflow_dispatch" and ref == "refs/heads/main")
            or (event == "pull_request" and re.fullmatch("refs/pull/[1-9][0-9]*/merge", ref))
        )
    ):
        raise ValueError("unexpected workflow context")
    receipt = verify()
    receipt.update(source_revision=revision, event=event, ref=ref, run_id=run, run_attempt=attempt)
    with (Path(os.environ["RUNNER_TEMP"]) / "t06-cpic-snapshots.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
