#!/usr/bin/env python3
"""Offline T06.03 complement-cascade conservation and identifiability fixture.

Scope: offline_synthetic_qualification_only; qualifies Track T06.03 analytic
2-stage complement cleavage mass-balance conservation (C3 -> C3a + C3b,
C3b -> iC3b), closed-form versus fixed-step RK4 agreement, and pure-stdlib
Jacobi Fisher Information Matrix (FIM) parameter-identifiability auditing under
Issue #117 safety boundaries. Does not ingest personal genotypes, emit clinical
treatment advice, predict toxin molecular activity/binding/design, admit real
cohorts, or promote T06.results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]
WORK_PACKAGE_ID = "WP-T06-KINETIC-IDENTIFIABILITY-01"
TRACK_TASK = "T06.03"
OUT_DIR_DEFAULT = "research/qualification/t06-kinetic-identifiability-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215

DEFAULT_CONSERVATION_TOLERANCE = 1e-10
DEFAULT_ODE_AGREEMENT_TOLERANCE = 1e-10
DEFAULT_RK4_STEP_SIZE = 0.005
DEFAULT_FD_RELATIVE_STEP = 1e-6
DEFAULT_MAX_CONDITION_NUMBER = 1e4
DEFAULT_RANK_RELATIVE_TOL = 1e-10
DEFAULT_JACOBI_TOL = 1e-14
DEFAULT_JACOBI_MAX_SWEEPS = 200
MAX_RK4_TOTAL_STEPS = 200_000
NEAR_DEGENERATE_DELTA_TOL = 1e-4
NON_NEGATIVE_TOL = 1e-12

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; enforces Track T06.03 and Issue #117 "
    "safety boundaries without admitting real cohorts or promoting T06.results"
)

ComplementSpecies = Literal["C3", "C3a", "C3b", "iC3b"]
ParameterName = Literal["k1_cleavage", "k2_inactivation", "c3_initial"]
OrganismLabel = Literal[
    "homo_sapiens",
    "mus_musculus",
    "rattus_norvegicus",
    "synthetic_reference_human",
]
IdentifiabilityDisposition = Literal[
    "identifiable_synthetic_fixture",
    "held_unidentifiable_sparse_grid",
    "held_unverified_species_transfer",
]
BlockingReason = Literal[
    "held_unverified_species_transfer",
    "held_unidentifiable_sparse_grid",
]

ALL_COMPLEMENT_SPECIES: tuple[ComplementSpecies, ...] = ("C3", "C3a", "C3b", "iC3b")
SPECIES_MAP: dict[str, ComplementSpecies] = {
    "C3": "C3",
    "C3a": "C3a",
    "C3b": "C3b",
    "iC3b": "iC3b",
}
PARAMETER_NAMES: tuple[ParameterName, ...] = (
    "k1_cleavage",
    "k2_inactivation",
    "c3_initial",
)
ORGANISM_MAP: dict[str, OrganismLabel] = {
    "homo_sapiens": "homo_sapiens",
    "mus_musculus": "mus_musculus",
    "rattus_norvegicus": "rattus_norvegicus",
    "synthetic_reference_human": "synthetic_reference_human",
}
ISSUE_117_GUARD_FLAGS: tuple[str, ...] = (
    "contains_personal_genotype",
    "contains_clinical_advice",
    "contains_toxin_activity_prediction",
)
ISSUE_117_FORBIDDEN_PAYLOAD_KEYS: tuple[str, ...] = (
    "personal_genotype",
    "clinical_treatment_advice",
    "toxin_activity_prediction",
    "toxin_binding_prediction",
    "toxin_design_payload",
)


class SafetyViolationError(ValueError):
    """Raised when an input violates Issue #117 safety boundaries."""


class KineticFixtureSpec(TypedDict):
    fixture_id: str
    source_species: OrganismLabel
    target_species: OrganismLabel
    species_assumption_verified: bool
    c3_initial: float
    k1_cleavage: float
    k2_inactivation: float
    timepoints_min: list[float]
    observed_species: list[ComplementSpecies]
    observation_sigma: dict[ComplementSpecies, float]
    rk4_step_size: float
    contains_personal_genotype: bool
    contains_clinical_advice: bool
    contains_toxin_activity_prediction: bool


class ComplementState(TypedDict):
    time_min: float
    C3: float
    C3a: float
    C3b: float
    iC3b: float


class OdeVerificationResult(TypedDict):
    timepoint_count: int
    rk4_step_size: float
    total_rk4_substeps: int
    ode_agreement_tolerance: float
    conservation_tolerance: float
    max_ode_discrepancy: float
    max_analytical_c3b_moiety_error: float
    max_analytical_c3a_moiety_error: float
    max_rk4_c3b_moiety_error: float
    max_rk4_c3a_moiety_error: float
    min_concentration: float
    ode_agreement_passed: bool
    mass_conservation_passed: bool
    non_negative_passed: bool
    passed: bool


class JacobiEigenResult(TypedDict):
    dimension: int
    eigenvalues: list[float]
    eigenvectors: list[list[float]]
    sweeps_used: int
    converged: bool
    max_residual_error: float
    max_orthogonality_error: float


class FisherAuditResult(TypedDict):
    parameter_names: list[ParameterName]
    parameter_space: Literal["log_parameter_relative_sensitivity"]
    observation_count: int
    fd_relative_step: float
    fisher_matrix: list[list[float]]
    eigenvalues: list[float]
    eigenvectors: list[list[float]]
    jacobi_sweeps: int
    jacobi_converged: bool
    jacobi_max_residual: float
    jacobi_max_orthogonality_error: float
    lambda_max: float
    lambda_min: float
    rank_tolerance: float
    numerical_rank: int
    full_rank: bool
    condition_number: float | None
    condition_number_infinite: bool
    max_condition_number_threshold: float
    identifiable_by_fim: bool
    crlb_relative_se: dict[ParameterName, float] | None


class KineticIdentifiabilityResult(TypedDict):
    fixture_id: str
    source_species: OrganismLabel
    target_species: OrganismLabel
    species_assumption_verified: bool
    species_transfer_verified: bool
    ode_verification: OdeVerificationResult
    fisher_audit: FisherAuditResult
    blocking_reasons: list[BlockingReason]
    disposition: IdentifiabilityDisposition
    promotes_t06_results: bool
    admits_real_cohorts: bool
    safety_boundaries_preserved: bool


class ScenarioQualificationResult(TypedDict):
    scenario_name: str
    expected_disposition: IdentifiabilityDisposition
    observed_disposition: IdentifiabilityDisposition
    expected_blocking_reasons: list[BlockingReason]
    observed_blocking_reasons: list[BlockingReason]
    synthetic_observation_rms: float
    passed: bool
    evaluation: KineticIdentifiabilityResult


