#!/usr/bin/env python3
"""Atheris-compatible fuzzing harness for public qualification validators.

Exercises untrusted byte streams decoded into JSON payloads against the
strict configuration, probe-binning, multiplicity, and cross-modal
validators in ``scripts/``. Expected validation rejections propagate only
when caught as documented ``ValueError`` (or missing required dict keys in
raw probe records), while unexpected crashes surface as fuzzing findings.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypeGuard, cast

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import t02_dmr_pathway_harness as t02_harness  # noqa: E402
import t02_regional_pathway_inference as t02_inf  # noqa: E402
import t05_cross_modal_baselines as t05_base  # noqa: E402

_MAPPING_KEYS = (
    "gene_id",
    "transcript_id",
    "genome_build",
    "tissue_context",
    "ontology_version",
)


def _is_finite_number(value: object) -> TypeGuard[int | float]:
    if not isinstance(value, int | float) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _is_number_list(value: object) -> TypeGuard[list[int | float]]:
    return isinstance(value, list) and all(
        _is_finite_number(item) for item in cast(list[object], value)
    )


def _fuzz_dict_validators(payload: dict[str, object]) -> None:
    try:
        t02_inf.validate_regional_config(payload)
    except ValueError:
        pass
    try:
        t02_inf.validate_pathway_config(payload)
    except ValueError:
        pass

    matrix = payload.get("matrix")
    rhs = payload.get("rhs")
    if not isinstance(matrix, list) or not _is_number_list(rhs) or not 0 < len(rhs) <= 8:
        return
    matrix = cast(list[object], matrix)
    if len(matrix) != len(rhs):
        return
    num_matrix: list[list[float]] = []
    for row in matrix:
        if not _is_number_list(row) or len(row) != len(rhs):
            return
        num_matrix.append([float(v) for v in row])
    num_rhs = [float(v) for v in rhs]
    try:
        t05_base.solve_linear_system(num_matrix, num_rhs)
    except ValueError:
        pass


def _fuzz_t02_list_validators(items: list[object]) -> None:
    dict_rows = [cast(dict[str, object], row) for row in items[:64] if isinstance(row, dict)]
    if dict_rows:
        try:
            probes = t02_inf.build_probe_list(dict_rows)
            t02_harness.bin_probes_to_regions(probes)
        except (ValueError, KeyError):
            pass

    pvals: list[float | None] = []
    for item in items[:64]:
        if item is None or _is_finite_number(item):
            pvals.append(None if item is None else float(item))
    if pvals:
        try:
            t02_harness.benjamini_hochberg(pvals)
        except ValueError:
            pass


def _fuzz_t05_list_validators(items: list[object]) -> None:
    mapping_entries: list[t05_base.MappingEntry] = []
    cross_modal_records: list[t05_base.CrossModalRecord] = []

    for item in items[:64]:
        if not isinstance(item, dict):
            continue
        row = cast(dict[str, object], item)
        if all(isinstance(row.get(key), str) for key in _MAPPING_KEYS):
            mapping_entries.append(
                cast(
                    t05_base.MappingEntry,
                    {key: str(row[key]) for key in _MAPPING_KEYS},
                )
            )
        modality = row.get("modality_present")
        pairing = row.get("pairing_status")
        methylation = row.get("methylation_features")
        ontology = row.get("ontology_features")
        target = row.get("expression_target")
        if isinstance(methylation, list):
            methylation = cast(list[object], methylation)[:16]
        if isinstance(ontology, list):
            ontology = cast(list[object], ontology)[:16]
        if (
            isinstance(row.get("record_id"), str)
            and isinstance(row.get("participant_id"), str)
            and (row.get("family_id") is None or isinstance(row.get("family_id"), str))
            and isinstance(row.get("disease_label"), str)
            and isinstance(modality, str)
            and modality in t05_base.VALID_MODALITIES
            and isinstance(pairing, str)
            and pairing in t05_base.VALID_PAIRING_STATUSES
            and _is_number_list(methylation)
            and _is_number_list(ontology)
            and (target is None or _is_finite_number(target))
        ):
            cross_modal_records.append(
                cast(
                    t05_base.CrossModalRecord,
                    {
                        "record_id": row["record_id"],
                        "participant_id": row["participant_id"],
                        "family_id": row.get("family_id"),
                        "disease_label": row["disease_label"],
                        "modality_present": modality,
                        "pairing_status": pairing,
                        "methylation_features": [float(v) for v in methylation],
                        "ontology_features": [float(v) for v in ontology],
                        "expression_target": None if target is None else float(target),
                    },
                )
            )

    if mapping_entries:
        try:
            t05_base.compute_frozen_mapping_fingerprint(mapping_entries)
        except ValueError:
            pass
    if cross_modal_records:
        try:
            t05_base.partition_pairing_records(cross_modal_records)
        except ValueError:
            pass


def fuzz_one_input(data: bytes) -> None:
    """Decode arbitrary bytes as JSON and dispatch to qualification validators."""
    if not data or len(data) > 16_384:
        return
    try:
        decoded = data.decode("utf-8")
        payload: object = json.loads(decoded)
    except (ValueError, RecursionError):
        return

    if isinstance(payload, dict):
        _fuzz_dict_validators(cast(dict[str, object], payload))
    elif isinstance(payload, list):
        items = cast(list[object], payload)
        _fuzz_t02_list_validators(items)
        _fuzz_t05_list_validators(items)


def main() -> None:
    """Launch coverage-guided fuzzing with Atheris when invoked directly."""
    import atheris

    # The bundled Atheris stub omits this documented runtime API.
    instrument_all = cast(Callable[[], None], vars(atheris)["instrument_all"])
    instrument_all()
    atheris.Setup(sys.argv, fuzz_one_input)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
