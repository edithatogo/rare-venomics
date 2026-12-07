"""Independent invented-data oracle and explicit retrospective replay for PR 113."""

from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import platform
import sys
import time
import types
import unittest
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SOURCE_REVISION = "11ce72351bfba6db344231129c95a7a182cfd4cc"
HISTORICAL_HEAD = "b3e6f0d7970f5d46f37f378ad3e9485ddf1f72a1"
RECEIVING_COMMIT = "de4ba1d1b104d223f503ebe4d650d081e81f4cf1"
SOURCE_PINS = {
    "scripts/clinical_extraction_eval.py": "792310ada38f039abe10dfcca004b770b17aa12c",
    "scripts/tests/test_clinical_extraction_eval.py": "233a558cf13e6c2086a1e8430d4f80c3df8f34df",
    "scripts/tests/test_clinical_extraction_paired.py": "4f9aad184046660b102696d71212a6f291e61d7a",
}
GROUPS = (("g1", "g1", "g2"), ("g1", "g2", "g3"), ("g1", "g1", "g1"))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def direct_difference(reference, baseline, candidate, selected):
    before = sum(k in baseline and baseline[k] == reference[k] for k in selected)
    after = sum(k in candidate and candidate[k] == reference[k] for k in selected)
    return (after - before) / len(selected)


def direct_oracle(api):
    """Delete each group and recompute correctness from retained reference units."""
    missing = object()
    fact = api.Evidence(0, 4, "Home", "present", "current", "patient")
    wrong = api.Evidence(0, 4, "Home", "present", "current", "other")
    values = (missing, None, fact, wrong)
    outcomes = hashlib.sha256()
    checked = 0
    for groups in GROUPS:
        docs = {str(i): api.Document(groups[i], "evaluation", "Home.") for i in range(3)}
        reference = {(str(i), "field"): None if i == 1 else fact for i in range(3)}
        keys = list(reference)
        pin = api.benchmark_digest(docs, reference)
        for codes in itertools.product(range(4), repeat=6):
            states = [values[i] for i in codes]
            baseline = {keys[i]: states[i] for i in range(3) if states[i] is not missing}
            candidate = {keys[i]: states[i + 3] for i in range(3) if states[i + 3] is not missing}
            actual = api.paired_score(docs, reference, baseline, candidate, pin)["field"]

            expected_delta = direct_difference(reference, baseline, candidate, keys)
            deleted = []
            for group in sorted(set(groups)):
                retained = [k for k in keys if docs[k[0]].group != group]
                if retained:
                    deleted.append(direct_difference(reference, baseline, candidate, retained))
            expected_range = (min(deleted), max(deleted)) if deleted else None
            if actual["exact_agreement_delta"] != expected_delta:
                raise AssertionError("independent exact agreement delta differs")
            if actual["leave_one_group_out_delta_range"] != expected_range:
                raise AssertionError("independent whole-group deletion range differs")
            counts = {
                (True, True): 0,
                (True, False): 0,
                (False, True): 0,
                (False, False): 0,
            }
            for key in keys:
                counts[
                    (
                        key in baseline and baseline[key] == reference[key],
                        key in candidate and candidate[key] == reference[key],
                    )
                ] += 1
            for field, pair in zip(
                (
                    "both_correct",
                    "baseline_only_correct",
                    "candidate_only_correct",
                    "neither_correct",
                ),
                counts,
                strict=True,
            ):
                if actual[field] != counts[pair]:
                    raise AssertionError("independent paired category count differs")
            outcomes.update(canonical([groups, codes, actual]) + b"\n")
            checked += 1
    return {
        "cases_checked": checked,
        "mismatches": 0,
        "canonical_outputs_sha256": outcomes.hexdigest(),
        "units_per_case": 3,
        "group_assignments": GROUPS,
        "prediction_states": [
            "missing",
            "explicit_null",
            "correct_fact",
            "wrong_subject",
        ],
        "properties": [
            "exact_agreement_delta",
            "whole_group_deletion_range",
            "exact_paired_category_counts",
        ],
    }


