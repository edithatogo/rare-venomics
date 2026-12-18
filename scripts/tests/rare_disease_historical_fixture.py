"""Explicit old catalogue inputs for regression tests, never current admission."""

from __future__ import annotations

import inspect
import json
import subprocess
from contextlib import ExitStack, contextmanager
from functools import wraps
from pathlib import Path
from unittest.mock import patch

import rare_disease_batch as batch
import studies_orchestrator as orchestration
from historical_source_fixture import copy_historical_sources

CATALOGUE_PATH = "research/qualification/methylation-catalogue-2026-12-18/reconciliation.json"
HUB_PATH = (
    "research/qualification/rare-disease-orchestration-2026-12-18/hub-inventory.whole-release.json"
)


def catalogue_source_root(repository: Path, destination: Path) -> Path:
    """Use retained input bytes with actual current code in a temporary Git root.

    This lets the existing readers exercise the original reviewed fixture. It
    does not rebind an old observation to the current release registry, change
    any production check, or certify a current scientific execution.
    """
    document = json.loads((repository / CATALOGUE_PATH).read_bytes())
    expected = {item["path"]: item["sha256"] for item in document["source_bindings"]}
    plan_path = "research/study-evidence/studies.json"
    plan = json.loads((repository / plan_path).read_bytes())
    for item in plan["evidence"]:
        name, pin = item["path"], item["sha256"]
        if name in expected and expected[name] != pin:
            raise ValueError("historical source inventories disagree")
        expected[name] = pin
    config = json.loads((repository / orchestration.PLAN).read_bytes())
    paths = {
        *expected,
        *batch.CODE_PATHS,
        *batch.ENVIRONMENT_PATHS,
        *orchestration.CODE,
        orchestration.BENCHMARK,
        orchestration.PROTOCOL,
        "conductor/dependencies.json",
        "README.md",
        "research/experiment-publication-plan.md",
        CATALOGUE_PATH,
        HUB_PATH,
        plan_path,
        *(item["manifest"] for item in config["input_releases"]),
        *(
            item["parameters"]["protocol"]
            for item in config["stages"]
            if item["id"] in batch.graph_api.CANONICAL_STAGES
        ),
    }
    copy_historical_sources(repository, destination, paths, expected_sha256=expected)
    # A real, temporary repository keeps the normal revision/tree/dirt checks
    # active. This fixture commit has no relationship to a scientific approval.
    for arguments in (
        ["init", "--quiet"],
        ["add", "--all"],
        [
            "-c",
            "user.name=Historical test fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "--quiet",
            "--message=Test-only historical source context",
        ],
    ):
        subprocess.run(["git", *arguments], cwd=destination, check=True, capture_output=True)
    return destination


@contextmanager
def graph_source_context(source_root: Path):
    """Supply an explicit fixture root to real repository adapter functions.

    Omitted roots use the fixture; explicit positional or keyword roots retain
    precedence. The original implementation always executes, with no return
    value oracle or changed admission check. Keeping its original code location
    also preserves ordinary repository branch coverage without any filter edit.
    """
    module = batch.graph_api

    def with_source_root(function):
        signature = inspect.signature(function)

        @wraps(function)
        def invoke(*args, **kwargs):
            if "root" not in signature.bind_partial(*args, **kwargs).arguments:
                kwargs["root"] = source_root
            return function(*args, **kwargs)

        return invoke

    with ExitStack() as context:
        context.enter_context(patch.object(module, "ROOT", source_root))
        for name in (
            "provenance_paths",
            "build_graph",
            "validate_graph",
            "study_definitions",
            "prepare_study",
        ):
            original = getattr(module, name)
            context.enter_context(patch.object(module, name, with_source_root(original)))
        yield module