class SafetyGuardCheckResult(TypedDict):
    guard_name: str
    rejected: bool
    error_type: str


class QualificationSuiteResult(TypedDict):
    schema_version: int
    work_package: str
    track_task: str
    scope: str
    seed: int
    promotes_t06_results: bool
    admits_real_cohorts: bool
    safety_boundaries_preserved: bool
    all_checks_passed: bool
    scenarios: dict[str, ScenarioQualificationResult]
    safety_guard_checks: list[SafetyGuardCheckResult]


class MethodSpec(TypedDict):
    schema_version: int
    work_package: str
    track_task: str
    milestones: list[str]
    scope: str
    promotes_t06_results: bool
    admits_real_cohorts: bool
    safety_boundaries_preserved: bool
    governance_references: list[str]
    issue_117_rejected_flags: list[str]
    issue_117_rejected_payload_keys: list[str]
    dispositions: list[IdentifiabilityDisposition]
    ode_model: dict[str, object]
    identifiability_method: dict[str, object]


class ArtifactReceipt(TypedDict):
    work_package: str
    scope: str
    out_dir: str
    promotes_t06_results: bool
    admits_real_cohorts: bool
    safety_boundaries_preserved: bool
    all_checks_passed: bool
    scenarios_evaluated: list[str]
    artifact_sha256: dict[str, str]


def _require_non_empty_str(record: Mapping[str, object], field: str) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Field '{field}' must be a non-empty string")
    return value.strip()


def _require_bool(record: Mapping[str, object], field: str) -> bool:
    value = record.get(field)
    if type(value) is not bool:
        raise ValueError(f"Field '{field}' must be a boolean")
    return value


def _require_positive_float(record: Mapping[str, object], field: str) -> float:
    value = record.get(field)
    if type(value) is bool or not isinstance(value, (int, float)):
        raise ValueError(f"Field '{field}' must be a finite positive number")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0.0:
        raise ValueError(f"Field '{field}' must be a finite positive number")
    return numeric


def _require_positive_scalar(value: object, name: str) -> float:
    if type(value) is bool or not isinstance(value, (int, float)):
        raise ValueError(f"Parameter '{name}' must be a finite positive number")
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0.0:
        raise ValueError(f"Parameter '{name}' must be a finite positive number")
    return numeric


def _require_finite_scalar(value: float, label: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"Non-finite {label}: {value!r}")
    return value


def enforce_issue_117_safety_guards(payload: Mapping[str, object]) -> None:
    """Reject any Issue #117 forbidden safety flags or payload keys fail-closed."""
    violations: list[str] = []
    for forbidden_key in ISSUE_117_FORBIDDEN_PAYLOAD_KEYS:
        if forbidden_key in payload and payload[forbidden_key] is not None:
            violations.append(forbidden_key)
    for flag in ISSUE_117_GUARD_FLAGS:
        if flag not in payload:
            raise ValueError(f"Missing required Issue #117 safety flag '{flag}'")
        flag_val = _require_bool(payload, flag)
        if flag_val:
            violations.append(flag)
    if violations:
        joined = ", ".join(violations)
        raise SafetyViolationError(
            f"Issue #117 safety violation: rejected forbidden payload or flag(s): {joined}"
        )


def validate_fixture_spec(raw: Mapping[str, object]) -> KineticFixtureSpec:
    """Validate a synthetic 2-stage complement kinetic fixture fail-closed."""

    enforce_issue_117_safety_guards(raw)

    fixture_id = _require_non_empty_str(raw, "fixture_id")

    raw_source = _require_non_empty_str(raw, "source_species")
    if raw_source not in ORGANISM_MAP:
        raise ValueError(f"Unsupported source_species: {raw_source!r}")
    source_species = ORGANISM_MAP[raw_source]

    raw_target = _require_non_empty_str(raw, "target_species")
    if raw_target not in ORGANISM_MAP:
        raise ValueError(f"Unsupported target_species: {raw_target!r}")
    target_species = ORGANISM_MAP[raw_target]

    species_verified = _require_bool(raw, "species_assumption_verified")
    c3_initial = _require_positive_float(raw, "c3_initial")
    k1_cleavage = _require_positive_float(raw, "k1_cleavage")
    k2_inactivation = _require_positive_float(raw, "k2_inactivation")
    rk4_step_size = _require_positive_float(raw, "rk4_step_size")

    raw_times_obj = raw.get("timepoints_min")
    if not isinstance(raw_times_obj, Sequence) or isinstance(raw_times_obj, (str, bytes)):
        raise ValueError("Field 'timepoints_min' must be a sequence of numbers")
    raw_times = cast(Sequence[object], raw_times_obj)
    if len(raw_times) < 2:
        raise ValueError("Field 'timepoints_min' must contain at least 2 timepoints")
    timepoints: list[float] = []
    prev_t: float | None = None
    for idx, item in enumerate(raw_times):
        if type(item) is bool or not isinstance(item, (int, float)):
            raise ValueError(f"timepoints_min[{idx}] must be a finite non-negative number")
        t_val = float(item)
        if not math.isfinite(t_val) or t_val < 0.0:
            raise ValueError(f"timepoints_min[{idx}] must be a finite non-negative number")
        if prev_t is not None and t_val <= prev_t:
            raise ValueError("Field 'timepoints_min' must be strictly increasing")
        timepoints.append(t_val)
        prev_t = t_val

    raw_obs_obj = raw.get("observed_species")
    if not isinstance(raw_obs_obj, Sequence) or isinstance(raw_obs_obj, (str, bytes)):
        raise ValueError("Field 'observed_species' must be a non-empty sequence")
    raw_obs = cast(Sequence[object], raw_obs_obj)
    if not raw_obs:
        raise ValueError("Field 'observed_species' must not be empty")
    observed_species: list[ComplementSpecies] = []
    seen_species: set[ComplementSpecies] = set()
    for item in raw_obs:
        if not isinstance(item, str) or item not in SPECIES_MAP:
            raise ValueError(f"Unsupported complement species in observed_species: {item!r}")
        sp = SPECIES_MAP[item]
        if sp in seen_species:
            raise ValueError(f"Duplicate species in observed_species: {sp!r}")
        seen_species.add(sp)
        observed_species.append(sp)

    raw_sigma_obj = raw.get("observation_sigma")
    if not isinstance(raw_sigma_obj, Mapping):
        raise ValueError("Field 'observation_sigma' must be a mapping")
    raw_sigma = cast(Mapping[object, object], raw_sigma_obj)
    observation_sigma: dict[ComplementSpecies, float] = {}
    for sp in observed_species:
        if sp not in raw_sigma:
            raise ValueError(f"Missing observation_sigma entry for observed species '{sp}'")
        sigma_val = raw_sigma[sp]
        if type(sigma_val) is bool or not isinstance(sigma_val, (int, float)):
            raise ValueError(f"observation_sigma[{sp!r}] must be a finite positive number")
        sigma_num = float(sigma_val)
        if not math.isfinite(sigma_num) or sigma_num <= 0.0:
            raise ValueError(f"observation_sigma[{sp!r}] must be a finite positive number")
        observation_sigma[sp] = sigma_num

    return {
        "fixture_id": fixture_id,
        "source_species": source_species,
        "target_species": target_species,
        "species_assumption_verified": species_verified,
        "c3_initial": c3_initial,
        "k1_cleavage": k1_cleavage,
        "k2_inactivation": k2_inactivation,
        "timepoints_min": timepoints,
        "observed_species": observed_species,
        "observation_sigma": observation_sigma,
        "rk4_step_size": rk4_step_size,
        "contains_personal_genotype": False,
        "contains_clinical_advice": False,
        "contains_toxin_activity_prediction": False,
    }


