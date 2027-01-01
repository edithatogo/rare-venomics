"""Run reviewed, bounded receiving experiments on immutable published inputs.

The only numerical adapter receives the existing T07 synthetic export. Scientific
designs remain explicit held cells; configuration and Hub objects cannot select
commands, imports, model runtimes or scientific admission.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import platform
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeAlias, cast

import model_eval
import named_artifact_receiving
from named_artifact_receiving import project_common_regions, verify_named_artifacts

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "edithatogo/rare-venomics"
HUB_REPOSITORY = "edithatogo/rare-omics-atlas"
MAX_JSON = 4 * 1024 * 1024
MAX_CELLS = 256
CODE_PATHS = (
    "scripts/experiment_pipeline.py",
    "scripts/named_artifact_receiving.py",
    "scripts/model_eval.py",
)
ENVIRONMENT_PATHS = (
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    ".github/workflows/publish-hf.yml",
)
T07 = "t07-synthetic-native-receiving"
CATALOGUE = "catalogue-metadata-audit"
Scalar: TypeAlias = str | int | bool
Record: TypeAlias = dict[str, object]
LIMITATIONS = [
    "Receiving and metadata audits do not fit a model or establish scientific admission.",
    "Scientific designs are unfrozen drafts; held cells and null results remain in the denominator.",
    "The trusted workflow authenticates the source checkout and Hub publication receipt.",
    "This attempt precedes output publication; a separate verified Hub receipt records transfer.",
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def unique(pairs: list[tuple[str, object]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_value: str) -> object:
    raise ValueError("nonfinite JSON value")


def mapping(value: object, keys: set[str] | None = None) -> Record:
    require(isinstance(value, dict), "expected JSON object")
    result = cast(Record, value)
    require(keys is None or result.keys() == keys, "unexpected object fields")
    return result


def sequence(value: object) -> list[object]:
    require(isinstance(value, list), "expected JSON array")
    return cast(list[object], value)


def text(value: object) -> str:
    require(isinstance(value, str), "expected text")
    return cast(str, value)


def identifier(value: object) -> str:
    result = text(value)
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", result) is not None, "invalid ID")
    return result


def sha(value: object, length: int = 64) -> str:
    result = text(value)
    require(
        re.fullmatch(r"[0-9a-f]{" + str(length) + "}", result) is not None
        and bool(result.strip("0")),
        "immutable nonzero hash required",
    )
    return result


def relative(value: object) -> str:
    result = text(value)
    require(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", result) is not None
        and not any(part in {"", ".", ".."} for part in result.split("/")),
        "invalid relative path",
    )
    return result


def strings(value: object) -> list[str]:
    result = [identifier(item) for item in sequence(value)]
    require(len(result) == len(set(result)), "duplicate identifier")
    return result


def regular(root: Path, name: str) -> Path:
    path = root.absolute() / relative(name)
    require(path.resolve(strict=True) == path and path.is_file(), "linked or nonregular input")
    return path


def load(path: Path, max_bytes: int = MAX_JSON) -> tuple[Record, bytes]:
    require(path.resolve(strict=True) == path.absolute() and path.is_file(), "invalid JSON file")
    require(type(max_bytes) is int and 0 < max_bytes <= 32 * 1024 * 1024, "invalid JSON budget")
    with path.open("rb") as stream:
        raw = stream.read(max_bytes + 1)
    require(len(raw) <= max_bytes, "JSON exceeds size limit")
    value: object = json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)
    return mapping(value), raw


@dataclass(frozen=True)
class Stage:
    id: str
    label: str
    requires: list[str]
    milestones: list[str]
    input_release: str | None
    adapter: str
    scope: str
    axes: dict[str, list[Scalar]]
    parameters: Record
    hold_reason: str


@dataclass(frozen=True)
class Config:
    experiment_id: str
    releases: dict[str, Record]
    stages: list[Stage]
    standard: dict[str, str]
    raw: bytes


def read_config(path: Path) -> Config:
    value, raw = load(path)
    mapping(
        value,
        {
            "schema_version",
            "experiment_id",
            "repository",
            "dataset_repo_id",
            "evidence_standard",
            "input_releases",
            "stages",
        },
    )
    require(type(value["schema_version"]) is int and value["schema_version"] == 1, "schema version")
    require(
        value["repository"] == REPOSITORY and value["dataset_repo_id"] == HUB_REPOSITORY,
        "unreviewed repository",
    )
    standard = mapping(
        value["evidence_standard"],
        {
            "repository",
            "revision",
            "script_sha256",
            "schema_sha256",
        },
    )
    require(standard["repository"] == "edithatogo/repository-standards", "unreviewed evidence tool")
    sha(standard["revision"], 40)
    sha(standard["script_sha256"])
    sha(standard["schema_sha256"])
    releases: dict[str, Record] = {}
    for item in sequence(value["input_releases"]):
        release = mapping(item)
        keys = {"id", "manifest", "manifest_sha256", "owner_milestone", "consumer_stages", "mode"}
        require(release.get("mode") in {"publish", "reuse"}, "invalid release mode")
        mapping(release, keys | ({"revision"} if release["mode"] == "reuse" else set()))
        key = identifier(release["id"])
        require(key not in releases, "duplicate release")
        relative(release["manifest"])
        sha(release["manifest_sha256"])
        identifier(release["owner_milestone"])
        strings(release["consumer_stages"])
        if release["mode"] == "reuse":
            sha(release["revision"], 40)
        releases[key] = release
    stages: list[Stage] = []
    for item in sequence(value["stages"]):
        stage = mapping(
            item,
            {
                "id",
                "label",
                "requires",
                "requires_milestones",
                "input_release",
                "adapter",
                "scope",
                "axes",
                "parameters",
                "hold_reason",
            },
        )
        key, label = identifier(stage["id"]), text(stage["label"])
        require(re.fullmatch(r"[A-Z][A-Za-z0-9_]{0,39}", key) is not None, "invalid stage ID")
        require(re.fullmatch(r"[A-Za-z0-9 ,.&()/+:_-]{1,120}", label) is not None, "invalid label")
        selected = None if stage["input_release"] is None else identifier(stage["input_release"])
        require(selected is None or selected in releases, "unknown input release")
        require(stage["scope"] in {"engineering", "scientific", "reference"}, "invalid scope")
        axes: dict[str, list[Scalar]] = {}
        for axis, values in mapping(stage["axes"]).items():
            identifier(axis)
            choices = sequence(values)
            require(0 < len(choices) <= MAX_CELLS, "empty or excessive factor axis")
            require(all(type(v) in {str, int, bool} for v in choices), "invalid factor value")
            require(
                all(not isinstance(v, str) or len(v) <= 128 for v in choices), "factor text limit"
            )
            require(len({canonical(v) for v in choices}) == len(choices), "duplicate factor value")
            axes[axis] = cast(list[Scalar], choices)
        require(len(axes) <= 8, "factor axis limit")
        stages.append(
            Stage(
                key,
                label,
                strings(stage["requires"]),
                strings(stage["requires_milestones"]),
                selected,
                identifier(stage["adapter"]),
                text(stage["scope"]),
                axes,
                mapping(stage["parameters"]),
                text(stage["hold_reason"]),
            )
        )
    require(0 < len(stages) <= 32, "stage limit")
    by_id = {stage.id: stage for stage in stages}
    require(len(by_id) == len(stages), "duplicate stage")
    require(all(set(stage.requires) <= by_id.keys() for stage in stages), "unknown dependency")
    order: list[Stage] = []
    while len(order) < len(stages):
        ready = [s for s in stages if s not in order and set(s.requires) <= {x.id for x in order}]
        require(bool(ready), "dependency cycle")
        order.extend(sorted(ready, key=lambda s: s.id))
    for key, release in releases.items():
        expected = {stage.id for stage in stages if stage.input_release == key}
        require(
            set(strings(release["consumer_stages"])) == expected, "consumer registration mismatch"
        )
    return Config(
        identifier(value["experiment_id"]),
        releases,
        order,
        {key: text(item) for key, item in standard.items()},
        raw,
    )


def milestone_snapshot(root: Path, config: Config) -> Record:
    value, raw = load(root / "conductor/dependencies.json")
    entries: dict[str, Record] = {}
    for item in sequence(value["milestones"]):
        entry = mapping(item)
        key = identifier(entry["id"])
        require(key not in entries, "duplicate milestone")
        entries[key] = {"status": text(entry["status"]), "requires": strings(entry["requires"])}
    result: Record = {}

    def visit(key: str, visiting: set[str]) -> None:
        require(key not in visiting, "milestone cycle")
        if key not in result:
            entry = entries.get(key, {"status": "unknown", "requires": []})
            result[key] = entry
            for parent in strings(entry["requires"]):
                visit(parent, visiting | {key})

    for stage in config.stages:
        for key in stage.milestones:
            visit(key, set())
    return {
        "source_path": "conductor/dependencies.json",
        "source_sha256": digest(raw),
        "milestones": result,
    }


def object_pin(value: object, *, receipt: bool) -> Record:
    item = mapping(value)
    size = item.get("size_bytes")
    require(type(size) is int and size >= 0, "invalid object size")
    return {
        "path_in_repo": relative(item["path_in_repo"]),
        "relative_path": relative(
            item["relative_path"] if receipt else item.get("local_path", item["path_in_repo"])
        ),
        "size_bytes": size,
        "sha256": sha(item["sha256"]),
    }


@dataclass(frozen=True)
class Arrival:
    root: Path
    identity: Record


def read_arrivals(
    paths: list[Path],
    config: Config,
    source_root: Path,
    input_root: Path,
) -> dict[str, Arrival]:
    result: dict[str, Arrival] = {}
    inventories: dict[Path, set[str]] = {}
    all_paths: set[Path] = set()
    permitted = input_root.absolute()
    require(
        permitted.resolve(strict=True) == permitted and permitted.is_dir(), "invalid input root"
    )
    for path in paths:
        value, _ = load(path)
        key = identifier(value.get("release_id"))
        require(key in config.releases and key not in result, "unknown or duplicate arrival")
        release = config.releases[key]
        require(
            value.get("schema_version") == 1 and type(value["schema_version"]) is int,
            "arrival schema version",
        )
        require(
            value.get("record_type") == "verified_pipeline_input"
            and value.get("status") == "downloaded_verified"
            and value.get("role") == "input",
            "arrival was not downloaded and verified",
        )
        require(value.get("dataset_repo_id") == HUB_REPOSITORY, "unexpected Hub repository")
        require(value.get("plan_sha256") == digest(config.raw), "arrival plan mismatch")
        require(value.get("manifest_sha256") == release["manifest_sha256"], "manifest pin mismatch")
        require(value.get("manifest_path") == release["manifest"], "manifest path mismatch")
        source_manifest = mapping(value["source_manifest"], {"path", "sha256"})
        require(
            source_manifest == {"path": release["manifest"], "sha256": release["manifest_sha256"]},
            "source manifest mismatch",
        )
        revision = sha(value.get("hub_revision"), 40)
        if release["mode"] == "reuse":
            require(revision == release["revision"], "immutable reuse revision mismatch")
        consumer = identifier(value.get("consumer"))
        require(
            consumer in {s.adapter for s in config.stages if s.input_release == key},
            "consumer mismatch",
        )
        manifest, raw = load(regular(source_root, text(release["manifest"])))
        require(digest(raw) == release["manifest_sha256"], "reviewed manifest changed")
        require(manifest.get("release_id", manifest.get("stage_id")) == key, "release ID mismatch")
        expected = [object_pin(item, receipt=False) for item in sequence(manifest["objects"])]
        observed = [object_pin(item, receipt=True) for item in sequence(value["objects"])]
        expected.sort(key=lambda item: text(item["relative_path"]))
        observed.sort(key=lambda item: text(item["relative_path"]))
        require(expected == observed and bool(expected), "arrival inventory mismatch")
        require(
            len({item["relative_path"] for item in expected}) == len(expected)
            and len({item["path_in_repo"] for item in expected}) == len(expected),
            "duplicate object",
        )
        root = Path(text(value["input_root"])).absolute()
        require(
            root.is_relative_to(permitted) and root.resolve(strict=True) == root,
            "arrival root outside input snapshot",
        )
        inventory = inventories.setdefault(root, set())
        for item in expected:
            name = text(item["relative_path"])
            local = regular(root, name)
            require(local not in all_paths, "overlapping arrival objects")
            all_paths.add(local)
            inventory.add(name)
            model_eval.verify_artifact(local, cast(int, item["size_bytes"]), text(item["sha256"]))
        result[key] = Arrival(
            root,
            {
                "release_id": key,
                "dataset_repo_id": HUB_REPOSITORY,
                "hub_revision": revision,
                "manifest_sha256": release["manifest_sha256"],
                "source_manifest": source_manifest,
                "source_revision": sha(value["source_revision"], 40),
                "consumer": consumer,
                "objects": expected,
            },
        )
    for root, expected_paths in inventories.items():
        require(not any(p.is_symlink() for p in root.rglob("*")), "linked snapshot entry")
        actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if not p.is_dir()}
        require(actual == expected_paths, "unexpected local inventory")
    return result


def execution_environment(root: Path) -> Record:
    """Bind the actual receiving runtime and reviewed setup, without host-specific paths."""
    return {
        "schema_version": 1,
        "python": platform.python_version(),
        "implementation": sys.implementation.name,
        "system": platform.system(),
        "machine": platform.machine(),
        "contracts": {
            name: digest(regular(root / Path(name).parent, Path(name).name).read_bytes())
            for name in ENVIRONMENT_PATHS
        },
    }


def compute_analysis_id(
    code: Record,
    plan_sha256: str,
    inputs: list[Record],
    gates: Record,
    environment: Record | None = None,
) -> str:
    # Repo head and the Hub snapshot are retained as provenance, but incidental
    # commits do not schedule an identical code/plan/input-content experiment again.
    content_inputs = [
        {k: v for k, v in row.items() if k not in {"hub_revision", "source_revision"}}
        for row in inputs
    ]
    definition: Record = {
        "code": code,
        "plan_sha256": plan_sha256,
        "inputs": content_inputs,
        "gates": gates["milestones"],
    }
    # Preserve already-published identities; all new invocations bind the environment.
    if environment is not None:
        definition["environment"] = environment
    return digest(canonical(definition))


def expand(
    config: Config,
    arrivals: dict[str, Arrival],
    gates: Record,
    code: Record,
    environment: Record | None = None,
) -> Record:
    identities = [arrivals[key].identity for key in sorted(arrivals)]
    analysis_id = compute_analysis_id(code, digest(config.raw), identities, gates, environment)
    milestones = mapping(gates["milestones"])
    cells: list[Record] = []
    for stage in config.stages:
        reasons = [stage.hold_reason] if stage.hold_reason else []
        if stage.scope == "scientific":
            reasons.append("scientific adapter and analysis-specific admission are not implemented")
        if stage.adapter not in {T07, CATALOGUE}:
            reasons.append("adapter is not in the executable allowlist")
        if stage.axes and stage.adapter in {T07, CATALOGUE}:
            reasons.append("receiving adapters do not accept scientific factor axes")
        if stage.input_release not in arrivals:
            reasons.append("verified input snapshot has not been received for this consumer")
        if any(cell["stage"] in stage.requires and cell["status"] != "ready" for cell in cells):
            reasons.append("an upstream stage is held")
        pending = list(stage.milestones)
        seen: set[str] = set()
        while pending:
            key = pending.pop()
            if key not in seen:
                seen.add(key)
                entry = mapping(milestones.get(key, {"status": "unknown", "requires": []}))
                if entry["status"] != "complete":
                    reasons.append(f"milestone {key}: {entry['status']}")
                pending.extend(strings(entry["requires"]))
        keys = sorted(stage.axes)
        for values in itertools.product(*(stage.axes[key] for key in keys)):
            factors = dict(zip(keys, values, strict=True))
            cell_id = digest(canonical({"stage": stage.id, "factors": factors}))
            cells.append(
                {
                    "id": cell_id,
                    "stage": stage.id,
                    "scope": stage.scope,
                    "adapter": stage.adapter,
                    "factors": factors,
                    "status": "held" if reasons else "ready",
                    "reasons": sorted(set(reasons)),
                }
            )
            require(len(cells) <= MAX_CELLS, "factorial cell limit")
    plan: Record = {
        "analysis_id": analysis_id,
        "plan_sha256": digest(config.raw),
        "code": code,
        "cells": cells,
        "input_releases": identities,
    }
    if environment is not None:
        plan["environment"] = environment
    return plan


def graph(config: Config) -> Record:
    return {
        "steps": [
            {"id": f"Step{i}", "label": stage.label} for i, stage in enumerate(config.stages)
        ],
        "edges": [
            {
                "from": f"Step{next(i for i, s in enumerate(config.stages) if s.id == parent)}",
                "to": f"Step{index}",
            }
            for index, stage in enumerate(config.stages)
            for parent in stage.requires
        ],
    }


def run_adapter(stage: Stage, arrival: Arrival) -> dict[str, object]:
    require(stage.scope != "scientific" and not stage.axes, "non-executable adapter scope")
    if stage.adapter == T07:
        parameters = mapping(stage.parameters, {"relative_root", "summary_sha256"})
        root = arrival.root / relative(parameters["relative_root"])
        pin = sha(parameters["summary_sha256"])
        result: Record = dict(verify_named_artifacts(root, pin))
        gold = project_common_regions(root, pin)
        regions = [mapping(row) for row in sequence(gold["regions"])]
        statuses = sorted({text(row["status"]) for row in regions})
        result.update(
            {
                "total_regions": len(regions),
                "region_status_counts": {
                    status: sum(row["status"] == status for row in regions) for status in statuses
                },
                "held_regions_have_null_effects": all(
                    row["discovery"] is None and row["replication"] is None
                    for row in regions
                    if row["status"] != "tested"
                ),
            }
        )
        return {"result.json": result, "gold.json": gold}
    require(stage.adapter == CATALOGUE, "unimplemented adapter")
    parameters = mapping(stage.parameters, {"tables"})
    tables = [relative(item) for item in sequence(parameters["tables"])]
    require(bool(tables) and len(tables) == len(set(tables)), "invalid catalogue tables")
    counts: Record = {}
    for name in tables:
        require(name.endswith(".jsonl"), "catalogue audit accepts JSONL metadata only")
        raw = regular(arrival.root, name).read_bytes()
        require(len(raw) <= MAX_JSON, "catalogue table exceeds audit bound")
        pins = [mapping(item) for item in sequence(arrival.identity["objects"])]
        pin = next((item for item in pins if item["relative_path"] == name), None)
        require(
            pin is not None and len(raw) == pin["size_bytes"] and digest(raw) == pin["sha256"],
            "catalogue bytes changed after receiving",
        )
        rows = raw.splitlines()
        for row in rows:
            mapping(json.loads(row, object_pairs_hook=unique, parse_constant=reject_constant))
        counts[name] = len(rows)
    return {
        "result.json": {
            "scope": "public_metadata_only",
            "rows_by_table": counts,
            "scientific_admission": False,
            "independent_biological_units": None,
        }
    }


def write_json(path: Path, value: object) -> None:
    raw = json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with path.open("xb") as stream:
        stream.write(raw)


def reference(root: Path, name: str, role: str) -> Record:
    pin = digest(regular(root, name).read_bytes())
    return {
        "role": role,
        "locator": name,
        "revision": f"sha256:{pin}",
        "sha256": pin,
        "retention": "retained",
    }


def central(config: Config, root: Path, python: str, command: list[str]) -> None:
    for name, key in (
        ("scripts/research_evidence.py", "script_sha256"),
        ("schemas/research-evidence-run.schema.json", "schema_sha256"),
    ):
        require(
            digest(regular(root, name).read_bytes()) == config.standard[key],
            "central tool pin mismatch",
        )
    subprocess.run(
        [python, str(root / "scripts/research_evidence.py"), *command],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )


def execute(config: Config, plan: Record, arrivals: dict[str, Arrival], output: Path) -> Record:
    cells: list[Record] = []
    for stage in config.stages:
        parent_cells = [cell for cell in cells if cell["stage"] in stage.requires]
        for planned in sequence(plan["cells"]):
            cell = dict(mapping(planned))
            if cell["stage"] != stage.id:
                continue
            reasons = list(sequence(cell["reasons"]))
            if any(parent["status"] != "passed" for parent in parent_cells):
                reasons.append("an upstream stage did not complete successfully")
            cell.update({"reasons": reasons, "outputs": []})
            if reasons:
                cell["status"] = "held"
            else:
                try:
                    payloads = run_adapter(stage, arrivals[stage.input_release or ""])
                    directory = output / "cells" / text(cell["id"])
                    directory.mkdir(parents=True)
                    outputs: list[str] = []
                    for name, payload in payloads.items():
                        write_json(directory / name, payload)
                        outputs.append((directory / name).relative_to(output).as_posix())
                    cell.update({"status": "passed", "outputs": outputs})
                except (ValueError, OSError) as error:
                    cell.update(
                        {
                            "status": "failed",
                            "error": type(error).__name__,
                            "reasons": [str(error)],
                            "outputs": [
                                path.relative_to(output).as_posix()
                                for path in sorted((output / "cells" / text(cell["id"])).rglob("*"))
                                if path.is_file()
                            ],
                        }
                    )
            cells.append(cell)
    counts = {
        status: sum(cell["status"] == status for cell in cells)
        for status in ("passed", "failed", "held")
    }
    return {
        "analysis_id": plan["analysis_id"],
        "cells": cells,
        "counts": counts,
        "registered_cells": len(cells),
        "scientific_admission": False,
    }


def engineering_outcome(counts: Record) -> tuple[str, str]:
    status = (
        "failed"
        if counts["failed"]
        else (
            "partial"
            if counts["held"] and counts["passed"]
            else "held"
            if counts["held"]
            else "passed"
        )
    )
    decision = "accepted_bounded" if counts["passed"] and not counts["failed"] else "held"
    return status, decision


def retain_run(
    config: Config,
    plan: Record,
    result: Record,
    output: Path,
    source_revision: str,
    attempt_id: str,
    observed_at: str,
    standards_root: Path,
    evidence_python: str,
    dispositions: Record,
) -> Record:
    counts = mapping(result["counts"])
    status, decision = engineering_outcome(counts)
    receipt = {
        "attempt_id": attempt_id,
        "source_revision": source_revision,
        "observed_at": observed_at,
        "completed_at": datetime.now(UTC).isoformat(),
        "execution_status": status,
        "analysis_id": plan["analysis_id"],
    }
    write_json(output / "receipt.json", receipt)
    central(
        config, standards_root, evidence_python, ["render", str(output / "graph.json"), str(output)]
    )
    definition: Record = {
        "repository": REPOSITORY,
        "source_revision": source_revision,
        "protocol": reference(output, "config.json", "reviewed-protocol"),
        "inputs": [
            reference(output, "arrivals.json", "immutable-arrivals"),
            reference(output, "gates.json", "applicable-milestones"),
            dispositions,
        ],
        "pipeline": reference(output, "graph.json", "pipeline"),
        "environment": reference(output, "environment.json", "environment"),
        "parameters": reference(output, "parameters.json", "parameters"),
    }
    run_id = "sha256:" + digest(canonical(definition))
    output_names = ["result.json"] + [
        text(name)
        for item in sequence(result["cells"])
        for name in sequence(mapping(item)["outputs"])
    ]
    refs = [
        reference(output, name, "result" if name == "result.json" else f"output-{index}")
        for index, name in enumerate(output_names)
    ]
    observed_claims: list[Record] = []
    observed_report: list[str] = []
    for item in sequence(result["cells"]):
        cell = mapping(item)
        if cell["status"] != "passed":
            continue
        name = f"cells/{cell['id']}/result.json"
        observed, _ = load(output / name)
        ref = next(ref for ref in refs if ref["locator"] == name)
        if cell["adapter"] == T07:
            fields = [
                "verified_files",
                "total_regions",
                "region_status_counts",
                "held_regions_have_null_effects",
            ]
            statement = "The synthetic receiver preserves the complete regional denominator and held effects."
            observed_report += [
                "### Synthetic named-region replay",
                "",
                f"Verified {observed['verified_files']} inventory payload files, plus the outer "
                "summary and inventory tables. This is a replay of retained synthetic outputs.",
                "",
                f"The {observed['total_regions']} frozen regions have these observed dispositions: "
                f"`{json.dumps(observed['region_status_counts'], sort_keys=True)}`. "
                "A tested region has a retained native fit; a held region retains null effects, "
                "rather than an invented zero. These counts do not establish biological replication.",
                "",
            ]
        else:
            fields = ["rows_by_table", "scientific_admission", "independent_biological_units"]
            statement = "The published catalogue tables contain the recorded metadata row counts."
            observed_report += [
                "### Published catalogue metadata",
                "",
                "| Table | Rows |",
                "|---|---:|",
            ]
            observed_report += [
                f"| {key} | {value} |" for key, value in mapping(observed["rows_by_table"]).items()
            ]
            observed_report += [
                "",
                "These are metadata records and request receipts. Assay or study "
                "memberships do not count independent people or admit scientific analysis.",
                "",
            ]
        observed_claims.append(
            {
                "id": f"observed-{cell['id']}",
                "statement": statement,
                "result_role": ref["role"],
                "result_sha256": ref["sha256"],
                "evidence_fields": [
                    {"pointer": f"/{key}", "value": observed[key]} for key in fields
                ],
                "limitations": LIMITATIONS,
            }
        )
    interpretation = {
        "schema_version": 1,
        "record_mode": "prospective",
        "run_id": run_id,
        "attempt_id": attempt_id,
        "source_revision": source_revision,
        "results": [{key: ref[key] for key in ("role", "locator", "sha256")} for ref in refs],
        "claims": [
            {
                "id": "complete-denominator",
                "statement": "All registered cells are retained.",
                "result_role": "result",
                "result_sha256": refs[0]["sha256"],
                "evidence_fields": [
                    {"pointer": "/registered_cells", "value": result["registered_cells"]},
                    {"pointer": "/counts", "value": counts},
                    {"pointer": "/scientific_admission", "value": False},
                ],
                "limitations": LIMITATIONS,
            }
        ]
        + observed_claims,
        "decision": {
            "engineering": decision,
            "scientific": "not_assessed",
            "publication": "not_published",
        },
        "limitations": LIMITATIONS,
    }
    write_json(output / "interpretation.json", interpretation)
    report = [
        f"# {config.experiment_id}",
        "",
        f"Engineering decision: **{decision}**.",
        "",
        f"Registered cells: {result['registered_cells']}; passed {counts['passed']}, "
        f"failed {counts['failed']}, held {counts['held']}.",
        "",
        *observed_report,
        "## Cells",
        "",
        "| Stage | Factors | Outcome | Reasons |",
        "|---|---|---|---|",
    ]
    for item in sequence(result["cells"]):
        cell = mapping(item)
        factors = json.dumps(cell["factors"], sort_keys=True).replace("|", "\\|")
        reasons = "; ".join(text(reason) for reason in sequence(cell["reasons"])).replace(
            "|", "\\|"
        )
        report.append(f"| {cell['stage']} | {factors} | {cell['status']} | {reasons} |")
    report += [
        "",
        "## Interpretation and limits",
        "",
        *[f"- {item}" for item in LIMITATIONS],
        "",
        "Complete machine results: [result.json](result.json). "
        "Digest-bound claims: [interpretation.json](interpretation.json).",
        "",
    ]
    with (output / "report.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(report))
    run: Record = {
        "schema_version": 1,
        "experiment_id": config.experiment_id,
        "record_mode": "prospective",
        "definition": definition,
        "run_id": run_id,
        "attempt": {
            "id": attempt_id,
            "observed_at": observed_at,
            "execution_status": status,
            "scientific_status": "not_assessed",
            "publication_status": "not_published",
            "evidence": [
                reference(output, name, role)
                for name, role in (
                    ("receipt.json", "execution-receipt"),
                    ("interpretation.json", "interpretation"),
                    ("report.md", "human-report"),
                    ("plan.json", "expanded-plan"),
                )
            ],
            "outputs": refs,
            "limitations": LIMITATIONS,
        },
        "diagrams": {
            key: reference(output, name, key)
            for key, name in (
                ("bpmn", "pipeline.bpmn"),
                ("mermaid", "pipeline.mmd"),
                ("erd", "lineage.mmd"),
            )
        },
    }
    write_json(output / "run.json", run)
    central(config, standards_root, evidence_python, ["verify", str(output / "run.json")])
    run_sha = digest((output / "run.json").read_bytes())
    write_json(
        output / "central-validation.json",
        {"status": "passed", "run_sha256": run_sha, "tool": config.standard},
    )
    manifest: Record = {
        "schema_version": 1,
        "role": "output",
        "analysis_id": plan["analysis_id"],
        "source_revision": source_revision,
        "plan_sha256": digest(config.raw),
        "execution_code_sha256": plan["code"],
        "input_receipts_sha256": digest((output / "arrivals.json").read_bytes()),
        "run_id": run_id,
        "run_sha256": run_sha,
        "objects": [
            {
                "relative_path": path.relative_to(output).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": digest(path.read_bytes()),
            }
            for path in sorted(output.rglob("*"))
            if path.is_file()
        ],
    }
    write_json(output / "output-manifest.json", manifest)
    return manifest


def known_output(
    path: Path | None, plan: Record, *, experiment_id: str, source_revision: str
) -> Record | None:
    """Reuse historical results only through the current checkout's verified inventory."""
    if path is None:
        return None
    value, raw = load(path)
    require(
        value.get("schema_version") == 1
        and type(value["schema_version"]) is int
        and value.get("record_type") == "pipeline_inventory"
        and value.get("command") == "inventory-inputs"
        and value.get("source_revision") == source_revision
        and value.get("status") == "complete",
        "unverified output inventory",
    )
    require(value.get("plan_sha256") == plan["plan_sha256"], "inventory plan mismatch")
    hub = sha(value.get("hub_revision"), 40)
    selected: Record | None = None
    seen: set[str] = set()
    outputs = sequence(value.get("known_outputs"))
    require(len(outputs) <= 100, "known-output inventory exceeds bound")
    for item in outputs:
        # This row is copied to skip.json. Require the producer's reviewed schema.
        entry = mapping(
            item,
            {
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
            },
        )
        key = sha(entry.get("analysis_id"))
        require(
            key not in seen
            and entry.get("status") == "published_verified"
            and entry.get("completion_eligible") is True
            and entry.get("outcome") == "complete",
            "unverified, failed or ambiguous output inventory",
        )
        seen.add(key)
        require(entry.get("hub_revision") == hub, "output read from another Hub revision")
        require(
            entry.get("prefix") == f"gold/experiments/{experiment_id}/{key}",
            "output path differs from experiment or analysis",
        )
        # An inventory can span earlier plans. Only a matching analysis may replace this run.
        entry_plan = sha(entry.get("plan_sha256"))
        sha(entry.get("input_receipts_sha256"))
        sha(entry.get("manifest_sha256"))
        sha(entry.get("source_revision"), 40)
        require(text(entry.get("run_id")).startswith("sha256:"), "invalid canonical run ID")
        sha(text(entry["run_id"])[7:])
        if key == plan["analysis_id"]:
            require(entry_plan == plan["plan_sha256"], "selected output plan mismatch")
            selected = {"known_output": entry, "inventory_sha256": digest(raw)}
    return selected