class PairedOracleTests(unittest.TestCase):
    def test_direct_deletion_oracle(self):
        import clinical_extraction_eval

        self.assertEqual(direct_oracle(clinical_extraction_eval)["cases_checked"], 12288)

    def test_oracle_rejects_changed_outputs(self):
        import clinical_extraction_eval as api

        for field in (
            "exact_agreement_delta",
            "leave_one_group_out_delta_range",
            "both_correct",
        ):

            def changed(*args, field=field):
                answer = api.paired_score(*args)
                answer["field"][field] = 9.0
                return answer

            altered = types.SimpleNamespace(
                Document=api.Document,
                Evidence=api.Evidence,
                benchmark_digest=api.benchmark_digest,
                paired_score=changed,
            )
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(AssertionError, "independent"),
            ):
                direct_oracle(altered)


def replay(source_root, output):
    """Create a new attempt; never replace an existing result directory."""
    output.mkdir(parents=True, exist_ok=False)
    started_at = datetime.now(UTC).isoformat()
    started = time.monotonic()
    log = io.StringIO()
    bindings = {}
    status = "failed"
    error_type = None
    result = None
    try:
        modules = {}
        for relative, expected in SOURCE_PINS.items():
            path = source_root / relative
            if path.is_symlink() or not path.is_file():
                raise ValueError("expected regular historical source file")
            raw = path.read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            if blob != expected:
                raise ValueError("historical source blob mismatch")
            bindings[relative] = {
                "git_blob": blob,
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
            name = path.stem
            module = types.ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            exec(compile(raw, str(path), "exec"), module.__dict__)
            modules[name] = module
        suite = unittest.TestSuite()
        for name in (
            "test_clinical_extraction_eval",
            "test_clinical_extraction_paired",
        ):
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(modules[name]))
        tests = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
        if tests.testsRun != 6 or not tests.wasSuccessful() or tests.skipped:
            raise AssertionError("original six evaluator tests did not all pass")
        api = modules["clinical_extraction_eval"]
        oracle = direct_oracle(api)
        example = modules["test_clinical_extraction_paired"].PairedTests()
        example.setUp()
        metrics = api.paired_score(
            example.documents,
            example.reference,
            example.baseline,
            example.candidate,
            example.pin,
        )
        result = {
            "schema_version": 1,
            "scope": "invented_software_acceptance_only",
            "original_tests_passed": tests.testsRun,
            "oracle": oracle,
            "fixture_benchmark_sha256": example.pin,
            "fixture_metrics": metrics,
            "scientific_admission": False,
            "n1_frozen": False,
        }
        status = "passed"
        log.write(f"Independent direct-deletion oracle cases passed: {oracle['cases_checked']}\n")
    except (AssertionError, OSError, TypeError, ValueError) as error:
        error_type = type(error).__name__
        log.write(f"Replay failed: {error_type}: {error}\n")
    finally:
        ended_at = datetime.now(UTC).isoformat()
        environment = {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "system": platform.system(),
            "architecture": platform.machine(),
            "runtime_dependencies": "Python standard library",
            "full_environment_lock": "not_observed",
            "official_owner_device_accepted": False,
        }
        receipt = {
            "schema_version": 1,
            "record_mode": "retrospective",
            "execution_status": status,
            "historical_head": HISTORICAL_HEAD,
            "historical_receiving_commit": RECEIVING_COMMIT,
            "source_revision": SOURCE_REVISION,
            "source_binding": "exact file blobs, not a full checkout",
            "sources": bindings,
            "oracle_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "command": [sys.executable, *sys.argv],
            "observed_start_utc": started_at,
            "observed_end_utc": ended_at,
            "elapsed_seconds": round(time.monotonic() - started, 6),
            "error_type": error_type,
            "historical_premerge_review_status": "not_verified",
            "scientific_admission": False,
            "pinned_full_strict_qualification": False,
        }
        outputs = {"environment.json": environment, "receipt.json": receipt}
        if result is not None:
            outputs["result.json"] = result
        for name, value in outputs.items():
            with (output / name).open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
        with (output / "stdout.log").open("x", encoding="utf-8") as stream:
            stream.write(log.getvalue())
    return int(status != "passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    raise SystemExit(replay(arguments.source_root, arguments.output))
