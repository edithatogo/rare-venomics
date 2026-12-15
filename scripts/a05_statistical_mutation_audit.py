#!/usr/bin/env python3
"""Fail-closed in-memory fault-seeding mutation audit for Wave 5-7 harnesses.

Expands A05.advanced_verification by seeding 12 targeted statistical and safety
invariant mutations strictly in memory across six production Wave 5-7 modules
without modifying any production bytes on disk.

Pure Python 3.11+ standard library only. Non-promoting (`promotes_a05: false`,
`promotes_milestones: false`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import subprocess
import sys
import tempfile
import time
import types
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, TypedDict, cast

SCHEMA_VERSION: int = 1
WORK_PACKAGE_ID: str = "WP-A05-MUTATION-SUITE-02"
MILESTONE_ID: str = "A05.advanced_verification"
DEFAULT_BASE_REVISION: str = "acff81187f583a468b25f25f383148b44ec2cdd0"
DEFAULT_TIMEOUT_SECONDS: float = 15.0
MAX_CHILD_OUTPUT_BYTES: int = 131_072
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")

MutantStatus = Literal["killed", "survived", "error"]
ProbeFunc = Callable[[types.ModuleType], None]


class AnchorMatchError(ValueError):
    """Raised when a mutant anchor does not match exactly once in target source."""

    def __init__(self, mutant_id: str, target_path: str, match_count: int) -> None:
        self.mutant_id = mutant_id
        self.target_path = target_path
        self.match_count = match_count
        super().__init__(
            f"Mutant {mutant_id!r} anchor matched {match_count} times in "
            f"{target_path!r} (expected exactly 1)"
        )


@dataclass(frozen=True)
class MutantSpec:
    """Immutable specification of one in-memory fault-seeding mutation."""

    mutant_id: str
    target_path: str
    invariant_category: str
    description: str
    before: str
    after: str
    probe_name: str


class MutantResult(TypedDict):
    """Per-mutant execution, kill status, timing, and disk-integrity record."""

    mutant_id: str
    target_path: str
    invariant_category: str
    description: str
    target_sha256_before: str
    target_sha256_after: str
    mutated_sha256: str | None
    anchor_match_count: int
    bytes_unchanged: bool
    baseline_passed: bool
    baseline_detail: str
    mutant_killed: bool
    status: MutantStatus
    kill_reason: str
    elapsed_ms: float


class HonestyBoundary(TypedDict):
    """Explicit non-promotion and bounded-scope governance assertions."""

    promotes_a05: Literal[False]
    promotes_milestones: Literal[False]
    admits_real_cohorts: Literal[False]
    in_memory_only: Literal[True]
    limitations: list[str]


class SuiteReceipt(TypedDict):
    """Deterministic audit receipt for the full in-memory mutation suite."""

    schema_version: int
    work_package: str
    milestone: str
    source_revision: str
    python_version: str
    promotes_a05: Literal[False]
    promotes_milestones: Literal[False]
    admits_real_cohorts: Literal[False]
    execution_mode: str
    timeout_seconds: float
    target_modules: list[str]
    total_mutants: int
    killed: int
    survived: int
    errored: int
    kill_rate: float
    all_killed: bool
    all_bytes_unchanged: bool
    status: Literal["passed", "failed"]
    total_elapsed_ms: float
    source_sha256_before: dict[str, str]
    source_sha256_after: dict[str, str]
    mutants: list[MutantResult]
    honesty_boundary: HonestyBoundary


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hex SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    """Return lowercase hex SHA-256 digest of a file on disk."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_target_path(repo_root: Path, rel_path: str) -> Path:
    root_resolved = repo_root.resolve()
    target = (root_resolved / rel_path).resolve()
    try:
        target.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Target path escapes repository root: {rel_path!r}") from exc
    if not target.is_file():
        raise FileNotFoundError(f"Target module not found: {target}")
    return target


def apply_in_memory_mutation(
    source: str,
    before: str,
    after: str,
    *,
    mutant_id: str,
    target_path: str,
) -> tuple[str, int]:
    """Replace a unique anchor string strictly in memory; fail closed if count != 1."""
    if not before or before == after:
        raise ValueError(f"Mutant {mutant_id!r} requires a non-empty distinct replacement")
    match_count = source.count(before)
    if match_count != 1:
        raise AnchorMatchError(mutant_id, target_path, match_count)
    return source.replace(before, after, 1), match_count


def load_ephemeral_module(
    source: str,
    module_name: str,
    virtual_path: Path,
) -> types.ModuleType:
    """Compile and execute Python source inside an ephemeral ModuleType in memory."""
    module = types.ModuleType(module_name)
    module.__file__ = str(virtual_path)
    sys.modules[module_name] = module
    try:
        code_obj = compile(source, str(virtual_path), "exec")
        exec(code_obj, module.__dict__)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


# ---------------------------------------------------------------------------
# Targeted Statistical & Safety Invariant Probes (12 probes across 6 modules)
# ---------------------------------------------------------------------------


def _probe_t03_bh_full_family_denominator(mod: types.ModuleType) -> None:
    res = cast(
        dict[str, Any],
        mod.benjamini_hochberg_full_family(
            [("L1", 0.02), ("L2", None), ("L3", None), ("L4", None)],
            alpha=0.05,
        ),
    )
    entries = cast(list[dict[str, Any]], res["entries"])
    q1 = entries[0]["q_bh"]
    if not isinstance(q1, float) or abs(q1 - 0.08) > 1e-12 or entries[0]["rejected"] is not False:
        raise AssertionError(
            f"Full-family BH denominator violated: q_bh={q1!r}, rejected={entries[0]['rejected']!r}"
        )


