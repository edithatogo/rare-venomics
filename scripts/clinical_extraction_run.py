"""Bind offline extraction outputs to a fixed experimental identity; no model runtime."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TypedDict, cast

from clinical_extraction_eval import Document, Evidence, Facts, Metrics, score
from model_eval import verify_artifact


@dataclass(frozen=True)
class RunSpec:
    model_id: str
    model_revision: str
    code_revision: str
    benchmark_sha256: str
    prompt_sha256: str
    assets_sha256: str
    runtime_sha256: str
    generation_sha256: str
    device: str
    precision: str


class RunReceipt(TypedDict):
    schema: str
    spec_sha256: str
    outputs_sha256: str
    metrics: dict[str, Metrics]


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()


def spec_digest(spec: RunSpec) -> str:
    """Check identifier syntax and bind declared inputs, not their actual provenance."""
    if re.fullmatch(r"[\w.-]+/[\w.-]+", spec.model_id, flags=re.ASCII) is None:
        raise ValueError("invalid model identity")
    for revision in (spec.model_revision, spec.code_revision):
        if re.fullmatch(r"[0-9a-f]{40}", revision) is None:
            raise ValueError("immutable commit revision required")
    for digest in (
        spec.benchmark_sha256,
        spec.prompt_sha256,
        spec.assets_sha256,
        spec.runtime_sha256,
        spec.generation_sha256,
    ):
        if re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError("SHA-256 required for each experimental input")
    if not spec.device.strip() or not spec.precision.strip():
        raise ValueError("device and precision required")
    return _digest({"schema": "clinical-extraction-run-v1", "spec": asdict(spec)})


# Each materialized checkpoint asset has a relative POSIX path, positive size and digest.
AssetPins = dict[str, tuple[int, str]]


def asset_manifest_digest(pins: AssetPins) -> str:
    """Bind an exact, order-independent local file inventory to RunSpec.assets_sha256."""
    if not pins:
        raise ValueError("empty asset manifest")
    for name, (size, digest) in pins.items():
        if any(part in {"", ".", ".."} for part in name.split("/")) or re.search(
            r"[\\:\x00-\x1f\x7f]", name
        ):
            raise ValueError("invalid asset path")
        if type(size) is not int or size <= 0 or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError("invalid asset pin")
    return _digest({"schema": "clinical-extraction-assets-v1", "files": pins})


def verify_run_inputs(
    spec: RunSpec,
    root: Path,
    pins: AssetPins,
    *,
    prompt: Path,
    runtime: Path,
    generation: Path,
) -> str:
    """Check local bytes before loading; no admission, authenticity or runtime claim.

    The operator must supply a stable, dedicated materialized snapshot, not a shared
    cache or a directory with concurrent writers. No file is loaded as code or weights.
    """
    run_id = spec_digest(spec)
    if asset_manifest_digest(pins) != spec.assets_sha256:
        raise ValueError("asset manifest digest mismatch")
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected materialized snapshot directory")
    root = root.resolve(strict=True)

    def files(directory: Path) -> Iterator[Path]:
        for entry in directory.iterdir():
            if entry.resolve(strict=True) != entry:
                raise ValueError("linked snapshot entry")
            if entry.is_dir():
                yield from files(entry)
            else:
                yield entry

    observed = {path.relative_to(root).as_posix(): path for path in files(root)}
    if observed.keys() != pins.keys():
        raise ValueError("snapshot inventory mismatch")
    for name, (size, digest) in pins.items():
        verify_artifact(observed[name], size, digest)
    for path, digest in (
        (prompt, spec.prompt_sha256),
        (runtime, spec.runtime_sha256),
        (generation, spec.generation_sha256),
    ):
        if path.is_symlink() or not path.is_file():
            raise ValueError("expected regular run input")
        verify_artifact(path, path.stat().st_size, digest)
    return run_id


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate response key")
        result[name] = value
    return result


def decode_response(raw: str) -> Evidence | None:
    """Accept one exact JSON evidence object or null; reject malformed or extra content."""
    value: object = json.loads(raw, object_pairs_hook=_unique_pairs)
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("expected evidence object or null")
    fields = cast(dict[str, object], value)
    if fields.keys() != {"start", "end", "literal", "assertion", "time", "subject"}:
        raise ValueError("unexpected response fields")
    start, end = fields["start"], fields["end"]
    if type(start) is not int or type(end) is not int:
        raise ValueError("integer offsets required")
    literal, assertion, time, subject = (
        fields["literal"],
        fields["assertion"],
        fields["time"],
        fields["subject"],
    )
    if not (
        isinstance(literal, str)
        and isinstance(assertion, str)
        and isinstance(time, str)
        and isinstance(subject, str)
    ):
        raise ValueError("text fields required")
    return Evidence(start, end, literal, assertion, time, subject)


def bind_outputs(
    spec: RunSpec,
    documents: dict[str, Document],
    reference: Facts,
    responses: dict[tuple[str, str], str],
) -> RunReceipt:
    """Score a complete declared run without treating invalid responses as abstentions."""
    run_id = spec_digest(spec)
    predictions = {unit: decode_response(raw) for unit, raw in responses.items()}
    metrics = score(documents, reference, predictions, spec.benchmark_sha256)
    outputs = [(name, field, raw) for (name, field), raw in sorted(responses.items())]
    return {
        "schema": "clinical-extraction-run-receipt-v1",
        "spec_sha256": run_id,
        "outputs_sha256": _digest(outputs),
        "metrics": metrics,
    }