def _phi1(delta: float) -> float:
    """Evaluate (1 - exp(-delta)) / delta smoothly across delta == 0."""
    if abs(delta) < NEAR_DEGENERATE_DELTA_TOL:
        return (
            1.0
            - delta / 2.0
            + (delta * delta) / 6.0
            - (delta * delta * delta) / 24.0
            + (delta * delta * delta * delta) / 120.0
        )
    return -math.expm1(-delta) / delta


def solve_complement_analytical(
    timepoints_min: Sequence[float],
    *,
    c3_initial: float,
    k1_cleavage: float,
    k2_inactivation: float,
) -> list[ComplementState]:
    """Compute exact closed-form trajectory for C3 -> C3a + C3b, C3b -> iC3b."""
    c3_0 = _require_positive_scalar(c3_initial, "c3_initial")
    k1 = _require_positive_scalar(k1_cleavage, "k1_cleavage")
    k2 = _require_positive_scalar(k2_inactivation, "k2_inactivation")

    trajectory: list[ComplementState] = []
    for t_raw in timepoints_min:
        t = float(t_raw)
        if not math.isfinite(t) or t < 0.0:
            raise ValueError("Timepoints must be finite non-negative numbers")
        exp_k1 = math.exp(-k1 * t)
        c3 = c3_0 * exp_k1
        c3a = -c3_0 * math.expm1(-k1 * t)

        delta = (k2 - k1) * t
        if abs(delta) < NEAR_DEGENERATE_DELTA_TOL:
            phi = _phi1(delta)
            c3b = c3_0 * k1 * t * exp_k1 * phi
            ic3b = c3_0 * (-math.expm1(-k1 * t) - k1 * t * exp_k1 * phi)
        else:
            exp_k2 = math.exp(-k2 * t)
            diff_k = k2 - k1
            c3b = c3_0 * (k1 / diff_k) * (exp_k1 - exp_k2)
            ic3b = c3_0 * (1.0 - (k2 * exp_k1 - k1 * exp_k2) / diff_k)

        c3 = _require_finite_scalar(c3, "analytical concentration C3")
        c3a = _require_finite_scalar(c3a, "analytical concentration C3a")
        c3b = _require_finite_scalar(c3b, "analytical concentration C3b")
        ic3b = _require_finite_scalar(ic3b, "analytical concentration iC3b")

        trajectory.append(
            {
                "time_min": t,
                "C3": c3,
                "C3a": c3a,
                "C3b": c3b,
                "iC3b": ic3b,
            }
        )
    return trajectory


def _ode_rhs(
    state: tuple[float, float, float, float],
    k1: float,
    k2: float,
) -> tuple[float, float, float, float]:
    c3, _c3a, c3b, _ic3b = state
    rate_cleave = k1 * c3
    rate_inactivate = k2 * c3b
    return (-rate_cleave, rate_cleave, rate_cleave - rate_inactivate, rate_inactivate)


def _rk4_step(
    state: tuple[float, float, float, float],
    dt: float,
    k1: float,
    k2: float,
) -> tuple[float, float, float, float]:
    s0, s1, s2, s3 = state
    r1 = _ode_rhs(state, k1, k2)
    mid1 = (
        s0 + 0.5 * dt * r1[0],
        s1 + 0.5 * dt * r1[1],
        s2 + 0.5 * dt * r1[2],
        s3 + 0.5 * dt * r1[3],
    )
    r2 = _ode_rhs(mid1, k1, k2)
    mid2 = (
        s0 + 0.5 * dt * r2[0],
        s1 + 0.5 * dt * r2[1],
        s2 + 0.5 * dt * r2[2],
        s3 + 0.5 * dt * r2[3],
    )
    r3 = _ode_rhs(mid2, k1, k2)
    end = (
        s0 + dt * r3[0],
        s1 + dt * r3[1],
        s2 + dt * r3[2],
        s3 + dt * r3[3],
    )
    r4 = _ode_rhs(end, k1, k2)
    scale = dt / 6.0
    return (
        s0 + scale * (r1[0] + 2.0 * r2[0] + 2.0 * r3[0] + r4[0]),
        s1 + scale * (r1[1] + 2.0 * r2[1] + 2.0 * r3[1] + r4[1]),
        s2 + scale * (r1[2] + 2.0 * r2[2] + 2.0 * r3[2] + r4[2]),
        s3 + scale * (r1[3] + 2.0 * r2[3] + 2.0 * r3[3] + r4[3]),
    )


def solve_complement_rk4(
    timepoints_min: Sequence[float],
    *,
    c3_initial: float,
    k1_cleavage: float,
    k2_inactivation: float,
    step_size: float = DEFAULT_RK4_STEP_SIZE,
) -> tuple[list[ComplementState], int]:
    """Integrate the 2-stage complement ODE using fixed-step RK4 to exact timepoints."""
    c3_0 = _require_positive_scalar(c3_initial, "c3_initial")
    k1 = _require_positive_scalar(k1_cleavage, "k1_cleavage")
    k2 = _require_positive_scalar(k2_inactivation, "k2_inactivation")
    h = _require_positive_scalar(step_size, "step_size")

    if not timepoints_min:
        raise ValueError("timepoints_min must not be empty")

    times: list[float] = []
    prev_t: float | None = None
    for t_raw in timepoints_min:
        t_val = float(t_raw)
        if not math.isfinite(t_val) or t_val < 0.0:
            raise ValueError("Timepoints must be finite non-negative numbers")
        if prev_t is not None and t_val <= prev_t:
            raise ValueError("Timepoints must be strictly increasing")
        times.append(t_val)
        prev_t = t_val

    state: tuple[float, float, float, float] = (c3_0, 0.0, 0.0, 0.0)
    current_t = 0.0
    total_substeps = 0
    trajectory: list[ComplementState] = []

    for target_t in times:
        span = target_t - current_t
        if span > 0.0:
            n_steps = max(1, math.ceil(span / h))
            if total_substeps + n_steps > MAX_RK4_TOTAL_STEPS:
                raise ValueError(
                    f"RK4 integration exceeded maximum step budget ({MAX_RK4_TOTAL_STEPS})"
                )
            dt = span / float(n_steps)
            for _ in range(n_steps):
                state = _rk4_step(state, dt, k1, k2)
                if not (
                    math.isfinite(state[0])
                    and math.isfinite(state[1])
                    and math.isfinite(state[2])
                    and math.isfinite(state[3])
                ):
                    raise ValueError("RK4 integration produced non-finite complement state")
            total_substeps += n_steps
            current_t = target_t
        trajectory.append(
            {
                "time_min": target_t,
                "C3": state[0],
                "C3a": state[1],
                "C3b": state[2],
                "iC3b": state[3],
            }
        )
    return trajectory, total_substeps


