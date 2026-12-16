"""Deterministic corpus and byte-mutation tests for intake/manifest fuzzing."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

FUZZ_PATH = Path(__file__).resolve().parents[2] / "fuzz" / "fuzz_intake_and_manifest_parsers.py"


def _load_fuzzer_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fuzz_intake_and_manifest_parsers", FUZZ_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load fuzz harness from {FUZZ_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fuzzer = _load_fuzzer_module()


def _valid_effect_row(
    *,
    study_id: str = "S1",
    effect: object = 0.5,
    se: object = 0.15,
) -> dict[str, object]:
    return {
        "study_id": study_id,
        "disease": "Kabuki",
        "region_id": "reg_01",
        "effect": effect,
        "se": se,
        "n_cases": 12,
        "n_controls": 15,
        "ontology_group": "chromatin",
        "outcome_edge_excluded": True,
    }


def _numeric_adapter_cases(value: int | float) -> list[tuple[str, ModuleType, str, object]]:
    valid_probe = {"probe_id": "cg1", "chrom": "chr1", "pos": 100, "pval": 0.05, "masked": False}
    return [
        (
            "t02_probe_pval",
            fuzzer.t02_inf,
            "run_regional_inference",
            {"cpg_effects": [{**valid_probe, "pval": value}]},
        ),
        (
            "t02_regional_config",
            fuzzer.t02_inf,
            "run_regional_inference",
            {"cpg_effects": [valid_probe], "regional_config": {"ar1_rho": value}},
        ),
        (
            "t04_effect",
            fuzzer.t04_cal,
            "validate_effect_rows",
            {"effect_rows": [_valid_effect_row(effect=value)]},
        ),
        (
            "t04_se",
            fuzzer.t04_cal,
            "validate_effect_rows",
            {"effect_rows": [_valid_effect_row(se=value)]},
        ),
        (
            "t04_i2_threshold",
            fuzzer.t04_cal,
            "fit_selective_pooling",
            {
                "effect_rows": [_valid_effect_row(study_id="S1"), _valid_effect_row(study_id="S2")],
                "i2_threshold": value,
            },
        ),
    ]


class FuzzIntakeAndManifestParsersTests(unittest.TestCase):
    def test_decoder_integer_limit_and_recursion_rejected_cleanly(self) -> None:
        previous_limit = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(4300)
            fuzzer.fuzz_one_input(b"[" + b"9" * 4301 + b"]")
        finally:
            sys.set_int_max_str_digits(previous_limit)
        fuzzer.fuzz_one_input(b"[" * 1200 + b"]" * 1200)

    def test_nesting_depth_limit_blocks_deep_payloads_before_dispatch(self) -> None:
        deep_list = b"[" * 20 + b"1" + b"]" * 20
        deep_dict = b'{"a":' * 20 + b"1" + b"}" * 20
        with patch.object(fuzzer, "_fuzz_dict_payload") as dict_mock:
            with patch.object(fuzzer, "_fuzz_t04_calibration_rows") as list_mock:
                fuzzer.fuzz_one_input(deep_list)
                fuzzer.fuzz_one_input(deep_dict)
                dict_mock.assert_not_called()
                list_mock.assert_not_called()

    def test_unrepresentable_numbers_do_not_reach_numeric_targets(self) -> None:
        huge = int("9" * 400)
        for value in (huge, -huge, float("inf"), float("-inf"), float("nan")):
            for name, module, target, payload in _numeric_adapter_cases(value):
                with self.subTest(adapter=name, value=value):
                    with patch.object(module, target, wraps=getattr(module, target)) as wrapped:
                        fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))
                        wrapped.assert_not_called()

    def test_representable_numbers_reach_numeric_targets(self) -> None:
        for name, module, target, payload in _numeric_adapter_cases(0.25):
            with self.subTest(adapter=name):
                with patch.object(module, target, wraps=getattr(module, target)) as wrapped:
                    fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))
                    self.assertGreaterEqual(wrapped.call_count, 1)

    def test_unexpected_target_crashes_are_never_suppressed(self) -> None:
        crash_types = (
            OverflowError("target overflow"),
            ZeroDivisionError("target zero division"),
            AttributeError("target attribute failure"),
        )
        for err in crash_types:
            for name, module, target, payload in _numeric_adapter_cases(0.25):
                with self.subTest(adapter=name, error=type(err).__name__):
                    with patch.object(module, target, side_effect=err):
                        with self.assertRaises(type(err)):
                            fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))

    def test_v02_unexpected_crashes_are_never_suppressed(self) -> None:
        v02_cases: list[tuple[str, dict[str, object]]] = [
            ("metadata_table", {"csv_text": "a,b\n1,2\n", "table_name": fuzzer.v02_arch.SUMMARY}),
            ("code_pairs", {"r_code": "same_specimen_pairs <- data.frame()"}),
            ("readme_ids", {"readme_text": "Nine samples"}),
        ]
        for target, payload in v02_cases:
            for err in (OverflowError("v02"), ZeroDivisionError("v02"), AttributeError("v02")):
                with self.subTest(target=target, error=type(err).__name__):
                    with patch.object(fuzzer.v02_arch, target, side_effect=err):
                        with self.assertRaises(type(err)):
                            fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))

    def test_edge_case_branches_and_non_dict_elements(self) -> None:
        cases: list[object] = [
            {"cpg_effects": [123]},
            {"cpg_effects": [], "regional_config": "not-a-dict"},
            {"effect_rows": ["not-a-dict"]},
            {
                "effect_rows": [_valid_effect_row(se=1e-9)],
                "estimator": "pm",
                "i2_threshold": "not-numeric",
            },
            {
                "effect_rows": [_valid_effect_row(study_id="S1"), _valid_effect_row(study_id="S2")],
                "estimator": 123,
                "i2_threshold": "not-numeric",
            },
            {"csv_text": '"unterminated', "table_name": fuzzer.v02_arch.SUMMARY},
            {"csv_text": "a,b\n1,2\n", "table_name": "UnknownTable.csv"},
            {"r_code": "same_specimen_pairs <- data.frame(Species = c())"},
            {"readme_text": "no exclusion section here"},
        ]
        for payload in cases:
            fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))

    def test_deterministic_corpus_and_400_plus_mutations(self) -> None:
        stats = fuzzer.run_deterministic_corpus(n_mutations=450, seed=20261215)
        self.assertEqual(stats["mutated_inputs"], 450)
        self.assertEqual(stats["seed"], 20261215)
        self.assertGreaterEqual(stats["seed_inputs"], 15)
        self.assertEqual(stats["total_inputs"], stats["seed_inputs"] + 450)
        with self.assertRaises(ValueError):
            fuzzer.run_deterministic_corpus(n_mutations=-1)

    def test_main_deterministic_and_atheris_dispatch(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fuzzer.main(["--deterministic"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["mutated_inputs"], 400)

        buf2 = io.StringIO()
        with patch.object(sys, "argv", ["fuzz_intake_and_manifest_parsers.py", "--deterministic"]):
            with contextlib.redirect_stdout(buf2):
                self.assertEqual(fuzzer.main(), 0)

        buf3 = io.StringIO()
        with patch.dict(sys.modules, {"atheris": None}):
            with contextlib.redirect_stdout(buf3):
                self.assertEqual(fuzzer.main([]), 0)

        calls: list[str] = []
        fake_atheris = ModuleType("atheris")

        def _instrument_all() -> None:
            calls.append("instrument_all")

        def _setup(argv: list[str], callback: object) -> None:
            calls.append(f"setup:{len(argv)}:{callable(callback)}")

        def _fuzz() -> None:
            calls.append("fuzz")

        fake_atheris.instrument_all = _instrument_all  # type: ignore[attr-defined]
        fake_atheris.Setup = _setup  # type: ignore[attr-defined]
        fake_atheris.Fuzz = _fuzz  # type: ignore[attr-defined]

        with patch.dict(sys.modules, {"atheris": fake_atheris}):
            rc_ath = fuzzer.main(["-atheris_runs=1"])
        self.assertEqual(rc_ath, 0)
        self.assertEqual(calls, ["instrument_all", "setup:2:True", "fuzz"])


if __name__ == "__main__":
    unittest.main()
