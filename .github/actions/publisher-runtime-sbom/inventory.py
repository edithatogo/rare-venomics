#!/usr/bin/env python3
"""Catalogue the complete active installed runtime with the pinned Syft helper."""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import importlib.util
import itertools
import json
import os
import re
import site
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, cast
from urllib.parse import unquote

Record = dict[str, Any]
CENTRAL_REVISION = "57e5a8dfbfd93f3bee5607dee68aa547f0bd9cdf"
CENTRAL_SHA256 = "08d5cf680b975edb7b139f1164728bb11a9022f09cbfb34c1812599eae5ba7dc"
HELPER_PATH = ".github/actions/publisher-runtime-sbom/inventory.py"
PROFILES = ("encoder", "projection", "gold")
MAX_PATHS = 16
MAX_PACKAGES = 256
MAX_PROBE_BYTES = 131072
MAX_OBJECT_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_COMPONENTS = 16384
MAX_REFERENCES = 65536
MAX_JSON_NODES = 500000
ALLOWED_TOP = {
    "$schema",
    "bomFormat",
    "specVersion",
    "serialNumber",
    "version",
    "metadata",
    "components",
    "services",
    "dependencies",
    "properties",
    "externalReferences",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def canonical(value: object) -> bytes:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return (text + "\n").encode()


def canonical_name(value: object) -> str:
    require(
        isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}", value)),
        "invalid installed package name",
    )
    return re.sub(r"[-_.]+", "-", str(value)).lower()


def identities(value: object) -> set[tuple[str, str]]:
    require(isinstance(value, list) and 0 < len(value) <= MAX_PACKAGES, "invalid package count")
    result: set[tuple[str, str]] = set()
    versions: dict[str, str] = {}
    for pair in cast(list[Any], value):
        require(isinstance(pair, (list, tuple)) and len(pair) == 2, "invalid package identity")
        name, version = canonical_name(pair[0]), pair[1]
        require(
            isinstance(version, str)
            and 0 < len(version) <= 256
            and not any(character.isspace() for character in version),
            "invalid installed package version",
        )
        require(name not in versions or versions[name] == version, "conflicting installed versions")
        versions[name] = version
        result.add((name, version))
    return result


def probe_runtime() -> Record:
    """Run inside the active overlay; never re-exec its interpreter to infer paths."""
    distributions = list(itertools.islice(importlib.metadata.distributions(), MAX_PACKAGES + 1))
    require(0 < len(distributions) <= MAX_PACKAGES, "installed distribution count exceeds bound")
    packages = sorted((item.metadata["Name"], item.version) for item in distributions)
    identities(packages)
    require(len(sys.path) <= 256, "active import path count exceeds bound")
    active = sorted({str(Path(value).resolve()) for value in sys.path if value})
    paths = [value for value in active if Path(value).name == "site-packages"]
    locations = sorted(
        {str(Path(item.locate_file("")).resolve(strict=True)) for item in distributions}
    )
    users = site.getusersitepackages()
    user_paths = [users] if isinstance(users, str) else list(users)
    user_paths = [str(Path(value).resolve()) for value in user_paths]
    record = {
        "python": sys.version.split()[0],
        "executable": str(Path(sys.executable).absolute()),
        "resolved_executable": str(Path(sys.executable).resolve(strict=True)),
        "prefix": str(Path(sys.prefix).resolve(strict=True)),
        "paths": paths,
        "distribution_paths": locations,
        "packages": packages,
        "user_site_enabled": site.ENABLE_USER_SITE,
        "user_site_on_path": any(
            Path(value).is_relative_to(Path(user)) for value in active for user in user_paths
        ),
    }
    require(len(canonical(record)) <= MAX_PROBE_BYTES, "runtime observation exceeds bound")
    return record


def work_directory(profile: str, environment: dict[str, str], runner_temp: Path) -> Path:
    names: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
        "encoder": (("GRAPH_WORK", ("graph-biomedical", "graph-publication")),),
        "projection": (
            ("GRAPH_WORK", ("graph-biomedical", "graph-publication")),
            ("SILVER_WORK", ("silver-publication",)),
        ),
        "gold": (("GOLD_WORK", ("gold-publication",)),),
    }
    require(profile in names, "unsupported installed runtime profile")
    present = [(key, choices) for key, choices in names[profile] if environment.get(key)]
    require(len(present) == 1, "runtime work directory is absent or ambiguous")
    key, choices = present[0]
    path = Path(environment[key])
    require(
        path.is_absolute()
        and path.resolve(strict=True) in [runner_temp / name for name in choices],
        "runtime work directory is outside the fixed hosted layout",
    )
    return path.resolve(strict=True)