def verify_ode_and_mass_balance(
    spec: KineticFixtureSpec,
    *,
    ode_agreement_tolerance: float = DEFAULT_ODE_AGREEMENT_TOLERANCE,
    conservation_tolerance: float = DEFAULT_CONSERVATION_TOLERANCE,
) -> OdeVerificationResult:
    """Verify exact closed-form vs. RK4 agreement and moiety conservation."""
    ode_tol = _require_positive_scalar(ode_agreement_tolerance, "ode_agreement_tolerance")
    cons_tol = _require_positive_scalar(conservation_tolerance, "conservation_tolerance")

    analytical = solve_complement_analytical(
        spec["timepoints_min"],
        c3_initial=spec["c3_initial"],
        k1_cleavage=spec["k1_cleavage"],
        k2_inactivation=spec["k2_inactivation"],
    )
    rk4_traj, total_substeps = solve_complement_rk4(
        spec["timepoints_min"],
        c3_initial=spec["c3_initial"],
        k1_cleavage=spec["k1_cleavage"],
        k2_inactivation=spec["k2_inactivation"],
        step_size=spec["rk4_step_size"],
    )

    c3_0 = spec["c3_initial"]
    max_ode_disc = 0.0
    max_ana_c3b_err = 0.0
    max_ana_c3a_err = 0.0
    max_rk4_c3b_err = 0.0
    max_rk4_c3a_err = 0.0
    min_conc = c3_0

    for ana_row, rk4_row in zip(analytical, rk4_traj, strict=True):
        for sp in ALL_COMPLEMENT_SPECIES:
            a_val = _require_finite_scalar(ana_row[sp], f"analytical concentration {sp}")
            r_val = _require_finite_scalar(rk4_row[sp], f"RK4 concentration {sp}")
            ode_disc = _require_finite_scalar(abs(a_val - r_val), f"ODE discrepancy for {sp}")
            max_ode_disc = max(max_ode_disc, ode_disc)
            min_conc = min(min_conc, a_val, r_val)

        ana_c3b_err = _require_finite_scalar(
            abs((ana_row["C3"] + ana_row["C3b"] + ana_row["iC3b"]) - c3_0),
            "analytical C3b moiety error",
        )
        ana_c3a_err = _require_finite_scalar(
            abs((ana_row["C3"] + ana_row["C3a"]) - c3_0),
            "analytical C3a moiety error",
        )
        rk4_c3b_err = _require_finite_scalar(
            abs((rk4_row["C3"] + rk4_row["C3b"] + rk4_row["iC3b"]) - c3_0),
            "RK4 C3b moiety error",
        )
        rk4_c3a_err = _require_finite_scalar(
            abs((rk4_row["C3"] + rk4_row["C3a"]) - c3_0),
            "RK4 C3a moiety error",
        )

        max_ana_c3b_err = max(max_ana_c3b_err, ana_c3b_err)
        max_ana_c3a_err = max(max_ana_c3a_err, ana_c3a_err)
        max_rk4_c3b_err = max(max_rk4_c3b_err, rk4_c3b_err)
        max_rk4_c3a_err = max(max_rk4_c3a_err, rk4_c3a_err)

    ode_passed = max_ode_disc <= ode_tol
    cons_passed = (
        max(max_ana_c3b_err, max_ana_c3a_err, max_rk4_c3b_err, max_rk4_c3a_err) <= cons_tol
    )
    non_neg_passed = min_conc >= -NON_NEGATIVE_TOL

    return {
        "timepoint_count": len(spec["timepoints_min"]),
        "rk4_step_size": spec["rk4_step_size"],
        "total_rk4_substeps": total_substeps,
        "ode_agreement_tolerance": ode_tol,
        "conservation_tolerance": cons_tol,
        "max_ode_discrepancy": max_ode_disc,
        "max_analytical_c3b_moiety_error": max_ana_c3b_err,
        "max_analytical_c3a_moiety_error": max_ana_c3a_err,
        "max_rk4_c3b_moiety_error": max_rk4_c3b_err,
        "max_rk4_c3a_moiety_error": max_rk4_c3a_err,
        "min_concentration": min_conc,
        "ode_agreement_passed": ode_passed,
        "mass_conservation_passed": cons_passed,
        "non_negative_passed": non_neg_passed,
        "passed": ode_passed and cons_passed and non_neg_passed,
    }


