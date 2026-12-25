#!/usr/bin/env python3
"""Capture the pinned howfairis CLI at one exact source revision as advisory evidence."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from urllib.parse import unquote, urlsplit

REPOSITORY = "https://github.com/edithatogo/rare-venomics"
REPOSITORY_API = "https://api.github.com/repos/edithatogo/rare-venomics"
REPOSITORY_ID = 1467227964
TOOL_VERSION = "0.14.2+rv.1"
TOOL_SOURCE_REVISION = "e0282bbc28ab065d27f1afe62c9c5d8d876be032"
TOOL_SOURCE_URL = (
    "https://github.com/fair-software/howfairis/archive/" + TOOL_SOURCE_REVISION + ".tar.gz"
)
TOOL_ARCHIVE_SHA256 = "55c782443c84f8ce57d871ee8fec1eab00e9e05694548ff875b7e0d0563a9244"
TOOL_CHECKLIST_SHA256 = "87161b0f9a0e8de216264912d2284e92194dd9240ad1b79bac3327265f0cb8c9"
TOOL_WHEEL_FILENAME = "howfairis-0.14.2+rv.1-py3-none-any.whl"
TOOL_WHEEL_SIZE = 39206
TOOL_WHEEL_SHA256 = "f2562f691868e55a51566538064fecfaf2c113868e359badeccff3b681918981"
TOOL_SOURCE_RECEIPT_SHA256 = "52798d005e1f40bf4ad0c84a9dfd22fbcd2a8060bcb7832390d695e9f917a08a"
TOOL_README_SHA256 = "ee4835a3b6b4c41a12e70c8753ca5dc07a094bd157786032faf6e177d250a218"
TOOL_VERSION_MODULE_SHA256 = "a652c0ebc3b7d8ce1724fb2f84aa37a8ca2f0edfc8389f004a38a3914c741465"
CATEGORIES = ("repository", "license", "registry", "citation", "checklist")
SOURCE_FILES = ("README.md", "LICENSE", "CITATION.cff", "codemeta.json", ".howfairis.yml")
HTTP_EVIDENCE = "http-evidence.json"
PREASSESSMENT_STAGES = ("setup_uv", "install_cli", "environment_check", "qualify_cli")
Record = dict[str, Any]


def request_with_evidence(
    request: Callable[..., Any],
    method: str,
    url: str,
    *,
    events: list[Record],
    token: str,
    revision: str,
    **kwargs: Any,
) -> Any:
    """Observe actual CLI requests without turning transport errors into findings."""
    parsed = urlsplit(url)
    api_path = "/repos/edithatogo/rare-venomics"
    target_api = (
        parsed.scheme == "https"
        and parsed.netloc == "api.github.com"
        and (parsed.path == api_path or parsed.path.startswith(api_path + "/"))
    )
    endpoint = (
        "repository"
        if target_api and parsed.path == api_path
        else "license"
        if target_api and parsed.path == api_path + "/license"
        else "target_api"
        if target_api
        else "other_http"
    )
    if method.upper() != "GET":
        raise ValueError("FAIR assessment permits only HTTP GET requests")
    if target_api:
        # The token never accompanies frontend, raw-content or third-party requests.
        # Do not forward it through redirects, even within the same hostname.
        kwargs["allow_redirects"] = False
        if token:
            kwargs["headers"] = {
                **(kwargs.get("headers") or {}),
                "Authorization": f"Bearer {token}",
            }
        if endpoint == "license":
            kwargs["params"] = {**(kwargs.get("params") or {}), "ref": revision}
    kwargs["timeout"] = 10
    for attempt in range(1, 4):
        event: Record = {
            "endpoint": endpoint,
            "attempt": attempt,
            "authenticated": bool(token and target_api),
            "status_code": None,
            "error_type": None,
            "disposition": "operational_failure",
        }
        try:
            response = request(method, url, **kwargs)
        except OSError as error:
            # requests' transport exceptions inherit OSError. Never record their
            # messages, request headers, response bodies or credential-bearing URLs.
            event["error_type"] = type(error).__name__
            event["disposition"] = "retry" if attempt < 3 else "operational_failure"
            events.append(event)
            if attempt == 3:
                raise
            time.sleep(attempt)
            continue
        status = response.status_code
        event["status_code"] = status
        retry_after = response.headers.get("Retry-After", "")
        retry_wait_known = not retry_after or retry_after.isdigit()
        delay = max(attempt, int(retry_after)) if retry_after.isdigit() else attempt
        transient = status in (429, 500, 502, 503, 504) or (
            status == 403 and response.headers.get("X-RateLimit-Remaining") == "0"
        )
        # Stop for a longer or unparsed server wait instead of retrying early.
        if transient and attempt < 3 and retry_wait_known and delay <= 5:
            event["disposition"] = "retry"
            events.append(event)
            response.close()
            time.sleep(delay)
            continue
        if 200 <= status < 300:
            event["disposition"] = "response_received"
            if endpoint == "repository":
                try:
                    metadata = response.json()
                    public_identity = (
                        isinstance(metadata, dict)
                        and cast(Record, metadata).get("id") == REPOSITORY_ID
                        and cast(Record, metadata).get("private") is False
                    )
                except ValueError:
                    public_identity = False
                # Authenticated access alone does not prove public access.
                event["public_repository_identity_verified"] = public_identity
                if not public_identity:
                    event["disposition"] = "operational_failure"
        elif status == 404 and endpoint not in ("repository", "target_api"):
            # A missing license or optional metadata file is an advisory finding.
            event["disposition"] = "metadata_absent"
        events.append(event)
        return response
    raise AssertionError("bounded request attempts exhausted")


def observe_cli(revision: str, evidence_path: Path) -> int:
    """Run the installed pinned entrypoint in the child with HTTP observation."""
    if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("source revision must be an exact lowercase Git SHA")
    if importlib.metadata.version("howfairis") != TOOL_VERSION:
        raise ValueError("howfairis version differs from the qualified pin")
    requests = importlib.import_module("requests")
    original = requests.sessions.Session.request
    events: list[Record] = []
    token = os.environ.pop("FAIR_GITHUB_TOKEN", "")

    def observed(session: Any, method: str, url: str, **kwargs: Any) -> Any:
        return request_with_evidence(
            lambda *args, **options: original(session, *args, **options),
            method,
            url,
            events=events,
            token=token,
            revision=revision,
            **kwargs,
        )

    requests.sessions.Session.request = observed
    completed, exit_code = False, 2
    try:
        entrypoints = [
            entry
            for entry in importlib.metadata.distribution("howfairis").entry_points
            if entry.group == "console_scripts" and entry.name == "howfairis"
        ]
        if len(entrypoints) != 1:
            raise ValueError("expected one installed howfairis console entrypoint")
        entrypoints[0].load()(
            args=["--branch", revision, REPOSITORY], prog_name="howfairis", standalone_mode=False
        )
        completed, exit_code = True, 0
    except SystemExit as error:
        completed = True
        exit_code = error.code if isinstance(error.code, int) else 2
    except Exception as error:
        print(
            f"qualification runner: observed CLI failed ({type(error).__name__})", file=sys.stderr
        )
    finally:
        requests.sessions.Session.request = original
        evidence_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "source_revision": revision,
                    "completed": completed,
                    "cli_exit_code": exit_code,
                    "requests": events,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
    return exit_code


def classify(
    stdout: str,
    stderr: str,
    raw_exit_code: int | None,
    revision: str,
    transport: Record | None = None,
) -> Record:
    """Separate a completed five-part assessment from CLI/transport failures."""
    if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
        raise ValueError("source revision must be an exact lowercase Git SHA")
    errors: list[str] = []
    if (
        transport is None
        or transport.get("schema_version") != 1
        or transport.get("source_revision") != revision
        or transport.get("completed") is not True
        or transport.get("cli_exit_code") != raw_exit_code
        or not isinstance(transport.get("requests"), list)
        or not transport["requests"]
        or any(
            not isinstance(event, dict)
            or cast(Record, event).get("disposition")
            not in ("retry", "response_received", "metadata_absent")
            for event in transport["requests"]
        )
        or transport["requests"][-1].get("disposition") == "retry"
    ):
        errors.append(
            "actual CLI HTTP evidence is missing, incomplete or contains an operational failure"
        )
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


def verified_tool_source() -> Record:
    """Bind the installed derivative to independently verified wheel and module bytes."""
    distribution = importlib.metadata.distribution("howfairis")
    if distribution.version != TOOL_VERSION:
        raise ValueError("howfairis installed distribution version differs")
    raw = distribution.read_text("direct_url.json")
    if raw is None or len(raw) > 8192:
        raise ValueError("howfairis direct-source installation metadata is missing or oversized")
    data: object = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("howfairis direct-source installation metadata is invalid")
    metadata = cast(Record, data)
    wheel = Path(os.environ.get("FAIR_DERIVATIVE_WHEEL", ""))
    if (
        not wheel.is_absolute()
        or wheel.name != TOOL_WHEEL_FILENAME
        or wheel.is_symlink()
        or not wheel.is_file()
        or wheel.stat().st_size != TOOL_WHEEL_SIZE
    ):
        raise ValueError("howfairis derivative wheel is not the expected regular file")
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != TOOL_WHEEL_SHA256:
        raise ValueError("howfairis derivative wheel digest differs")
    url = metadata.get("url")
    archive = metadata.get("archive_info")
    if not isinstance(url, str) or not isinstance(archive, dict):
        raise ValueError("howfairis installed derivative source metadata is invalid")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "file"
        or parsed.netloc
        or parsed.query
        or parsed.fragment
        or Path(unquote(parsed.path)) != wheel.resolve()
    ):
        raise ValueError("howfairis installed source differs from the qualified wheel")
    archive = cast(Record, archive)
    hashes = archive.get("hashes", {})
    if not isinstance(hashes, dict):
        raise ValueError("howfairis installation archive hashes are invalid")
    hashes = cast(Record, hashes)
    declared_hash = hashes.get("sha256")
    legacy_hash = archive.get("hash")
    if ("sha256" in hashes and declared_hash != TOOL_WHEEL_SHA256) or (
        "hash" in archive and legacy_hash != "sha256=" + TOOL_WHEEL_SHA256
    ):
        raise ValueError("howfairis installation wheel digest differs")
    modules = {
        "howfairis/mixins/checklist_mixin.py": TOOL_CHECKLIST_SHA256,
        "howfairis/readme.py": TOOL_README_SHA256,
        "howfairis/__version__.py": TOOL_VERSION_MODULE_SHA256,
    }
    for name, expected in modules.items():
        module = Path(str(distribution.locate_file(name)))
        if module.is_symlink() or not module.is_file() or module.stat().st_size > 64 * 1024:
            raise ValueError("howfairis installed module is not a bounded regular file")
        if hashlib.sha256(module.read_bytes()).hexdigest() != expected:
            raise ValueError("howfairis installed module differs from the qualified derivative")
    return {
        "revision": TOOL_SOURCE_REVISION,
        "upstream_source_url": TOOL_SOURCE_URL,
        "upstream_archive_sha256": TOOL_ARCHIVE_SHA256,
        "source_derivative_receipt_sha256": TOOL_SOURCE_RECEIPT_SHA256,
        "installation_origin": "verified_local_wheel",
        "wheel_filename": TOOL_WHEEL_FILENAME,
        "wheel_sha256": TOOL_WHEEL_SHA256,
        "wheel_size_bytes": TOOL_WHEEL_SIZE,
        "checklist_module_sha256": TOOL_CHECKLIST_SHA256,
        "module_sha256": modules,
        "archive_hash_present_in_installation_metadata": (
            declared_hash is not None or legacy_hash is not None
        ),
        "scope": (
            "Exact wheel bytes, local installation origin and three installed module hashes "
            "verified; upstream archive identity is retained separately."
        ),
    }


def workflow_execution_identity() -> Record:
    """Capture non-secret runner identifiers; provider readback must corroborate them."""
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_REPOSITORY") != "edithatogo/rare-venomics"
        or os.environ.get("GITHUB_REPOSITORY_ID") != str(REPOSITORY_ID)
        or os.environ.get("GITHUB_JOB") != "howfairis"
        or re.fullmatch(r"[1-9][0-9]{0,19}", run_id) is None
        or re.fullmatch(r"[1-9][0-9]{0,9}", attempt) is None
    ):
        raise ValueError("missing or invalid FAIR workflow execution identity")
    return {
        "repository_id": REPOSITORY_ID,
        "run_id": run_id,
        "run_attempt": int(attempt),
        "job_key": "howfairis",
        "identity_source": "github_actions_runner_environment",
    }


def record_preassessment_failure(root: Path, revision: str, output: Path, stage: str) -> Record:
    """Retain a failed workflow prerequisite without invoking or scoring the CLI."""
    if stage not in PREASSESSMENT_STAGES:
        raise ValueError("unknown FAIR prerequisite stage")
    root = root.resolve()
    output = output.absolute()
    if output.resolve() != output or output.is_relative_to(root) or output.exists():
        raise ValueError("output must be a new regular directory outside the checkout")
    bindings = source_bindings(root, revision)
    return _write_preassessment_failure(revision, output, stage, bindings)


def _write_preassessment_failure(
    revision: str, output: Path, stage: str, bindings: list[Record]
) -> Record:
    """Write only after source and output guards; never overwrite prior evidence."""
    workflow_execution = workflow_execution_identity()
    capture_preflight = stage == "capture_preflight"
    result: Record = {
        "schema_version": 1,
        "status": "operational_failure",
        "workflow_execution": workflow_execution,
        "source_revision": revision,
        "repository": REPOSITORY,
        "tool": "howfairis",
        "tool_version": None,
        "tool_source_identity": None,
        "expected_tool_version": TOOL_VERSION,
        "expected_tool_source_revision": TOOL_SOURCE_REVISION,
        "execution_method": (
            "capture_preflight_failure_receipt"
            if capture_preflight
            else "workflow_preassessment_failure_receipt"
        ),
        "execution_outcome": (
            "capture_preflight_failed" if capture_preflight else "preassessment_failed"
        ),
        "failed_stage": stage,
        "workflow_step_outcome": "failure",
        "assessment_executed": False,
        "raw_exit_code": None,
        "categories": None,
        "calculated_parts": None,
        "possible_parts": len(CATEGORIES),
        "badge_call_to_action": None,
        "errors": [
            "capture preflight rejected the installed tool"
            if capture_preflight
            else f"preassessment workflow step failed: {stage}"
        ],
        "source_files": bindings,
        "completed_at_utc": datetime.now(UTC).isoformat(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "artifacts": [],
        "certification": False,
        "registry_acceptance": False,
        "owner_acceptance": False,
    }
    output.mkdir(parents=True)
    (output / "assessment.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def run(
    root: Path, revision: str, output: Path, *, retain_preflight_failure: bool = False
) -> Record:
    """Capture exact-source findings, HTTP evidence and original CLI disposition."""
    root = root.resolve()
    output = output.absolute()
    if output.resolve() != output or output.is_relative_to(root) or output.exists():
        raise ValueError("output must be a new regular directory outside the checkout")
    bindings = source_bindings(root, revision)
    try:
        if importlib.metadata.version("howfairis") != TOOL_VERSION:
            raise ValueError("howfairis version differs from the qualified pin")
        tool_source = verified_tool_source()
    except (ValueError, OSError, importlib.metadata.PackageNotFoundError):
        if not retain_preflight_failure:
            raise
        # No CLI has been launched at this point. A valid checkout and workflow
        # identity are still mandatory, and output creation remains exclusive.
        return _write_preassessment_failure(revision, output, "capture_preflight", bindings)
    output.mkdir(parents=True)
    command = [
        sys.executable,
        "-I",
        str(Path(__file__).resolve()),
        "--observe-howfairis",
        revision,
    ]
    # Ambient APIKEY_GITHUB/APIKEY_GITLAB and netrc credentials remain excluded.
    # Only the explicit read-only workflow token reaches the HTTP observer.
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
    token = os.environ.get("FAIR_GITHUB_TOKEN", "")
    if token:
        environment["FAIR_GITHUB_TOKEN"] = token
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
    transport: Record | None = None
    evidence_path = output / HTTP_EVIDENCE
    if evidence_path.is_file() and not evidence_path.is_symlink():
        if evidence_path.stat().st_size <= 1024 * 1024:
            try:
                parsed_transport = json.loads(evidence_path.read_text())
                if isinstance(parsed_transport, dict):
                    transport = cast(Record, parsed_transport)
            except (ValueError, UnicodeError):
                pass
    result = classify(
        stdout.decode("utf-8", "replace"),
        stderr.decode("utf-8", "replace"),
        raw_exit_code,
        revision,
        transport,
    )
    result.update(
        schema_version=1,
        tool="howfairis",
        tool_version=TOOL_VERSION,
        tool_source_revision=tool_source["revision"],
        tool_source_identity=tool_source,
        execution_outcome=execution_outcome,
        launch_error_type=launch_error_type,
        source_files=bindings,
        started_at_utc=started,
        completed_at_utc=datetime.now(UTC).isoformat(),
        command=["--branch", revision, REPOSITORY],
        execution_method="isolated_pinned_console_entrypoint_with_http_observation",
        github_or_gitlab_credentials_supplied=bool(token),
        github_api_authentication="explicit_token" if token else "anonymous",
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
    if evidence_path.is_file() and not evidence_path.is_symlink():
        raw = evidence_path.read_bytes()
        result["artifacts"].append(
            {
                "path": HTTP_EVIDENCE,
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
    (output / "assessment.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--observe-howfairis":
        raise SystemExit(observe_cli(sys.argv[2], Path(HTTP_EVIDENCE)))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preassessment-failure", choices=PREASSESSMENT_STAGES)
    args = parser.parse_args()
    if args.preassessment_failure is not None:
        result = record_preassessment_failure(
            args.root, args.source_revision, args.out, args.preassessment_failure
        )
        print(json.dumps({"status": result["status"], "failed_stage": result["failed_stage"]}))
        return
    result = run(
        args.root,
        args.source_revision,
        args.out,
        retain_preflight_failure=os.environ.get("GITHUB_ACTIONS") == "true",
    )
    print(
        json.dumps(
            {k: result[k] for k in ("status", "raw_exit_code", "categories", "calculated_parts")}
        )
    )
    raise SystemExit(0 if result["status"] == "assessment_completed_advisory" else 1)


if __name__ == "__main__":
    main()
