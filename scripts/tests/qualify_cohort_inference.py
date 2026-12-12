"""Actual Python-to-R entry check using only the native test's invented bundles."""

import argparse
import json
import os
import shutil
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cohort_inference as inference
import cohort_m_receive as exchange
import cohort_native_qc as qc


def qualify(source: Path, output: Path, rscript: str) -> None:
    source, output = source.resolve(), output.absolute()
    observed = inference.read_kv(source / "qualification.tsv")
    count = int(observed["features_per_study"])
    assert observed["scope"] == "invented_inputs_native_qualification"
    assert observed["status"] == "passed" and count in (16, 408966)
    assert observed["scientific_admission"] == "false"
    assert observed["actual_cohort_effects_fitted"] == "false"
    assert all(
        observed[f"{key}_sha256"] == qc.digest(path)
        for key, path in inference.source_paths().items()
    )
    output.mkdir(mode=0o700)
    evidence = output / "invented-evidence.txt"
    evidence.write_text(
        "Invented qualification only. No biological admission or independent scientific approval.\n"
    )
    candidate_root = output / "candidate"
    candidate_root.mkdir(mode=0o700)
    entries = []
    for role in ("discovery", "replication"):
        series = inference.N1_RULES[f"{role}_series"]
        folder = candidate_root / series
        (folder / "native").mkdir(parents=True, mode=0o700)
        for name in (
            *exchange.BUNDLE_FILES,
            "manifest.tsv",
            "native/receipt.tsv",
            "native/audit.tsv",
            "native/session-info.txt",
        ):
            os.link(source / series / name, folder / name)
        native = inference.read_kv(folder / "native/receipt.tsv")
        entries.append(
            {
                "series": series,
                "samples": int(native["samples"]),
                "features": count,
                "manifest_sha256": qc.digest(folder / "manifest.tsv"),
                "status": "candidate_input_validated_no_inference",
                "R_version": observed["R_version"],
                "bundle_sha256": {
                    name: qc.digest(folder / name)
                    for name in (*exchange.BUNDLE_FILES, "manifest.tsv")
                },
                "output_sha256": {
                    name: qc.digest(folder / "native" / name)
                    for name in ("receipt.tsv", "audit.tsv", "session-info.txt")
                },
            }
        )
    candidate = {
        "schema_version": 1,
        "scope": exchange.SCOPE,
        "model": "primary",
        "status": "candidate_input_validated_no_inference",
        "family_readiness_report_only": True,
        "scientific_admission": False,
        "sample_admission": False,
        "n1_frozen": False,
        "disease_effects_fitted": False,
        "studies": entries,
        "input_sha256": {name: qc.digest(evidence) for name in inference.INPUTS},
    }
    candidate_path = candidate_root / "receipt.local.json"
    qc.private_json(candidate_path, candidate)
    n1 = {
        **inference.N1_RULES,
        "analysis_id": "invented-command-integration",
        "frozen_at_utc": "2026-01-01T00:00:00Z",
        "model": "primary",
        "rscript_sha256": qc.digest(Path(shutil.which(rscript) or rscript).resolve(strict=True)),
        **{f"{name}_sha256": qc.digest(path) for name, path in inference.source_paths().items()},
    }
    for role in ("discovery", "replication"):
        n1[f"{role}_manifest_sha256"] = next(
            row["manifest_sha256"] for row in entries if row["series"] == n1[f"{role}_series"]
        )
    for name in inference.N1_EVIDENCE:
        path = (
            candidate_path
            if name == "candidate"
            else source / "qualification.tsv"
            if name == "qualification"
            else evidence
        )
        n1.update({f"{name}_path": str(path), f"{name}_sha256": qc.digest(path)})
    n1_path = output / "n1.tsv"
    exchange.write_table(n1_path, ["key", "value"], n1.items())
    admission = {
        **inference.ADMISSION_RULES,
        "candidate_sha256": qc.digest(candidate_path),
        **{f"{key}_sha256": pin for key, pin in candidate["input_sha256"].items()},
    }
    for name in inference.ADMISSION_EVIDENCE:
        path = n1_path if name == "n1" else evidence
        admission.update({f"{name}_path": str(path), f"{name}_sha256": qc.digest(path)})
    admission_path = output / "admission.tsv"
    exchange.write_table(admission_path, ["key", "value"], admission.items())
    # A bounded test uses a declared test-only denominator override; production source is unchanged.
    # The full-width hosted test uses the actual production denominator with no size change.
    size_context = patch.object(qc, "DENOMINATOR", count) if count != 408966 else nullcontext()
    with size_context:
        result = inference.run(
            output,
            admission_path,
            output / "data/silver/discovery-attempt",
            rscript,
            admission_sha256=qc.digest(admission_path),
            n1_sha256=qc.digest(n1_path),
        )
        if count == 408966:
            assert result["status"] == "completed_pending_independent_export_receiving"
        else:
            assert result["status"] == "failed"
            assert (
                "atlas_inference_features"
                in (output / "data/silver/discovery-attempt/discovery.log").read_text()
            )
            assert not (output / "data/silver/discovery-attempt/discovery").exists()
        assert result["studies"][0]["role"] == "discovery" and len(result["studies"]) == 1
        try:
            inference.run(
                output,
                admission_path,
                output / "data/silver/forbidden-replication",
                rscript,
                role="replication",
                admission_sha256=qc.digest(admission_path),
                n1_sha256=qc.digest(n1_path),
            )
        except ValueError:
            pass
        else:
            raise AssertionError("replication ran without independent numerical receiving")
    assert not (output / "data/silver/forbidden-replication").exists()
    report = {
        "scope": "invented_inputs_actual_python_r_integration",
        "status": "passed",
        "features": count,
        "test_harness_denominator_override": count != 408966,
        "native_fixed_feature_domain_rejection": count != 408966,
        "native_execution_status": result["status"],
        "production_sources_changed": False,
        "source_sha256": {key: qc.digest(path) for key, path in inference.source_paths().items()},
        "native_qualification_sha256": qc.digest(source / "qualification.tsv"),
        "actual_discovery_receipt_sha256": qc.digest(
            output / "data/silver/discovery-attempt/receipt.local.json"
        ),
        "scientific_admission": False,
        "actual_cohort_effects_fitted": False,
        "replication_without_independent_receiving_rejected": True,
    }
    qc.private_json(output / "qualification.json", report)
    print(json.dumps({"scope": report["scope"], "status": report["status"], "features": count}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rscript", default="Rscript")
    arguments = parser.parse_args()
    qualify(arguments.source, arguments.output, arguments.rscript)