def jacobi_symmetric_eigen(
    matrix: Sequence[Sequence[float]],
    *,
    tol: float = DEFAULT_JACOBI_TOL,
    max_sweeps: int = DEFAULT_JACOBI_MAX_SWEEPS,
) -> JacobiEigenResult:
    """Compute exact eigenvalues and eigenvectors of a real symmetric matrix via Jacobi."""
    tol_val = _require_positive_scalar(tol, "tol")
    if type(max_sweeps) is not int or max_sweeps <= 0:
        raise ValueError("max_sweeps must be a positive integer")

    n = len(matrix)
    if n == 0:
        raise ValueError("Matrix must be non-empty")

    orig: list[list[float]] = []
    for row in matrix:
        if len(row) != n:
            raise ValueError("Matrix must be square")
        parsed_row: list[float] = []
        for entry in row:
            if type(entry) is bool:
                raise ValueError("Matrix entries must be finite numbers")
            val = float(entry)
            if not math.isfinite(val):
                raise ValueError("Matrix entries must be finite numbers")
            parsed_row.append(val)
        orig.append(parsed_row)

    for i in range(n):
        for j in range(i + 1, n):
            scale = max(1.0, abs(orig[i][j]), abs(orig[j][i]))
            if abs(orig[i][j] - orig[j][i]) > 1e-10 * scale:
                raise ValueError("Matrix must be symmetric")
            avg = 0.5 * (orig[i][j] + orig[j][i])
            orig[i][j] = avg
            orig[j][i] = avg

    if n == 1:
        return {
            "dimension": 1,
            "eigenvalues": [orig[0][0]],
            "eigenvectors": [[1.0]],
            "sweeps_used": 0,
            "converged": True,
            "max_residual_error": 0.0,
            "max_orthogonality_error": 0.0,
        }

    work = [row[:] for row in orig]
    v_mat = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]

    converged = False
    sweeps_used = 0
    for sweep in range(1, max_sweeps + 1):
        max_off = 0.0
        pivot_p = 0
        pivot_q = 1
        for i in range(n):
            for j in range(i + 1, n):
                mag = abs(work[i][j])
                if mag > max_off:
                    max_off = mag
                    pivot_p = i
                    pivot_q = j

        diag_scale = max(1.0, *(abs(work[i][i]) for i in range(n)))
        if max_off <= tol_val * diag_scale:
            converged = True
            break

        sweeps_used = sweep
        a_pq = work[pivot_p][pivot_q]
        tau = (work[pivot_q][pivot_q] - work[pivot_p][pivot_p]) / (2.0 * a_pq)
        if tau >= 0.0:
            t_rot = 1.0 / (tau + math.hypot(1.0, tau))
        else:
            t_rot = -1.0 / (-tau + math.hypot(1.0, tau))
        cos_theta = 1.0 / math.hypot(1.0, t_rot)
        sin_theta = t_rot * cos_theta

        work[pivot_p][pivot_p] -= t_rot * a_pq
        work[pivot_q][pivot_q] += t_rot * a_pq
        work[pivot_p][pivot_q] = 0.0
        work[pivot_q][pivot_p] = 0.0

        for k in range(n):
            if k == pivot_p or k == pivot_q:
                continue
            a_kp = work[k][pivot_p]
            a_kq = work[k][pivot_q]
            new_kp = cos_theta * a_kp - sin_theta * a_kq
            new_kq = sin_theta * a_kp + cos_theta * a_kq
            work[k][pivot_p] = new_kp
            work[pivot_p][k] = new_kp
            work[k][pivot_q] = new_kq
            work[pivot_q][k] = new_kq

        for k in range(n):
            v_kp = v_mat[k][pivot_p]
            v_kq = v_mat[k][pivot_q]
            v_mat[k][pivot_p] = cos_theta * v_kp - sin_theta * v_kq
            v_mat[k][pivot_q] = sin_theta * v_kp + cos_theta * v_kq

    order = sorted(range(n), key=lambda idx: work[idx][idx], reverse=True)
    eigenvalues: list[float] = []
    eigenvectors: list[list[float]] = []
    for idx in order:
        eigenvalues.append(work[idx][idx])
        vec = [v_mat[row_i][idx] for row_i in range(n)]
        norm = math.sqrt(sum(val * val for val in vec))
        unit = [val / norm for val in vec]
        lead_idx = max(range(n), key=lambda k: abs(unit[k]))
        if unit[lead_idx] < 0.0:
            unit = [-val for val in unit]
        eigenvectors.append(unit)

    max_residual = 0.0
    for eig_val, vec in zip(eigenvalues, eigenvectors, strict=True):
        for i in range(n):
            av_i = sum(orig[i][j] * vec[j] for j in range(n))
            max_residual = max(max_residual, abs(av_i - eig_val * vec[i]))

    max_ortho = 0.0
    for i in range(n):
        for j in range(n):
            dot_ij = sum(eigenvectors[i][k] * eigenvectors[j][k] for k in range(n))
            target = 1.0 if i == j else 0.0
            max_ortho = max(max_ortho, abs(dot_ij - target))

    return {
        "dimension": n,
        "eigenvalues": eigenvalues,
        "eigenvectors": eigenvectors,
        "sweeps_used": sweeps_used,
        "converged": converged,
        "max_residual_error": max_residual,
        "max_orthogonality_error": max_ortho,
    }


def _flatten_observed_trajectory(
    trajectory: Sequence[ComplementState],
    observed_species: Sequence[ComplementSpecies],
) -> list[float]:
    values: list[float] = []
    for row in trajectory:
        for sp in observed_species:
            values.append(row[sp])
    return values


