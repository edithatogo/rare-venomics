"""Receive one pinned GitHub archive for three existing read-only native replays."""

from __future__ import annotations

import argparse
import json
import stat
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import native_qc_receive as qc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/hf-release"))
import pipeline
import publisher as pub
import reference_evidence as ref

Record = dict[str, Any]
PRODUCER: Record = {
    "repository": "edithatogo/rare-venomics",
    "repository_id": qc.CARRIER_RUN["repository_id"],
    "workflow_path": ".github/workflows/native-reference.yml",
    "run_id": qc.CARRIER_RUN["id"],
    "run_attempt": 1,
    "source_revision": qc.CARRIER_REVISION,
    "artifact_id": qc.CARRIER_TRANSPORT["id"],
    "artifact_name": qc.CARRIER_TRANSPORT["name"],
    "size_bytes": qc.CARRIER_TRANSPORT["size_in_bytes"],
    "sha256": str(qc.CARRIER_TRANSPORT["digest"]).removeprefix("sha256:"),
}


def metadata(suffix: str) -> Record:
    result = subprocess.run(
        ["gh", "api", f"repos/{PRODUCER['repository']}/actions/{suffix}"],
        capture_output=True,
        timeout=30,
        check=True,
    )
    return pipeline.load_json(result.stdout)


def verify_index(path: Path) -> None:
    """Read the index only. Consumers separately check their original member bytes."""
    ref.verify_carrier(path, PRODUCER)
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        qc.require(
            len(infos) == len(set(archive.namelist())) == qc.CARRIER_COUNT
            and sum(item.file_size for item in infos) == qc.CARRIER_EXPANDED,
            "native replay index differs",
        )
        for item in infos:
            pub.relative_path(item.filename)
            qc.require(
                item.orig_filename == item.filename
                and not item.flag_bits & 1
                and not item.is_dir()
                and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                and 0 <= item.file_size <= ref.MAX_MEMBER,
                "unexpected native replay entry",
            )


def receive(work: Path) -> None:
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    archive = work / "native.zip"
    result: Record = {
        "schema_version": 1,
        "stage": "producer",
        "status": "failed",
        "requested": PRODUCER,
        "role": "replacement_carrier_only",
        "original_archive_received": False,
        "scientific_admission": False,
        "publication": False,
    }
    try:
        ref.validate_run(metadata(f"runs/{PRODUCER['run_id']}/attempts/1"), PRODUCER)
        result["stage"] = "download"
        source = ref.artifact_source(PRODUCER)
        ref.replay.download_artifact(source, archive)
        result["stage"] = "archive"
        verify_index(archive)
        # Keep the observed provider fields for independent checks in the consumers.
        result["stage"] = "readback"
        observed = metadata(f"artifacts/{PRODUCER['artifact_id']}")
        ref.replay.validate_provider(observed, source)
        expires = datetime.fromisoformat(observed["expires_at"])
        qc.require(
            expires.tzinfo is not None and expires.timestamp() > time.time(),
            "native replay carrier expired",
        )
        (work / "native-transport.json").write_text(json.dumps(observed) + "\n")
        result.update(
            status="verified",
            stage="complete",
            expires_at=observed["expires_at"],
            members=qc.CARRIER_COUNT,
            expanded_bytes=qc.CARRIER_EXPANDED,
        )
    except Exception as error:
        result["error_type"] = type(error).__name__
        archive.unlink(missing_ok=True)
        raise
    finally:
        (work / "carrier-check.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    receive(parser.parse_args().work)