def _probe_t03_student_t_ci_critical_value(mod: types.ModuleType) -> None:
    ctrl = mod.summarize_arm("ctrl", [0.0, 0.1, -0.1, 0.05])
    arm1 = mod.summarize_arm("arm1", [1.0, 1.2, 0.9, 1.1])
    arm2 = mod.summarize_arm("arm2", [-0.8, -1.0, -0.7, -0.9])
    deltas, _shared, sigma, _corr, _vars, _df = mod.compute_shared_control_covariance(
        ctrl, [arm1, arm2], variance_mode="welch"
    )
    res = cast(
        dict[str, Any],
        mod.evaluate_linear_contrast(
            "arm1_minus_arm2",
            [1.0, -1.0],
            deltas,
            sigma,
            ctrl,
            [arm1, arm2],
            variance_mode="welch",
        ),
    )
    z95 = float(mod.Z_95)
    t_crit = float(res["t_crit_95"])
    if t_crit <= z95 + 0.15:
        raise AssertionError(
            f"Finite-df Student-t critical value violated: got {t_crit:.6f} vs Z_95={z95:.6f}"
        )


def _probe_t04_outcome_edge_exclusion_guard(mod: types.ModuleType) -> None:
    sources = mod._default_pinned_sources()
    nodes = mod._default_clean_provenance_nodes()
    edges = [dict(edge) for edge in mod._build_well_specified_edges(sources)[:2]]
    edges[0]["provenance_tags"] = ["held_out_disease_outcome"]
    leak_error = cast(type[Exception], mod.OutcomeEdgeLeakageError)
    try:
        mod.enforce_outcome_edge_exclusion(sources, nodes, edges)
    except leak_error:
        return
    raise AssertionError("Outcome-edge exclusion guard failed to raise OutcomeEdgeLeakageError")


def _probe_t04_negative_transfer_rmse_threshold(mod: types.ModuleType) -> None:
    sources = mod._default_pinned_sources()
    nodes = mod._default_clean_provenance_nodes()
    rows = mod._build_synthetic_cohort(mod.DEFAULT_SEED)
    adv_edges = mod._build_adversarial_edges(sources)
    report = cast(
        dict[str, Any],
        mod.run_source_removal_ablation(
            "adversarial_probe",
            rows,
            sources,
            nodes,
            adv_edges,
            expected_negative_transfer=True,
        ),
    )
    reasons = cast(list[str], report["arms"]["full_prior"]["negative_transfer_reasons"])
    if "rmse_degraded_vs_unpooled_baseline" not in reasons:
        raise AssertionError(
            f"Negative-transfer RMSE hold reason missing from full_prior reasons: {reasons!r}"
        )


def _probe_t06_issue117_safety_scan_bypass(mod: types.ModuleType) -> None:
    violation_cls = cast(type[Exception], mod.SafetyBoundaryViolation)
    try:
        mod.enforce_issue117_safety({"guidance": "clinical_advice and personal_genotype"})
    except violation_cls:
        return
    raise AssertionError("Issue #117 safety boundary failed to block forbidden clinical tokens")


def _probe_t06_excluded_unresolved_cpic_id_guard(mod: types.ModuleType) -> None:
    row: dict[str, object] = {
        "source_identity": "CPIC",
        "release_version": "2026-01",
        "license_spdx": "CC0-1.0",
        "source_record_id": "1405723",
        "gene": "CYP2C19",
        "diplotype": "*1/*2",
        "phenotype_label": "Intermediate Metabolizer",
        "row_class": "simple_reference",
    }
    res = cast(dict[str, Any], mod.validate_pgx_reference_replay([row]))
    errors = cast(list[str], res.get("errors", []))
    if res.get("valid") is not False or not any("1405723" in msg for msg in errors):
        raise AssertionError(
            f"Excluded unresolved CPIC record id 1405723 was not rejected: {res!r}"
        )


def _probe_a08_conflated_redistribution_rights_guard(mod: types.ModuleType) -> None:
    doc = cast(dict[str, Any], mod.build_synthetic_biocroissant_fixture())
    doc["bioCroissant"]["rightsBoundary"]["datasetRedistributionRights"] = (
        "Blanket redistribution inherited from code under Apache-2.0."
    )
    report = mod.validate_croissant_document(doc, require_biocroissant=True)
    codes = {finding.code for finding in report.findings}
    if report.valid or "conflated_redistribution_rights" not in codes:
        raise AssertionError(
            f"Conflated redistribution rights not flagged: valid={report.valid}, codes={codes!r}"
        )


def _probe_a08_rights_separation_boolean_guard(mod: types.ModuleType) -> None:
    doc = cast(dict[str, Any], mod.build_synthetic_biocroissant_fixture())
    doc["bioCroissant"]["rightsBoundary"]["codeAndDataRightsSeparated"] = False
    report = mod.validate_croissant_document(doc, require_biocroissant=True)
    codes = {finding.code for finding in report.findings}
    if report.valid or "conflated_redistribution_rights" not in codes:
        raise AssertionError(
            f"codeAndDataRightsSeparated=False not rejected: valid={report.valid}, codes={codes!r}"
        )


def _probe_v01_v02_iso3166_country_code_allowlist(mod: types.ModuleType) -> None:
    res = cast(
        dict[str, Any],
        mod.validate_darwin_core_record(
            {
                "dwc:scientificName": "Carukia barnesi",
                "dwc:taxonRank": "species",
                "dwc:eventDate": "2024-01-15",
                "dwc:countryCode": "ZZ",
            }
        ),
    )
    if res["valid"] or not res["invalid_country_code"]:
        raise AssertionError(f"Invalid ISO-3166 country code 'ZZ' was not rejected: {res!r}")


def _probe_v01_v02_cross_source_discrepancy_guard(mod: types.ModuleType) -> None:
    pub, ea, cs = mod._build_clean_records(mod.DEFAULT_SEED)
    ea[0]["EVENT_TYPE"] = "specimen"
    res = cast(dict[str, Any], mod.audit_concordance(pub, ea, cs))
    if res["disposition"] != "held_cross_source_discrepancy" or res["concordance_passed"]:
        raise AssertionError(
            f"Cross-source discrepancy was not held: disposition={res['disposition']!r}"
        )