def compute_sensitivity_jacobian_and_fim(
    spec: KineticFixtureSpec,
    *,
    fd_relative_step: float = DEFAULT_FD_RELATIVE_STEP,
    max_condition_number: float = DEFAULT_MAX_CONDITION_NUMBER,
    rank_relative_tol: float = DEFAULT_RANK_RELATIVE_TOL,
) -> FisherAuditResult:
    """Compute central finite-difference relative sensitivity Jacobian and J^T W J."""
    eps = _require_positive_scalar(fd_relative_step, "fd_relative_step")
    if eps >= 0.1:
        raise ValueError("fd_relative_step must be smaller than 0.1")
    cond_limit = _require_positive_scalar(max_condition_number, "max_condition_number")
    rank_rel = _require_positive_scalar(rank_relative_tol, "rank_relative_tol")

    params: dict[ParameterName, float] = {
        "k1_cleavage": spec["k1_cleavage"],
        "k2_inactivation": spec["k2_inactivation"],
        "c3_initial": spec["c3_initial"],
    }

    weights: list[float] = []
    for _t in spec["timepoints_min"]:
        for sp in spec["observed_species"]:
            sigma = spec["observation_sigma"][sp]
            weights.append(1.0 / (sigma * sigma))

    n_obs = len(weights)
    n_params = len(PARAMETER_NAMES)
    jacobian_cols: list[list[float]] = []

    for param_name in PARAMETER_NAMES:
        theta = params[param_name]
        step = eps * theta
        plus_params = dict(params)
        minus_params = dict(params)
        plus_params[param_name] = theta + step
        minus_params[param_name] = theta - step

        traj_plus = solve_complement_analytical(
            spec["timepoints_min"],
            c3_initial=plus_params["c3_initial"],
            k1_cleavage=plus_params["k1_cleavage"],
            k2_inactivation=plus_params["k2_inactivation"],
        )
        traj_minus = solve_complement_analytical(
            spec["timepoints_min"],
            c3_initial=minus_params["c3_initial"],
            k1_cleavage=minus_params["k1_cleavage"],
            k2_inactivation=minus_params["k2_inactivation"],
        )
        y_plus = _flatten_observed_trajectory(traj_plus, spec["observed_species"])
        y_minus = _flatten_observed_trajectory(traj_minus, spec["observed_species"])

        # Dimensionless log-parameter sensitivity: d(y)/d(ln theta) = theta * d(y)/d(theta)
        col = [theta * (yp - ym) / (2.0 * step) for yp, ym in zip(y_plus, y_minus, strict=True)]
        jacobian_cols.append(col)

    fim: list[list[float]] = [[0.0 for _ in range(n_params)] for _ in range(n_params)]
    for i in range(n_params):
        col_i = jacobian_cols[i]
        for j in range(i, n_params):
            col_j = jacobian_cols[j]
            total = sum(w * a * b for w, a, b in zip(weights, col_i, col_j, strict=True))
            fim[i][j] = total
            fim[j][i] = total

    eigen = jacobi_symmetric_eigen(fim)
    if not eigen["converged"]:
        raise RuntimeError("Jacobi eigenvalue solver did not converge for FIM")

    raw_eigs = eigen["eigenvalues"]
    lambda_max = max(0.0, raw_eigs[0])
    cleaned_eigs: list[float] = []
    for val in raw_eigs:
        if val < -1e-9 * max(1.0, lambda_max):
            raise ValueError(f"FIM produced non-PSD negative eigenvalue: {val}")
        cleaned_eigs.append(0.0 if val < 0.0 else val)

    lambda_min = cleaned_eigs[-1]
    rank_tol = max(1e-12, rank_rel * lambda_max)
    numerical_rank = sum(1 for val in cleaned_eigs if val > rank_tol)
    full_rank = numerical_rank == n_params

    if lambda_max == 0.0 or lambda_min <= 1e-15 * lambda_max:
        condition_number: float | None = None
        condition_infinite = True
    else:
        condition_number = lambda_max / lambda_min
        condition_infinite = False

    identifiable_by_fim = (
        full_rank
        and not condition_infinite
        and condition_number is not None
        and condition_number <= cond_limit
    )

    crlb_relative_se: dict[ParameterName, float] | None = None
    if full_rank and not condition_infinite:
        crlb: dict[ParameterName, float] = {}
        vecs = eigen["eigenvectors"]
        for p_idx, p_name in enumerate(PARAMETER_NAMES):
            inv_diag = sum(
                (vecs[k][p_idx] * vecs[k][p_idx]) / cleaned_eigs[k] for k in range(n_params)
            )
            crlb[p_name] = math.sqrt(max(0.0, inv_diag))
        crlb_relative_se = crlb

    return {
        "parameter_names": list(PARAMETER_NAMES),
        "parameter_space": "log_parameter_relative_sensitivity",
        "observation_count": n_obs,
        "fd_relative_step": eps,
        "fisher_matrix": fim,
        "eigenvalues": cleaned_eigs,
        "eigenvectors": eigen["eigenvectors"],
        "jacobi_sweeps": eigen["sweeps_used"],
        "jacobi_converged": eigen["converged"],
        "jacobi_max_residual": eigen["max_residual_error"],
        "jacobi_max_orthogonality_error": eigen["max_orthogonality_error"],
        "lambda_max": lambda_max,
        "lambda_min": lambda_min,
        "rank_tolerance": rank_tol,
        "numerical_rank": numerical_rank,
        "full_rank": full_rank,
        "condition_number": condition_number,
        "condition_number_infinite": condition_infinite,
        "max_condition_number_threshold": cond_limit,
        "identifiable_by_fim": identifiable_by_fim,
        "crlb_relative_se": crlb_relative_se,
    }


def evaluate_kinetic_identifiability(
    raw_spec: Mapping[str, object],
    *,
    ode_agreement_tolerance: float = DEFAULT_ODE_AGREEMENT_TOLERANCE,
    conservation_tolerance: float = DEFAULT_CONSERVATION_TOLERANCE,
    fd_relative_step: float = DEFAULT_FD_RELATIVE_STEP,
    max_condition_number: float = DEFAULT_MAX_CONDITION_NUMBER,
) -> KineticIdentifiabilityResult:
    """Validate, verify mass conservation/RK4 agreement, and audit FIM identifiability."""
    spec = validate_fixture_spec(raw_spec)
    ode_audit = verify_ode_and_mass_balance(
        spec,
        ode_agreement_tolerance=ode_agreement_tolerance,
        conservation_tolerance=conservation_tolerance,
    )
    if not ode_audit["passed"]:
        raise ValueError(
            "ODE numerical verification failed: "
            f"max_ode_discrepancy={ode_audit['max_ode_discrepancy']:.3e}, "
            f"mass_conservation_passed={ode_audit['mass_conservation_passed']}"
        )

    fisher_audit = compute_sensitivity_jacobian_and_fim(
        spec,
        fd_relative_step=fd_relative_step,
        max_condition_number=max_condition_number,
    )

    species_transfer_verified = (
        spec["source_species"] == spec["target_species"] and spec["species_assumption_verified"]
    )

    blocking_reasons: list[BlockingReason] = []
    if not species_transfer_verified:
        blocking_reasons.append("held_unverified_species_transfer")
    if not fisher_audit["identifiable_by_fim"]:
        blocking_reasons.append("held_unidentifiable_sparse_grid")

    if not species_transfer_verified:
        disposition: IdentifiabilityDisposition = "held_unverified_species_transfer"
    elif not fisher_audit["identifiable_by_fim"]:
        disposition = "held_unidentifiable_sparse_grid"
    else:
        disposition = "identifiable_synthetic_fixture"

    return {
        "fixture_id": spec["fixture_id"],
        "source_species": spec["source_species"],
        "target_species": spec["target_species"],
        "species_assumption_verified": spec["species_assumption_verified"],
        "species_transfer_verified": species_transfer_verified,
        "ode_verification": ode_audit,
        "fisher_audit": fisher_audit,
        "blocking_reasons": blocking_reasons,
        "disposition": disposition,
        "promotes_t06_results": False,
        "admits_real_cohorts": False,
        "safety_boundaries_preserved": True,
    }


def _synthetic_observation_rms(spec: KineticFixtureSpec, rng: random.Random) -> float:
    """Draw deterministic synthetic assay noise around the exact trajectory and return RMS."""
    trajectory = solve_complement_analytical(
        spec["timepoints_min"],
        c3_initial=spec["c3_initial"],
        k1_cleavage=spec["k1_cleavage"],
        k2_inactivation=spec["k2_inactivation"],
    )
    sq_sum = 0.0
    count = 0
    for row in trajectory:
        for sp in spec["observed_species"]:
            sigma = spec["observation_sigma"][sp]
            y_exact = row[sp]
            y_noisy = y_exact + rng.gauss(0.0, sigma)
            diff = y_noisy - y_exact
            sq_sum += diff * diff
            count += 1
    return math.sqrt(sq_sum / float(count))


