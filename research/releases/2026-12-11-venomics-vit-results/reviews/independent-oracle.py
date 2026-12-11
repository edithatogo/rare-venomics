"""Independent post-receipt oracle for the complete frozen GSE92866 family.

No production module is imported.  Only --self-test may be run before the actual
hosted artifact is received.  Real-mode arguments must identify that artifact,
its independently established receiving revision, and its Strict CI run.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

BASE = Path(__file__).resolve().parent
ANALYSIS = "research/analyses/venomics-vit-pilot-2026-12-11"
N1_ANCHOR = "de6fec78eaeb24da8d2e4dc916df235b82d74ff3"
FREEZE_SHA = "24b6b45d3a0c50900d7d7f538e2466d37ce5129664a3458d262bdedf61f4c016"
PROTOCOL_SHA = "d4fc5acc031f62c3a8b6831634b70db156bc9ea3e1f1085e741d472f3af95d0a"
CONSUMER_SHA = "87019c23d0ba0895b30438a94a2a99d63c5321bcd89b5d840080412505f96b60"
QUALIFIER_SHA = "7955a39f38b23e0fd1ec9d88433699aaa7d8f81cdc69391ab79f3a8a15328ebd"
RANK_SHA = "b9bbad7e63a77db15f498d73ea1cc3ecadfe8b654e2c7c140ec0b40f478d78d9"
HUB_REVISION = "5d6bc611a16e39b061c670f60611a05a3b187afe"
PINS = {
    "GSE92866/GSE92866_series_matrix.txt.gz": (
        8675215, "cdc6ec7d12e65503bbf63dea55dfa0a2a674dab3b239c57e548689fd11011727"
    ),
    "GSE92866/GSE92866_gsm_2026-12-11.txt": (
        214988, "2ec3626d975975a17c5547a4cc6367f18d639384c5cae0e1bb1a7aeace3e310f"
    ),
    "GSE92866/GSE92866_series_2026-12-11.txt": (
        4127, "69d884e4f0f8b802a1f5c11901a6ff7db81dd8e2ca4aaf56e77eda7abd62ded0"
    ),
}
GROUPS = {"priorVIT": 11, "after12monthsVIT": 12, "control": 12,
          "after1MonthVIT": 12, "beekeeper": 12}
CONTRAST = "after12months_minus_prior"
NUMERIC = ("mean", "median", "minimum", "maximum", "range", "loo_mean_minimum",
           "loo_mean_maximum", "loo_max_absolute_shift")
COUNTS = ("positive_people", "zero_people", "negative_people")
FLAGS = ("loo_sign_stable", "loo_sign_reversal")
FIELDS = ["feature_key", "contrast", "mean", "median", "minimum", "maximum", "range",
          *COUNTS, "loo_mean_minimum", "loo_mean_maximum", "loo_max_absolute_shift", *FLAGS]
TOLERANCE = Fraction(1, 10**12)
ZERO = 1e-12


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_json(data):
    def bad_number(value):
        raise ValueError("nonfinite JSON constant")
    return json.loads(data, parse_constant=bad_number)


def direction(value):
    if abs(value) <= ZERO:
        return "zero"
    return "positive" if value > 0 else "negative"


def median_exact(values):
    values = sorted(values)
    n = len(values)
    require(n > 0, "empty median family")
    return values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2


def exact_summaries(values):
    """Exact rational order/location/omission summaries, no statistics helper."""
    require(len(values) == 11, "oracle requires eleven people")
    total = sum(values, Fraction())
    mean = total / 11
    omission = [(total - value) / 10 for value in values]
    return {"mean": mean, "median": median_exact(values), "minimum": min(values),
            "maximum": max(values), "range": max(values) - min(values),
            "loo_mean_minimum": min(omission), "loo_mean_maximum": max(omission),
            "loo_max_absolute_shift": max(abs(value - mean) for value in omission)}


def discrete_summaries(exact_differences):
    """Independently implement the frozen one-rounding and direction semantics.

    Fraction.from_float preserves the once-rounded differences exactly.  Rounding
    the exact total once before division reproduces fsum/fmean's binary64 target
    without calling statistics, math.fsum or any production function.  Numerical
    fields are separately compared with unrounded rational source arithmetic.
    """
    once = [float(value) for value in exact_differences]
    rounded = [Fraction.from_float(value) for value in once]
    total = sum(rounded, Fraction())
    mean = float(total) / 11
    omission = [float(total - value) / 10 for value in rounded]
    counts = Counter(direction(value) for value in once)
    full_direction = direction(mean)
    omission_directions = [direction(value) for value in omission]
    signs = {"positive": 1, "zero": 0, "negative": -1}
    return ({"positive_people": counts["positive"], "zero_people": counts["zero"],
             "negative_people": counts["negative"],
             "loo_sign_stable": all(s == full_direction for s in omission_directions),
             "loo_sign_reversal": any(signs[s] * signs[full_direction] == -1
                                      for s in omission_directions)},
            rounded, mean, omission)


def compare_row(row, expected, discrete, maxima):
    require(row["contrast"] == CONTRAST, "feature contrast differs")
    for field in NUMERIC:
        value = Decimal(row[field])
        require(value.is_finite(), "nonfinite feature summary")
        error = abs(Fraction(value) - expected[field])
        maxima[field] = max(maxima[field], error)
        require(error <= TOLERANCE, "numeric comparison exceeds frozen tolerance")
    for field in COUNTS:
        require(re.fullmatch(r"(?:0|[1-9][0-9]*)", row[field]) is not None,
                "noninteger or noncanonical direction count")
        require(int(row[field]) == discrete[field], "person-direction count differs")
    require(sum(int(row[field]) for field in COUNTS) == 11, "person-count total differs")
    for field in FLAGS:
        require(row[field] in ("True", "False"), "nonboolean LOO field")
        require((row[field] == "True") == discrete[field], "LOO direction flag differs")


def paired_source_records(path):
    """Source-name/individual-id linkage independently checked against titles."""
    records = {}
    by_person = defaultdict(dict)
    for block in re.split(r"^\^SAMPLE = ", path.read_text(), flags=re.M)[1:]:
        accession = block.splitlines()[0].strip()
        require(accession not in records, "duplicate source accession")
        def one(label):
            values = re.findall(r"^!Sample_" + label + r" = (.*)$", block, re.M)
            require(len(values) == 1, "source field cardinality differs")
            return values[0]
        char_pairs = re.findall(r"^!Sample_characteristics_ch1 = ([^:]+): (.*)$", block, re.M)
        require(len(dict(char_pairs)) == len(char_pairs), "duplicate source characteristic")
        chars = dict(char_pairs)
        person, group = chars["individual id"], one("source_name_ch1")
        require(group in GROUPS and person.isdecimal(), "source person or group differs")
        require(one("title") == group + "_" + person, "source title linkage differs")
        require(one("organism_ch1") == "Homo sapiens" and one("platform_id") == "GPL22841",
                "source organism/platform differs")
        require(chars["tissue"] == "whole blood", "source tissue differs")
        require(group not in by_person[person], "duplicate person/group source cell")
        by_person[person][group] = accession
        records[accession] = (person, group, chars)
    require(len(records) == 59 and len(by_person) == 48, "source unit counts differ")
    require(dict(Counter(row[1] for row in records.values())) == GROUPS, "group counts differ")
    pairs = []
    for person, visits in sorted(by_person.items(), key=lambda pair: int(pair[0])):
        if "priorVIT" in visits:
            require(set(visits) == {"priorVIT", "after12monthsVIT"}, "paired cells differ")
            before, after = visits["priorVIT"], visits["after12monthsVIT"]
            for field in ("age", "gender", "tissue"):
                require(records[before][2].get(field) == records[after][2].get(field),
                        "paired source covariate conflict")
            pairs.append((before, after))
        else:
            require(len(visits) == 1, "inventory-only source cells overlap")
    require(len(pairs) == 11, "complete pair count differs")
    return records, pairs


def verify_bindings(args):
    """No expression arithmetic is performed until all identity checks pass."""
    require(args.actual_hosted_artifact_received, "actual hosted artifact is not acknowledged")
    require(re.fullmatch(r"[0-9a-f]{40}", args.expected_source_revision) is not None,
            "receiving revision missing")
    require(args.expected_strict_run_id > 0, "actual Strict run identity missing")
    freeze_raw = (args.repo_root / ANALYSIS / "freeze.json").read_bytes()
    require(sha(freeze_raw) == FREEZE_SHA, "frozen evidence identity differs")
    freeze = read_json(freeze_raw)
    require(freeze["n1_revision"] == N1_ANCHOR and freeze["protocol_sha256"] == PROTOCOL_SHA,
            "immutable protocol anchor differs")
    for relative, expected in freeze["code_and_evidence"].items():
        require(sha((args.repo_root / relative).read_bytes()) == expected,
                "frozen local code/evidence bytes differ")
    protocol_raw = (args.repo_root / ANALYSIS / "t06/n1.json").read_bytes()
    require(sha(protocol_raw) == PROTOCOL_SHA, "current protocol bytes differ")
    historic = subprocess.check_output(
        ["git", "show", N1_ANCHOR + ":" + ANALYSIS + "/t06/n1.json"],
        cwd=args.repo_root, timeout=30)
    require(historic == protocol_raw, "historic protocol bytes differ")
    for relative, (size, expected) in PINS.items():
        raw = (args.source_root / relative).read_bytes()
        require(len(raw) == size and sha(raw) == expected, "original source bytes differ")
    artifact_names = {"feature-response.csv", "excluded-features.csv", "receipt.json",
                      "execution.json", "vit-strict-gate.json"}
    paths = [path for path in args.artifact_dir.rglob("*") if path.is_file()]
    require(len(paths) == 5 and {path.name for path in paths} == artifact_names,
            "unexpected, missing or duplicated artifact files")
    require(not any(path.is_symlink() for path in args.artifact_dir.rglob("*")),
            "artifact contains symlink")
    files = {path.name: path.read_bytes() for path in paths}
    gate, execution, receipt = [read_json(files[name]) for name in
                                ("vit-strict-gate.json", "execution.json", "receipt.json")]
    require(gate["status"] == "passed" and gate["source_revision"] == args.expected_source_revision
            and gate["strict_run_id"] == args.expected_strict_run_id,
            "actual Strict gate identity/status differs")
    require(gate["scientific_admission"] is False and gate["strict_run_attempt"] >= 1,
            "Strict gate scope/attempt differs")
    require(execution["status"] == "passed" and execution["exit_code"] == 0
            and execution["source_revision"] == args.expected_source_revision
            and execution["n1_revision"] == N1_ANCHOR
            and execution["protocol_sha256"] == PROTOCOL_SHA
            and execution["hub_revision"] == HUB_REVISION,
            "actual execution identity/status differs")
    require(execution["python"].startswith("3.15.2"), "executed runtime pin differs")
    require(execution["max_child_peak_rss_bytes"] > 0
            and math.isfinite(execution["elapsed_seconds"]) and execution["elapsed_seconds"] >= 0,
            "actual resource evidence missing")
    expected_inputs = {"bronze/geo/" + relative: (size, pin)
                       for relative, (size, pin) in PINS.items()}
    require(len(execution["inputs"]) == 3 and
            {obj["path_in_repo"]: (obj["size_bytes"], obj["sha256"])
             for obj in execution["inputs"]} == expected_inputs,
            "executed source inventory differs")
    require(len(execution["outputs"]) == 3 and {obj["path"] for obj in execution["outputs"]}
            == {"feature-response.csv", "excluded-features.csv", "receipt.json"},
            "execution output inventory differs")
    for obj in execution["outputs"]:
        raw = files[obj["path"]]
        require(len(raw) == obj["size_bytes"] and sha(raw) == obj["sha256"],
                "execution output bytes differ")
    require(receipt["schema_version"] == 1 and receipt["scope"] ==
            "finite_deposit_paired_venom_allergy_immunotherapy_RMA_benchmark"
            and receipt["protocol_sha256"] == PROTOCOL_SHA
            and receipt["consumer_sha256"] == CONSUMER_SHA
            and receipt["qualifier_sha256"] == QUALIFIER_SHA
            and receipt["rank_helper_sha256"] == RANK_SHA,
            "consumer receipt identity differs")
    require(len(receipt["source_pins"]) == 3 and
            {obj["relative_path"]: (obj["bytes"], obj["sha256"])
             for obj in receipt["source_pins"]} == PINS,
            "consumer receipt source pins differ")
    for field in ("population_inference", "clinical_efficacy_estimate", "natural_envenomation_estimate",
                  "cell_composition_adjustment", "new_RMA_normalisation", "causal_claim"):
        require(receipt[field] is False, "receipt exceeds descriptive scope")
    require(receipt["private_object"] is None, "private payload in public artifact")
    require(receipt["inventory"] == {"assays": 59, "reported_participants": 48,
            "group_counts": GROUPS, "complete_pairs": 11, "paired_assays": 22,
            "unmatched_after_arrays": 1, "other_group_arrays": 36, "inventory_only_arrays": 37},
            "consumer inventory differs")
    require(receipt["paired_design"] == {"rows": 22, "columns": 12, "rank": 12,
            "residual_df": 10, "full_column_rank": True,
            "contrasts_estimable": {"after_minus_prior": True}}, "paired design receipt differs")
    require(len(receipt["public_objects"]) == 2 and {obj["file"] for obj in receipt["public_objects"]}
            == {"feature-response.csv", "excluded-features.csv"}, "public output inventory differs")
    for obj in receipt["public_objects"]:
        raw = files[obj["file"]]
        require(len(raw) == obj["bytes"] and sha(raw) == obj["sha256"],
                "public output bytes differ")
        require(obj["rows"] == (18487 if obj["file"] == "feature-response.csv" else 0),
                "public output row count differs")
    require(files["excluded-features.csv"] == b"feature_key,reason\n", "exclusion family differs")
    return files, receipt, execution, gate


def full_oracle(args):
    started = time.monotonic()
    files, receipt, execution, gate = verify_bindings(args)
    records, pairs = paired_source_records(args.source_root / "GSE92866/GSE92866_gsm_2026-12-11.txt")
    output_reader = csv.DictReader(io.StringIO(files["feature-response.csv"].decode("utf-8")))
    require(output_reader.fieldnames == FIELDS, "feature output schema differs")
    numerical_max = {field: Fraction() for field in NUMERIC}
    rounded_max = {field: Fraction() for field in NUMERIC}
    sums = Counter()
    feature_keys = []
    absolute_means, ranges, shifts = [], [], []
    direction_boundary_count = 0
    source_path = args.source_root / "GSE92866/GSE92866_series_matrix.txt.gz"
    with gzip.open(source_path, "rt", encoding="utf-8", newline="") as handle:
        for line in handle:
            if line.rstrip("\r\n") == "!series_matrix_table_begin":
                break
        else:
            raise ValueError("missing source matrix marker")
        reader = csv.reader(handle, delimiter="\t")
        header = next(reader)
        require(header[0] == "ID_REF" and len(header) == 60 and len(set(header)) == 60
                and set(header[1:]) == set(records), "source matrix/metadata axis differs")
        indices = [(header.index(before), header.index(after)) for before, after in pairs]
        terminated = False
        for row in reader:
            if row == ["!series_matrix_table_end"]:
                terminated = True
                break
            require(len(row) == 60 and re.fullmatch(r"[0-9]+_at", row[0]) is not None,
                    "invalid source feature row")
            require(all(Decimal(value).is_finite() for value in row[1:]), "nonfinite source value")
            actual = next(output_reader, None)
            require(actual is not None and None not in actual and actual["feature_key"] == row[0],
                    "missing, reordered or unexpected output feature")
            feature_keys.append(row[0])
            deltas = [Fraction(row[after]) - Fraction(row[before]) for before, after in indices]
            exact = exact_summaries(deltas)
            discrete, rounded, mean_float, loo_float = discrete_summaries(deltas)
            compare_row(actual, exact, discrete, numerical_max)
            rounded_exact = exact_summaries(rounded)
            for field in NUMERIC:
                error = abs(Fraction(actual[field]) - rounded_exact[field])
                rounded_max[field] = max(rounded_max[field], error)
                require(error <= TOLERANCE, "once-rounded-difference target differs")
            # Record closeness to the direction boundary without listing selected features.
            if any(abs(abs(value) - ZERO) <= 1e-15
                   for value in [*(float(delta) for delta in deltas), mean_float, *loo_float]):
                direction_boundary_count += 1
            sums["mean_" + direction(mean_float)] += 1
            for label in ("positive", "negative", "zero"):
                sums["all_eleven_" + label] += discrete[label + "_people"] == 11
            sums["both_positive_and_negative_people"] += (
                discrete["positive_people"] > 0 and discrete["negative_people"] > 0)
            for field in FLAGS:
                sums[field] += discrete[field]
            absolute_means.append(abs(exact["mean"]))
            ranges.append(exact["range"])
            shifts.append(exact["loo_max_absolute_shift"])
        require(terminated, "missing source matrix end marker")
    require(len(feature_keys) == len(set(feature_keys)) == 18487, "source family incomplete")
    require(next(output_reader, None) is None, "additional output features")
    expected_summary = {"deposited_features": 18487, "eligible_features": 18487,
        "excluded_features": 0, "contrast": CONTRAST,
        "mean_direction_counts": {label: sums["mean_" + label] for label in ("negative", "zero", "positive")},
        **{field: sums[field] for field in ("all_eleven_positive", "all_eleven_zero", "all_eleven_negative",
                                          "both_positive_and_negative_people", *FLAGS)}}
    summary_numeric = {"median_absolute_mean": median_exact(absolute_means),
                       "median_person_range": median_exact(ranges),
                       "median_loo_max_absolute_shift": median_exact(shifts)}
    require(set(receipt["results"]) == set(expected_summary) | set(summary_numeric),
            "aggregate summary schema differs")
    for field, expected in expected_summary.items():
        require(receipt["results"][field] == expected, "aggregate discrete family differs")
    summary_errors = {}
    for field, expected in summary_numeric.items():
        actual = receipt["results"][field]
        require(isinstance(actual, (int, float)) and math.isfinite(actual), "invalid aggregate number")
        error = abs(Fraction.from_float(float(actual)) - expected)
        summary_errors[field] = float(error)
        require(error <= TOLERANCE, "aggregate numerical summary differs")
    return {"schema_version": 1, "status": "passed", "review_phase": "N2_actual_hosted_artifact",
        "source_revision": args.expected_source_revision, "strict_run_id": args.expected_strict_run_id,
        "strict_run_attempt": gate["strict_run_attempt"], "n1_revision": N1_ANCHOR,
        "freeze_sha256": FREEZE_SHA, "protocol_sha256": PROTOCOL_SHA, "consumer_sha256": CONSUMER_SHA,
        "oracle_sha256": sha(Path(__file__).read_bytes()), "python": sys.version,
        "source_inputs": [{"relative_path": p, "bytes": n, "sha256": h} for p, (n, h) in PINS.items()],
        "artifact_files": [{"file": name, "bytes": len(raw), "sha256": sha(raw)} for name, raw in sorted(files.items())],
        "features_verified": 18487, "complete_pairs_verified": 11,
        "all_source_finite_cells_verified": 18487 * 59,
        "source_exact_numeric_comparisons": 18487 * len(NUMERIC),
        "once_rounded_difference_numeric_comparisons": 18487 * len(NUMERIC),
        "discrete_feature_comparisons": 18487 * (len(COUNTS) + len(FLAGS)),
        "absolute_tolerance": "1e-12", "maximum_source_exact_error_by_field": {k: float(v) for k, v in numerical_max.items()},
        "maximum_once_rounded_target_error_by_field": {k: float(v) for k, v in rounded_max.items()},
        "aggregate_numeric_error_by_field": summary_errors,
        "feature_near_direction_boundary_count": direction_boundary_count,
        "complete_exact_feature_order_and_key_set": True, "exclusions": 0,
        "all_discrete_and_aggregate_checks_passed": True,
        "public_artifact_has_no_person_labelled_payload": True,
        "production_code_imported": False,
        "method": "Independent original-metadata pairing and streaming matrix parse; exact Fraction source-decimal arithmetic, exact Fraction summaries and once-rounded binary64 direction oracle. All features and every registered summary are checked.",
        "authority_limit": "Local artifact bytes and receiving revision/Strict IDs supplied by integrator are cross-checked. External hosted run/artifact authentication is separately retained by integrator.",
        "actual_hosted_resources": {key: execution[key] for key in ("elapsed_seconds", "max_child_peak_rss_bytes", "rss_interpretation")},
        "oracle_elapsed_seconds": round(time.monotonic() - started, 6),
        "verified_aggregate_results": receipt["results"],
        "population_or_causal_inference": False, "selected_feature_reporting": False}


def self_test():
    cases = [([Fraction(0)] * 11, (0, 0, 0, 0, 0, 0, 0, 0), (0, 11, 0, True, False)),
             ([Fraction(1)] * 11, (1, 1, 1, 1, 0, 1, 1, 0), (11, 0, 0, True, False)),
             ([Fraction(value) for value in range(-5, 6)],
              (0, 0, -5, 5, 10, Fraction(-1, 2), Fraction(1, 2), Fraction(1, 2)),
              (5, 1, 5, False, False)),
             ([Fraction(100)] + [Fraction(-1)] * 10,
              (Fraction(90, 11), -1, -1, 100, 101, -1, Fraction(91, 10), Fraction(101, 11)),
              (1, 0, 10, False, True))]
    checks = 0
    for values, numeric_expected, discrete_expected in cases:
        numeric = exact_summaries(values)
        discrete, _, _, _ = discrete_summaries(values)
        require(tuple(numeric[field] for field in NUMERIC) == numeric_expected,
                "synthetic exact oracle assertion failed")
        require(tuple(discrete[field] for field in (*COUNTS, *FLAGS)) == discrete_expected,
                "synthetic discrete oracle assertion failed")
        row = {"feature_key": "1_at", "contrast": CONTRAST,
               **{field: repr(float(numeric[field])) for field in NUMERIC},
               **{field: str(discrete[field]) for field in (*COUNTS, *FLAGS)}}
        compare_row(row, numeric, discrete, dict.fromkeys(NUMERIC, Fraction()))
        checks += len(NUMERIC) + len(COUNTS) + len(FLAGS)
    # Expected semantics at the threshold, and deliberately corrupted output checks.
    require(direction(1e-12) == direction(-1e-12) == "zero", "zero boundary differs")
    require(direction(math.nextafter(1e-12, math.inf)) == "positive", "positive boundary differs")
    require(direction(math.nextafter(-1e-12, -math.inf)) == "negative", "negative boundary differs")
    malformed = 0
    for field, value in (("mean", "99"), ("positive_people", "2"), ("loo_sign_stable", "True"),
                         ("mean", "nan"), ("contrast", "opposite"), ("negative_people", "10.0")):
        changed = dict(row)
        changed[field] = value
        try:
            compare_row(changed, numeric, discrete, dict.fromkeys(NUMERIC, Fraction()))
        except (ValueError, ArithmeticError):
            malformed += 1
        else:
            raise ValueError("synthetic corrupt output was accepted")
    return {"schema_version": 1, "status": "passed", "mode": "synthetic_only",
            "oracle_sha256": sha(Path(__file__).read_bytes()), "known_case_comparisons": checks,
            "known_cases": len(cases), "direction_boundary_assertions": 4,
            "malformed_output_checks_rejected": malformed, "real_effects_computed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--actual-hosted-artifact-received", action="store_true")
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--repo-root", type=Path)
    parser.add_argument("--artifact-dir", type=Path)
    parser.add_argument("--expected-source-revision")
    parser.add_argument("--expected-strict-run-id", type=int)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.output.resolve().is_relative_to(BASE) and not args.output.exists(),
            "review receipt must be new and stay in private review area")
    result = self_test() if args.self_test else full_oracle(args)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "oracle_sha256")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
