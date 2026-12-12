#!/usr/bin/env python3
"""Capture the pinned howfairis CLI at one exact source revision as advisory evidence."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPOSITORY = "https://github.com/edithatogo/rare-venomics"
TOOL_VERSION = "0.14.2"
CATEGORIES = ("repository", "license", "registry", "citation", "checklist")
SOURCE_FILES = ("README.md", "CITATION.cff", "codemeta.json", ".howfairis.yml")
Record = dict[str, Any]


def classify(stdout: str, stderr: str, raw_exit_code: int | None, revision: str) -> Record:
    """Separate a completed five-part assessment from CLI/transport failures."""
    if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("source revision must be an exact lowercase Git SHA")
    errors: list[str] = []
    if len(stdout.encode()) > 1024 * 1024 or stderr.strip():
        errors.append("oversized output or nonempty diagnostic stream")
    if re.findall(r"^url: (.+)$", stdout, re.M) != [REPOSITORY]:
        errors.append("repository feedback differs")
    if re.findall(r"^branch: (.+)$", stdout, re.M) != [revision]:
        errors.append("source revision feedback differs")
    headings = re.findall(r"^\(([1-5])/5\) (\w+)$", stdout, re.M)
    if headings != [(str(i), name) for i, name in enumerate(CATEGORIES, 1)]:
        errors.append("five category headings are incomplete or repeated")
    scores = re.findall(r"^Calculated compliance: ([●○](?: [●○]){4})$", stdout, re.M)
    if len(scores) != 1:
        errors.append("one complete five-category result is required")
    cta = None
    if (
        raw_exit_code == 0
        and "Expected badge is equal to the actual badge. It's all good." in stdout
    ):
        cta = "existing_badge_matches"
    elif raw_exit_code == 1:
        for prefix, name in (
            (
                "It seems you have not yet added the fair-software.eu badge",
                "missing_badge",
            ),
            (
                "Congratulations! The compliance of your repository exceeds",
                "badge_understates_result",
            ),
            (
                "The compliance of your repository is different from the current",
                "badge_differs",
            ),
        ):
            if prefix in stdout:
                cta = name
                break
    if cta is None:
        errors.append("raw exit code and badge call-to-action do not match")
    categories = (
        dict(zip(CATEGORIES, (symbol == "●" for symbol in scores[0].split()), strict=True))
        if not errors
        else None
    )
    return {
        "status": "assessment_completed_advisory" if not errors else "operational_failure",
        "source_revision": revision,
        "repository": REPOSITORY,
        "raw_exit_code": raw_exit_code,
        "categories": categories,
        "calculated_parts": sum(categories.values()) if categories is not None else None,
        "possible_parts": 5,
        "badge_call_to_action": cta,
        "errors": errors,
        "certification": False,
        "registry_acceptance": False,
        "owner_acceptance": False,
    }


def source_bindings(root: Path, revision: str) -> list[Record]:
    """Bind the assessment to Git objects, including absent metadata, at HEAD."""
    if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("source revision must be an exact lowercase Git SHA")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if head != revision:
        raise ValueError("checkout HEAD differs from assessed source revision")
    result: list[Record] = []
    for filename in SOURCE_FILES:
        present = (
            subprocess.check_output(
                ["git", "ls-tree", "--name-only", revision, "--", filename],
                cwd=root,
                text=True,
            ).strip()
            == filename
        )
        record: Record = {"path": filename, "present": present}
        if present:
            raw = subprocess.check_output(["git", "show", f"{revision}:{filename}"], cwd=root)
            record.update(size_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        result.append(record)
    return result


def run(root: Path, revision: str, output: Path) -> Record:
    """Run the actual pinned CLI without credentials or automatic badge changes."""
    root = root.resolve()
    output = output.absolute()
    if output.resolve() != output or output.is_relative_to(root) or output.exists():
        raise ValueError("output must be a new regular directory outside the checkout")
    bindings = source_bindings(root, revision)
    if importlib.metadata.version("howfairis") != TOOL_VERSION:
        raise ValueError("howfairis version differs from the qualified pin")
    output.mkdir(parents=True)
    command = [
        str(Path(sys.executable).with_name("howfairis")),
        "--branch",
        revision,
        REPOSITORY,
    ]
    # howfairis reads APIKEY_GITHUB/APIKEY_GITLAB; neither is inherited. Requests'
    # NETRC override points to an absent file so ambient user credentials are not read.
    transport_keys = (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
        "SSL_CERT_FILE",
    )
    environment = {name: os.environ[name] for name in transport_keys if name in os.environ}
    environment.update(
        {
            "PATH": os.environ.get("PATH", ""),
            "LANG": "C.UTF-8",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONNOUSERSITE": "1",
            "NETRC": str(output / "absent-netrc"),
        }
    )
    started = datetime.now(UTC).isoformat()
    execution_outcome = "process_exited"
    launch_error_type: str | None = None
    try:
        completed = subprocess.run(
            command,
            cwd=output,
            env=environment,
            capture_output=True,
            check=False,
            timeout=300,
        )
        stdout, stderr, raw_exit_code = (
            completed.stdout,
            completed.stderr,
            completed.returncode,
        )
    except subprocess.TimeoutExpired as error:
        stdout = error.stdout or b""
        stderr = (error.stderr or b"") + b"\nqualification runner: timed out after300seconds\n"
        raw_exit_code = 124
        execution_outcome = "runner_timeout"
    except OSError as error:
        launch_error_type = type(error).__name__
        stdout = b""
        stderr = f"qualification runner: CLI launch failed ({launch_error_type})\n".encode()
        raw_exit_code = None
        execution_outcome = "launch_failed"
    result = classify(
        stdout.decode("utf-8", "replace"),
        stderr.decode("utf-8", "replace"),
        raw_exit_code,
        revision,
    )
    result.update(
        schema_version=1,
        tool="howfairis",
        tool_version=TOOL_VERSION,
        execution_outcome=execution_outcome,
        launch_error_type=launch_error_type,
        source_files=bindings,
        started_at_utc=started,
        completed_at_utc=datetime.now(UTC).isoformat(),
        command=command[1:],
        github_or_gitlab_credentials_supplied=False,
        network_transport_environment_keys=sorted(set(environment) & set(transport_keys)),
        repo_configuration="normal exact-source .howfairis.yml semantics; absence is recorded",
        python_version=platform.python_version(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        environment={d.metadata["Name"]: d.version for d in importlib.metadata.distributions()},
        artifacts=[],
    )
    for name, raw in (("stdout.log", stdout), ("stderr.log", stderr)):
        (output / name).write_bytes(raw)
        result["artifacts"].append(
            {
                "path": name,
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
    (output / "assessment.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root, args.source_revision, args.out)
    print(
        json.dumps(
            {k: result[k] for k in ("status", "raw_exit_code", "categories", "calculated_parts")}
        )
    )
    raise SystemExit(0 if result["status"] == "assessment_completed_advisory" else 1)


if __name__ == "__main__":
    main()
