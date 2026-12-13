"""Execute the fixed observed-M Rust fixture through the unchanged named limma consumer.

The arithmetic oracle below is the closed-form two-group answer for eight
invented rows. It is not an analysis API. Existing qualify_limma owns the separate
independent-R eBayes comparison; this receipt qualifies the new transport only.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from bootstrap import RUST
from qualify_limma import (
    COLUMNS,
    CONTRACT,
    METHOD,
    check_source,
    digest,
    git,
    matches,
    matrix,
    prepare_source,
    read_manifest,
    read_object,
    require,
)
from t02_dmr_pathway_harness import benjamini_hochberg

ROOT = Path(__file__).resolve().parents[1]
SCALE = "log2_methylation_odds"
FEATURES = [
    "complete_zero",
    "complete_positive",
    "complete_negative",
    "complete_large",
    "complete_small",
    "partial_observation",
    "held_measurement",
    "absent_on_platform",
]
SAMPLES = [f"control_{n}" for n in range(1, 5)] + [f"case_{n}" for n in range(1, 5)]
DESIGN = ["intercept", "case"]
CONTRASTS = ["case_minus_control"]
STATUS_COLUMNS = [
    "feature_id",
    "sample_id",
    "source_value",
    "flags",
    "analysis_value",
    "input_scale",
    "origin",
]
DECLARATION = {
    "contract": CONTRACT,
    "purpose": "synthetic_qualification",
    "input_scale": SCALE,
    "origin": "observed_corrected",
    "status_companion": "cell_status.csv",
    "producer_boundary": "separate_process",
    "weights": "none",
}
# Independently recorded teaching table, including the unmasked held row.
VALUES: tuple[tuple[float | None, ...], ...] = (
    (-1.3, -0.9, -0.8, -1.0, -0.9, -1.2, -1.0, -0.9),
    (0.1, 0.3, 0.2, 0.4, 0.7, 0.8, 0.6, 0.9),
    (1.4, 1.0, 1.2, 0.8, 0.2, -0.2, 0.0, 0.4),
    (-2.5, -2.0, -2.25, -1.75, -0.75, -0.25, -0.5, 0.0),
    (0.6, 0.7, 0.8, 0.9, 0.8, 1.0, 1.2, 1.4),
    (0.1, -0.1, 0.3, 0.5, 0.8, 1.0, 1.2, None),
    (-2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0),
    (None,) * 8,
)
# Group-mean difference and pooled within-group variance * (1/n0 + 1/n1).
ESTIMATES = (0.0, 0.5, -1.0, 1.75, 0.35, 0.8)
SE_SQUARED = (1 / 60, 1 / 120, 1 / 30, 5 / 96, 1 / 48, 49 / 1500)
SOURCE_PATHS = (
    "scripts/qualify_rare_disease_foundations.py",
    "scripts/qualify_limma.py",
    "scripts/t02_dmr_pathway_harness.py",
    "research/contracts/limma-named-v1.json",
    "tools/sesame-rs/crates/meth-types/src/observed.rs",
    "tools/sesame-rs/crates/meth-preprocess/src/lib.rs",
    "tools/sesame-rs/crates/meth-preprocess/src/exchange.rs",
    "tools/sesame-rs/crates/meth-preprocess/examples/export_named_input.rs",
)


def rows(path: Path, columns: list[str]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == columns, f"unexpected columns: {path.name}")
        result = list(reader)
    require(
        all(None not in row and all(isinstance(v, str) for v in row.values()) for row in result),
        f"malformed CSV row: {path.name}",
    )
    return result


def same_number(value: float, expected: float | None) -> bool:
    return math.isnan(value) if expected is None else value == expected


def validate_input(fixture: Path) -> dict[str, int]:
    """Bind all 64 values, identities and statuses to this one fixed fixture."""
    require(read_object(fixture / "input_contract.json") == DECLARATION, "input declaration")
    features, samples, values = matrix(fixture / "input_log2.csv")
    require(features == FEATURES and samples == SAMPLES, "fixed synthetic axes differ")
    sample_ids, coefficients, design = matrix(fixture / "design.csv")
    require(sample_ids == SAMPLES and coefficients == DESIGN, "design axes differ")
    require(
        design == [{"intercept": 1.0, "case": float(n >= 4)} for n in range(8)],
        "fixed two-group design differs",
    )
    coefficient_ids, contrasts, contrast_values = matrix(fixture / "contrasts.csv")
    require(
        coefficient_ids == DESIGN
        and contrasts == CONTRASTS
        and contrast_values == [{"case_minus_control": 0.0}, {"case_minus_control": 1.0}],
        "fixed named contrast differs",
    )
    statuses = rows(fixture / "cell_status.csv", STATUS_COLUMNS)
    require(len(statuses) == 64, "incomplete status universe")
    for col, sample in enumerate(SAMPLES):
        for row, feature in enumerate(FEATURES):
            original = VALUES[row][col]
            analysed = None if row >= 6 else original
            flag = 3 if row == 6 else 8 if row == 7 else 4 if original is None else 1
            status = statuses[col * 8 + row]
            require(
                (status["feature_id"], status["sample_id"]) == (feature, sample),
                "status axes differ",
            )
            require(
                status["flags"] == str(flag)
                and status["input_scale"] == SCALE
                and status["origin"] == "observed_corrected",
                "status provenance differs",
            )
            for field, expected in (("source_value", original), ("analysis_value", analysed)):
                actual = math.nan if status[field] == "NA" else float(status[field])
                require(same_number(actual, expected), f"status {field} differs")
            require(same_number(values[row][sample], analysed), "transported value differs")
    return {"cells": 64, "analysed_cells": 47, "held_measured_cells": 8, "missing_cells": 9}


def validate_output(fixture: Path, received: Path) -> dict[str, object]:
    counts = validate_input(fixture)
    metadata = read_object(received / "metadata.json")
    warnings = metadata.get("warnings")
    require(
        isinstance(warnings, list)
        and all(isinstance(x, str) for x in cast(list[object], warnings)),
        "invalid consumer warnings",
    )
    expected: dict[str, object] = {
        "schema_version": 1,
        "contract_id": CONTRACT,
        "crate_version": "0.1.0",
        "purpose": "synthetic_qualification",
        "input_scale": SCALE,
        "feature_ids": FEATURES[:6],
        "sample_ids": SAMPLES,
        "design_ids": DESIGN,
        "contrast_ids": CONTRASTS,
        "layout": "contrast_major_then_feature",
        "columns": COLUMNS,
        "method": METHOD,
        "warnings": warnings,
    }
    require(
        json.dumps(metadata, sort_keys=True, allow_nan=False)
        == json.dumps(expected, sort_keys=True, allow_nan=False),
        "received metadata differs from pinned contract",
    )
    result = rows(received / "estimates.csv", COLUMNS)
    require(len(result) == 6, "received declared six-feature universe is incomplete")
    for n, row in enumerate(result):
        require(
            row["feature_id"] == FEATURES[n]
            and row["contrast_id"] == CONTRASTS[0]
            and row["input_scale"] == SCALE,
            "received identity or scale differs",
        )
        require(row["non_estimable"] == "false", "non-estimability differs")
        for field, value in {
            "estimate": ESTIMATES[n],
            "ordinary_se": math.sqrt(SE_SQUARED[n]),
            "stdev_unscaled": math.sqrt(7 / 12 if n == 5 else 1 / 2),
            "df_residual": 5.0 if n == 5 else 6.0,
        }.items():
            require(matches(float(row[field]), value, field), f"closed-form mismatch: {n}/{field}")
        numeric = {field: float(row[field]) for field in COLUMNS[2:14]}
        require(all(math.isfinite(v) for v in numeric.values()), "nonfinite estimable result")
        require(
            numeric["moderated_se"] > 0
            and numeric["s2_post"] > 0
            and 0 <= numeric["p_value"] <= numeric["adj_p_value"] <= 1
            and numeric["ci_lower"] <= numeric["estimate"] <= numeric["ci_upper"]
            and numeric["df_total"] >= numeric["df_residual"],
            "invalid uncertainty domain",
        )
        require(
            matches(
                numeric["moderated_se"],
                math.sqrt(numeric["s2_post"]) * numeric["stdev_unscaled"],
                "moderated_se",
            )
            and matches(numeric["t"], numeric["estimate"] / numeric["moderated_se"], "t"),
            "moderated fields are inconsistent",
        )
    producer_pvalues = [float(row["p_value"]) for row in result]
    producer_bh = benjamini_hochberg(producer_pvalues)
    for row, expected_row in zip(result, producer_bh["results"], strict=True):
        expected_q = expected_row["q_bh"]
        require(
            expected_q is not None
            and matches(float(row["adj_p_value"]), expected_q, "adj_p_value"),
            "producer BH differs from its declared six-feature family",
        )
    pvalues: list[float | None] = [*producer_pvalues, None, None]
    full_family = benjamini_hochberg(pvalues)
    return {
        "cells": counts,
        "estimable_features": 6,
        "held_features": 2,
        "closed_form_comparisons": 24,
        "producer_adjusted_p_family_size": 6,
        "producer_adjusted_p_values": [float(row["adj_p_value"]) for row in result],
        "full_family_feature_ids": FEATURES,
        "full_family_bh": full_family,
        "held": [
            {
                "feature_id": FEATURES[6],
                "reason": "all_observations_qc_held",
                "estimate": None,
                "ordinary_se": None,
                "moderated_se": None,
                "p_value": None,
            },
            {
                "feature_id": FEATURES[7],
                "reason": "absent_on_platform",
                "estimate": None,
                "ordinary_se": None,
                "moderated_se": None,
                "p_value": None,
            },
        ],
        "warnings": warnings,
        "independent_ebayes_reference": "separate_existing_qualify_limma_gate",
    }


def fixed_subset(fixture: Path, destination: Path) -> dict[str, object]:
    """A declared teaching-fixture subset; no production feature-selection API."""
    validate_input(fixture)
    destination.mkdir()
    with (fixture / "input_log2.csv").open(newline="") as stream:
        records = list(csv.reader(stream))
    with (destination / "input_log2.csv").open("x", newline="") as stream:
        csv.writer(stream).writerows(records[:7])
    for name in ("design.csv", "contrasts.csv"):
        (destination / name).write_bytes((fixture / name).read_bytes())
    selection: dict[str, object] = {
        "scope": "fixed_synthetic_fixture_only",
        "full_feature_ids": FEATURES,
        "included_feature_ids": FEATURES[:6],
        "held_feature_ids": FEATURES[6:],
        "rule": "explicit_fixed_fixture_rows_with_positive_residual_df",
        "all_statuses_retained": "../input/cell_status.csv",
        "full_input_sha256": {path.name: digest(path) for path in sorted(fixture.iterdir())},
        "production_selection_authorized": False,
    }
    (destination / "selection.json").write_text(json.dumps(selection, indent=2) + "\n")
    return selection


def execute(checkout: Path, revision: str, output: Path) -> dict[str, object]:
    prepare_source(checkout, revision)
    environment = dict(os.environ)
    for key in ("MD_GOLDEN_CORPUS_DIR", "LIMMA_FRESH_REFERENCE_DIR"):
        environment.pop(key, None)
    commands = [
        (
            [
                "cargo",
                f"+{RUST}",
                "run",
                "--locked",
                "--manifest-path",
                "tools/sesame-rs/Cargo.toml",
                "-p",
                "meth-preprocess",
                "--example",
                "export_named_input",
                "--",
                str(output / "input"),
            ],
            ROOT,
            "typed-input.log",
        ),
        (
            [
                "cargo",
                f"+{RUST}",
                "run",
                "--locked",
                "--example",
                "export_named",
                "--",
                str(output / "eligible"),
                str(output / "received"),
                SCALE,
            ],
            checkout,
            "limma-consumer.log",
        ),
    ]
    selection: dict[str, object] = {}
    for index, (command, cwd, logfile) in enumerate(commands):
        if index == 1:
            validate_input(output / "input")
            rejection = [
                *command[:-3],
                str(output / "input"),
                str(output / "rejected-output"),
                SCALE,
            ]
            with (output / "full-fixture-rejection.log").open("x", encoding="utf-8") as stream:
                rejected = subprocess.run(
                    rejection,
                    cwd=cwd,
                    env=environment,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    check=False,
                    timeout=1200,
                )
            require(
                rejected.returncode != 0
                and not (output / "rejected-output").exists()
                and "named v1 requires positive residual degrees of freedom for every feature"
                in (output / "full-fixture-rejection.log").read_text(),
                "full fixture did not meet the expected pinned-consumer rejection",
            )
            selection = fixed_subset(output / "input", output / "eligible")
        with (output / logfile).open("x", encoding="utf-8") as stream:
            subprocess.run(
                command,
                cwd=cwd,
                env=environment,
                stdout=stream,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=1200,
            )
    check_source(checkout, revision)
    result = validate_output(output / "input", output / "received")
    result["selection"] = selection
    result["full_fixture_expected_rejection"] = True
    result["artifacts"] = {
        path.relative_to(output).as_posix(): digest(path)
        for path in sorted(output.rglob("*"))
        if path.is_file()
    }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkout", type=Path)
    args = parser.parse_args(argv)
    selected: Path = args.output.absolute()
    output = selected.resolve()
    require(
        output.is_relative_to(ROOT / "artifacts/verification")
        and not any(path.is_symlink() for path in [selected, *selected.parents]),
        "output must be inside artifacts/verification without symlinks",
    )
    output.mkdir(parents=True, exist_ok=False)
    receipt: dict[str, object] = {
        "schema_version": 1,
        "status": "failed",
        "scope": "fixed_synthetic_interchange_only",
        "source_revision": git(ROOT, "rev-parse", "HEAD"),
        "source_sha256": {name: digest(ROOT / name) for name in SOURCE_PATHS},
        "started_at": datetime.now(UTC).isoformat(),
        "rust_toolchain": RUST,
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "production_ingestion_qualified": False,
        "scientific_admitted": False,
    }
    try:
        revision = read_manifest(ROOT / "research/contracts/limma-named-v1.json")
        receipt["limma_revision"] = revision
        checkout = args.checkout or ROOT / "artifacts/integration" / f"limma-{revision}"
        receipt["receiving"] = execute(checkout.resolve(), revision, output)
        receipt["status"] = "passed_synthetic_interchange_only"
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        receipt.update({"error_type": type(exc).__name__, "error": str(exc)})
    receipt["completed_at"] = datetime.now(UTC).isoformat()
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    print(f"Synthetic interchange {receipt['status']}: {output / 'receipt.json'}")
    return int(receipt["status"] != "passed_synthetic_interchange_only")


if __name__ == "__main__":
    raise SystemExit(main())