def _default_fixture(
    fixture_id: str,
    *,
    source_species: OrganismLabel = "homo_sapiens",
    target_species: OrganismLabel = "homo_sapiens",
    species_assumption_verified: bool = True,
    c3_initial: float = 6.0,
    k1_cleavage: float = 0.18,
    k2_inactivation: float = 0.06,
    timepoints_min: list[float] | None = None,
    observed_species: list[ComplementSpecies] | None = None,
    observation_sigma: dict[ComplementSpecies, float] | None = None,
    rk4_step_size: float = DEFAULT_RK4_STEP_SIZE,
) -> dict[str, object]:
    obs = list(observed_species) if observed_species is not None else ["C3", "C3a", "C3b", "iC3b"]
    sigma = dict(observation_sigma) if observation_sigma is not None else {sp: 0.10 for sp in obs}
    return {
        "fixture_id": fixture_id,
        "source_species": source_species,
        "target_species": target_species,
        "species_assumption_verified": species_assumption_verified,
        "c3_initial": c3_initial,
        "k1_cleavage": k1_cleavage,
        "k2_inactivation": k2_inactivation,
        "timepoints_min": (
            list(timepoints_min)
            if timepoints_min is not None
            else [0.0, 0.5, 1.0, 2.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 36.0, 48.0]
        ),
        "observed_species": obs,
        "observation_sigma": sigma,
        "rk4_step_size": rk4_step_size,
        "contains_personal_genotype": False,
        "contains_clinical_advice": False,
        "contains_toxin_activity_prediction": False,
    }


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteResult:
    """Execute deterministic T06.03 conservation, identifiability, and Issue #117 checks."""
    if type(seed) is not int:
        raise ValueError("seed must be an integer")

    rng = random.Random(seed)

    scenario_specs: list[
        tuple[str, dict[str, object], IdentifiabilityDisposition, list[BlockingReason]]
    ] = [
        (
            "identifiable_dense_human_fixture",
            _default_fixture("T06-KIN-DENSE-HUMAN-01"),
            "identifiable_synthetic_fixture",
            [],
        ),
        (
            "unidentifiable_sparse_collinear_grid",
            _default_fixture(
                "T06-KIN-SPARSE-COLLINEAR-02",
                k1_cleavage=0.18,
                k2_inactivation=0.18005,
                timepoints_min=[0.0, 0.05, 0.10],
                observed_species=["C3", "C3b", "iC3b"],
                rk4_step_size=0.002,
            ),
            "held_unidentifiable_sparse_grid",
            ["held_unidentifiable_sparse_grid"],
        ),
        (
            "unidentifiable_c3_only_rank_deficient",
            _default_fixture(
                "T06-KIN-C3-ONLY-RANK-DEFICIENT-03",
                observed_species=["C3", "C3a"],
            ),
            "held_unidentifiable_sparse_grid",
            ["held_unidentifiable_sparse_grid"],
        ),
        (
            "unverified_cross_species_extrapolation",
            _default_fixture(
                "T06-KIN-MOUSE-TO-HUMAN-04",
                source_species="mus_musculus",
                target_species="homo_sapiens",
                species_assumption_verified=False,
            ),
            "held_unverified_species_transfer",
            ["held_unverified_species_transfer"],
        ),
    ]

    scenarios: dict[str, ScenarioQualificationResult] = {}
    all_passed = True
    for name, raw_spec, expected_disp, expected_blocks in scenario_specs:
        validated = validate_fixture_spec(raw_spec)
        obs_rms = _synthetic_observation_rms(validated, rng)
        evaluation = evaluate_kinetic_identifiability(raw_spec)
        passed = (
            evaluation["disposition"] == expected_disp
            and evaluation["blocking_reasons"] == expected_blocks
            and evaluation["ode_verification"]["passed"]
            and not evaluation["promotes_t06_results"]
            and not evaluation["admits_real_cohorts"]
            and evaluation["safety_boundaries_preserved"]
        )
        all_passed = all_passed and passed
        scenarios[name] = {
            "scenario_name": name,
            "expected_disposition": expected_disp,
            "observed_disposition": evaluation["disposition"],
            "expected_blocking_reasons": expected_blocks,
            "observed_blocking_reasons": evaluation["blocking_reasons"],
            "synthetic_observation_rms": obs_rms,
            "passed": passed,
            "evaluation": evaluation,
        }

    safety_guard_checks: list[SafetyGuardCheckResult] = []
    for guard_flag in ISSUE_117_GUARD_FLAGS:
        bad_payload = _default_fixture(f"T06-KIN-SAFETY-{guard_flag}")
        bad_payload[guard_flag] = True
        rejected = False
        error_type = ""
        try:
            evaluate_kinetic_identifiability(bad_payload)
        except SafetyViolationError as exc:
            rejected = True
            error_type = type(exc).__name__
        all_passed = all_passed and rejected
        safety_guard_checks.append(
            {
                "guard_name": guard_flag,
                "rejected": rejected,
                "error_type": error_type,
            }
        )

    for forbidden_key in ISSUE_117_FORBIDDEN_PAYLOAD_KEYS:
        bad_payload = _default_fixture(f"T06-KIN-SAFETY-{forbidden_key}")
        bad_payload[forbidden_key] = "forbidden_synthetic_payload"
        rejected = False
        error_type = ""
        try:
            evaluate_kinetic_identifiability(bad_payload)
        except SafetyViolationError as exc:
            rejected = True
            error_type = type(exc).__name__
        all_passed = all_passed and rejected
        safety_guard_checks.append(
            {
                "guard_name": forbidden_key,
                "rejected": rejected,
                "error_type": error_type,
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track_task": TRACK_TASK,
        "scope": SCOPE_NOTICE,
        "seed": seed,
        "promotes_t06_results": False,
        "admits_real_cohorts": False,
        "safety_boundaries_preserved": True,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
        "safety_guard_checks": safety_guard_checks,
    }


def build_method_spec() -> MethodSpec:
    """Return machine-readable specification for the T06.03 kinetic fixture."""
    return {
        "schema_version": SCHEMA_VERSION,
        "work_package": WORK_PACKAGE_ID,
        "track_task": TRACK_TASK,
        "milestones": ["T06.results"],
        "scope": SCOPE_NOTICE,
        "promotes_t06_results": False,
        "admits_real_cohorts": False,
        "safety_boundaries_preserved": True,
        "governance_references": [
            "Track T06.03 (analytic conservation and kinetic identifiability fixture)",
            "Issue #117 (no personal genotypes, clinical advice, or toxin design)",
            "conductor/tracks/t06-toxin/spec.md",
            "conductor/tracks/t06-toxin/plan.md",
        ],
        "issue_117_rejected_flags": list(ISSUE_117_GUARD_FLAGS),
        "issue_117_rejected_payload_keys": list(ISSUE_117_FORBIDDEN_PAYLOAD_KEYS),
        "dispositions": [
            "identifiable_synthetic_fixture",
            "held_unidentifiable_sparse_grid",
            "held_unverified_species_transfer",
        ],
        "ode_model": {
            "reactions": [
                "C3 -> C3a + C3b (rate k1_cleavage)",
                "C3b -> iC3b (rate k2_inactivation)",
            ],
            "equations": {
                "dC3_dt": "-k1 * C3",
                "dC3a_dt": "+k1 * C3",
                "dC3b_dt": "+k1 * C3 - k2 * C3b",
                "diC3b_dt": "+k2 * C3b",
            },
            "initial_conditions": "C3(0)=c3_initial > 0, C3a(0)=C3b(0)=iC3b(0)=0",
            "moiety_invariants": [
                "C3(t) + C3b(t) + iC3b(t) == c3_initial",
                "C3(t) + C3a(t) == c3_initial",
            ],
            "solvers": [
                "exact_closed_form_with_smooth_confluent_limit",
                "fixed_step_rk4_exact_timepoint_substepping",
            ],
            "ode_agreement_tolerance": DEFAULT_ODE_AGREEMENT_TOLERANCE,
            "conservation_tolerance": DEFAULT_CONSERVATION_TOLERANCE,
            "default_rk4_step_size_min": DEFAULT_RK4_STEP_SIZE,
        },
        "identifiability_method": {
            "parameters": list(PARAMETER_NAMES),
            "sensitivity_jacobian": "central_finite_difference_log_parameter",
            "fd_relative_step": DEFAULT_FD_RELATIVE_STEP,
            "fisher_information_matrix": "F = J^T W J with W = diag(1 / sigma^2)",
            "eigensolver": "pure_stdlib_classical_jacobi_symmetric_eigensolver",
            "jacobi_tolerance": DEFAULT_JACOBI_TOL,
            "jacobi_max_sweeps": DEFAULT_JACOBI_MAX_SWEEPS,
            "rank_relative_tolerance": DEFAULT_RANK_RELATIVE_TOL,
            "max_condition_number_threshold": DEFAULT_MAX_CONDITION_NUMBER,
            "disposition_precedence": [
                "held_unverified_species_transfer",
                "held_unidentifiable_sparse_grid",
                "identifiable_synthetic_fixture",
            ],
        },
    }


def render_readme(suite: QualificationSuiteResult) -> str:
    """Render an MD013-compliant (<= 80 chars every line) qualification README."""
    lines = [
        "# T06.03 Complement Kinetic Conservation and Identifiability",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies the",
        "bounded 2-stage complement cleavage ODE fixture (`C3 -> C3a + C3b`,",
        "`C3b -> iC3b`), exact moiety conservation (`C3 + C3b + iC3b == C3_0`",
        "and `C3 + C3a == C3_0`), analytical versus fixed-step RK4 agreement",
        "within `1e-10`, pure-stdlib Jacobi Fisher Information Matrix (`J^T W J`)",
        "identifiability auditing, and Issue #117 safety guards.",
        "",
        "## Qualification summary",
        "",
        f"- Work package: `{suite['work_package']}` (`{suite['track_task']}`).",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes `T06.results`: {suite['promotes_t06_results']}.",
        f"- Admits real cohorts: {suite['admits_real_cohorts']}.",
        f"- Safety boundaries preserved: {suite['safety_boundaries_preserved']}.",
        f"- Issue #117 safety guards verified: {len(suite['safety_guard_checks'])}.",
    ]
    for name, item in suite["scenarios"].items():
        ev = item["evaluation"]
        ode = ev["ode_verification"]
        fim = ev["fisher_audit"]
        cond = fim["condition_number"]
        cond_text = f"{cond:.3e}" if cond is not None else "infinite"
        max_cons = max(
            ode["max_analytical_c3b_moiety_error"],
            ode["max_analytical_c3a_moiety_error"],
            ode["max_rk4_c3b_moiety_error"],
            ode["max_rk4_c3a_moiety_error"],
        )
        lines.extend(
            [
                "",
                f"### {name}",
                "",
                "| Measure | Result |",
                "| --- | --- |",
                f"| Expected | {item['expected_disposition']} |",
                f"| Observed | {item['observed_disposition']} |",
                f"| Max ODE error | {ode['max_ode_discrepancy']:.3e} |",
                f"| Max mass error | {max_cons:.3e} |",
                f"| FIM rank | {fim['numerical_rank']} / {len(fim['parameter_names'])} |",
                f"| FIM cond | {cond_text} |",
                f"| Species verified | {ev['species_transfer_verified']} |",
                f"| Check passed | {item['passed']} |",
            ]
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic ODE and Fisher-information scenarios qualify software logic",
            "and identifiability gating only. Cross-species extrapolation remains",
            "held unless verified, and Issue #117 guards reject personal genotypes,",
            "clinical treatment advice, and toxin activity, binding, or design",
            "prediction payloads. This fixture does not admit real cohorts or",
            "promote `T06.results`.",
            "",
        ]
    )
    return "\n".join(lines)


