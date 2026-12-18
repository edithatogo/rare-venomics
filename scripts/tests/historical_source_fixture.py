"""Materialize explicit historical inputs for tests and offline graph replay.

Production readers still validate every source in the supplied root. Only the
two exact historical registry identities below select retained snapshot bytes.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from types import MappingProxyType

from experiment_pipeline import digest, regular, relative, require, sha

SNAPSHOT_DIRECTORY = "research/qualification/envenomation-omics-intake-2026-12-18/source-snapshots"
HISTORICAL_REGISTRY_SHA256: Mapping[str, str] = MappingProxyType(
    {
        "research/experiments/pipeline.json": (
            "acb38f5723777b3bbfc5990c25b70190a97b9a07847fa5d3a8a866e6153f0918"
        ),
        "research/experiments/source-dispositions.json": (
            "2d473542a63023044180181e25125b885c5a862bffb7c5a1f85e9980e8cccad7"
        ),
    }
)


def _name(value: str) -> str:
    # Workflow bytes are genuine source inputs; the production relative-path
    # grammar intentionally excludes a leading dot from ordinary data paths.
    if value.startswith(".github/"):
        return ".github/" + relative(value.removeprefix(".github/"))
    return relative(value)


def _source(repository: Path, name: str) -> Path:
    if name.startswith(".github/"):
        return regular(repository / ".github", name.removeprefix(".github/"))
    return regular(repository, name)


def copy_historical_sources(
    repository: Path,
    destination: Path,
    paths: Iterable[str],
    *,
    expected_sha256: Mapping[str, str],
) -> Path:
    """Copy selected inputs into a fresh root without changing their identity.

    A snapshot is selected only by its exact logical path and original digest.
    Other paths use current repository bytes, checked against any supplied pin.
    Missing or changed snapshots fail; there is no fallback to current bytes.
    """
    repository = repository.resolve(strict=True)
    destination = destination.absolute()
    require(
        destination.resolve() == destination and destination != repository,
        "fixture destination must be a distinct non-symlink root",
    )
    require(
        not destination.exists() or (destination.is_dir() and not any(destination.iterdir())),
        "fixture destination must be fresh or empty",
    )
    names = [_name(name) for name in paths]
    require(len(names) == len(set(names)), "duplicate fixture source path")
    selected: list[tuple[str, bytes]] = []
    for name in names:
        expected = expected_sha256.get(name)
        if expected is not None:
            sha(expected)
        source_name = name
        if expected is not None and HISTORICAL_REGISTRY_SHA256.get(name) == expected:
            source_name = SNAPSHOT_DIRECTORY + "/" + name
        raw = _source(repository, source_name).read_bytes()
        require(
            expected is None or digest(raw) == expected,
            "fixture source checksum differs: " + name,
        )
        selected.append((name, raw))
    destination.mkdir(parents=True, exist_ok=True)
    for name, raw in selected:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    return destination