def _probe_t07_tolerance_envelope_breach_guard(mod: types.ModuleType) -> None:
    vecs = cast(
        dict[str, tuple[list[float | None], list[float | None]]],
        mod.build_synthetic_stage_vectors(),
    )
    ref_v, cand_v = vecs["QCDPB"]
    vecs["QCDPB"] = (ref_v, [v + 0.5 if v is not None else None for v in cand_v])
    res = cast(dict[str, Any], mod.evaluate_synthetic_stage_fixture(vecs))
    qcdpb = cast(dict[str, Any], res["stages"]["QCDPB"])
    if qcdpb["over_tolerance"] <= 0 or res["overall_honest_status"] != "held":
        raise AssertionError(f"QCDPB tolerance breach was masked: stage={qcdpb!r}")


def _probe_t07_missing_probe_na_mismatch_guard(mod: types.ModuleType) -> None:
    vecs = cast(
        dict[str, tuple[list[float | None], list[float | None]]],
        mod.build_synthetic_stage_vectors(),
    )
    ref_v, cand_v = vecs["raw"]
    cand_drop = list(cand_v)
    cand_drop[0] = None
    vecs["raw"] = (ref_v, cand_drop)
    res = cast(dict[str, Any], mod.evaluate_synthetic_stage_fixture(vecs))
    raw_stage = cast(dict[str, Any], res["stages"]["raw"])
    if raw_stage["na_mismatches"] != 1 or raw_stage["honest_status"] != "held":
        raise AssertionError(f"Missing-probe NA mismatch was not held: stage={raw_stage!r}")


PROBE_REGISTRY: dict[str, ProbeFunc] = {
    "t03_bh_full_family_denominator": _probe_t03_bh_full_family_denominator,
    "t03_student_t_ci_critical_value": _probe_t03_student_t_ci_critical_value,
    "t04_outcome_edge_exclusion_guard": _probe_t04_outcome_edge_exclusion_guard,
    "t04_negative_transfer_rmse_threshold": _probe_t04_negative_transfer_rmse_threshold,
    "t06_issue117_safety_scan_bypass": _probe_t06_issue117_safety_scan_bypass,
    "t06_excluded_unresolved_cpic_id_guard": _probe_t06_excluded_unresolved_cpic_id_guard,
    "a08_conflated_redistribution_rights_guard": _probe_a08_conflated_redistribution_rights_guard,
    "a08_rights_separation_boolean_guard": _probe_a08_rights_separation_boolean_guard,
    "v01_v02_iso3166_country_code_allowlist": _probe_v01_v02_iso3166_country_code_allowlist,
    "v01_v02_cross_source_discrepancy_guard": _probe_v01_v02_cross_source_discrepancy_guard,
    "t07_tolerance_envelope_breach_guard": _probe_t07_tolerance_envelope_breach_guard,
    "t07_missing_probe_na_mismatch_guard": _probe_t07_missing_probe_na_mismatch_guard,
}

DEFAULT_MUTANTS: tuple[MutantSpec, ...] = (
    MutantSpec(
        mutant_id="t03_bh_full_family_denominator",
        target_path="scripts/t03_shared_control_contrasts.py",
        invariant_category="statistical_multiplicity",
        description="Replace BH full-family denominator family_size with tested-only count m.",
        before="candidate = min(1.0, p_f * family_size / rank_desc)",
        after="candidate = min(1.0, p_f * m / rank_desc)",
        probe_name="t03_bh_full_family_denominator",
    ),
    MutantSpec(
        mutant_id="t03_student_t_ci_critical_value",
        target_path="scripts/t03_shared_control_contrasts.py",
        invariant_category="statistical_uncertainty",
        description="Replace finite-df Student-t CI critical value with asymptotic normal Z_95.",
        before="t_crit_95 = student_t_critical_value(df_exact, DEFAULT_ALPHA)",
        after="t_crit_95 = Z_95",
        probe_name="t03_student_t_ci_critical_value",
    ),
    MutantSpec(
        mutant_id="t04_outcome_edge_exclusion_guard",
        target_path="scripts/t04_negative_transfer_guard.py",
        invariant_category="leakage_prevention",
        description="Disable fail-closed OutcomeEdgeLeakageError check on prior graph audit.",
        before='if not audit["passed"]:\n        first = audit["violations"][0]',
        after='if False:\n        first = audit["violations"][0]',
        probe_name="t04_outcome_edge_exclusion_guard",
    ),
    MutantSpec(
        mutant_id="t04_negative_transfer_rmse_threshold",
        target_path="scripts/t04_negative_transfer_guard.py",
        invariant_category="negative_transfer_guard",
        description="Suppress unpooled-baseline RMSE degradation hold threshold detection.",
        before=(
            "if delta_rmse_unpooled > neg_transfer_tol:\n"
            '                reasons.append("rmse_degraded_vs_unpooled_baseline")'
        ),
        after='if False:\n                reasons.append("rmse_degraded_vs_unpooled_baseline")',
        probe_name="t04_negative_transfer_rmse_threshold",
    ),
    MutantSpec(
        mutant_id="t06_issue117_safety_scan_bypass",
        target_path="scripts/t06_complement_pgx_contract.py",
        invariant_category="clinical_safety_boundary",
        description="Bypass Issue #117 clinical-advice and personal-genotype token scanner.",
        before=(
            "if token in lowered:\n"
            "                raise SafetyBoundaryViolation(category, field_path, token)"
        ),
        after=(
            "if False and token in lowered:\n"
            "                raise SafetyBoundaryViolation(category, field_path, token)"
        ),
        probe_name="t06_issue117_safety_scan_bypass",
    ),
    MutantSpec(
        mutant_id="t06_excluded_unresolved_cpic_id_guard",
        target_path="scripts/t06_complement_pgx_contract.py",
        invariant_category="reference_integrity",
        description="Disable fail-closed exclusion of unresolved CPIC record id 1405723.",
        before="elif source_record_id in EXCLUDED_UNRESOLVED_CPIC_IDS:",
        after="elif False and source_record_id in EXCLUDED_UNRESOLVED_CPIC_IDS:",
        probe_name="t06_excluded_unresolved_cpic_id_guard",
    ),
    MutantSpec(
        mutant_id="a08_conflated_redistribution_rights_guard",
        target_path="scripts/a08_biocroissant_validator.py",
        invariant_category="rights_boundary",
        description="Bypass conflated Apache-2.0 dataset redistribution rights text guard.",
        before="elif _has_conflated_rights(dataset_rights):",
        after="elif False and _has_conflated_rights(dataset_rights):",
        probe_name="a08_conflated_redistribution_rights_guard",
    ),
    MutantSpec(
        mutant_id="a08_rights_separation_boolean_guard",
        target_path="scripts/a08_biocroissant_validator.py",
        invariant_category="rights_boundary",
        description="Bypass codeAndDataRightsSeparated boolean true enforcement.",
        before="if separated is not True:",
        after="if False and separated is not True:",
        probe_name="a08_rights_separation_boolean_guard",
    ),
    MutantSpec(
        mutant_id="v01_v02_iso3166_country_code_allowlist",
        target_path="scripts/v01_v02_concordance_audit.py",
        invariant_category="taxonomic_metadata_integrity",
        description="Weaken ISO-3166-1 alpha-2 allowlist check to any two alphabetic characters.",
        before="return code in ISO_3166_1_ALPHA2_CODES",
        after="return len(code) == 2 and code.isalpha()",
        probe_name="v01_v02_iso3166_country_code_allowlist",
    ),
    MutantSpec(
        mutant_id="v01_v02_cross_source_discrepancy_guard",
        target_path="scripts/v01_v02_concordance_audit.py",
        invariant_category="cross_source_concordance",
        description="Disable fail-closed hold disposition on cross-source key conflicts.",
        before=(
            "elif conflicting_keys > 0:\n"
            '        final_disposition = "held_cross_source_discrepancy"'
        ),
        after=(
            "elif False and conflicting_keys > 0:\n"
            '        final_disposition = "held_cross_source_discrepancy"'
        ),
        probe_name="v01_v02_cross_source_discrepancy_guard",
    ),
    MutantSpec(
        mutant_id="t07_tolerance_envelope_breach_guard",
        target_path="scripts/t07_sesame_parity_audit.py",
        invariant_category="numerical_parity_tolerance",
        description="Mask tolerant-stage numerical deviations by always returning within-tolerance.",
        before="return (abs_err <= abs_tol or rel_err <= rel_tol), abs_err, rel_err",
        after="return True, abs_err, rel_err",
        probe_name="t07_tolerance_envelope_breach_guard",
    ),
    MutantSpec(
        mutant_id="t07_missing_probe_na_mismatch_guard",
        target_path="scripts/t07_sesame_parity_audit.py",
        invariant_category="missing_probe_preservation",
        description="Drop na_mismatches == 0 requirement from stage parity pass predicate.",
        before="stage_passed = paired_finite > 0 and na_mismatches == 0 and over_tolerance == 0",
        after="stage_passed = paired_finite > 0 and over_tolerance == 0",
        probe_name="t07_missing_probe_na_mismatch_guard",
    ),
)

