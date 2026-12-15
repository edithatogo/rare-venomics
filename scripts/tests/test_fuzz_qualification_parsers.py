"""Deterministic corpus and byte-mutation tests for the qualification fuzz harness."""

from __future__ import annotations

import importlib.util
import json
import random
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

FUZZ_PATH = Path(__file__).resolve().parents[2] / "fuzz" / "fuzz_qualification_parsers.py"


def _load_fuzzer_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fuzz_qualification_parsers", FUZZ_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load fuzz harness from {FUZZ_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fuzzer = _load_fuzzer_module()


def _numeric_adapter_cases(value: int | float) -> list[tuple[str, ModuleType, str, object]]:
    cases: list[tuple[str, ModuleType, str, object]] = [
        ("pvalue", fuzzer.t02_harness, "benjamini_hochberg", [value]),
        ("matrix", fuzzer.t05_base, "solve_linear_system", {"matrix": [[value]], "rhs": [1.0]}),
        ("rhs", fuzzer.t05_base, "solve_linear_system", {"matrix": [[1.0]], "rhs": [value]}),
    ]
    record: dict[str, object] = {
        "record_id": "synthetic-record",
        "participant_id": "synthetic-participant",
        "family_id": None,
        "disease_label": "synthetic-group",
        "modality_present": "both",
        "pairing_status": "paired",
        "methylation_features": [0.1],
        "ontology_features": [0.2],
        "expression_target": 0.3,
    }
    for field in ("methylation_features", "ontology_features", "expression_target"):
        changed = {**record, field: [value] if field.endswith("_features") else value}
        cases.append((field, fuzzer.t05_base, "partition_pairing_records", [changed]))
    return cases


