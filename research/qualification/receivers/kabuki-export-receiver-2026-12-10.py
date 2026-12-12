"""Independent private exported-CpG arithmetic review in the pinned review runtime.

This is an evidence receiver, not the production fitting implementation. The
ordinary fit is recomputed with NumPy SVD; moderated variance is not independently
re-estimated. SciPy independently checks serialized t probabilities and intervals.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import scipy
from scipy import stats

FIT_BOUND = 1e-10
ARITHMETIC_BOUND = 1e-12
FAMILIES = ("primary", "sensitivity")
FIT_FIELDS = [
    "id",
    "effect",
    "ordinary_se",
    "moderated_se",
    "residual_df",
    "moderated_df",
    "p",
    "bh",
    "ci_lower",
    "ci_upper",
]


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def kv(path):
    with Path(path).open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream, delimiter="\t")
        if next(reader) != ["key", "value"]:
            raise ValueError("key-value schema differs")
        rows = list(reader)
    if any(len(r) != 2 or not all(r) for r in rows):
        raise ValueError("malformed key-value record")
    result = dict(rows)
    if len(result) != len(rows):
        raise ValueError("duplicate key")
    return result


def audit(bundle, output):
    """Read all original M rows and both entire serialized families independently."""
    started = time.monotonic()
    bundle, output = Path(bundle), Path(output)
    with (bundle / "design.tsv").open() as stream:
        table = list(csv.reader(stream, delimiter="\t"))
    if table[0][:3] != ["sample", "intercept", "case"]:
        raise ValueError("fixed design columns differ")
    sample_ids = [r[0] for r in table[1:]]
    design = np.array([[float(v) for v in r[1:]] for r in table[1:]])
    if len(set(sample_ids)) != len(sample_ids) or not np.all(np.isfinite(design)):
        raise ValueError("design identity or numeric domain differs")
    with (bundle / "samples.tsv").open() as stream:
        samples = list(csv.DictReader(stream, delimiter="\t"))
    if [r["sample"] for r in samples] != sample_ids:
        raise ValueError("sample order differs")
    if any(r["case"] not in {"0", "1"} for r in samples):
        raise ValueError("case metadata is not binary")
    cases = np.array([int(r["case"]) for r in samples], dtype=bool)
    if not np.array_equal(design[:, 1], cases.astype(float)) or not np.all(design[:, 0] == 1):
        raise ValueError("case/intercept coding differs")
    reports = {
        family: {
            "rows": 0,
            "max_effect_error": 0.0,
            "max_ordinary_se_error": 0.0,
            "max_residual_df_error": 0.0,
            "p": [],
            "bh": [],
            "effect": [],
            "moderated_se": [],
            "moderated_df": [],
            "ci_lower": [],
            "ci_upper": [],
        }
        for family in FAMILIES
    }
    cache = {}
    features = 0
    seen_features = set()
    files = []
    try:
        for name in ("M.tsv", "features.tsv"):
            files.append((bundle / name).open(newline="", encoding="utf-8"))
        files.append((output / "audit.tsv").open(newline="", encoding="utf-8"))
        matrix, feature_reader, audit_reader = (csv.DictReader(f, delimiter="\t") for f in files)
        if matrix.fieldnames != ["probe", *sample_ids]:
            raise ValueError("M sample axes differ")
        fit_readers = {}
        for family in FAMILIES:
            handle = (output / f"{family}.tsv").open(newline="", encoding="utf-8")
            files.append(handle)
            reader = csv.DictReader(handle, delimiter="\t")
            if reader.fieldnames != FIT_FIELDS:
                raise ValueError("fit schema differs")
            fit_readers[family] = reader
        for mrow, frow, arow in itertools.zip_longest(matrix, feature_reader, audit_reader):
            if mrow is None or frow is None or arow is None:
                raise ValueError("input/audit row count differs")
            probe = mrow["probe"]
            if probe in seen_features:
                raise ValueError("duplicated input probe")
            seen_features.add(probe)
            if probe != frow["probe"] or probe != arow["probe"]:
                raise ValueError("feature identity differs")
            y = np.array([math.nan if mrow[s] == "NA" else float(mrow[s]) for s in sample_ids])
            if np.any(np.isinf(y)):
                raise ValueError("infinite M")
            valid = np.isfinite(y)
            key = valid.tobytes()
            if key not in cache:
                x = design[valid]
                if len(x):
                    u, singular, vt = np.linalg.svd(x, full_matrices=False)
                    rank = int(np.count_nonzero(singular > 1e-10))
                else:
                    u, singular, vt, rank = None, None, None, 0
                residual_df = int(valid.sum()) - rank
                fit_ready = rank == design.shape[1] and residual_df >= 5
                inverse = (vt.T / singular) @ u.T if fit_ready else None
                cache[key] = (rank, residual_df, fit_ready, inverse, x)
            rank, residual_df, fit_ready, inverse, x = cache[key]
            ncase, ncontrol = int(np.sum(valid & cases)), int(np.sum(valid & ~cases))
            eligible = frow["chr"] in {f"chr{i}" for i in range(1, 23)}
            expected = {
                "eligible": eligible,
                "control_valid": ncontrol,
                "case_valid": ncase,
                "rank": rank,
                "residual_df": residual_df,
                "primary": eligible and fit_ready and bool(valid.all()),
                "sensitivity": eligible
                and fit_ready
                and ncase >= math.ceil(0.8 * int(cases.sum()))
                and ncontrol >= math.ceil(0.8 * int((~cases).sum())),
            }
            for field, value in expected.items():
                observed = arow[field] == "TRUE" if isinstance(value, bool) else int(arow[field])
                if value != observed:
                    raise ValueError("independent eligibility audit differs")
            if expected["primary"] or expected["sensitivity"]:
                beta = inverse @ y[valid]
                residual = y[valid] - x @ beta
                effect = float(beta[1])
                standard_error = math.sqrt(
                    float(residual @ residual) / residual_df * float(inverse[1] @ inverse[1])
                )
                for family in FAMILIES:
                    if not expected[family]:
                        continue
                    row = next(fit_readers[family], None)
                    if row is None or row["id"] != probe or set(row) != set(FIT_FIELDS):
                        raise ValueError("serialized complete family differs")
                    numbers = {name: float(row[name]) for name in FIT_FIELDS[1:]}
                    if not all(math.isfinite(v) for v in numbers.values()):
                        raise ValueError("nonfinite fitted result")
                    errors = {
                        "max_effect_error": abs(effect - numbers["effect"]),
                        "max_ordinary_se_error": abs(standard_error - numbers["ordinary_se"]),
                        "max_residual_df_error": abs(residual_df - numbers["residual_df"]),
                    }
                    if max(errors.values()) > FIT_BOUND:
                        raise ValueError("independent SVD ordinary fit differs")
                    report = reports[family]
                    report["rows"] += 1
                    for field, value in errors.items():
                        report[field] = max(report[field], value)
                    for field in (
                        "p",
                        "bh",
                        "effect",
                        "moderated_se",
                        "moderated_df",
                        "ci_lower",
                        "ci_upper",
                    ):
                        report[field].append(numbers[field])
            features += 1
        if any(next(reader, None) is not None for reader in fit_readers.values()):
            raise ValueError("extra fitted output rows")
    finally:
        for handle in files:
            handle.close()
    for report in reports.values():
        arrays = {
            field: np.array(report.pop(field))
            for field in (
                "p",
                "bh",
                "effect",
                "moderated_se",
                "moderated_df",
                "ci_lower",
                "ci_upper",
            )
        }
        if not report["rows"]:
            raise ValueError("empty fitting family requires explicit hold")
        if np.any(arrays["moderated_se"] <= 0) or np.any(arrays["moderated_df"] < 5):
            raise ValueError("moderated numerical domain differs")
        expected_p = 2 * stats.t.sf(
            np.abs(arrays["effect"] / arrays["moderated_se"]), arrays["moderated_df"]
        )
        critical = stats.t.ppf(0.975, arrays["moderated_df"])
        report["max_probability_error"] = float(np.max(np.abs(arrays["p"] - expected_p)))
        report["max_ci_error"] = float(
            max(
                np.max(
                    np.abs(
                        arrays["ci_lower"] - (arrays["effect"] - critical * arrays["moderated_se"])
                    )
                ),
                np.max(
                    np.abs(
                        arrays["ci_upper"] - (arrays["effect"] + critical * arrays["moderated_se"])
                    )
                ),
            )
        )
        report["max_bh_error"] = float(
            np.max(np.abs(arrays["bh"] - stats.false_discovery_control(arrays["p"], method="bh")))
        )
        if (
            report["max_probability_error"] > ARITHMETIC_BOUND
            or report["max_bh_error"] > ARITHMETIC_BOUND
            or report["max_ci_error"] > FIT_BOUND
        ):
            raise ValueError("independent probability, confidence interval or BH differs")
    return {
        "status": "passed",
        "features": features,
        "samples": len(sample_ids),
        "distinct_observation_patterns": len(cache),
        "families": reports,
        "elapsed_seconds": time.monotonic() - started,
        "fit_absolute_bound": FIT_BOUND,
        "arithmetic_absolute_bound": ARITHMETIC_BOUND,
        "moderation_prior_independently_reestimated": False,
    }


def receive(admission_path, role, native_output, out, *, admission_sha256, n1_sha256):
    if (
        re.fullmatch(r"[0-9a-f]{64}", admission_sha256) is None
        or re.fullmatch(r"[0-9a-f]{64}", n1_sha256) is None
        or digest(admission_path) != admission_sha256
    ):
        raise ValueError("independently expected admission or N1 digest differs")
    if role not in ("discovery", "replication"):
        raise ValueError("unsupported review role")
    if (
        sys.version_info[:3] != (3, 12, 16)
        or np.__version__ != "2.3.5"
        or scipy.__version__ != "1.17.0"
    ):
        raise ValueError("independent review runtime differs")
    if any(os.environ.get(name) for name in ("GITHUB_ACTIONS", "GITLAB_CI", "CI")):
        raise ValueError("actual scientific export review requires the private route")
    admission = kv(admission_path)
    if (
        admission.get("status") != "admitted_for_research_inference"
        or admission.get("required_gates") != "none_unresolved"
    ):
        raise ValueError("cohort admission is held")
    n1_path = Path(admission["n1_path"])
    if admission["n1_sha256"] != n1_sha256 or digest(n1_path) != n1_sha256:
        raise ValueError("N1 changed")
    n1 = kv(n1_path)
    if n1["status"] != "frozen_before_effects":
        raise ValueError("N1 is not frozen")
    qualification = Path(n1["qualification_path"])
    if digest(qualification) != n1["qualification_sha256"]:
        raise ValueError("method qualification changed")
    if json.loads(qualification.read_text())["independent_export_receiver_sha256"] != digest(
        __file__
    ):
        raise ValueError("independent receiver was not frozen before effects")
    candidate_path = Path(n1["candidate_path"])
    if (
        digest(candidate_path) != n1["candidate_sha256"]
        or n1["candidate_sha256"] != admission["candidate_sha256"]
    ):
        raise ValueError("candidate changed")
    candidate = json.loads(candidate_path.read_text())
    study = next(s for s in candidate["studies"] if s["series"] == n1[f"{role}_series"])
    bundle = candidate_path.parent / study["series"]
    pins = {
        admission_path: admission_sha256,
        n1_path: n1_sha256,
        qualification: digest(qualification),
        candidate_path: digest(candidate_path),
        Path(__file__): digest(__file__),
    }
    for name, expected in study["bundle_sha256"].items():
        path = bundle / name
        if digest(path) != expected:
            raise ValueError("candidate bundle changed")
        pins[path] = expected
    receipt_path = native_output / "receipt.tsv"
    receipt = kv(receipt_path)
    if (
        receipt["status"] != "completed"
        or receipt["role"] != role
        or receipt["n1_sha256"] != admission["n1_sha256"]
        or receipt["admission_sha256"] != pins[admission_path]
    ):
        raise ValueError("native result receipt differs")
    names = {"primary.tsv", "sensitivity.tsv", "audit.tsv", "session-info.txt", "resources.tsv"}
    if {p.name for p in native_output.iterdir()} != names | {"receipt.tsv"}:
        raise ValueError("native output inventory differs")
    for name in names:
        path = native_output / name
        if digest(path) != receipt[f"{name}_sha256"]:
            raise ValueError("native output changed")
        pins[path] = digest(path)
    pins[receipt_path] = digest(receipt_path)
    if any(p.resolve() != p.absolute() or not p.is_file() for p in pins):
        raise ValueError("review input is not an ordinary file")
    if out.exists() or out.is_symlink():
        raise ValueError("review cannot overwrite an earlier receipt")
    result = audit(bundle, native_output)
    if any(digest(p) != h for p, h in pins.items()):
        raise ValueError("review inputs changed during execution")
    result.update(
        role=role,
        scope="independent_export_arithmetic_not_new_biological_analysis",
        observed_at_utc=datetime.now(UTC).isoformat(),
        python=sys.version.split()[0],
        numpy=np.__version__,
        scipy=scipy.__version__,
        receiver_sha256=digest(__file__),
        input_sha256={str(p): h for p, h in pins.items()},
        interpreter_sha256=digest(sys.executable),
    )
    with out.open("x", encoding="utf-8") as stream:
        os.chmod(out, 0o600)
        json.dump(result, stream, indent=2)
        stream.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admission", type=Path, required=True)
    parser.add_argument("--admission-sha256", required=True)
    parser.add_argument("--n1-sha256", required=True)
    parser.add_argument("--role", choices=("discovery", "replication"), required=True)
    parser.add_argument("--native-output", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = receive(
        args.admission,
        args.role,
        args.native_output,
        args.out,
        admission_sha256=args.admission_sha256,
        n1_sha256=args.n1_sha256,
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "features": result["features"],
                "samples": result["samples"],
                "families": result["families"],
            }
        )
    )


if __name__ == "__main__":
    main()