def pointer(value: object, path: str) -> object:
    """Read an RFC 6901 pointer without accepting ambiguous array indices."""
    require(path == "" or path.startswith("/"), "invalid JSON pointer")
    for token in path.split("/")[1:]:
        require(re.search(r"~(?![01])", token) is None, "invalid pointer escape")
        token = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            require(re.fullmatch(r"0|[1-9][0-9]*", token) is not None, "invalid array index")
            items = cast(list[object], value)
            require(int(token) < len(items), "pointer outside array")
            value = items[int(token)]
        else:
            value = mapping(value)[token]
    return value


def validate_transport_bundle(
    repository_root: Path,
    bundle: Path,
    arrival_receipt_paths: list[Path],
    *,
    require_current: bool = False,
) -> None:
    """Check retained evidence before publication or deduplication, without execution.

    Historical code hashes are bound records, not a requirement that current
    source remain unchanged. The caller verifies the remote snapshot; this
    function does not authenticate a Git checkout or execute downloaded code.
    """
    manifest, _ = load(bundle / "output-manifest.json")
    require(
        manifest.get("schema_version") == 1
        and type(manifest["schema_version"]) is int
        and manifest.get("role") == "output",
        "invalid output manifest",
    )
    pins = [
        mapping(item, {"relative_path", "size_bytes", "sha256"})
        for item in sequence(manifest["objects"])
    ]
    names = [relative(pin["relative_path"]) for pin in pins]
    require(
        len(names) == len(set(names)) and 0 < len(names) <= 600,
        "output inventory limit or duplicate",
    )
    paths = list(bundle.rglob("*"))
    require(not any(path.is_symlink() for path in paths), "linked output")
    require(
        {p.relative_to(bundle).as_posix() for p in paths if p.is_file()}
        == {*names, "output-manifest.json"},
        "output inventory mismatch",
    )
    require(
        sum(p.stat().st_size for p in paths if p.is_file()) <= 32 * MAX_JSON, "output byte limit"
    )
    for pin in pins:
        size = pin["size_bytes"]
        require(type(size) is int and size >= 0, "invalid output size")
        model_eval.verify_artifact(
            regular(bundle, text(pin["relative_path"])), cast(int, size), sha(pin["sha256"])
        )
    config = read_config(bundle / "config.json")
    plan, _ = load(bundle / "plan.json")
    gates, _ = load(bundle / "gates.json")
    received, raw = load(bundle / "arrivals.json")
    require(manifest["input_receipts_sha256"] == digest(raw), "arrival record hash mismatch")
    code = mapping(plan["code"], set(CODE_PATHS))
    for value in code.values():
        sha(value)
    environment = None
    if "environment" in plan:
        environment = mapping(
            plan["environment"],
            {"schema_version", "python", "implementation", "system", "machine", "contracts"},
        )
        require(
            type(environment["schema_version"]) is int and environment["schema_version"] == 1,
            "invalid execution environment version",
        )
        for key in ("python", "implementation", "system", "machine"):
            require(bool(text(environment[key])), "missing execution environment field")
        for value in mapping(environment["contracts"], set(ENVIRONMENT_PATHS)).values():
            sha(value)
        retained_environment, _ = load(bundle / "environment.json")
        require(
            retained_environment == {**environment, "code": code},
            "execution environment binding mismatch",
        )
    require(
        manifest["execution_code_sha256"] == code and manifest["plan_sha256"] == digest(config.raw),
        "execution definition binding mismatch",
    )
    inputs = [mapping(item) for item in sequence(received["inputs"])]
    arrivals = {identifier(row["release_id"]): Arrival(bundle, row) for row in inputs}
    require(len(arrivals) == len(inputs), "duplicate retained arrival")
    expected_plan = expand(config, arrivals, gates, code, environment)
    require(
        plan == expected_plan and manifest["analysis_id"] == plan["analysis_id"],
        "analysis identity mismatch",
    )
    if require_current or arrival_receipt_paths:
        require(
            digest(regular(repository_root, "research/experiments/pipeline.json").read_bytes())
            == digest(config.raw),
            "current configuration mismatch",
        )
        roots = [
            Path(text(load(path)[0]["input_root"])).absolute() for path in arrival_receipt_paths
        ]
        common = roots[0] if roots else repository_root
        while not all(root.is_relative_to(common) for root in roots):
            common = common.parent
        actual = read_arrivals(arrival_receipt_paths, config, repository_root, common)
        current_code: Record = {
            name: digest(regular(repository_root, name).read_bytes()) for name in CODE_PATHS
        }
        current = expand(
            config,
            actual,
            milestone_snapshot(repository_root, config),
            current_code,
            execution_environment(repository_root),
        )
        require(
            current["analysis_id"] == plan["analysis_id"], "current receiving definition mismatch"
        )
    result, _ = load(bundle / "result.json")
    cells = [mapping(item) for item in sequence(result["cells"])]
    planned = [mapping(item) for item in sequence(plan["cells"])]
    require(
        type(result["registered_cells"]) is int
        and len(cells) == len(planned) == result["registered_cells"],
        "incomplete cell denominator",
    )
    for cell, before in zip(cells, planned, strict=True):
        require(
            all(
                canonical(cell[key]) == canonical(before[key])
                for key in ("id", "stage", "scope", "adapter", "factors")
            ),
            "cell definition changed",
        )
        require(
            cell["status"] in {"passed", "failed", "held"}
            and (before["status"] != "held" or cell["status"] == "held"),
            "held cell executed",
        )
    counts = {
        state: sum(cell["status"] == state for cell in cells)
        for state in ("passed", "failed", "held")
    }
    require(
        canonical(result["counts"]) == canonical(counts)
        and result["scientific_admission"] is False
        and result["analysis_id"] == plan["analysis_id"],
        "result summary mismatch",
    )
    run, run_bytes = load(bundle / "run.json")
    definition = mapping(run["definition"])
    run_id = "sha256:" + digest(canonical(definition))
    require(
        run["run_id"] == manifest["run_id"] == run_id
        and manifest["run_sha256"] == digest(run_bytes),
        "canonical run binding mismatch",
    )
    require(
        definition["source_revision"] == manifest["source_revision"], "source revision mismatch"
    )
    sha(manifest["source_revision"], 40)
    attempt = mapping(run["attempt"])
    expected_status, expected_decision = engineering_outcome(mapping(result["counts"]))
    require(
        attempt["execution_status"] == expected_status,
        "execution status disagrees with result counts",
    )
    receipt, _ = load(bundle / "receipt.json")
    require(
        receipt["source_revision"] == manifest["source_revision"]
        and receipt["attempt_id"] == attempt["id"]
        and receipt["analysis_id"] == manifest["analysis_id"]
        and receipt["execution_status"] == expected_status
        and receipt["observed_at"] == attempt["observed_at"],
        "execution receipt identity or outcome mismatch",
    )
    require(
        attempt["scientific_status"] == "not_assessed"
        and attempt["publication_status"] == "not_published",
        "unsupported scientific or publication claim",
    )
    refs = [
        mapping(item)
        for group in (attempt["outputs"], attempt["evidence"], definition["inputs"])
        for item in sequence(group)
    ]
    refs += [
        mapping(definition[key]) for key in ("protocol", "pipeline", "environment", "parameters")
    ]
    refs += [mapping(item) for item in mapping(run["diagrams"]).values()]
    for ref in refs:
        if ref.get("retention") == "retained":
            require(
                ref == reference(bundle, relative(ref["locator"]), identifier(ref["role"])),
                "run artifact reference mismatch",
            )
    require(
        any(ref.get("locator") == "interpretation.json" for ref in refs), "unbound interpretation"
    )
    interpretation, _ = load(bundle / "interpretation.json")
    require(
        interpretation["run_id"] == run_id
        and interpretation["attempt_id"] == attempt["id"]
        and interpretation["source_revision"] == manifest["source_revision"],
        "interpretation identity mismatch",
    )
    outputs = [mapping(item) for item in sequence(attempt["outputs"])]
    require(
        interpretation["results"]
        == [{key: ref[key] for key in ("role", "locator", "sha256")} for ref in outputs],
        "interpretation result binding mismatch",
    )
    by_role = {text(ref["role"]): ref for ref in outputs}
    require(len(by_role) == len(outputs), "duplicate result role")
    for item in sequence(interpretation["claims"]):
        claim = mapping(item)
        ref = by_role[text(claim["result_role"])]
        require(claim["result_sha256"] == ref["sha256"], "claim result digest mismatch")
        payload, _ = load(bundle / text(ref["locator"]))
        for field in sequence(claim["evidence_fields"]):
            selected = mapping(field, {"pointer", "value"})
            require(
                canonical(pointer(payload, text(selected["pointer"])))
                == canonical(selected["value"]),
                "claim value or JSON type mismatch",
            )
    decision = mapping(interpretation["decision"])
    require(
        decision["engineering"] == expected_decision,
        "engineering decision disagrees with result counts",
    )
    require(
        decision["scientific"] == "not_assessed" and decision["publication"] == "not_published",
        "interpretation exceeds acceptance scope",
    )
    checked, _ = load(bundle / "central-validation.json")
    require(
        checked == {"status": "passed", "run_sha256": digest(run_bytes), "tool": config.standard},
        "central verification receipt mismatch",
    )