class FuzzQualificationParsersTests(unittest.TestCase):
    def test_decoder_integer_limit_is_rejected_without_a_crash(self) -> None:
        previous_limit = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(4300)
            fuzzer.fuzz_one_input(b"[" + b"9" * 4301 + b"]")
        finally:
            sys.set_int_max_str_digits(previous_limit)

    def test_unrepresentable_numbers_do_not_reach_numeric_targets(self) -> None:
        huge = int("9" * 400)
        for value in (huge, -huge, float("inf"), float("-inf"), float("nan")):
            for name, module, target, payload in _numeric_adapter_cases(value):
                with self.subTest(adapter=name, value=value):
                    with patch.object(module, target, wraps=getattr(module, target)) as wrapped:
                        fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))
                        wrapped.assert_not_called()

    def test_representable_numbers_still_reach_numeric_targets(self) -> None:
        for name, module, target, payload in _numeric_adapter_cases(0.25):
            with self.subTest(adapter=name):
                with patch.object(module, target, wraps=getattr(module, target)) as wrapped:
                    fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))
                    wrapped.assert_called_once()

    def test_unexpected_target_overflow_is_not_suppressed(self) -> None:
        for name, module, target, payload in _numeric_adapter_cases(0.25):
            with self.subTest(adapter=name):
                with patch.object(module, target, side_effect=OverflowError("target failure")):
                    with self.assertRaisesRegex(OverflowError, "target failure"):
                        fuzzer.fuzz_one_input(json.dumps(payload).encode("utf-8"))

    def test_dispatch_value_error_is_not_a_decoder_rejection(self) -> None:
        with patch.object(fuzzer, "_fuzz_t02_list_validators", side_effect=ValueError("dispatch")):
            with self.assertRaisesRegex(ValueError, "dispatch"):
                fuzzer.fuzz_one_input(b"[]")

    def test_curated_corpus_inputs_do_not_crash(self) -> None:
        corpus: list[bytes] = [
            b"",
            b"not-json",
            b"\xff\xfe\x00",
            b"{" + b" " * 17_000 + b"}",
            json.dumps({"ar1_rho": 0.5, "bh_alpha": 0.05}).encode("utf-8"),
            json.dumps({"ar1_rho": True, "unknown": 1}).encode("utf-8"),
            json.dumps({"mean_inter_gene_corr": 0.05, "bh_alpha": 0.05}).encode("utf-8"),
            json.dumps({"matrix": [[2.0, 1.0], [1.0, 3.0]], "rhs": [1.0, 2.0]}).encode("utf-8"),
            json.dumps({"matrix": [[1.0, 1.0], [1.0, 1.0]], "rhs": [1.0, 2.0]}).encode("utf-8"),
            json.dumps([0.01, None, 0.5, -1.0, 2.0]).encode("utf-8"),
            json.dumps(
                [
                    {
                        "probe_id": "cg1",
                        "chrom": "chr1",
                        "pos": 100,
                        "pval": 0.01,
                        "masked": False,
                    }
                ]
            ).encode("utf-8"),
            json.dumps(
                [
                    {
                        "gene_id": "KMT2D",
                        "transcript_id": "ENST00000301067",
                        "genome_build": "GRCh38",
                        "tissue_context": "whole_blood",
                        "ontology_version": "HPO-2026-01",
                    }
                ]
            ).encode("utf-8"),
            json.dumps(
                [
                    {
                        "record_id": "R1",
                        "participant_id": "P1",
                        "family_id": "F1",
                        "disease_label": "kabuki",
                        "modality_present": "both",
                        "pairing_status": "paired",
                        "methylation_features": [0.1, 0.2],
                        "ontology_features": [0.3],
                        "expression_target": 1.0,
                    },
                    {
                        "record_id": "R2",
                        "participant_id": "P2",
                        "family_id": None,
                        "disease_label": "kabuki",
                        "modality_present": "methylation",
                        "pairing_status": "unresolved",
                        "methylation_features": [0.5],
                        "ontology_features": [],
                        "expression_target": None,
                    },
                    {
                        "record_id": "R3",
                        "participant_id": "P3",
                        "family_id": None,
                        "disease_label": "sotos",
                        "modality_present": [],
                        "pairing_status": {},
                        "methylation_features": [0.1],
                        "ontology_features": [0.2],
                        "expression_target": 0.0,
                    },
                ]
            ).encode("utf-8"),
        ]
        for raw in corpus:
            fuzzer.fuzz_one_input(raw)

    def test_deterministic_random_byte_and_json_mutations(self) -> None:
        rng = random.Random(20261214)
        seeds: list[object] = [
            {"ar1_rho": 0.5, "min_probes_per_bin": 3, "bin_max_gap_bp": 1000, "bh_alpha": 0.05},
            {"matrix": [[2.0, 0.5], [0.5, 1.5]], "rhs": [1.0, -1.0]},
            [0.001, 0.05, None, 0.99],
            [{"probe_id": "cg1", "chrom": "chr1", "pos": 10, "pval": 0.02}],
            [
                {
                    "gene_id": "NSD1",
                    "transcript_id": "ENST00000439151",
                    "genome_build": "GRCh38",
                    "tissue_context": "whole_blood",
                    "ontology_version": "HPO-2026-01",
                }
            ],
            [
                {
                    "record_id": "R1",
                    "participant_id": "P1",
                    "family_id": None,
                    "disease_label": "sotos",
                    "modality_present": "expression",
                    "pairing_status": "unpaired",
                    "methylation_features": [0.4],
                    "ontology_features": [0.2],
                    "expression_target": 0.5,
                }
            ],
        ]
        for idx in range(400):
            if idx % 3 == 0:
                blob = bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 96)))
            else:
                base_str = json.dumps(seeds[idx % len(seeds)])
                buf = bytearray(base_str.encode("utf-8"))
                pos = rng.randrange(len(buf))
                buf[pos] = rng.randrange(32, 127)
                blob = bytes(buf)
            fuzzer.fuzz_one_input(blob)


if __name__ == "__main__":
    unittest.main()
