"""Exact-ID reference coverage and synthetic-only reconstruction evaluation.

This module does not load models, admit cohorts or authenticate provenance claims.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from collections import Counter
from pathlib import Path
from statistics import fmean
from typing import TypedDict

Profiles = dict[str, dict[str, float]]
Identities = dict[str, tuple[str, str, str]]
Targets = set[tuple[str, str]]


class Metrics(TypedDict):
    scored: int
    mae: float | None
    rmse: float | None
    bias: float | None


def verify_artifact(path: Path, size: int, sha256: str) -> str:
    """Verify exact bytes before any model loading; not an archive-safety claim."""
    if size <= 0 or re.fullmatch(r"[0-9a-f]{64}", sha256) is None:
        raise ValueError("invalid artifact pin")
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size:
        raise ValueError("unexpected artifact type or size")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != sha256:
        raise ValueError("artifact checksum mismatch")
    return digest


def coverage_audit(
    vocabulary: list[str], reference: dict[str, str | None], qc_pass: set[str] | None = None
) -> dict[str, int | None]:
    """Reference regions with None are coordinate-ineligible, not absent probes."""
    ids = set(vocabulary)
    if not ids or not reference or len(ids) != len(vocabulary):
        raise ValueError("empty or duplicate probe axis")
    if any(not p or p != p.strip() for p in ids | reference.keys()):
        raise ValueError("invalid literal probe identity")
    if any(region is not None and not region.strip() for region in reference.values()):
        raise ValueError("invalid region")
    if qc_pass is not None and not qc_pass <= reference.keys():
        raise ValueError("QC pass list outside reference")

    def ge3(probes: set[str]) -> int:
        counts = Counter(reference[p] for p in probes if reference[p] is not None)
        return sum(n >= 3 for n in counts.values())

    common = ids & reference.keys()
    qc = common & qc_pass if qc_pass is not None else None
    return {
        "reference_probes": len(reference),
        "vocabulary_probes": len(ids),
        "exact_matches": len(common),
        "vocabulary_unmatched": len(ids - common),
        "coordinate_eligible_matches": sum(reference[p] is not None for p in common),
        "reference_regions_ge3": ge3(set(reference)),
        "vocabulary_regions_ge3": ge3(common),
        "qc_pass_reference_probes": len(qc_pass) if qc_pass is not None else None,
        "qc_pass_matches": len(qc) if qc is not None else None,
        "qc_pass_regions_ge3": ge3(qc) if qc is not None else None,
    }


def reconstruct_vocabulary(
    annotation: bytes, annotation_sha256: str, vocabulary_sha256: str
) -> bytes:
    """Reconstruct the exact released axis from a pinned public annotation table."""
    if hashlib.sha256(annotation).hexdigest() != annotation_sha256:
        raise ValueError("vocabulary annotation checksum mismatch")
    rows = csv.reader(io.StringIO(annotation.decode("utf-8"), newline=""))
    if next(rows, None) != ["cpg", "chr", "pos_hg19", "island_relation", "enhancer"]:
        raise ValueError("unexpected vocabulary annotation schema")
    probes: list[str] = []
    for row in rows:
        if len(row) != 5 or not row[0] or row[0] != row[0].strip():
            raise ValueError("invalid vocabulary annotation row")
        probes.append(row[0])
    if not probes or len(probes) != len(set(probes)):
        raise ValueError("empty or duplicate vocabulary")
    vocabulary = ("\n".join(probes) + "\n").encode("utf-8")
    if hashlib.sha256(vocabulary).hexdigest() != vocabulary_sha256:
        raise ValueError("reconstructed vocabulary checksum mismatch")
    return vocabulary


def pinned_reference_coverage(
    vocabulary_path: Path,
    coordinates_path: Path,
    vocabulary_sha256: str,
    coordinates_sha256: str,
) -> dict[str, int | None]:
    """Receive exact vocabulary and the existing T07 native coordinate export.

    Hash the same bytes parsed; no downloaded file is executed or deserialized.
    """
    vocabulary_bytes = vocabulary_path.read_bytes()
    coordinate_bytes = coordinates_path.read_bytes()
    if (
        hashlib.sha256(vocabulary_bytes).hexdigest() != vocabulary_sha256
        or hashlib.sha256(coordinate_bytes).hexdigest() != coordinates_sha256
    ):
        raise ValueError("reference checksum mismatch")
    vocabulary = vocabulary_bytes.decode("utf-8").splitlines()
    rows = csv.reader(io.StringIO(coordinate_bytes.decode("utf-8")), delimiter="\t")
    header = [
        "probe",
        "build",
        "chr",
        "native_start1",
        "native_end1",
        "strand",
        "start0",
        "end0",
        "region",
        "duplicate_anchor",
        "historical_comparison",
    ]
    if next(rows, None) != header:
        raise ValueError("unexpected native coordinate schema")
    reference: dict[str, str | None] = {}
    for row in rows:
        if len(row) != len(header) or row[0] in reference or row[9] not in {"TRUE", "FALSE"}:
            raise ValueError("invalid or duplicate native coordinate row")
        # The pinned T07 receipt owns build, coordinate and duplicate-anchor validation.
        reference[row[0]] = row[8] if row[9] == "FALSE" else None
    return coverage_audit(vocabulary, reference)


def pinned_gene_coverage(
    vocabulary_path: Path,
    gene_pairs_path: Path,
    vocabulary_sha256: str,
    gene_pairs_sha256: str,
) -> dict[str, int]:
    """Count literal CpG–Entrez pairs from the accepted native hg19 gene mapping.

    Descriptive pre-QC coverage, not pathway eligibility or a new coordinate join.
    The separate T07 receipt owns the mapping's source and reference universe.
    """
    vocabulary_bytes = vocabulary_path.read_bytes()
    gene_bytes = gene_pairs_path.read_bytes()
    if (
        hashlib.sha256(vocabulary_bytes).hexdigest() != vocabulary_sha256
        or hashlib.sha256(gene_bytes).hexdigest() != gene_pairs_sha256
    ):
        raise ValueError("gene reference checksum mismatch")
    vocabulary = vocabulary_bytes.decode("utf-8").splitlines()
    ids = set(vocabulary)
    if not ids or len(ids) != len(vocabulary) or any(not p or p != p.strip() for p in ids):
        raise ValueError("invalid vocabulary axis")
    rows = csv.reader(io.StringIO(gene_bytes.decode("utf-8")), delimiter="\t")
    if next(rows, None) != ["cpg", "entrezid", "symbol", "alias", "group"]:
        raise ValueError("unexpected native gene-pair schema")
    pairs: set[tuple[str, str]] = set()
    for row in rows:
        if (
            len(row) != 5
            or not row[0]
            or row[0] != row[0].strip()
            or re.fullmatch(r"[1-9][0-9]*", row[1]) is None
            or (row[0], row[1]) in pairs
        ):
            raise ValueError("invalid or duplicate native gene pair")
        pairs.add((row[0], row[1]))
    if not pairs:
        raise ValueError("empty native gene mapping")
    retained = {(p, g) for p, g in pairs if p in ids}
    reference_genes = Counter(g for _, g in pairs)
    vocabulary_genes = Counter(g for _, g in retained)
    return {
        "reference_mapped_probes": len({p for p, _ in pairs}),
        "vocabulary_mapped_probes": len({p for p, _ in retained}),
        "reference_gene_pairs": len(pairs),
        "vocabulary_gene_pairs": len(retained),
        "reference_genes": len(reference_genes),
        "vocabulary_genes": len(vocabulary_genes),
        "reference_genes_ge3": sum(n >= 3 for n in reference_genes.values()),
        "vocabulary_genes_ge3": sum(n >= 3 for n in vocabulary_genes.values()),
        "genes_with_all_reference_pairs_retained": sum(
            vocabulary_genes[g] == n for g, n in reference_genes.items()
        ),
    }


def _beta(value: float) -> bool:
    return not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1


def _targets(profiles: Profiles) -> Targets:
    return {(sample, probe) for sample, row in profiles.items() for probe in row}


def masked_inputs(test: Profiles, targets: Targets) -> Profiles:
    if not targets or not targets <= _targets(test):
        raise ValueError("mask must select measured test values")
    return {
        sample: {probe: value for probe, value in row.items() if (sample, probe) not in targets}
        for sample, row in test.items()
    }


def _metrics(errors: list[float]) -> Metrics:
    return {
        "scored": len(errors),
        "mae": fmean(abs(x) for x in errors) if errors else None,
        "rmse": math.sqrt(fmean(x * x for x in errors)) if errors else None,
        "bias": fmean(errors) if errors else None,
    }


def evaluate(
    train: Profiles,
    test: Profiles,
    identities: Identities,
    targets: Targets,
    predictions: Profiles | None = None,
) -> dict[str, object]:
    """Score synthetic masked targets with a training-only mean baseline.

    Identity tuples are declared participant, family and study groups. This checks
    their separation, not actual independence. Scores weight measured targets;
    no inferential confidence interval or clinical interpretation is implied.
    External candidate predictions require their own fit/input provenance.
    """
    if not train or not test or train.keys() & test.keys():
        raise ValueError("invalid assay split")
    combined = train | test
    if identities.keys() != combined.keys():
        raise ValueError("identity manifest must cover exactly the samples")
    for sample, row in combined.items():
        if not sample.startswith("synthetic-") or not row:
            raise ValueError("synthetic-only nonempty profiles required")
        if any(not probe or not _beta(value) for probe, value in row.items()):
            raise ValueError("invalid measured beta")
        if len(identities[sample]) != 3 or any(
            not x.strip() or x != x.strip() or x.lower() in {"unknown", "na", "none"}
            for x in identities[sample]
        ):
            raise ValueError("missing declared biological group")
    for index in range(3):
        if {identities[s][index] for s in train} & {identities[s][index] for s in test}:
            raise ValueError("participant, family or study leakage")
    visible = masked_inputs(test, targets)
    training_values: dict[str, list[float]] = {}
    for row in train.values():
        for probe, value in row.items():
            training_values.setdefault(probe, []).append(value)
    means = {probe: fmean(values) for probe, values in training_values.items()}
    baseline = {(s, p): means[p] - test[s][p] for s, p in sorted(targets) if p in means}
    candidate: dict[tuple[str, str], float] = {}
    if predictions is not None:
        if not predictions.keys() <= test.keys() or not _targets(predictions) <= _targets(test):
            raise ValueError("unexpected prediction axes")
        for s, row in predictions.items():
            for p, value in row.items():
                if not _beta(value):
                    raise ValueError("invalid predicted beta")
                if (s, p) in targets:
                    candidate[s, p] = value - test[s][p]
                elif value != visible[s][p]:
                    raise ValueError("observed value was overwritten")
    common = sorted(baseline.keys() & candidate.keys())
    return {
        "scope": "synthetic_only",
        "eligible_targets": len(targets),
        "observed_only": _metrics([]),
        "training_probe_mean": _metrics(list(baseline.values())),
        "candidate": _metrics(list(candidate.values())) if predictions is not None else None,
        "paired": {
            "scored": len(common),
            "declared_participants": len({identities[s][0] for s, _ in common}),
            "mean_mae_delta": (
                fmean(abs(candidate[k]) - abs(baseline[k]) for k in common) if common else None
            ),
        },
    }
