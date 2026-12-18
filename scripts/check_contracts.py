#!/usr/bin/env python3
"""Check local document links, JSON syntax, MD013 prose length and Conductor DAG."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any, TypedDict, cast

from repo_context import validate_repository

ROOT = Path(__file__).resolve().parents[1]
IMMUTABLE_MARKDOWN_PATH = ".github/health-immutable-markdown.json"
MD013_LIMIT = 80
LINK_REF_DEF_RE = re.compile(
    r"^\s{0,3}\[[^\]]+\]:\s+\S+(?:\s+<!--\s*markdownlint-disable-line\s+MD013\s*-->)?$"
)
LINK_REF_DEF_CONT_RE = re.compile(r"^\s{2,}\.\./\.\./\.\./")


class Milestone(TypedDict):
    id: str
    requires: list[str]
    status: str


class Dependencies(TypedDict):
    milestones: list[Milestone]


def load_immutable_markdown(root: Path) -> dict[str, str]:
    """Return path -> sha256 exemptions from the immutable-Markdown declaration."""
    declaration = root / IMMUTABLE_MARKDOWN_PATH
    if not declaration.is_file():
        return {}
    raw = cast(dict[str, Any], json.loads(declaration.read_text(encoding="utf-8")))
    entries = cast(list[dict[str, str]], raw.get("files", []))
    return {entry["path"]: entry["sha256"] for entry in entries}


def check_markdown_line_length(root: Path, names: list[str] | None = None) -> None:
    """Enforce MD013 (80-char prose lines), skipping tables, link refs and immutable files."""
    if names is None:
        names = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            text=True,
        ).split("\0")
    exempt = load_immutable_markdown(root)
    violations: list[str] = []
    for name in sorted(set(names)):
        if not name or not name.endswith((".md", ".markdown")):
            continue
        path = root / name
        if not path.is_file() or path.is_symlink():
            continue
        raw = path.read_bytes()
        if name in exempt and hashlib.sha256(raw).hexdigest() == exempt[name]:
            continue
        for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
            if (
                line.lstrip().startswith("|")
                or LINK_REF_DEF_RE.match(line)
                or LINK_REF_DEF_CONT_RE.match(line)
            ):
                continue
            if len(line) > MD013_LIMIT and re.search(r"\s\S", line[MD013_LIMIT:]) is not None:
                violations.append(f"{name}:{line_no} ({len(line)} > {MD013_LIMIT})")
    if violations:
        raise ValueError("Markdown line length violations (MD013):\n" + "\n".join(violations))


def validate_graph(milestones: list[Milestone]) -> None:
    graph = {item["id"]: item["requires"] for item in milestones}
    if len(graph) != len(milestones):
        raise ValueError("Duplicate milestone identifier")
    visited: set[str] = set()
    active: set[str] = set()

    def visit(name: str) -> None:
        if name not in graph:
            raise ValueError(f"Unknown prerequisite: {name}")
        if name in active:
            raise ValueError(f"Dependency cycle: {name}")
        if name not in visited:
            active.add(name)
            for dependency in graph[name]:
                visit(dependency)
            active.remove(name)
            visited.add(name)

    for name in graph:
        visit(name)


def main() -> None:
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
        text=True,
    ).split("\0")
    for name in sorted(set(names)):
        path = ROOT / name
        if not name or not path.is_file() or path.is_symlink():
            continue
        if path.suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
        if path.suffix == ".md":
            for link in re.findall(r"\[[^\]]*\]\(([^\s)]+)", path.read_text(encoding="utf-8")):
                target = link.split("#", 1)[0]
                if target and ":" not in target and not (path.parent / target).exists():
                    raise ValueError(f"Broken local link in {name}: {target}")
    check_markdown_line_length(ROOT, names)
    dependencies = cast(
        Dependencies, json.loads((ROOT / "conductor/dependencies.json").read_text())
    )
    validate_graph(dependencies["milestones"])
    validate_repository(ROOT)
    print(
        f"Local links, JSON, MD013, work packages and {len(dependencies['milestones'])} milestones passed"
    )


if __name__ == "__main__":
    main()