def pipeline(
    config_path: Path,
    arrival_paths: list[Path],
    source_root: Path,
    input_root: Path,
    output: Path,
    source_revision: str,
    *,
    mode: str = "run",
    standards_root: Path | None = None,
    evidence_python: str = sys.executable,
    attempt_id: str = "attempt-1",
    known_outputs: Path | None = None,
) -> Record:
    sha(source_revision, 40)
    identifier(attempt_id)
    require(mode in {"plan", "run"}, "unknown mode")
    require(mode == "plan" or standards_root is not None, "pinned central tools required")
    config = read_config(config_path)
    arrivals = read_arrivals(arrival_paths, config, source_root, input_root)
    gates = milestone_snapshot(source_root, config)
    code: Record = {name: digest(regular(source_root, name).read_bytes()) for name in CODE_PATHS}
    require(code[CODE_PATHS[0]] == digest(Path(__file__).read_bytes()), "executing source mismatch")
    for module, name in ((named_artifact_receiving, CODE_PATHS[1]), (model_eval, CODE_PATHS[2])):
        require(
            module.__file__ is not None
            and digest(Path(module.__file__).read_bytes()) == code[name],
            "imported adapter source mismatch",
        )
    environment = execution_environment(source_root)
    plan = expand(config, arrivals, gates, code, environment)
    disposition_path = "research/experiments/source-dispositions.json"
    disposition_sha = digest(regular(source_root, disposition_path).read_bytes())
    dispositions: Record = {
        "role": "source-dispositions",
        "locator": f"https://github.com/{REPOSITORY}/blob/{source_revision}/{disposition_path}",
        "revision": source_revision,
        "sha256": disposition_sha,
        "retention": "external",
    }
    observed_at = datetime.now(UTC).isoformat()
    output = output.absolute()
    require(output.parent.resolve(strict=True) == output.parent, "linked output parent")
    require(
        not output.is_relative_to(input_root.absolute()), "output must be outside input snapshot"
    )
    prior = (
        known_output(
            known_outputs,
            plan,
            experiment_id=config.experiment_id,
            source_revision=source_revision,
        )
        if mode == "run"
        else None
    )
    output.mkdir()
    if prior is not None:
        skip = {
            "schema_version": 1,
            "record_type": "pipeline_skip",
            "status": "already_published_verified",
            "analysis_id": plan["analysis_id"],
            "source_revision": source_revision,
            "plan_sha256": plan["plan_sha256"],
            "observed_at": observed_at,
            **prior,
        }
        write_json(output / "skip.json", skip)
        return skip
    with (output / "config.json").open("xb") as stream:
        stream.write(config.raw)
    for name, value in (
        ("plan.json", plan),
        ("graph.json", graph(config)),
        ("gates.json", gates),
        ("arrivals.json", {"inputs": plan["input_releases"]}),
        ("environment.json", {**environment, "code": code}),
        (
            "parameters.json",
            {"analysis_id": plan["analysis_id"], "plan_sha256": plan["plan_sha256"]},
        ),
    ):
        write_json(output / name, value)
    if mode == "plan":
        return plan
    result = execute(config, plan, arrivals, output)
    write_json(output / "result.json", result)
    return retain_run(
        config,
        plan,
        result,
        output,
        source_revision,
        attempt_id,
        observed_at,
        cast(Path, standards_root),
        evidence_python,
        dispositions,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "run"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--arrivals", type=Path, action="append", default=[])
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--standards-root", type=Path)
    parser.add_argument("--evidence-python", default=sys.executable)
    parser.add_argument("--attempt-id", default="attempt-1")
    parser.add_argument("--known-outputs", type=Path)
    args = parser.parse_args()
    try:
        result = pipeline(
            args.config,
            args.arrivals,
            ROOT,
            args.input_root,
            args.output_dir,
            args.source_revision,
            mode=args.mode,
            standards_root=args.standards_root,
            evidence_python=args.evidence_python,
            attempt_id=args.attempt_id,
            known_outputs=args.known_outputs,
        )
        print(json.dumps({"analysis_id": result["analysis_id"], "output": str(args.output_dir)}))
        if args.mode == "run" and result.get("status") != "already_published_verified":
            record, _ = load(args.output_dir / "result.json")
            return int(bool(mapping(record["counts"])["failed"]))
        return 0
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        print(f"Experiment pipeline failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