MUTANT_BY_ID: dict[str, MutantSpec] = {spec.mutant_id: spec for spec in DEFAULT_MUTANTS}


def _build_error_result(
    spec: MutantSpec,
    *,
    sha_before: str,
    sha_after: str,
    mutated_sha256: str | None,
    anchor_match_count: int,
    baseline_passed: bool,
    baseline_detail: str,
    kill_reason: str,
    elapsed_ms: float,
) -> MutantResult:
    return {
        "mutant_id": spec.mutant_id,
        "target_path": spec.target_path,
        "invariant_category": spec.invariant_category,
        "description": spec.description,
        "target_sha256_before": sha_before,
        "target_sha256_after": sha_after,
        "mutated_sha256": mutated_sha256,
        "anchor_match_count": anchor_match_count,
        "bytes_unchanged": sha_before == sha_after,
        "baseline_passed": baseline_passed,
        "baseline_detail": baseline_detail,
        "mutant_killed": False,
        "status": "error",
        "kill_reason": kill_reason,
        "elapsed_ms": round(elapsed_ms, 3),
    }


def evaluate_mutant_in_process(
    repo_root: Path,
    spec: MutantSpec,
    probe: ProbeFunc,
) -> MutantResult:
    """Execute baseline and in-memory mutant probes while verifying disk immutability."""
    started = time.monotonic()
    target = _resolve_target_path(repo_root, spec.target_path)
    sha_before = sha256_file(target)
    original_source = target.read_text(encoding="utf-8")

    try:
        mutated_source, match_count = apply_in_memory_mutation(
            original_source,
            spec.before,
            spec.after,
            mutant_id=spec.mutant_id,
            target_path=spec.target_path,
        )
    except AnchorMatchError as exc:
        sha_after = sha256_file(target)
        return _build_error_result(
            spec,
            sha_before=sha_before,
            sha_after=sha_after,
            mutated_sha256=None,
            anchor_match_count=exc.match_count,
            baseline_passed=False,
            baseline_detail="not_run_invalid_anchor",
            kill_reason=f"anchor_match_error:{exc}",
            elapsed_ms=(time.monotonic() - started) * 1000.0,
        )

    mutated_digest = sha256_bytes(mutated_source.encode("utf-8"))
    base_name = f"_a05_base_{spec.mutant_id}"
    try:
        base_mod = load_ephemeral_module(original_source, base_name, target)
        probe(base_mod)
    except Exception as exc:
        sha_after = sha256_file(target)
        return _build_error_result(
            spec,
            sha_before=sha_before,
            sha_after=sha_after,
            mutated_sha256=mutated_digest,
            anchor_match_count=match_count,
            baseline_passed=False,
            baseline_detail=f"{type(exc).__name__}: {exc}",
            kill_reason="baseline_probe_failed",
            elapsed_ms=(time.monotonic() - started) * 1000.0,
        )
    finally:
        sys.modules.pop(base_name, None)

    mut_name = f"_a05_mut_{spec.mutant_id}"
    status: MutantStatus
    mutant_killed: bool
    kill_reason: str
    try:
        mut_mod = load_ephemeral_module(mutated_source, mut_name, target)
        probe(mut_mod)
    except AssertionError as exc:
        status = "killed"
        mutant_killed = True
        kill_reason = str(exc) or "assertion_failed"
    except Exception as exc:
        status = "error"
        mutant_killed = False
        kill_reason = f"unexpected_exception:{type(exc).__name__}: {exc}"
    else:
        status = "survived"
        mutant_killed = False
        kill_reason = "mutant_survived_invariant_probe"
    finally:
        sys.modules.pop(mut_name, None)

    sha_after = sha256_file(target)
    bytes_unchanged = sha_before == sha_after
    if not bytes_unchanged:
        status = "error"
        mutant_killed = False
        kill_reason = "target_bytes_changed_on_disk"

    return {
        "mutant_id": spec.mutant_id,
        "target_path": spec.target_path,
        "invariant_category": spec.invariant_category,
        "description": spec.description,
        "target_sha256_before": sha_before,
        "target_sha256_after": sha_after,
        "mutated_sha256": mutated_digest,
        "anchor_match_count": match_count,
        "bytes_unchanged": bytes_unchanged,
        "baseline_passed": True,
        "baseline_detail": "passed",
        "mutant_killed": mutant_killed,
        "status": status,
        "kill_reason": kill_reason,
        "elapsed_ms": round((time.monotonic() - started) * 1000.0, 3),
    }


