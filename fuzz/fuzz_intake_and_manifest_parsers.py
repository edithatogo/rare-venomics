#!/usr/bin/env python3
"""Atheris-compatible fuzzing harness for intake and manifest parsers.

Exercises untrusted byte streams decoded into JSON payloads against three
pure, offline target parser families on ``main`` that are disjoint from
``fuzz/fuzz_qualification_parsers.py``:

1. ``t02_regional_pathway_inference.run_regional_inference``
2. ``t04_hierarchical_calibration.validate_effect_rows``,
   ``fit_hierarchical_normal_normal``, and ``fit_selective_pooling``
3. ``v02_museumvenomics_archive.metadata_table``, ``code_pairs``, and
   ``readme_ids``

Payload size, JSON nesting depth, and numeric float representability are
bounded before dispatch. Only documented validation and parse exceptions
are swallowed; unexpected crashes (such as ``AttributeError``,
``ZeroDivisionError``, or ``OverflowError``) propagate as fuzz findings.
"""

from __future__ import annotations

import csv
import importlib
import json
import math
import random
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal, TypeGuard, cast

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:  # pragma: no branch
    sys.path.insert(0, str(SCRIPTS_DIR))

import t02_regional_pathway_inference as t02_inf  # noqa: E402
import t04_hierarchical_calibration as t04_cal  # noqa: E402
import v02_museumvenomics_archive as v02_arch  # noqa: E402

MAX_INPUT_BYTES = 16_384
MAX_NESTING_DEPTH = 16
MAX_TEXT_CHARS = 4_096
MAX_PROBES = 16
MAX_EFFECT_ROWS = 24
MIN_FIT_SE = 1e-6
MAX_FIT_SE = 1e6
MAX_FIT_EFFECT = 1e6

_VALID_V02_TABLES = frozenset(v02_arch.FIELDS.keys())


def _is_finite_number(value: object) -> TypeGuard[int | float]:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _has_unrepresentable_number(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and not _is_finite_number(value)
    )


def _exceeds_nesting_depth(root: object, max_depth: int = MAX_NESTING_DEPTH) -> bool:
    """Return True if nested JSON containers exceed ``max_depth`` levels."""
    stack: list[tuple[object, int]] = [(root, 0)]
    while stack:
        current, depth = stack.pop()
        if isinstance(current, dict):
            children = list(cast(dict[object, object], current).values())
        elif isinstance(current, list):
            children = cast(list[object], current)
        else:
            continue
        next_depth = depth + 1
        if next_depth > max_depth:
            return True
        for child in children:
            if isinstance(child, dict | list):
                stack.append((cast(object, child), next_depth))
    return False


def _fuzz_t02_regional_inference(payload: dict[str, object]) -> None:
    raw_effects = payload.get("cpg_effects")
    if not isinstance(raw_effects, list):
        return
    effect_rows: list[dict[str, object]] = []
    for item in cast(list[object], raw_effects)[:MAX_PROBES]:
        if not isinstance(item, dict):
            return
        row = cast(dict[str, object], item)
        if _has_unrepresentable_number(row.get("pval")):
            return
        effect_rows.append(row)

    raw_cfg = payload.get("regional_config")
    if raw_cfg is None:
        cfg: dict[str, object] = dict(t02_inf.DEFAULT_REGIONAL_CONFIG)
    elif isinstance(raw_cfg, dict):
        cfg = cast(dict[str, object], raw_cfg)
        if any(_has_unrepresentable_number(val) for val in cfg.values()):
            return
    else:
        return

    try:
        t02_inf.run_regional_inference(
            effect_rows,
            cast(t02_inf.RegionalInferenceConfig, cfg),
        )
    except (ValueError, KeyError):
        pass


def _within_stable_fit_bounds(rows: Sequence[t04_cal.StudyRegionEffect]) -> bool:
    return all(
        MIN_FIT_SE <= row["se"] <= MAX_FIT_SE and abs(row["effect"]) <= MAX_FIT_EFFECT
        for row in rows
    )


def _fuzz_t04_calibration_rows(
    raw_rows: list[object],
    *,
    estimator: str = "pm",
    raw_threshold: object = 0.5,
) -> None:
    dict_rows: list[dict[str, object]] = []
    for item in raw_rows[:MAX_EFFECT_ROWS]:
        if not isinstance(item, dict):
            return
        row = cast(dict[str, object], item)
        if _has_unrepresentable_number(row.get("effect")) or _has_unrepresentable_number(
            row.get("se")
        ):
            return
        dict_rows.append(row)

    try:
        clean = t04_cal.validate_effect_rows(dict_rows)
    except ValueError:
        return

    if not _within_stable_fit_bounds(clean):
        return

    try:
        t04_cal.fit_hierarchical_normal_normal(
            clean,
            estimator=cast(Literal["dl", "pm"], estimator),
        )
    except ValueError:
        pass

    if _has_unrepresentable_number(raw_threshold):
        return
    if _is_finite_number(raw_threshold):
        threshold = float(raw_threshold)
    else:
        threshold = 0.5
    try:
        t04_cal.fit_selective_pooling(clean, i2_threshold=threshold)
    except ValueError:
        pass


