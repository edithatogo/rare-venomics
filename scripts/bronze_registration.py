#!/usr/bin/env python3
"""Draft a review diff for explicitly selected, rights-cleared Bronze manifests.

No acquisition, rights decision, publication, checkout or index write. The
protected review owns the proposed registration and the new planning profile.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/hf-release"))
import experiment_pipeline
import pipeline
import publisher as pub
import rare_disease_evidence as reviews
from dataset_backup_inventory import INVENTORY_PATH

ROOT = Path(__file__).resolve().parents[1]
PLAN = reviews.orchestration.PLAN
WORKFLOW = reviews.WORKFLOW_PATH
STUDY = "research/study-evidence/studies.json"
PUBLISHER = "tools/hf-release/rare_disease_evidence.py"
GUIDE = "research/experiments/rare-disease-orchestration.md"
READER = "scripts/layered_hybrid_graphrag.py"
T09 = "conductor/work-packages/WP-T09-ENVENOMATION-INTAKE-01.json"
T08 = "conductor/work-packages/WP-T08-MEDALLION-CONTRACTS-01.json"
READY = "source_qualified_awaiting_publication"
Record = dict[str, Any]
Selection = tuple[str, str, str]


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError(why)


def encode(value: Record) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def read(root: Path, name: str) -> bytes:
    path = pub.local_path(root, name)
    require(
        path.is_file() and path.stat().st_size <= reviews.MAX_MEMBER, "expected bounded metadata"
    )
    return path.read_bytes()


def replace(body: bytes, old: str, new: str) -> bytes:
    require(body.count(old.encode()) == 1, "missing or ambiguous control")
    return body.replace(old.encode(), new.encode())


def advance(rows: list[Record], name: str, previous: str, current: str) -> None:
    (match,) = [row for row in rows if row["path"] == name]
    require(match["sha256"] == previous, "a prior file digest differs")
    match["sha256"] = current


def workflow_catalogue(root: Path) -> Path:
    """Read the explicit path and checksum that the public dry run will use."""
    flow = read(root, WORKFLOW).decode()
    (name,) = re.findall(r"^\s*--catalogue ([^ ]+) \\$", flow, re.M)
    (checksum,) = re.findall(r"^\s*--catalogue-sha256 ([0-9a-f]{64})$", flow, re.M)
    require(
        flow.count("--catalogue") == 2
        and name in reviews.CATALOGUE_REVIEWS
        and pipeline.digest(read(root, name)) == checksum,
        "unreviewed or changed workflow catalogue",
    )
    return root / name


def collides(name: str, known: Iterable[str]) -> bool:
    """A regular file cannot also be a directory, including on case-folded checkouts."""
    return any(
        name == held or name.startswith(held + "/") or held.startswith(name + "/") for held in known
    )


def additions(
    plan: pipeline.Plan, approved: list[Selection], extra: list[Record]
) -> tuple[list[Record], set[str]]:
    require(bool(approved), "no approved release specified")
    # Study selection also uses object accessions, independently of the stage list.
    _, roles = reviews.orchestration.study_roles(plan.root)
    names = {r.id.casefold() for r in plan.releases}
    occupied = {o["path_in_repo"].casefold() for r in plan.releases for o in r.manifest["objects"]}
    sources = {
        str(o["source_path"]).casefold(): (str(o["source_path"]), o["size_bytes"], o["sha256"])
        for r in plan.releases
        for o in r.manifest["objects"]
        if "source_path" in o
    }
    caches = {
        str(o["cache_path"]).casefold()
        for r in plan.releases
        for o in r.manifest["objects"]
        if "cache_path" in o
    }
    for release in plan.releases:
        occupied.update(name.casefold() for name in pub.generated_paths(release.manifest))
    added: list[Record] = []
    for key, checksum, owner in approved:
        require(
            owner
            in {
                "T09.complete_dataset_backup",
                "T09.hf_publication",
                "V01.source_metadata",
                "V02.animal_evidence",
            },
            "expected a storage owner",
        )
        require(
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key) is not None
            and key.casefold() not in names,
            "invalid or duplicate release",
        )
        names.add(key.casefold())
        name = f"research/releases/{key}/manifest.json"
        item, raw = pipeline.local_record(plan.root, name)
        require(pipeline.digest(raw) == checksum, "manifest digest differs")
        pub.validate_manifest(item)
        state = item.get("release_registered")
        require(
            item["release_id"] == key
            and ("release_registered" not in item or state is True)
            and ("preparation_status" not in item or item["preparation_status"] == READY)
            and (state is True or item.get("preparation_status") == READY),
            "inconsistent approval or preparation flags",
        )
        require(
            all(
                item.get(field, False) is False
                for field in (
                    "publication",
                    "publication_verified",
                    "scientific_admission",
                    "complete_dataset_backup",
                )
            )
            and item.get("consumer_stages", []) == [],
            "storage-only registration required",
        )
        objects = pipeline.records(item["objects"])
        for companion in pub.generated_paths(cast(pub.Manifest, item)):
            require(
                not collides(companion.casefold(), occupied),
                "generated companion destination differs",
            )
            occupied.add(companion.casefold())
        bronze = 0
        local: set[str] = set()
        for obj in objects:
            accession = obj.get("accession")
            require(
                accession is None or isinstance(accession, str) and accession not in roles,
                "storage-only manifest would change a reviewed study",
            )
            path = str(obj["path_in_repo"])
            is_bronze = path.startswith("bronze/")
            require(
                (is_bronze or path.startswith(f"releases/{key}/"))
                and path != "bronze/README.md"
                and "replace_if_sha256" not in obj,
                "expected new Bronze and release support objects",
            )
            target = str(obj.get("local_path", path)).casefold()
            require(
                not collides(path.casefold(), occupied)
                and not collides(target, local)
                and obj["size_bytes"] > 0
                and obj["sha256"] != "0" * 64,
                "duplicate destination or empty identity",
            )
            if "source_path" in obj:
                source = str(obj["source_path"])
                folded = source.casefold()
                identity = (source, obj["size_bytes"], obj["sha256"])
                require(
                    sources.get(folded) == identity or not collides(folded, sources),
                    "inconsistent local source reference",
                )
                sources[folded] = identity
            else:
                cache = str(obj["cache_path"]).casefold()
                require(not collides(cache, caches), "each download requires a distinct cache file")
                caches.add(cache)
            occupied.add(path.casefold())
            local.add(target)
            bronze += int(is_bronze)
        require(bronze > 0, "no Bronze path")
        entry = dict(id=key, manifest=name, manifest_sha256=checksum, mode="publish")
        extra.append(dict(**entry, registered_objects=len(objects), bronze_objects=bronze))
        added.append(dict(**entry, owner_milestone=owner, consumer_stages=[]))
    return added, set(sources)


def amend(root: Path, revision: str, added: list[Record], updates: dict[str, bytes]) -> None:
    """Retain every earlier catalogue and bind a distinct reviewed successor."""
    active = workflow_catalogue(root)
    old = active.relative_to(root).as_posix()
    directory = active.parent.relative_to(root).as_posix()
    meta, hash_value = reviews.CATALOGUE_REVIEWS[old]
    selected = read(root, meta)
    require(pipeline.digest(selected) == hash_value, "planning profile differs")
    review = reviews.document(selected)
    require(
        review["scope"] == "public_planning_only"
        and review["scientific_admission"] is False
        and pipeline.digest(read(root, reviews.PROFILE)) == review["base_profile"]["sha256"],
        "planning profile scope differs",
    )

    def identity(body: bytes) -> Record:
        return dict(size_bytes=len(body), sha256=pipeline.digest(body))

    def pin(name: str, body: bytes) -> Record:
        return dict(path=name, sha256=pipeline.digest(body))

    require(
        review["required_pins"]
        == {name: identity(read(root, name)) for name in (old, PLAN, STUDY)},
        "catalogue and current controls disagree",
    )
    prior = read(root, old)
    previous = review["catalogue_replay"]
    replay_raw = read(root, previous["path"])
    require(
        pipeline.digest(replay_raw) == previous["sha256"], "preceding receiving receipt changed"
    )
    replay = reviews.document(replay_raw)
    require(
        replay["current_catalogue"] == pin(old, prior)
        and replay["study_registry"] == pin(STUDY, read(root, STUDY))
        and all(
            replay[field] is False
            for field in (
                "fresh_network_observation",
                "publication_performed",
                "scientific_admission",
            )
        ),
        "preceding receipt belongs to another edition",
    )
    catalogue = reviews.document(prior)
    require(
        catalogue["publication_performed"] is False and catalogue["scientific_admission"] is False,
        "planning-only catalogue required",
    )
    plan_sha = pipeline.digest(updates[PLAN])
    tag = plan_sha[:16]
    new = f"{directory}/reconciliation-{tag}.json"
    receipt = f"{directory}/catalogue-{tag}-receiving.json"
    profile = f"{directory}/catalogue-{tag}-profile.json"
    for path in (new, receipt, profile):
        require(
            not pub.local_path(root, path).exists(), "refusing to overwrite a catalogue version"
        )
    advance(catalogue["source_bindings"], PLAN, review["required_pins"][PLAN]["sha256"], plan_sha)
    catalogue["source_revision"] = revision
    catalogue["receiving_context"].update(
        source_revision=revision,
        source_receiving=Path(receipt).name,
        fresh_network_observation=False,
    )
    updates[new] = encode(catalogue)
    updates[receipt] = encode(
        dict(
            schema_version=1,
            record_type="storage_only_catalogue_transition",
            source_revision=revision,
            source_revision_scope="Parent of a proposed administrative change. The pins identify the draft bytes.",
            previous_catalogue=pin(old, prior),
            current_catalogue=pin(new, updates[new]),
            previous_profile=pin(meta, selected),
            previous_receipt=previous,
            storage_only=added,
            plan=pin(PLAN, updates[PLAN]),
            study_registry=pin(STUDY, updates[STUDY]),
            retained_observation_sha256=catalogue["observation_sha256"],
            fresh_network_observation=False,
            publication_performed=False,
            scientific_admission=False,
            preparation_status="pending_review",
        )
    )
    review.update(
        required_pins={n: identity(updates[n]) for n in (new, PLAN, STUDY)},
        catalogue_replay=pin(receipt, updates[receipt]),
        public_basis="The prior public planning observation and study definitions are unchanged. Only the registered storage inputs change. Review the releases and these exact control identities together. No new measurements or distribution rights are inferred.",
        preparation_status="pending_review",
    )
    updates[profile] = encode(review)
    for name in (WORKFLOW, GUIDE):
        source = replace(read(root, name), active.name, Path(new).name)
        prefix = "--catalogue-sha256 " if name == WORKFLOW else "catalogue_sha="
        updates[name] = replace(
            source, prefix + pipeline.digest(prior), prefix + pipeline.digest(updates[new])
        )
    # Add a single literal allowlist entry. Keep the exact historical editions.
    reader = read(root, PUBLISHER)
    require(
        reader == Path(reviews.__file__).read_bytes(), "publisher differs from the active reader"
    )
    marker = "CATALOGUE_REVIEWS = {\n"
    entry = f'    "{new}": (\n        "{profile}",\n        "{pipeline.digest(updates[profile])}",\n    ),\n'
    updates[PUBLISHER] = replace(reader, marker, marker + entry)


def prepare(root: Path, revision: str, approved: list[Selection]) -> str:
    pipeline.checked_revision(revision)
    plan = pipeline.read_plan(root, PLAN)
    inventory = reviews.document(read(root, INVENTORY_PATH))
    require(inventory["pipeline_manifest"] == PLAN, "inventory points to another plan")
    extra = pipeline.records(inventory["disposition_index"]["additional_releases"])
    added, protected_sources = additions(plan, approved, extra)
    plan.value["input_releases"].extend(added)
    updates = {PLAN: encode(plan.value), INVENTORY_PATH: encode(inventory)}
    require(len(updates[PLAN]) <= experiment_pipeline.MAX_JSON, "proposed plan exceeds study limit")
    source = read(root, STUDY)
    study = reviews.document(source)
    advance(study["evidence"], PLAN, plan.sha256, pipeline.digest(updates[PLAN]))
    updates[STUDY] = encode(study)
    prefix = 'STUDY_PLAN_SHA256 = "'
    updates[READER] = replace(
        read(root, READER),
        prefix + pipeline.digest(source) + '"',
        prefix + pipeline.digest(updates[STUDY]) + '"',
    )
    amend(root, revision, added, updates)
    for name in (T08, T09):
        package = reviews.document(read(root, name))
        require(package["status"] == "active", "the work package has changed")
        refs = pipeline.records(package["evidence"])
        for path, body in updates.items():
            checksum = pipeline.digest(body)
            if name == T08 and path not in (PUBLISHER, READER):
                continue
            if not pub.local_path(root, path).exists():
                refs.append(dict(kind="implementation", path=path, sha256=checksum))
            elif path != T08:
                advance(refs, path, pipeline.digest(read(root, path)), checksum)
        updates[name] = encode(package)
    require(
        not any(collides(name.casefold(), protected_sources) for name in updates),
        "a registered source would change",
    )
    lines: list[str] = []
    for name, body in sorted(updates.items()):
        path = pub.local_path(root, name)
        old = read(root, name) if path.exists() else b""
        lines.append(f"diff --git a/{name} b/{name}\n")
        if not old:
            lines.append("new file mode 100644\n")
        lines.extend(
            difflib.unified_diff(
                old.decode().splitlines(True),
                body.decode().splitlines(True),
                f"a/{name}" if old else "/dev/null",
                f"b/{name}",
            )
        )
    return "".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--add",
        nargs=3,
        action="append",
        required=True,
        metavar=("RELEASE_ID", "MANIFEST_SHA256", "OWNER"),
    )
    args = parser.parse_args(argv)
    try:
        revision = (
            subprocess.check_output(
                ["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL
            )
            .decode()
            .strip()
        )
        result = prepare(ROOT, revision, args.add)
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        subprocess.CalledProcessError,
        pub.ReleaseError,
    ):
        print(
            "Registration held. Check the reviewed manifests, destinations and current catalogue controls.",
            file=sys.stderr,
        )
        return 1
    sys.stdout.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
