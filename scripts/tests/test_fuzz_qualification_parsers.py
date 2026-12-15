"""Deterministic corpus and byte-mutation tests for the qualification fuzz harness."""

from __future__ import annotations

import importlib.util
import json
import random
import unittest
from pathlib import Path
from types import ModuleType

FUZZ_PATH = Path(__file__).resolve().parents[2] / "fuzz" / "fuzz_qualification_parsers.py"


def _load_fuzzer_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fuzz_qualification_parsers", FUZZ_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load fuzz harness from {FUZZ_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fuzzer = _load_fuzzer_module()


class FuzzQualificationParsersTests(unittest.TestCase):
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