def _fuzz_v02_text_parsers(
    *,
    csv_text: str | None = None,
    table_name: str = v02_arch.SUMMARY,
    code_text: str | None = None,
    readme_text: str | None = None,
) -> None:
    if csv_text is not None and len(csv_text) <= MAX_TEXT_CHARS and table_name in _VALID_V02_TABLES:
        try:
            v02_arch.metadata_table(csv_text.encode("utf-8"), table_name)
        except (ValueError, csv.Error):
            pass

    if code_text is not None and len(code_text) <= MAX_TEXT_CHARS:
        try:
            v02_arch.code_pairs(code_text)
        except ValueError:
            pass

    if readme_text is not None and len(readme_text) <= MAX_TEXT_CHARS:
        try:
            v02_arch.readme_ids(readme_text)
        except ValueError:
            pass


def _fuzz_dict_payload(payload: dict[str, object]) -> None:
    _fuzz_t02_regional_inference(payload)

    raw_rows = payload.get("effect_rows")
    if isinstance(raw_rows, list):
        raw_est = payload.get("estimator")
        estimator = raw_est if isinstance(raw_est, str) else "pm"
        raw_threshold = payload.get("i2_threshold", 0.5)
        _fuzz_t04_calibration_rows(
            cast(list[object], raw_rows),
            estimator=estimator,
            raw_threshold=raw_threshold,
        )

    raw_csv = payload.get("csv_text")
    raw_table = payload.get("table_name")
    raw_code = payload.get("r_code")
    raw_readme = payload.get("readme_text")
    _fuzz_v02_text_parsers(
        csv_text=raw_csv if isinstance(raw_csv, str) else None,
        table_name=raw_table if isinstance(raw_table, str) else v02_arch.SUMMARY,
        code_text=raw_code if isinstance(raw_code, str) else None,
        readme_text=raw_readme if isinstance(raw_readme, str) else None,
    )


def fuzz_one_input(data: bytes) -> None:
    """Decode arbitrary bytes as JSON and dispatch to intake/manifest parsers."""
    if not data or len(data) > MAX_INPUT_BYTES:
        return
    try:
        decoded = data.decode("utf-8")
        payload: object = json.loads(decoded)
    except (ValueError, RecursionError):
        return

    if _exceeds_nesting_depth(payload):
        return

    if isinstance(payload, dict):
        _fuzz_dict_payload(cast(dict[str, object], payload))
    elif isinstance(payload, list):
        _fuzz_t04_calibration_rows(cast(list[object], payload))
    elif isinstance(payload, str):
        _fuzz_v02_text_parsers(csv_text=payload, code_text=payload, readme_text=payload)