_MUTANT_SPEC_FIELDS: tuple[str, ...] = (
    "mutant_id",
    "target_path",
    "invariant_category",
    "description",
    "before",
    "after",
    "probe_name",
)

_MODULE_SHORT_KEYS: dict[str, str] = {
    "scripts/a08_biocroissant_validator.py": "a08",
    "scripts/t03_shared_control_contrasts.py": "t03",
    "scripts/t04_negative_transfer_guard.py": "t04",
    "scripts/t06_complement_pgx_contract.py": "t06",
    "scripts/t07_sesame_parity_audit.py": "t07",
    "scripts/v01_v02_concordance_audit.py": "v01_v02",
}


def _mutant_spec_to_dict(spec: MutantSpec) -> dict[str, str]:
    return {
        "mutant_id": spec.mutant_id,
        "target_path": spec.target_path,
        "invariant_category": spec.invariant_category,
        "description": spec.description,
        "before": spec.before,
        "after": spec.after,
        "probe_name": spec.probe_name,
    }


def _parse_mutant_spec_json(raw: str) -> MutantSpec:
    try:
        decoded: object = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid mutant spec JSON: {exc}") from exc
    if not isinstance(decoded, dict):
        raise ValueError("Mutant spec JSON must decode to an object")
    data = cast(dict[str, object], decoded)
    if set(data.keys()) != set(_MUTANT_SPEC_FIELDS):
        raise ValueError("Mutant spec JSON keys do not match MutantSpec schema")
    values: dict[str, str] = {}
    for field in _MUTANT_SPEC_FIELDS:
        val = data[field]
        if not isinstance(val, str):
            raise ValueError(f"Mutant spec field {field!r} must be a string")
        values[field] = val
    return MutantSpec(
        mutant_id=values["mutant_id"],
        target_path=values["target_path"],
        invariant_category=values["invariant_category"],
        description=values["description"],
        before=values["before"],
        after=values["after"],
        probe_name=values["probe_name"],
    )