def runtime_paths(
    observed: Record, profile: str, root: Path, environment: dict[str, str]
) -> list[Path]:
    require(profile in PROFILES, "unsupported installed runtime profile")
    require(
        observed.get("user_site_enabled") is False and observed.get("user_site_on_path") is False,
        "ambient user-site packages cannot qualify",
    )
    runner_temp = Path(environment["RUNNER_TEMP"]).resolve(strict=True)
    work = work_directory(profile, environment, runner_temp)
    publisher = (root / "tools/hf-release/.venv").resolve(strict=True)
    version = "3.12.16" if profile == "encoder" else "3.15.2"
    require(observed.get("python") == version, "actual interpreter version differs")
    require(isinstance(observed.get("prefix"), str), "actual runtime prefix is absent")
    prefix = Path(observed["prefix"]).resolve(strict=True)
    raw_paths = observed.get("paths")
    require(isinstance(raw_paths, list), "actual installed paths must be an array")
    path_values = cast(list[Any], raw_paths)
    require(
        0 < len(path_values) <= MAX_PATHS and all(isinstance(value, str) for value in path_values),
        "actual installed paths are absent or exceed their bound",
    )
    paths = [Path(value) for value in cast(list[str], path_values)]
    require(
        len(set(paths)) == len(paths)
        and all(
            path.is_absolute() and path.is_dir() and path.resolve(strict=True) == path
            for path in paths
        ),
        "installed paths must be distinct existing canonical directories",
    )
    if profile == "encoder":
        expected = (work / "model-runtime").resolve(strict=True)
        require(prefix == expected, "encoder prefix differs from the fixed interpreter")
        require(
            paths == [expected / "lib/python3.12/site-packages"],
            "encoder installed paths differ from its isolated runtime",
        )
        allowed_executables = {
            expected / "bin" / name for name in ("python", "python3", "python3.12")
        }
    else:
        cache = Path(environment.get("UV_CACHE_DIR", ""))
        require(
            cache.is_absolute() and cache.resolve(strict=True) == work / "uv-cache",
            "overlay cache differs from the isolated hosted runtime",
        )
        cache = cache.resolve(strict=True)
        base = publisher / "lib/python3.15/site-packages"
        require(base in paths, "active projection omits the frozen publisher installation")
        prefixes = {publisher}
        for path in paths:
            if path == base:
                continue
            require(
                path.is_relative_to(cache), "overlay installation is outside its isolated cache"
            )
            parts = path.relative_to(cache).parts
            require(
                len(parts) == 5
                and parts[0] in ("archive-v0", "builds-v0")
                and bool(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", parts[1]))
                and parts[2:] == ("lib", "python3.15", "site-packages"),
                "unexpected active overlay installation layout",
            )
            prefixes.add(path.parents[2])
        require(prefix in prefixes, "actual overlay interpreter prefix is not active")
        allowed_executables = {
            candidate / "bin" / name
            for candidate in prefixes
            for name in ("python", "python3", "python3.15")
        }
    executable = observed.get("executable")
    resolved = observed.get("resolved_executable")
    require(
        isinstance(executable, str) and isinstance(resolved, str), "interpreter identity is absent"
    )
    interpreter = Path(executable)
    require(
        interpreter in allowed_executables
        and interpreter.is_file()
        and str(interpreter.resolve(strict=True)) == resolved,
        "actual interpreter identity differs from the measured environment",
    )
    locations = observed.get("distribution_paths")
    require(isinstance(locations, list), "distribution paths must be an array")
    location_values = cast(list[Any], locations)
    require(
        0 < len(location_values) <= MAX_PATHS
        and all(isinstance(value, str) and Path(value) in paths for value in location_values),
        "a visible distribution is outside the complete measured installation paths",
    )
    identities(observed.get("packages"))
    return paths


def observe(profile: str, root: Path, environment: dict[str, str]) -> Record:
    if profile != "encoder":
        observed = probe_runtime()
    else:
        runner_temp = Path(environment["RUNNER_TEMP"]).resolve(strict=True)
        work = work_directory(profile, environment, runner_temp)
        interpreter = work / "model-runtime/bin/python"
        helper = root / HELPER_PATH
        result = subprocess.run(
            [str(interpreter), "-I", str(helper), "--probe"],
            check=True,
            capture_output=True,
            timeout=30,
        )
        require(len(result.stdout) <= MAX_PROBE_BYTES, "encoder observation exceeds bound")
        observed = json.loads(result.stdout)
        require(isinstance(observed, dict), "encoder observation must be an object")
    runtime_paths(observed, profile, root, environment)
    return observed


def write_graph_runtime(profile: str, root: Path, environment: dict[str, str]) -> list[str]:
    """Write the same bounded runtime record for graph qualification and publication."""
    require(profile in ("encoder", "projection"), "unsupported graph runtime")
    observed = observe(profile, root, environment)
    record = {key: observed[key] for key in ("python", "packages", "paths")}
    record.update(source_revision=environment["SOURCE_REVISION"], scientific_admission=False)
    raw = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    require(len(raw) <= MAX_PROBE_BYTES, "runtime record exceeds bound")
    evidence = Path(environment["GRAPH_WORK"]) / "evidence"
    with (evidence / f"{profile}-runtime.json").open("xb") as output:
        output.write(raw)
    return cast(list[str], observed["paths"])


def nodes(value: object) -> list[Record]:
    pending: list[tuple[object, int]] = [(value, 0)]
    result: list[Record] = []
    count = 0
    while pending:
        current, depth = pending.pop()
        count += 1
        require(count <= MAX_JSON_NODES and depth <= 64, "inventory structure exceeds bound")
        if isinstance(current, dict):
            mapping = cast(Record, current)
            require(all(isinstance(key, str) for key in mapping), "invalid inventory object key")
            result.append(mapping)
            pending.extend((item, depth + 1) for item in mapping.values())
        elif isinstance(current, list):
            pending.extend((item, depth + 1) for item in cast(list[object], current))
    return result


def references(document: Record) -> dict[str, str]:
    result: dict[str, str] = {}
    for node in nodes(document):
        if "bom-ref" not in node:
            continue
        value = node["bom-ref"]
        require(
            isinstance(value, str) and 0 < len(value) <= 4096 and value not in result,
            "invalid or duplicate inventory reference definition",
        )
        result[value] = value
    require(len(result) <= MAX_REFERENCES, "inventory reference count exceeds bound")
    return result


def namespace(document: Record, prefix: str) -> Record:
    renamed = {old: prefix + old for old in references(document)}
    result = copy.deepcopy(document)
    for node in nodes(result):
        for key, value in list(node.items()):
            if key in ("bom-ref", "ref"):
                require(isinstance(value, str) and value in renamed, "dangling inventory reference")
                node[key] = renamed[value]
            elif key in ("dependsOn", "provides"):
                require(isinstance(value, list), "dangling inventory dependency reference")
                links = cast(list[Any], value)
                require(
                    all(isinstance(item, str) and item in renamed for item in links),
                    "dangling inventory dependency reference",
                )
                node[key] = [renamed[item] for item in cast(list[str], links)]
            elif isinstance(value, str) and value.startswith("urn:cdx:"):
                raise ValueError("cross-document BOM links require a separately reviewed merger")
    return result


def array(document: Record, key: str) -> list[Any]:
    value = document.get(key, [])
    require(isinstance(value, list), "inventory array has an invalid shape")
    return cast(list[Any], value)


def merge_documents(documents: list[Record]) -> Record:
    require(0 < len(documents) <= MAX_PATHS, "invalid inventory document count")
    require(
        sum(len(canonical(item)) for item in documents) <= MAX_TOTAL_BYTES,
        "inventory family exceeds bound",
    )
    first = documents[0]
    version = first.get("specVersion")
    require(version in ("1.4", "1.5", "1.6", "1.7"), "unreviewed CycloneDX version")
    merged: Record = {
        "bomFormat": "CycloneDX",
        "specVersion": version,
        "version": 1,
        "metadata": {},
        "components": [],
        "services": [],
        "dependencies": [],
        "properties": [],
        "externalReferences": [],
    }
    if "$schema" in first:
        merged["$schema"] = first["$schema"]
    tools_object: Record = {"components": [], "services": []}
    tools_array: list[Any] = []
    tool_shape: str | None = None
    for number, document in enumerate(documents):
        require(
            document.get("bomFormat") == "CycloneDX"
            and document.get("specVersion") == version
            and set(document) <= ALLOWED_TOP,
            "inventory formats differ or contain unsupported sections",
        )
        require(len(canonical(document)) <= MAX_OBJECT_BYTES, "inventory document exceeds bound")
        current = namespace(document, f"runtime-{number:02d}:")
        metadata = current.get("metadata", {})
        require(isinstance(metadata, dict), "inventory metadata has an invalid shape")
        if number == 0:
            merged["metadata"] = {
                key: value for key, value in metadata.items() if key not in ("component", "tools")
            }
        for key in ("components", "services", "dependencies", "properties", "externalReferences"):
            merged[key].extend(array(current, key))
        if "component" in metadata:
            require(isinstance(metadata["component"], dict), "invalid inventory root component")
            merged["components"].append(metadata["component"])
        tools = metadata.get("tools", {})
        if isinstance(tools, list):
            require(tool_shape in (None, "array"), "catalogue tool metadata formats differ")
            tool_shape = "array"
            tools_array.extend(cast(list[Any], tools))
        else:
            require(
                isinstance(tools, dict) and set(tools) <= {"components", "services"},
                "invalid catalogue tool metadata",
            )
            require(tool_shape in (None, "object"), "catalogue tool metadata formats differ")
            tool_shape = "object"
            for key in ("components", "services"):
                tools_object[key].extend(array(tools, key))
    merged["metadata"]["tools"] = tools_array if tool_shape == "array" else tools_object
    definitions = references(merged)
    component_count = sum("type" in node and "name" in node for node in nodes(merged))
    require(component_count <= MAX_COMPONENTS, "inventory component count exceeds bound")
    for node in nodes(merged):
        if "ref" in node:
            require(node["ref"] in definitions, "merged inventory lost a referenced component")
        for key in ("dependsOn", "provides"):
            if key in node:
                require(
                    all(value in definitions for value in node[key]),
                    "merged dependency is dangling",
                )
    require(len(canonical(merged)) <= MAX_TOTAL_BYTES, "merged inventory exceeds bound")
    return merged


def pypi_identities(document: Record) -> set[tuple[str, str]]:
    """Read provider PURLs; never manufacture package identifiers."""
    result: set[tuple[str, str]] = set()
    for component in nodes({"components": array(document, "components")}):
        purl = component.get("purl")
        if not isinstance(purl, str) or not purl.startswith("pkg:pypi/"):
            continue
        identity = purl.split("?", 1)[0].split("#", 1)[0].removeprefix("pkg:pypi/")
        require("@" in identity, "PyPI identity has no exact version")
        name, version = identity.rsplit("@", 1)
        name, version = canonical_name(unquote(name)), unquote(version)
        require(
            version == component.get("version") and name == canonical_name(component.get("name")),
            "catalogued PyPI identity disagrees with its component",
        )
        result.add((name, version))
    return result


def reconcile(document: Record, installed: object, central: Any) -> Record:
    summary = central.inventory_summary(document)
    expected, observed = identities(installed), pypi_identities(document)
    require(observed == expected, "catalogued identities differ from the actual installed runtime")
    return {
        "inventory": summary,
        "installed_package_count": len(expected),
        "catalogued_package_count": len(observed),
        "package_identity_sha256": hashlib.sha256(
            json.dumps(sorted(expected), separators=(",", ":")).encode()
        ).hexdigest(),
    }


def read_document(path: Path, limit: int = MAX_OBJECT_BYTES) -> Record:
    require(
        path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= limit,
        "inventory report is missing, unsafe or oversized",
    )
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(len(raw) <= limit, "inventory report exceeds bound")
    document = json.loads(raw)
    require(isinstance(document, dict), "inventory report must be an object")
    nodes(document)
    return cast(Record, document)


def generate(profile: str, root: Path, helper: Path, output: Path) -> Record:
    environment = dict(os.environ)
    require(profile in PROFILES, "unsupported installed runtime profile")
    require(
        Path(__file__).resolve(strict=True) == (root / HELPER_PATH).resolve(strict=True),
        "runtime inventory code is outside the checked-out source",
    )
    source = environment.get("SBOM_SOURCE", "")
    require(bool(re.fullmatch(r"[0-9a-f]{40}", source)), "invalid inventory source revision")
    current = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    ).stdout.strip()
    require(current == source, "runtime inventory source revision differs")
    require(
        helper.is_file()
        and not helper.is_symlink()
        and hashlib.sha256(helper.read_bytes()).hexdigest() == CENTRAL_SHA256,
        "central inventory helper differs from its reviewed bytes",
    )
    spec = importlib.util.spec_from_file_location("qualified_grype", helper)
    if spec is None or spec.loader is None:
        raise ValueError("central inventory helper cannot load")
    central = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(central)
    output = output.absolute()
    require(
        output.resolve() == output and "\n" not in str(output) and "\r" not in str(output),
        "inventory output path is not canonical",
    )
    central.prepare_directory(output)
    receipt: Record = {
        "schema_version": 1,
        "source_revision": source,
        "runtime_profile": profile,
        "central_revision": CENTRAL_REVISION,
        "helper_sha256": CENTRAL_SHA256,
        "inventory_helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "status": "started",
        "scientific_admission": False,
    }
    try:
        observed = observe(profile, root, environment)
        paths = runtime_paths(observed, profile, root, environment)
        require(
            not any(output.is_relative_to(path) for path in paths),
            "inventory output is inside a scan source",
        )
        receipt["runtime"] = observed
        documents: list[Record] = []
        raw_inventory: list[Record] = []
        total = 0
        with tempfile.TemporaryDirectory(
            prefix="publisher-syft-", dir=environment["RUNNER_TEMP"]
        ) as temporary:
            work = Path(temporary)
            executable, receipt["syft"] = central.download_tool("syft", work)
            config = work / "syft.yaml"
            config.write_text("check-for-app-update: false\n", encoding="utf-8")
            scanner_environment = central.scanner_environment(environment)
            central.checked(
                [str(executable), "version", "-o", "json"],
                output / "syft-version.json",
                scanner_environment,
                work,
            )
            version = read_document(output / "syft-version.json")
            require(
                str(version.get("version", "")).lstrip("v") == central.TOOLS["syft"]["version"],
                "actual Syft version differs from its reviewed pin",
            )
            for number, path in enumerate(paths):
                inventory = output / f"installed-path-{number:02d}.cyclonedx.json"
                command = [
                    str(executable),
                    "scan",
                    "dir:" + str(path),
                    "--config",
                    str(config),
                    "-o",
                    "cyclonedx-json",
                ]
                central.checked(command, inventory, scanner_environment, work)
                document = read_document(inventory)
                total += inventory.stat().st_size
                require(total <= MAX_TOTAL_BYTES, "raw inventory family exceeds bound")
                documents.append(document)
                raw_inventory.append(
                    {
                        "installation_path": str(path),
                        "report": inventory.name,
                        "sha256": central.sha256(inventory),
                        "size_bytes": inventory.stat().st_size,
                        "command": command,
                    }
                )
                receipt["raw_inventories"] = raw_inventory
        # Empty overlay paths remain present in the raw evidence. Only the
        # complete union must satisfy the unchanged central identity policy.
        document = merge_documents(documents)
        receipt.update(reconcile(document, observed["packages"], central))
        inventory = output / "publisher-runtime.cyclonedx.json"
        with inventory.open("xb") as target:
            target.write(canonical(document))
        receipt.update(
            {
                "inventory_sha256": central.sha256(inventory),
                "inventory_bytes": inventory.stat().st_size,
                "component_count": len(document["components"]),
                "status": "verified",
            }
        )
        with Path(environment["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as target:
            target.write(f"sbom={inventory}\n")
        return receipt
    except Exception as error:
        receipt.update({"status": "failed", "error_type": type(error).__name__})
        raise
    finally:
        with (output / "generation.json").open("x", encoding="utf-8") as target:
            target.write(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--central-helper", type=Path)
    args = parser.parse_args()
    if args.probe:
        require(args.profile is None and args.central_helper is None, "probe options are exclusive")
        print(canonical(probe_runtime()).decode(), end="")
        return 0
    require(
        args.profile is not None and args.central_helper is not None,
        "inventory profile and helper are required",
    )
    generate(
        args.profile, Path.cwd().resolve(), args.central_helper, Path(os.environ["SBOM_OUTPUT"])
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
