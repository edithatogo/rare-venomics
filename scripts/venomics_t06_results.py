"""Frozen finite-deposit donor response summaries for GSE287744.

No differential-expression test or population inference. Source measurement
validation and the donor map reuse the received T06 design qualifier.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import math
import statistics
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "research/releases/2026-12-11-t06-response-originals/manifest.json"
RELEASE_SHA256 = "b89c15defc292aac3f080c052c1572cae3a70e0ffce393941195a4246ffaefeb"
QUALIFIER = ROOT / "research/qualification/venomics-designs-2026-12-11/t06/qualify_designs.py"
QUALIFIER_SHA256 = "7955a39f38b23e0fd1ec9d88433699aaa7d8f81cdc69391ab79f3a8a15328ebd"
RANK_HELPER = ROOT / "scripts/post_qc_design.py"
RANK_HELPER_SHA256 = "b9bbad7e63a77db15f498d73ea1cc3ecadfe8b654e2c7c140ec0b40f478d78d9"
PROTOCOL = ROOT / "research/analyses/venomics-first-results-2026-12-11/t06/n1.json"
ACCESSION = "GSE287744"
COUNT_FILE = "GSE287744_NSC-MRV-mRNA_rawcounts.txt.gz"
SELECTED_FILES = {
    COUNT_FILE,
    f"{ACCESSION}_gsm_2026-12-11.txt",
    f"{ACCESSION}_series_2026-12-11.txt",
}
CONTRASTS = ("low_4", "high_4", "low_24", "high_24")
ZERO_TOLERANCE = 1e-12
Row = dict[str, Any]


@dataclass(frozen=True)
class Feature:
    """Original key and decimal measurement values; symbols are annotations."""

    key: str
    symbol: str
    values: tuple[Decimal, ...]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def qualifier() -> Any:
    if digest(QUALIFIER.read_bytes()) != QUALIFIER_SHA256:
        raise ValueError("received design qualifier source changed")
    if digest(RANK_HELPER.read_bytes()) != RANK_HELPER_SHA256:
        raise ValueError("received design rank helper source changed")
    spec = importlib.util.spec_from_file_location("received_t06_design", QUALIFIER)
    if spec is None or spec.loader is None:
        raise ValueError("design qualifier unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verified_sources(source_root: Path) -> list[Row]:
    raw_manifest = RELEASE.read_bytes()
    if digest(raw_manifest) != RELEASE_SHA256:
        raise ValueError("received source manifest changed")
    manifest = json.loads(raw_manifest)
    selected = [
        item
        for item in manifest["objects"]
        if item["kind"] == "external_source" and item["source_record"] == ACCESSION
    ]
    if (
        len(selected) != 3
        or {Path(item["path_in_repo"]).name for item in selected} != SELECTED_FILES
    ):
        raise ValueError("expected exactly three registered GSE287744 inputs")
    pins: list[Row] = []
    for item in selected:
        name = Path(item["path_in_repo"]).name
        raw = (source_root / ACCESSION / name).read_bytes()
        if len(raw) != item["size_bytes"] or digest(raw) != item["sha256"]:
            raise ValueError("source differs from the received release pin")
        pins.append({"name": name, "bytes": len(raw), "sha256": digest(raw)})
    return sorted(pins, key=lambda item: item["name"])


def read_matrix(path: Path) -> tuple[list[str], list[Feature]]:
    """Read the already-qualified decimal table without rounding or symbol collapse."""
    reader = csv.reader(
        io.StringIO(gzip.decompress(path.read_bytes()).decode("cp1252")), delimiter="\t"
    )
    header = next(reader)
    names = header[4:]
    features = [
        Feature(row[0], row[1], tuple(Decimal(value) for value in row[4:])) for row in reader
    ]
    return names, features


def sign(value: float) -> str:
    if abs(value) <= ZERO_TOLERANCE:
        return "zero"
    return "positive" if value > 0 else "negative"


def summarize(differences: Sequence[float]) -> Row:
    """Four equal-weight donor differences; leave-one-out is sensitivity only."""
    if len(differences) != 4 or any(not math.isfinite(value) for value in differences):
        raise ValueError("expected four finite donor differences")
    values = tuple(differences)
    mean = statistics.fmean(values)
    loo = [statistics.fmean(values[:i] + values[i + 1 :]) for i in range(4)]
    signs = Counter(sign(value) for value in differences)
    loo_signs = {sign(value) for value in loo}
    return {
        "mean": mean,
        "median": statistics.median(differences),
        "minimum": min(differences),
        "maximum": max(differences),
        "range": max(differences) - min(differences),
        "positive_donors": signs["positive"],
        "zero_donors": signs["zero"],
        "negative_donors": signs["negative"],
        "loo_mean_minimum": min(loo),
        "loo_mean_maximum": max(loo),
        "loo_max_absolute_shift": max(abs(value - mean) for value in loo),
        "loo_sign_stable": len(loo_signs) == 1 and sign(mean) in loo_signs,
        "loo_sign_reversal": any(
            {sign(mean), value} == {"positive", "negative"} for value in loo_signs
        ),
    }


def analyze_matrix(
    names: Sequence[str],
    features: Sequence[Feature],
    design: Sequence[Row],
    *,
    include_private: bool = False,
) -> tuple[list[Row], list[Row], list[Row], Row]:
    """Pure mathematical consumer; qualification uses invented inputs only."""
    if len(names) != 24 or len(set(names)) != 24 or not features:
        raise ValueError("expected 24 unique assays and nonempty feature family")
    if {row["title"] for row in design} != set(names) or len(design) != 24:
        raise ValueError("measurement and design axes differ")
    donors = sorted({str(row["donor"]) for row in design})
    cells = {"control_4", "control_24", *CONTRASTS}
    pairs = [(str(row["donor"]), str(row["cell"])) for row in design]
    if len(donors) != 4 or set(pairs) != {(donor, cell) for donor in donors for cell in cells}:
        raise ValueError("incomplete or duplicate donor cells")
    keys = [feature.key for feature in features]
    if "" in keys or len(keys) != len(set(keys)):
        raise ValueError("missing or duplicate source feature key")
    if any(
        len(feature.values) != 24
        or any(not value.is_finite() or value < 0 for value in feature.values)
        for feature in features
    ):
        raise ValueError("invalid nonnegative finite rectangular measurement table")
    # 50 digits exceed the actual source precision; exact threshold comparison
    # uses multiplication rather than a rounded relative-abundance division.
    with localcontext() as context:
        context.prec = 50
        totals = [sum((feature.values[j] for feature in features), Decimal(0)) for j in range(24)]
        if any(total <= 0 for total in totals):
            raise ValueError("zero assay measurement total")
        mapping = {
            (str(row["donor"]), str(row["cell"])): names.index(row["title"]) for row in design
        }
        outputs: list[Row] = []
        exclusions: list[Row] = []
        private: list[Row] = []
        for feature in features:
            passing = sum(
                value * 1000000 >= total
                for value, total in zip(feature.values, totals, strict=True)
            )
            if passing < 4:
                exclusions.append(
                    {
                        "feature_key": feature.key,
                        "symbol": feature.symbol,
                        "passing_assays": passing,
                        "reason": "below_common_expression_filter",
                    }
                )
                continue
            transformed = [
                math.log2(1.0 + float(value * 1000000 / total))
                for value, total in zip(feature.values, totals, strict=True)
            ]
            for contrast in CONTRASTS:
                control = "control_" + contrast.rsplit("_", 1)[1]
                differences = [
                    transformed[mapping[(donor, contrast)]] - transformed[mapping[(donor, control)]]
                    for donor in donors
                ]
                outputs.append(
                    {
                        "feature_key": feature.key,
                        "symbol": feature.symbol,
                        "contrast": contrast,
                        **summarize(differences),
                    }
                )
                if include_private:
                    for i, donor in enumerate(donors):
                        private.append(
                            {
                                "feature_key": feature.key,
                                "contrast": contrast,
                                "donor": donor,
                                "difference": differences[i],
                                "loo_mean": statistics.fmean(
                                    differences[:i] + differences[i + 1 :]
                                ),
                            }
                        )
    summaries: Row = {}
    for contrast in CONTRASTS:
        rows = [row for row in outputs if row["contrast"] == contrast]
        mean_signs = Counter(sign(row["mean"]) for row in rows)
        summaries[contrast] = {
            "features": len(rows),
            "mean_direction_counts": {
                name: mean_signs[name] for name in ("negative", "zero", "positive")
            },
            "all_four_positive": sum(row["positive_donors"] == 4 for row in rows),
            "all_four_zero": sum(row["zero_donors"] == 4 for row in rows),
            "all_four_negative": sum(row["negative_donors"] == 4 for row in rows),
            "both_positive_and_negative_donors": sum(
                row["positive_donors"] > 0 and row["negative_donors"] > 0 for row in rows
            ),
            "loo_sign_stable": sum(row["loo_sign_stable"] for row in rows),
            "loo_sign_reversal": sum(row["loo_sign_reversal"] for row in rows),
            "median_absolute_mean": statistics.median(abs(row["mean"]) for row in rows)
            if rows
            else None,
            "median_donor_range": statistics.median(row["range"] for row in rows) if rows else None,
            "median_loo_max_absolute_shift": statistics.median(
                row["loo_max_absolute_shift"] for row in rows
            )
            if rows
            else None,
            "empty_family_reason": None if rows else "no_feature_passed_frozen_expression_filter",
        }
    return (
        outputs,
        exclusions,
        private,
        {
            "deposited_features": len(features),
            "eligible_features": len(features) - len(exclusions),
            "excluded_features": len(exclusions),
            "assays": 24,
            "source_reported_donors": 4,
            "source_total_minimum": str(min(totals)),
            "source_total_maximum": str(max(totals)),
            "contrasts": summaries,
        },
    )


def write_csv(path: Path, rows: Sequence[Row], fields: Sequence[str]) -> Row:
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": digest(raw), "rows": len(rows)}


def run(
    source_root: Path,
    public_output: Path,
    frozen_protocol_sha256: str,
    private_output: Path | None = None,
) -> Row:
    """Execute only after the integrator supplies the immutable N1 identity."""
    if digest(PROTOCOL.read_bytes()) != frozen_protocol_sha256:
        raise ValueError("frozen protocol hash mismatch")
    if private_output is not None and private_output.resolve().is_relative_to(ROOT):
        raise ValueError("labelled donor tables must remain outside the checkout")
    pins = verified_sources(source_root)
    helper = qualifier()
    directory = source_root / ACCESSION
    design, design_receipt = helper.neural(
        helper.samples(directory / f"{ACCESSION}_gsm_2026-12-11.txt")
    )
    validated_names, source_qc = helper.table(directory / COUNT_FILE, 4, "cp1252")
    names, features = read_matrix(directory / COUNT_FILE)
    if names != validated_names:
        raise ValueError("qualified and consumed axes differ")
    family, exclusions, private, summary = analyze_matrix(
        names, features, design, include_private=private_output is not None
    )
    public_output.mkdir(parents=True, exist_ok=False)
    family_fields = ["feature_key", "symbol", "contrast", *summarize([0.0] * 4)]
    objects = [
        write_csv(public_output / "feature-response.csv", family, family_fields),
        write_csv(
            public_output / "excluded-features.csv",
            exclusions,
            ["feature_key", "symbol", "passing_assays", "reason"],
        ),
    ]
    private_object = None
    if private_output is not None:
        private_output.mkdir(parents=True, exist_ok=False, mode=0o700)
        private_path = private_output / "donor-differences.csv"
        private_object = write_csv(
            private_path, private, ["feature_key", "contrast", "donor", "difference", "loo_mean"]
        )
        private_path.chmod(0o600)
    receipt = {
        "schema_version": 1,
        "scope": "finite_deposit_donor_response_descriptive_benchmark",
        "protocol_sha256": frozen_protocol_sha256,
        "consumer_sha256": digest(Path(__file__).read_bytes()),
        "qualifier_sha256": QUALIFIER_SHA256,
        "rank_helper_sha256": RANK_HELPER_SHA256,
        "manifest_sha256": digest(RELEASE.read_bytes()),
        "source_pins": pins,
        "source_qc": source_qc,
        "design": design_receipt,
        "results": summary,
        "public_objects": objects,
        "private_object": private_object,
        "population_inference": False,
        "batch_adjustment": False,
        "causal_or_mechanism_claim": False,
        "independent_external_validation": False,
    }
    (public_output / "receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return receipt


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--public-output", required=True, type=Path)
    parser.add_argument("--private-output", type=Path)
    parser.add_argument("--frozen-protocol-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        result = run(
            cast(Path, args.source_root),
            cast(Path, args.public_output),
            cast(str, args.frozen_protocol_sha256),
            cast(Path | None, args.private_output),
        )
    except (OSError, ValueError) as error:
        print(f"T06 response execution failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result["results"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