def _parse_child_payload(raw_stdout: str) -> MutantResult | None:
    try:
        decoded: object = json.loads(raw_stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(decoded, dict):
        return None
    data = cast(dict[str, Any], decoded)
    required = {
        "mutant_id",
        "target_path",
        "anchor_match_count",
        "baseline_passed",
        "baseline_detail",
        "mutant_killed",
        "status",
        "kill_reason",
    }
    if not required <= set(data.keys()):
        return None
    if data["status"] not in ("killed", "survived", "error"):
        return None
    return cast(MutantResult, data)


def execute_mutant_isolated(
    repo_root: Path,
    spec: MutantSpec,
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> MutantResult:
    """Run one mutant in a fresh child subprocess with strict timeout and hash check."""
    started = time.monotonic()
    target = _resolve_target_path(repo_root, spec.target_path)
    sha_before = sha256_file(target)
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "child",
        "--repo-root",
        str(repo_root.resolve()),
        "--mutant-spec-json",
        json.dumps(_mutant_spec_to_dict(spec), sort_keys=True),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        sha_after = sha256_file(target)
        return _build_error_result(
            spec,
            sha_before=sha_before,
            sha_after=sha_after,
            mutated_sha256=None,
            anchor_match_count=-1,
            baseline_passed=False,
            baseline_detail="child_timeout",
            kill_reason=f"child_timeout_after_{timeout_seconds}s",
            elapsed_ms=(time.monotonic() - started) * 1000.0,
        )

    sha_after = sha256_file(target)
    elapsed_ms = (time.monotonic() - started) * 1000.0
    if (
        proc.returncode != 0
        or len(proc.stdout.encode("utf-8")) > MAX_CHILD_OUTPUT_BYTES
        or len(proc.stderr.encode("utf-8")) > MAX_CHILD_OUTPUT_BYTES
    ):
        return _build_error_result(
            spec,
            sha_before=sha_before,
            sha_after=sha_after,
            mutated_sha256=None,
            anchor_match_count=-1,
            baseline_passed=False,
            baseline_detail="child_process_failed",
            kill_reason=f"child_returncode_{proc.returncode}",
            elapsed_ms=elapsed_ms,
        )

    parsed = _parse_child_payload(proc.stdout)
    if parsed is None:
        return _build_error_result(
            spec,
            sha_before=sha_before,
            sha_after=sha_after,
            mutated_sha256=None,
            anchor_match_count=-1,
            baseline_passed=False,
            baseline_detail="child_output_invalid",
            kill_reason="child_json_schema_invalid",
            elapsed_ms=elapsed_ms,
        )

    bytes_unchanged = sha_before == sha_after and bool(parsed["bytes_unchanged"])
    status: MutantStatus = parsed["status"]
    mutant_killed = bool(parsed["mutant_killed"])
    kill_reason = str(parsed["kill_reason"])
    if not bytes_unchanged:
        status = "error"
        mutant_killed = False
        kill_reason = "target_bytes_changed_on_disk"

    return {
        "mutant_id": spec.mutant_id,
        "target_path": spec.target_path,
        "invariant_category": spec.invariant_category,
        "description": spec.description,
        "target_sha256_before": sha_before,
        "target_sha256_after": sha_after,
        "mutated_sha256": parsed["mutated_sha256"],
        "anchor_match_count": int(parsed["anchor_match_count"]),
        "bytes_unchanged": bytes_unchanged,
        "baseline_passed": bool(parsed["baseline_passed"]),
        "baseline_detail": str(parsed["baseline_detail"]),
        "mutant_killed": mutant_killed,
        "status": status,
        "kill_reason": kill_reason,
        "elapsed_ms": round(elapsed_ms, 3),
    }


def run_mutation_suite(
    repo_root: Path,
    *,
    source_revision: str = DEFAULT_BASE_REVISION,
    specs: Sequence[MutantSpec] = DEFAULT_MUTANTS,
    probes: Mapping[str, ProbeFunc] | None = None,
    isolate_subprocesses: bool = True,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> SuiteReceipt:
    """Run the full fail-closed in-memory mutation suite across target modules."""
    if not COMMIT_SHA_RE.fullmatch(source_revision):
        raise ValueError(
            f"source_revision must be a 40-char lowercase hex SHA: {source_revision!r}"
        )
    if not math.isfinite(timeout_seconds) or timeout_seconds <= 0.0:
        raise ValueError(f"timeout_seconds must be finite and > 0: {timeout_seconds!r}")
    if not specs:
        raise ValueError("Mutation suite requires at least one MutantSpec")

    if isolate_subprocesses and probes is not None:
        raise ValueError("Custom probes mapping requires isolate_subprocesses=False")

    probe_map = PROBE_REGISTRY if probes is None else probes
    target_modules = sorted({spec.target_path for spec in specs})
    source_before = {
        rel: sha256_file(_resolve_target_path(repo_root, rel)) for rel in target_modules
    }

    suite_start = time.monotonic()
    results: list[MutantResult] = []
    for spec in specs:
        if spec.probe_name not in probe_map:
            raise KeyError(f"Unknown probe {spec.probe_name!r} for mutant {spec.mutant_id!r}")
        if isolate_subprocesses:
            res = execute_mutant_isolated(repo_root, spec, timeout_seconds=timeout_seconds)
        else:
            res = evaluate_mutant_in_process(repo_root, spec, probe_map[spec.probe_name])
        results.append(res)

    total_elapsed_ms = round((time.monotonic() - suite_start) * 1000.0, 3)
    source_after = {
        rel: sha256_file(_resolve_target_path(repo_root, rel)) for rel in target_modules
    }
    all_bytes_unchanged = source_before == source_after and all(
        item["bytes_unchanged"] for item in results
    )
    killed = sum(1 for item in results if item["status"] == "killed")
    survived = sum(1 for item in results if item["status"] == "survived")
    errored = sum(1 for item in results if item["status"] == "error")
    total = len(results)
    all_killed = killed == total and survived == 0 and errored == 0 and all_bytes_unchanged

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "source_revision": source_revision,
        "python_version": platform.python_version(),
        "promotes_a05": False,
        "promotes_milestones": False,
        "admits_real_cohorts": False,
        "execution_mode": (
            "isolated_subprocess_in_memory" if isolate_subprocesses else "in_process_in_memory"
        ),
        "timeout_seconds": timeout_seconds,
        "target_modules": target_modules,
        "total_mutants": total,
        "killed": killed,
        "survived": survived,
        "errored": errored,
        "kill_rate": round(killed / total, 6),
        "all_killed": all_killed,
        "all_bytes_unchanged": all_bytes_unchanged,
        "status": "passed" if all_killed else "failed",
        "total_elapsed_ms": total_elapsed_ms,
        "source_sha256_before": source_before,
        "source_sha256_after": source_after,
        "mutants": results,
        "honesty_boundary": {
            "promotes_a05": False,
            "promotes_milestones": False,
            "admits_real_cohorts": False,
            "in_memory_only": True,
            "limitations": [
                "Targeted 12-mutant invariant suite; not exhaustive AST mutation testing.",
                "Offline synthetic probes only; no real cohorts or external APIs executed.",
                "Does not promote A05.advanced_verification or any roadmap milestone.",
            ],
        },
    }


def write_json_output(
    output_path: Path,
    payload: Mapping[str, object],
    *,
    overwrite: bool = False,
) -> str:
    """Write deterministic JSON output, refusing existing paths unless overwrite=True."""
    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"Refusing to overwrite existing output without --overwrite: {output_path}"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    output_path.write_bytes(raw)
    return sha256_bytes(raw)


def render_qualification_readme(
    receipt: SuiteReceipt,
    *,
    observed_date: str = "2026-12-15",
) -> str:
    """Render the qualification README with every line strictly <= 80 characters."""
    bytes_flag = str(receipt["all_bytes_unchanged"]).lower()
    module_lines = [
        f"- `{_MODULE_SHORT_KEYS.get(rel, Path(rel).stem)}`: `{rel}`"
        for rel in receipt["target_modules"]
    ]
    table_rows = [
        f"| `{row['mutant_id']}` "
        f"| `{_MODULE_SHORT_KEYS.get(row['target_path'], Path(row['target_path']).stem)}` "
        f"| `{row['status']}` | {row['elapsed_ms']:.1f} |"
        for row in receipt["mutants"]
    ]
    lines = [
        "# A05 Statistical and Safety Invariant Mutation Audit",
        "",
        f"Base revision: `{receipt['source_revision']}`.",
        f"Work package: `{receipt['work_package']}`.",
        f"Milestone: `{receipt['milestone']}`.",
        f"Observed date: `{observed_date}`.",
        "",
        "This qualification bundle records a deterministic, fail-closed in-memory",
        "fault-seeding mutation audit across six production Wave 5-7 verification",
        "harnesses. It preserves explicit non-promotion boundaries:",
        "`promotes_a05` is `false`, `promotes_milestones` is `false`, and",
        "`admits_real_cohorts` is `false`.",
        "",
        "## Artifacts",
        "",
        "- [receipt.json](receipt.json): isolated subprocess mutation audit receipt",
        "  binding pre- and post-run SHA-256 digests of all six target modules.",
        "- [review.json](review.json): offline self-verification record with file",
        "  SHA-256 digests, branch coverage, and synthetic negative controls.",
        "- [mutation harness](../../../scripts/a05_statistical_mutation_audit.py):",
        "  pure Python 3.11+ standard-library in-memory mutation harness.",
        "- [unit tests](../../../scripts/tests/test_a05_statistical_mutation_audit.py):",
        "  offline unittest and branch-coverage suite.",
        "",
        "## Mutation Kill Summary",
        "",
        f"Executed {receipt['total_mutants']} targeted in-memory mutants across",
        f"{len(receipt['target_modules'])} Wave 5-7 modules in",
        f"{receipt['total_elapsed_ms']:.1f} ms "
        f"({receipt['killed']}/{receipt['total_mutants']} killed, "
        f"{receipt['survived']} survived,",
        f"{receipt['errored']} errored, `all_bytes_unchanged: {bytes_flag}`).",
        "",
        "Target module keys:",
        "",
        *module_lines,
        "",
        "| Mutant | Key | Status | Time (ms) |",
        "| --- | --- | --- | ---: |",
        *table_rows,
        "",
        "## Synthetic Negative Controls",
        "",
        "All three fail-closed negative controls passed in isolated temporary",
        "directories without modifying repository files:",
        "",
        "- Surviving mutant detection: `survived: 1`, `all_killed: false`,",
        "  non-zero exit code `1`.",
        "- Invalid anchor counts: missing (`count == 0`) and ambiguous",
        "  (`count == 2`) anchors rejected with `errored: 2`, `all_killed: false`.",
        "- Strict `--overwrite` refusal: existing output files refused without",
        "  `--overwrite` with original bytes preserved; `--overwrite` succeeds.",
        "",
        "## Deterministic Reproduction",
        "",
        "Run against a fresh output path (existing files are refused unless",
        "`--overwrite` is passed):",
        "",
        "```sh",
        "python3 scripts/a05_statistical_mutation_audit.py run \\",
        "  --repo-root . \\",
        f"  --source-revision {receipt['source_revision']} \\",
        "  --output /tmp/a05-statistical-mutation-receipt.json",
        "python3 scripts/a05_statistical_mutation_audit.py verify-controls",
        "```",
        "",
        "## Honesty Boundary and Non-Goals",
        "",
        "- Mutations are compiled strictly in child-process memory; production",
        "  target files on disk are never written and are SHA-256 verified before",
        "  and after every mutant.",
        "- Targeted 12-mutant invariant coverage is not exhaustive AST mutation",
        "  testing and executes no real cohorts or external APIs.",
        "- `promotes_a05: false`, `promotes_milestones: false`, and",
        "  `admits_real_cohorts: false`; `conductor/dependencies.json` and",
        "  `conductor/tracks.md` remain untouched.",
    ]
    return "\n".join(lines) + "\n"


def _synthetic_control_probe(mod: types.ModuleType) -> None:
    if mod.require_positive(-1) is not False or mod.require_positive(2) is not True:
        raise AssertionError("require_positive invariant violated")


def verify_negative_controls() -> dict[str, Any]:
    """Run synthetic negative controls verifying survival, anchor, and overwrite guards."""
    synthetic_source = (
        "UNUSED_LABEL = 'alpha'\n"
        "DUP_SENTINEL = 1\n"
        "SECOND_COPY = DUP_SENTINEL\n"
        "\n"
        "def require_positive(value: int) -> bool:\n"
        "    return value > 0\n"
    )

    with tempfile.TemporaryDirectory(prefix="a05_neg_ctrl_") as tmp_dir:
        root = Path(tmp_dir)
        target = root / "synthetic_guard.py"
        target.write_text(synthetic_source, encoding="utf-8")
        probes: dict[str, ProbeFunc] = {"synthetic_probe": _synthetic_control_probe}

        # (a) Surviving mutant detection
        surviving_spec = MutantSpec(
            mutant_id="ctrl_surviving_mutant",
            target_path="synthetic_guard.py",
            invariant_category="negative_control",
            description="Mutate unused constant so probe passes and mutant survives.",
            before="UNUSED_LABEL = 'alpha'",
            after="UNUSED_LABEL = 'beta'",
            probe_name="synthetic_probe",
        )
        surviving_receipt = run_mutation_suite(
            root,
            source_revision=DEFAULT_BASE_REVISION,
            specs=[surviving_spec],
            probes=probes,
            isolate_subprocesses=False,
        )
        surviving_exit_code = 0 if surviving_receipt["all_killed"] else 1
        ctrl_a_passed = (
            surviving_receipt["survived"] == 1
            and surviving_receipt["all_killed"] is False
            and surviving_receipt["status"] == "failed"
            and surviving_exit_code == 1
            and surviving_receipt["all_bytes_unchanged"] is True
        )

        # (b) Missing (count == 0) and ambiguous (count == 2) mutant anchors
        missing_spec = MutantSpec(
            mutant_id="ctrl_missing_anchor",
            target_path="synthetic_guard.py",
            invariant_category="negative_control",
            description="Anchor absent from target file (count == 0).",
            before="NON_EXISTENT_ANCHOR_STRING",
            after="REPLACED_STRING",
            probe_name="synthetic_probe",
        )
        ambiguous_spec = MutantSpec(
            mutant_id="ctrl_ambiguous_anchor",
            target_path="synthetic_guard.py",
            invariant_category="negative_control",
            description="Anchor occurs twice in target file (count == 2).",
            before="DUP_SENTINEL",
            after="DUP_CHANGED",
            probe_name="synthetic_probe",
        )
        anchor_receipt = run_mutation_suite(
            root,
            source_revision=DEFAULT_BASE_REVISION,
            specs=[missing_spec, ambiguous_spec],
            probes=probes,
            isolate_subprocesses=False,
        )
        m_missing, m_ambig = anchor_receipt["mutants"]
        ctrl_b_passed = (
            anchor_receipt["errored"] == 2
            and anchor_receipt["all_killed"] is False
            and m_missing["anchor_match_count"] == 0
            and m_ambig["anchor_match_count"] == 2
            and anchor_receipt["all_bytes_unchanged"] is True
        )

        # (c) Strict --overwrite refusal
        protected_out = root / "protected_receipt.json"
        sentinel_bytes = b'{"sentinel": true}\n'
        protected_out.write_bytes(sentinel_bytes)
        refused = False
        try:
            write_json_output(protected_out, {"overwritten": True}, overwrite=False)
        except FileExistsError:
            refused = True
        unchanged_after_refusal = protected_out.read_bytes() == sentinel_bytes
        write_json_output(protected_out, {"overwritten": True}, overwrite=True)
        overwritten_ok = json.loads(protected_out.read_text(encoding="utf-8")) == {
            "overwritten": True
        }
        ctrl_c_passed = refused and unchanged_after_refusal and overwritten_ok

    all_passed = ctrl_a_passed and ctrl_b_passed and ctrl_c_passed
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "milestone": MILESTONE_ID,
        "promotes_a05": False,
        "promotes_milestones": False,
        "admits_real_cohorts": False,
        "all_controls_passed": all_passed,
        "controls": {
            "surviving_mutant_flagged": {
                "passed": ctrl_a_passed,
                "survived": surviving_receipt["survived"],
                "all_killed": surviving_receipt["all_killed"],
                "exit_code": surviving_exit_code,
            },
            "invalid_anchor_counts_rejected": {
                "passed": ctrl_b_passed,
                "missing_anchor_count": m_missing["anchor_match_count"],
                "ambiguous_anchor_count": m_ambig["anchor_match_count"],
                "errored": anchor_receipt["errored"],
                "all_killed": anchor_receipt["all_killed"],
            },
            "strict_overwrite_refusal": {
                "passed": ctrl_c_passed,
                "refused_without_flag": refused,
                "bytes_preserved_on_refusal": unchanged_after_refusal,
                "succeeded_with_overwrite_flag": overwritten_ok,
            },
        },
    }


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for run, verify-controls, and isolated child modes."""
    parser = argparse.ArgumentParser(
        description=(
            "Deterministic fail-closed in-memory fault-seeding mutation audit "
            "for Wave 5-7 statistical and safety invariants."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Run the 12-mutant Wave 5-7 in-memory mutation suite.")
    run_p.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory.",
    )
    run_p.add_argument(
        "--source-revision",
        default=DEFAULT_BASE_REVISION,
        help="40-character base commit SHA recorded in the receipt.",
    )
    run_p.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Per-mutant isolated subprocess timeout in seconds.",
    )
    run_p.add_argument(
        "--in-process",
        action="store_true",
        help="Run in-memory mutants in-process instead of isolated child subprocesses.",
    )
    run_p.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write JSON audit receipt.",
    )
    run_p.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing output file.",
    )

    ctrl_p = sub.add_parser(
        "verify-controls",
        help="Verify synthetic negative controls (survival, anchor errors, overwrite refusal).",
    )
    ctrl_p.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write negative-control verification JSON.",
    )
    ctrl_p.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow overwriting an existing output file.",
    )

    child_p = sub.add_parser(
        "child",
        help="Internal isolated child runner for a single mutant specification.",
    )
    child_p.add_argument("--repo-root", type=Path, required=True)
    child_spec_group = child_p.add_mutually_exclusive_group(required=True)
    child_spec_group.add_argument(
        "--mutant-spec-json",
        default=None,
        help="Exact JSON-serialized MutantSpec payload executed verbatim by the child.",
    )
    child_spec_group.add_argument(
        "--mutant-id",
        default=None,
        help="Canonical mutant_id from DEFAULT_MUTANTS.",
    )

    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning 0 on verified pass and non-zero on failure."""
    args = parse_args(argv)
    if args.command == "child":
        if args.mutant_spec_json is not None:
            try:
                spec = _parse_mutant_spec_json(str(args.mutant_spec_json))
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 2
        else:
            mutant_id = str(args.mutant_id)
            if mutant_id not in MUTANT_BY_ID:
                print(f"Unknown mutant_id: {mutant_id}", file=sys.stderr)
                return 2
            spec = MUTANT_BY_ID[mutant_id]
        if spec.probe_name not in PROBE_REGISTRY:
            print(f"Unknown probe_name: {spec.probe_name}", file=sys.stderr)
            return 2
        result = evaluate_mutant_in_process(args.repo_root, spec, PROBE_REGISTRY[spec.probe_name])
        print(json.dumps(result, sort_keys=True))
        return 0

    if args.command == "verify-controls":
        controls_report = verify_negative_controls()
        if args.output is not None:
            try:
                write_json_output(args.output, controls_report, overwrite=bool(args.overwrite))
            except FileExistsError as exc:
                print(str(exc), file=sys.stderr)
                return 1
        print(json.dumps(controls_report, indent=2, sort_keys=True))
        return 0 if controls_report["all_controls_passed"] else 1

    receipt = run_mutation_suite(
        args.repo_root,
        source_revision=str(args.source_revision),
        isolate_subprocesses=not bool(args.in_process),
        timeout_seconds=float(args.timeout),
    )
    if args.output is not None:
        try:
            write_json_output(args.output, receipt, overwrite=bool(args.overwrite))
        except FileExistsError as exc:
            print(str(exc), file=sys.stderr)
            return 1
    summary = {
        "status": receipt["status"],
        "total_mutants": receipt["total_mutants"],
        "killed": receipt["killed"],
        "survived": receipt["survived"],
        "errored": receipt["errored"],
        "all_killed": receipt["all_killed"],
        "all_bytes_unchanged": receipt["all_bytes_unchanged"],
        "total_elapsed_ms": receipt["total_elapsed_ms"],
        "promotes_a05": receipt["promotes_a05"],
        "promotes_milestones": receipt["promotes_milestones"],
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if receipt["all_killed"] and receipt["all_bytes_unchanged"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
