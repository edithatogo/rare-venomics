"""Replay the retained invented T07 export with existing exact-byte receivers.

This creates a new local attempt directory, including a failure receipt when a
receiver rejects the input. It never performs a native fit or publication.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path


def write_json(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def identity(path: Path) -> dict[str, str | int]:
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def environment() -> dict[str, str | bool]:
    return {
        "implementation": platform.python_implementation(),
        "python": platform.python_version(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "receiver_runtime": "Python standard library",
        "full_environment_lock": "not_observed",
        "native_R_reexecution": False,
    }


def main() -> int:
    bundle = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=bundle.parents[2])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--attempt-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", args.attempt_id):
        parser.error("invalid attempt identifier")

    # An existing attempt is never overwritten, even after a rejected run.
    args.output.mkdir(exist_ok=False)
    started = datetime.now(UTC).isoformat()
    clock = time.perf_counter()
    log = [f"started_at={started}", f"attempt_id={args.attempt_id}"]
    receipt: dict[str, object] = {
        "schema_version": 1,
        "attempt_id": args.attempt_id,
        "scope": "synthetic_only",
        "execution_status": "failed",
        "scientific_status": "not_assessed",
        "publication_status": "not_published",
        "hf_preservation": "held",
        "started_at": started,
        "outputs": [],
        "receiver_sources": [],
        "driver": identity(Path(__file__)),
    }
    write_json(args.output / "environment.json", environment())
    try:
        parameters_path = bundle / "parameters.json"
        parameters = json.loads(parameters_path.read_text(encoding="utf-8"))
        receipt["parameters"] = identity(parameters_path)
        receipt["source_revision"] = parameters["source_revision"]
        for name, pin in parameters["receiver_sources"].items():
            path = args.source_root / name
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"expected regular receiver source: {name}")
            observed = identity(path)
            if any(observed[key] != pin[key] for key in ("bytes", "sha256")):
                raise ValueError(f"receiver source identity mismatch: {name}")
            receipt["receiver_sources"].append(
                {"path": name, "git_blob": pin["git_blob"], **observed}
            )
        log.append("receiver_source_identities=matched")
        sys.path.insert(0, str(args.source_root / "scripts"))
        from model_eval import verify_artifact
        from named_artifact_receiving import (
            EXPECTED,
            project_common_regions,
            verify_named_artifacts,
        )

        manifest_path = bundle / parameters["retained_input_manifest"]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        receipt["retained_input_manifest"] = identity(manifest_path)
        files = manifest["files"]
        expected_paths = {f"native-named/{name}" for name in EXPECTED} | {
            "native-named/summary.tsv",
            "native-named/output-hashes.tsv",
        }
        if len(files) != len(expected_paths) or {row["path"] for row in files} != expected_paths:
            raise ValueError("unexpected retained input manifest inventory")
        for row in files:
            verify_artifact(bundle / row["path"], row["bytes"], row["sha256"])
        log.append(f"retained_files={len(files)}; retained_bytes={sum(r['bytes'] for r in files)}")

        native = bundle / parameters["input_directory"]
        result = verify_named_artifacts(native, parameters["summary_sha256"])
        write_json(args.output / "result.json", result)
        receipt["outputs"].append(
            {
                "role": "byte_receiving",
                "file": "result.json",
                **identity(args.output / "result.json"),
            }
        )
        log.append(f"byte_receiving=passed; verified_files={result['verified_files']}")
        gold = project_common_regions(native, parameters["summary_sha256"])
        write_json(args.output / "gold.json", gold)
        gold_identity = identity(args.output / "gold.json")
        receipt["outputs"].append(
            {"role": "common_region_gold", "file": "gold.json", **gold_identity}
        )
        if gold_identity["sha256"] != parameters["expected_gold_sha256"]:
            raise ValueError("Gold projection differs from the earlier observed output digest")
        counts = Counter(region["status"] for region in gold["regions"])
        receipt["observations"] = {
            "retained_files": len(files),
            "retained_bytes": sum(row["bytes"] for row in files),
            "verified_files": result["verified_files"],
            "frozen_regions": len(gold["regions"]),
            "region_dispositions": dict(sorted(counts.items())),
            "gold_matches_prior_digest": True,
            "scientific_admission": gold["scientific_admission"],
            "clinical_inference": gold["clinical_inference"],
            "n1_frozen": gold["n1_frozen"],
            "independence": gold["independence"],
        }
        log.append(
            f"gold=passed; sha256={gold_identity['sha256']}; region_dispositions={dict(counts)}"
        )
        receipt["execution_status"] = "passed"
    except Exception as exc:
        receipt["error"] = {"type": type(exc).__name__, "message": str(exc)}
        log.append(f"receiver_rejected={type(exc).__name__}: {exc}")
    finally:
        receipt["finished_at"] = datetime.now(UTC).isoformat()
        receipt["elapsed_seconds"] = time.perf_counter() - clock
        log.append(f"execution_status={receipt['execution_status']}")
        write_json(args.output / "receipt.json", receipt)
        with (args.output / "execution.log").open("x", encoding="utf-8") as stream:
            stream.write("\n".join(log) + "\n")
        sys.stdout.write("\n".join(log) + "\n")
    return 0 if receipt["execution_status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