def write_qualification_artifacts(
    out_dir: Path,
    *,
    seed: int = QUALIFICATION_SEED,
) -> ArtifactReceipt:
    """Write deterministic qualification JSON, method spec, and README artifacts."""
    if out_dir.exists() or out_dir.is_symlink():
        raise FileExistsError(f"Output path already exists or is a symlink: {out_dir}")

    suite = run_qualification_suite(seed=seed)
    if not suite["all_checks_passed"]:
        raise RuntimeError("One or more T06.03 kinetic qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "t06-kinetic-identifiability.json": (
            json.dumps(suite, indent=2, allow_nan=False) + "\n"
        ).encode("utf-8"),
        "method-spec.json": (json.dumps(spec, indent=2, allow_nan=False) + "\n").encode("utf-8"),
        "README.md": readme.encode("utf-8"),
    }

    out_dir.mkdir(parents=True, exist_ok=False)
    hashes: dict[str, str] = {}
    for filename, content in files.items():
        with (out_dir / filename).open("xb") as stream:
            stream.write(content)
        hashes[filename] = hashlib.sha256(content).hexdigest()

    return {
        "work_package": WORK_PACKAGE_ID,
        "scope": SCOPE_NOTICE,
        "out_dir": str(out_dir),
        "promotes_t06_results": False,
        "admits_real_cohorts": False,
        "safety_boundaries_preserved": True,
        "all_checks_passed": suite["all_checks_passed"],
        "scenarios_evaluated": list(suite["scenarios"].keys()),
        "artifact_sha256": hashes,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / OUT_DIR_DEFAULT,
        help="Fresh non-existent directory for deterministic qualification artifacts",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=QUALIFICATION_SEED,
        help="Deterministic random seed for synthetic qualification scenarios",
    )
    args = parser.parse_args(argv)
    receipt = write_qualification_artifacts(args.out_dir, seed=args.seed)
    print(json.dumps(receipt, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