def _build_seed_corpus() -> list[bytes]:
    valid_summary_csv = (
        "Sample,D.E.Venom.Collection.Number,Family,Genus,Species,Species2,Form_short\n"
        "iBAQ DEVC_1_v,DEVC_1,Elapidae,Naja,naja,Naja naja,MilkedVenom\n"
        "iBAQ DEVC_2_g,DEVC_2,Elapidae,Naja,naja,Naja naja,PreservedFixedGland\n"
    )
    valid_r_code = (
        "same_specimen_pairs <- data.frame(\n"
        '  Species = c("Naja naja"),\n'
        '  Venom = c("DEVC_1_v"),\n'
        '  Gland = c("DEVC_2_g")\n'
        ")\n"
    )
    valid_readme = (
        "Nine samples that failed quality control are not included: "
        "DEVC_1, DEVC_2, DEVC_3, DEVC_4, DEVC_5, DEVC_6, DEVC_7, DEVC_8_g, DEVC_9_g "
        "analysed instead (DEVC_10_v, DEVC_11_v).\n\n### Next\n"
    )
    valid_effect_rows = [
        {
            "study_id": "S1",
            "disease": "Kabuki",
            "region_id": "R1",
            "effect": 0.65,
            "se": 0.15,
            "n_cases": 12,
            "n_controls": 14,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
        {
            "study_id": "S2",
            "disease": "Sotos",
            "region_id": "R1",
            "effect": 0.72,
            "se": 0.18,
            "n_cases": 10,
            "n_controls": 12,
            "ontology_group": "chromatin",
            "outcome_edge_excluded": True,
        },
    ]
    valid_probes = [
        {"probe_id": "cg1", "chrom": "chr1", "pos": 100, "pval": 0.01, "masked": False},
        {"probe_id": "cg2", "chrom": "chr1", "pos": 250, "pval": 0.02, "masked": False},
        {"probe_id": "cg3", "chrom": "chr1", "pos": 400, "pval": 0.03, "masked": False},
    ]

    structured: list[object] = [
        {"cpg_effects": valid_probes},
        {
            "cpg_effects": valid_probes,
            "regional_config": {
                "bin_max_gap_bp": 500,
                "min_probes_per_bin": 2,
                "ar1_rho": 0.4,
                "bh_alpha": 0.05,
            },
        },
        {"cpg_effects": valid_probes, "regional_config": {"ar1_rho": 1.5}},
        {"cpg_effects": [{"probe_id": "cg1", "chrom": "chr1", "pos": 10}]},
        {"effect_rows": valid_effect_rows, "estimator": "dl", "i2_threshold": 0.5},
        {"effect_rows": valid_effect_rows, "estimator": "bad_est", "i2_threshold": -0.2},
        valid_effect_rows,
        [{"study_id": "S1", "outcome_edge_excluded": False}],
        {"csv_text": valid_summary_csv, "table_name": v02_arch.SUMMARY},
        {"csv_text": "bad,header\n1,2\n", "table_name": v02_arch.MASSSPEC},
        {"r_code": valid_r_code, "readme_text": valid_readme},
        valid_r_code,
        valid_readme,
        42,
    ]
    raw_seeds: list[bytes] = [
        b"",
        b"not-json",
        b"\xff\xfe\x00",
        b"{" + b" " * (MAX_INPUT_BYTES + 16) + b"}",
        b"[" * (MAX_NESTING_DEPTH + 4) + b"]" * (MAX_NESTING_DEPTH + 4),
        b'{"a":' * (MAX_NESTING_DEPTH + 4) + b"1" + b"}" * (MAX_NESTING_DEPTH + 4),
    ]
    raw_seeds.extend(json.dumps(item).encode() for item in structured)
    return raw_seeds


def run_deterministic_corpus(n_mutations: int = 400, seed: int = 20261215) -> dict[str, int]:
    """Execute the curated seed corpus and deterministic byte/JSON mutations."""
    if n_mutations < 0:
        raise ValueError(f"n_mutations must be >= 0; got {n_mutations}")

    seeds = _build_seed_corpus()
    for blob in seeds:
        fuzz_one_input(blob)

    rng = random.Random(seed)
    structured_seeds = [blob for blob in seeds if blob.startswith((b"{", b"["))]
    for idx in range(n_mutations):
        mode = idx % 4
        if mode == 0:
            blob = bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 128)))
        elif mode == 1:
            base = bytearray(structured_seeds[idx % len(structured_seeds)])
            pos = rng.randrange(len(base))
            base[pos] = rng.randrange(32, 127)
            blob = bytes(base)
        elif mode == 2:
            depth = rng.randint(1, MAX_NESTING_DEPTH + 6)
            blob = (b"[" * depth) + b"1" + (b"]" * depth)
        else:
            extreme = rng.choice(["1e309", "-1e309", "NaN", "9" * 400, "-0.0", "1e-300"])
            blob = (
                '{"effect_rows":[{"study_id":"S1","disease":"D1","region_id":"R1",'
                f'"effect":{extreme},"se":0.1,"n_cases":5,"n_controls":5,'
                '"ontology_group":"G1","outcome_edge_excluded":true}]}'
            ).encode()
        fuzz_one_input(blob)

    return {
        "seed_inputs": len(seeds),
        "mutated_inputs": n_mutations,
        "total_inputs": len(seeds) + n_mutations,
        "seed": seed,
    }


def _run_atheris(argv: list[str]) -> int:
    atheris = importlib.import_module("atheris")
    namespace = vars(atheris)
    instrument_all = cast(Callable[[], None], namespace["instrument_all"])
    setup = cast(Callable[[list[str], Callable[[bytes], None]], object], namespace["Setup"])
    fuzz = cast(Callable[[], None], namespace["Fuzz"])
    instrument_all()
    setup(argv, fuzz_one_input)
    fuzz()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Launch Atheris coverage-guided fuzzing if installed, else run corpus."""
    cli_args = list(sys.argv[1:] if argv is None else argv)
    if "--deterministic" not in cli_args:
        try:
            return _run_atheris([sys.argv[0], *cli_args])
        except ImportError:
            pass
    stats = run_deterministic_corpus()
    print(json.dumps(stats, sort_keys=True))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
