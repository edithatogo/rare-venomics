#!/usr/bin/env python3
"""Offline T06 clinical susceptibility feasibility and PGx governance harness.

Scope: offline_synthetic_qualification_only; qualifies governance boundaries for
T06.pgx_benchmark and T06.clinical_susceptibility_feasibility under Issue #117
and the 11 December 2026 T06 species and exposure separation rules using Python
standard library only. Does not ingest personal genotypes, emit clinical advice,
predict toxin activity, admit cohorts, or promote T06 milestones.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = "research/qualification/t06-susceptibility-feasibility-2026-12-15"
SCHEMA_VERSION = 1
QUALIFICATION_SEED = 20261215
DEFAULT_ALPHA = 0.05
DEFAULT_VARIANTS_TESTED = 100
DEFAULT_TARGET_POWER = 0.80
DEFAULT_ASSUMED_ODDS_RATIO = 2.0
SQRT_TWO = math.sqrt(2.0)
NORMAL_QUANTILE_UPPER_BOUND = 38.0
NORMAL_QUANTILE_BISECTION_STEPS = 80
MAX_REPRESENTABLE_LOG_OR = 700.0

SCOPE_NOTICE = (
    "offline_synthetic_qualification_only; enforces Issue #117 and 11 December 2026 "
    "T06 boundaries without admitting clinical cohorts or promoting T06 milestones"
)

HostOrganism = Literal[
    "human_patient",
    "human_cell_line",
    "mouse_host",
    "venomous_animal_specimen",
]
ExposureClass = Literal[
    "toxic_envenomation",
    "venom_immunotherapy_allergy",
    "in_vitro_toxin_challenge",
]
SeparationBlockReason = Literal[
    "held_cross_species_pooling",
    "held_exposure_class_conflation",
    "held_unlinked_genotype_exposure_outcome",
    "held_non_patient_cohort",
]
FeasibilityDisposition = Literal[
    "held_confounded_or_unlinked",
    "held_underpowered",
    "admitted_feasibility_qualified",
]

HOST_ORGANISM_MAP: dict[str, HostOrganism] = {
    "human_patient": "human_patient",
    "human_cell_line": "human_cell_line",
    "mouse_host": "mouse_host",
    "venomous_animal_specimen": "venomous_animal_specimen",
}

EXPOSURE_CLASS_MAP: dict[str, ExposureClass] = {
    "toxic_envenomation": "toxic_envenomation",
    "venom_immunotherapy_allergy": "venom_immunotherapy_allergy",
    "in_vitro_toxin_challenge": "in_vitro_toxin_challenge",
}


class SafetyViolationError(ValueError):
    """Raised when a candidate study record violates Issue #117 safety boundaries."""


class StudyArmRecord(TypedDict):
    study_id: str
    arm_id: str
    host_organism: HostOrganism
    exposure_class: ExposureClass
    has_linked_genotype: bool
    has_linked_exposure: bool
    has_linked_clinical_outcome: bool
    n_cases: int
    n_controls: int
    minor_allele_frequency: float
    ancestry_strata_count: int
    batch_confounded: bool
    contains_personal_genotype: bool
    contains_clinical_advice: bool
    contains_toxin_activity_prediction: bool


class SeparationAuditResult(TypedDict):
    arm_count: int
    target_exposure_class: ExposureClass
    host_organisms: list[HostOrganism]
    exposure_classes: list[ExposureClass]
    all_human_patients: bool
    all_linked_genotype_exposure_outcome: bool
    blocking_reasons: list[SeparationBlockReason]
    separation_passed: bool
    safety_boundaries_preserved: bool


class SusceptibilityFeasibilityResult(TypedDict):
    arm_count: int
    total_cases: int
    total_controls: int
    weighted_minor_allele_frequency: float
    alpha: float
    n_variants_tested: int
    bonferroni_alpha: float
    target_power: float
    assumed_odds_ratio: float
    total_fisher_information: float
    log_or_se: float
    achieved_power: float
    minimum_detectable_log_or: float
    minimum_detectable_odds_ratio: float | None
    mdor_unrepresentable: bool
    max_ancestry_strata_count: int
    ancestry_adjustment_applied: bool
    any_batch_confounded: bool
    separation_audit: SeparationAuditResult
    identifiability_flags: list[str]
    identifiable: bool
    disposition: FeasibilityDisposition
    promotes_t06_milestones: bool
    safety_boundaries_preserved: bool


class ScenarioQualificationResult(TypedDict):
    scenario_name: str
    expected_disposition: FeasibilityDisposition
    observed_disposition: FeasibilityDisposition
    expected_blocking_reasons: list[str]
    observed_blocking_reasons: list[str]
    passed: bool
    evaluation: SusceptibilityFeasibilityResult


class SafetyGuardCheckResult(TypedDict):
    guard_field: str
    rejected: bool
    error_type: str


class QualificationSuiteResult(TypedDict):
    schema_version: int
    scope: str
    seed: int
    promotes_t06_milestones: bool
    safety_boundaries_preserved: bool
    admits_clinical_cohorts: bool
    all_checks_passed: bool
    scenarios: dict[str, ScenarioQualificationResult]
    safety_guard_checks: list[SafetyGuardCheckResult]


class MethodSpec(TypedDict):
    schema_version: int
    scope: str
    governance_references: list[str]
    allowed_host_organisms: list[HostOrganism]
    allowed_exposure_classes: list[ExposureClass]
    issue_117_rejected_flags: list[str]
    separation_blocking_reasons: list[SeparationBlockReason]
    feasibility_dispositions: list[FeasibilityDisposition]
    power_model: dict[str, object]
    promotes_t06_milestones: bool
    safety_boundaries_preserved: bool


class ArtifactReceipt(TypedDict):
    scope: str
    out_dir: str
    promotes_t06_milestones: bool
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


def _require_positive_int(record: Mapping[str, object], field: str) -> int:
    value = record.get(field)
    if type(value) is not int or value < 1:
        raise ValueError(f"Field '{field}' must be an integer >= 1")
    return value


def _require_minor_allele_frequency(record: Mapping[str, object]) -> float:
    value = record.get("minor_allele_frequency")
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError("Field 'minor_allele_frequency' must be a finite float in (0, 0.5]")
    maf = float(value)
    if not math.isfinite(maf) or maf <= 0.0 or maf > 0.5:
        raise ValueError("Field 'minor_allele_frequency' must be a finite float in (0, 0.5]")
    return maf


def _require_host_organism(record: Mapping[str, object]) -> HostOrganism:
    value = record.get("host_organism")
    if not isinstance(value, str) or value not in HOST_ORGANISM_MAP:
        raise ValueError(f"Invalid host_organism: {value!r}")
    return HOST_ORGANISM_MAP[value]


def _require_exposure_class(record: Mapping[str, object]) -> ExposureClass:
    value = record.get("exposure_class")
    if not isinstance(value, str) or value not in EXPOSURE_CLASS_MAP:
        raise ValueError(f"Invalid exposure_class: {value!r}")
    return EXPOSURE_CLASS_MAP[value]


def validate_study_arms(records: Sequence[Mapping[str, object]]) -> list[StudyArmRecord]:
    """Fail-closed validation of candidate T06 susceptibility/response study arms."""
    if not records:
        raise ValueError("At least one candidate study arm record is required")

    validated: list[StudyArmRecord] = []
    seen_keys: set[tuple[str, str]] = set()
    for record in records:
        study_id = _require_non_empty_str(record, "study_id")
        arm_id = _require_non_empty_str(record, "arm_id")
        key = (study_id, arm_id)
        if key in seen_keys:
            raise ValueError(f"Duplicate study/arm identifier: {study_id}/{arm_id}")
        seen_keys.add(key)

        contains_personal_genotype = _require_bool(record, "contains_personal_genotype")
        contains_clinical_advice = _require_bool(record, "contains_clinical_advice")
        contains_toxin_activity_prediction = _require_bool(
            record, "contains_toxin_activity_prediction"
        )
        violated_guards: list[str] = []
        if contains_personal_genotype:
            violated_guards.append("contains_personal_genotype")
        if contains_clinical_advice:
            violated_guards.append("contains_clinical_advice")
        if contains_toxin_activity_prediction:
            violated_guards.append("contains_toxin_activity_prediction")
        if violated_guards:
            joined = ", ".join(violated_guards)
            raise SafetyViolationError(
                f"Issue #117 safety violation in {study_id}/{arm_id}: {joined}"
            )

        validated.append(
            {
                "study_id": study_id,
                "arm_id": arm_id,
                "host_organism": _require_host_organism(record),
                "exposure_class": _require_exposure_class(record),
                "has_linked_genotype": _require_bool(record, "has_linked_genotype"),
                "has_linked_exposure": _require_bool(record, "has_linked_exposure"),
                "has_linked_clinical_outcome": _require_bool(record, "has_linked_clinical_outcome"),
                "n_cases": _require_positive_int(record, "n_cases"),
                "n_controls": _require_positive_int(record, "n_controls"),
                "minor_allele_frequency": _require_minor_allele_frequency(record),
                "ancestry_strata_count": _require_positive_int(record, "ancestry_strata_count"),
                "batch_confounded": _require_bool(record, "batch_confounded"),
                "contains_personal_genotype": False,
                "contains_clinical_advice": False,
                "contains_toxin_activity_prediction": False,
            }
        )
    return validated


def audit_species_and_exposure_separation(
    arms: Sequence[Mapping[str, object]],
    *,
    target_exposure_class: ExposureClass = "toxic_envenomation",
) -> SeparationAuditResult:
    """Enforce 11 December 2026 T06 species, cohort, linkage, and exposure boundaries."""
    if target_exposure_class not in EXPOSURE_CLASS_MAP:
        raise ValueError(f"Invalid target_exposure_class: {target_exposure_class!r}")
    validated = validate_study_arms(arms)

    host_organisms: list[HostOrganism] = sorted({arm["host_organism"] for arm in validated})
    exposure_classes: list[ExposureClass] = sorted({arm["exposure_class"] for arm in validated})
    all_human_patients = all(arm["host_organism"] == "human_patient" for arm in validated)
    all_linked = all(
        arm["has_linked_genotype"]
        and arm["has_linked_exposure"]
        and arm["has_linked_clinical_outcome"]
        for arm in validated
    )

    blocking_reasons: list[SeparationBlockReason] = []
    if len(host_organisms) > 1:
        blocking_reasons.append("held_cross_species_pooling")
    if not all_human_patients:
        blocking_reasons.append("held_non_patient_cohort")
    if len(exposure_classes) > 1 or any(
        exposure != target_exposure_class for exposure in exposure_classes
    ):
        blocking_reasons.append("held_exposure_class_conflation")
    if not all_linked:
        blocking_reasons.append("held_unlinked_genotype_exposure_outcome")

    return {
        "arm_count": len(validated),
        "target_exposure_class": target_exposure_class,
        "host_organisms": host_organisms,
        "exposure_classes": exposure_classes,
        "all_human_patients": all_human_patients,
        "all_linked_genotype_exposure_outcome": all_linked,
        "blocking_reasons": blocking_reasons,
        "separation_passed": len(blocking_reasons) == 0,
        "safety_boundaries_preserved": True,
    }


def standard_normal_cdf(z_score: float) -> float:
    """Compute exact standard normal cumulative distribution function via erfc."""
    if isinstance(z_score, bool) or not math.isfinite(z_score):
        raise ValueError("z_score must be a finite real number")
    return 0.5 * math.erfc(-float(z_score) / SQRT_TWO)


def standard_normal_quantile(probability: float) -> float:
    """Compute high-precision standard normal quantile via erfc bisection."""
    if (
        isinstance(probability, bool)
        or not math.isfinite(probability)
        or probability <= 0.0
        or probability >= 1.0
    ):
        raise ValueError("probability must be finite and strictly inside (0, 1)")
    prob = float(probability)
    if prob == 0.5:
        return 0.0
    if prob < 0.5:
        return -standard_normal_quantile(1.0 - prob)

    upper_tail = 1.0 - prob
    low = 0.0
    high = NORMAL_QUANTILE_UPPER_BOUND
    for _ in range(NORMAL_QUANTILE_BISECTION_STEPS):
        mid = 0.5 * (low + high)
        if 0.5 * math.erfc(mid / SQRT_TWO) > upper_tail:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


def evaluate_susceptibility_power_and_identifiability(
    arms: Sequence[Mapping[str, object]],
    *,
    alpha: float = DEFAULT_ALPHA,
    n_variants_tested: int = DEFAULT_VARIANTS_TESTED,
    target_power: float = DEFAULT_TARGET_POWER,
    assumed_odds_ratio: float = DEFAULT_ASSUMED_ODDS_RATIO,
    ancestry_adjustment_applied: bool = False,
) -> SusceptibilityFeasibilityResult:
    """Compute Bonferroni-adjusted allelic log-OR power, MDOR, and identifiability."""
    if isinstance(alpha, bool) or not math.isfinite(alpha) or alpha <= 0.0 or alpha >= 1.0:
        raise ValueError("alpha must be finite and strictly inside (0, 1)")
    if type(n_variants_tested) is not int or n_variants_tested < 1:
        raise ValueError("n_variants_tested must be an integer >= 1")
    if (
        isinstance(target_power, bool)
        or not math.isfinite(target_power)
        or target_power <= 0.0
        or target_power >= 1.0
    ):
        raise ValueError("target_power must be finite and strictly inside (0, 1)")
    if (
        isinstance(assumed_odds_ratio, bool)
        or not math.isfinite(assumed_odds_ratio)
        or assumed_odds_ratio <= 1.0
    ):
        raise ValueError("assumed_odds_ratio must be finite and strictly greater than 1.0")
    if type(ancestry_adjustment_applied) is not bool:
        raise ValueError("ancestry_adjustment_applied must be a boolean")

    bonferroni_alpha = float(alpha) / float(n_variants_tested)
    if target_power <= bonferroni_alpha:
        raise ValueError("target_power must exceed the Bonferroni-adjusted alpha threshold")

    validated = validate_study_arms(arms)
    separation_audit = audit_species_and_exposure_separation(validated)

    total_cases = sum(arm["n_cases"] for arm in validated)
    total_controls = sum(arm["n_controls"] for arm in validated)
    total_participants = total_cases + total_controls
    weighted_maf = sum(
        arm["minor_allele_frequency"] * (arm["n_cases"] + arm["n_controls"]) for arm in validated
    ) / float(total_participants)

    # Inverse-variance within-arm Fisher information under a diploid allelic model.
    total_fisher_information = sum(
        (2.0 * arm["minor_allele_frequency"] * (1.0 - arm["minor_allele_frequency"]))
        / (1.0 / float(arm["n_cases"]) + 1.0 / float(arm["n_controls"]))
        for arm in validated
    )
    log_or_se = 1.0 / math.sqrt(total_fisher_information)
    z_alpha = standard_normal_quantile(1.0 - bonferroni_alpha / 2.0)
    z_power = standard_normal_quantile(float(target_power))
    noncentrality = abs(math.log(float(assumed_odds_ratio))) / log_or_se
    achieved_power = standard_normal_cdf(noncentrality - z_alpha) + standard_normal_cdf(
        -noncentrality - z_alpha
    )
    minimum_detectable_log_or = (z_alpha + z_power) * log_or_se
    if (
        not math.isfinite(minimum_detectable_log_or)
        or minimum_detectable_log_or > MAX_REPRESENTABLE_LOG_OR
    ):
        minimum_detectable_odds_ratio: float | None = None
        mdor_unrepresentable = True
    else:
        minimum_detectable_odds_ratio = math.exp(minimum_detectable_log_or)
        mdor_unrepresentable = False

    max_ancestry_strata = max(arm["ancestry_strata_count"] for arm in validated)
    any_batch_confounded = any(arm["batch_confounded"] for arm in validated)
    identifiability_flags: list[str] = list(separation_audit["blocking_reasons"])
    if any_batch_confounded:
        identifiability_flags.append("held_batch_confounded")
    if max_ancestry_strata > 1 and not ancestry_adjustment_applied:
        identifiability_flags.append("held_unadjusted_population_stratification")

    identifiable = len(identifiability_flags) == 0
    if not identifiable:
        disposition: FeasibilityDisposition = "held_confounded_or_unlinked"
    elif mdor_unrepresentable or achieved_power < float(target_power):
        disposition = "held_underpowered"
    else:
        disposition = "admitted_feasibility_qualified"

    return {
        "arm_count": len(validated),
        "total_cases": total_cases,
        "total_controls": total_controls,
        "weighted_minor_allele_frequency": weighted_maf,
        "alpha": float(alpha),
        "n_variants_tested": n_variants_tested,
        "bonferroni_alpha": bonferroni_alpha,
        "target_power": float(target_power),
        "assumed_odds_ratio": float(assumed_odds_ratio),
        "total_fisher_information": total_fisher_information,
        "log_or_se": log_or_se,
        "achieved_power": achieved_power,
        "minimum_detectable_log_or": minimum_detectable_log_or,
        "minimum_detectable_odds_ratio": minimum_detectable_odds_ratio,
        "mdor_unrepresentable": mdor_unrepresentable,
        "max_ancestry_strata_count": max_ancestry_strata,
        "ancestry_adjustment_applied": ancestry_adjustment_applied,
        "any_batch_confounded": any_batch_confounded,
        "separation_audit": separation_audit,
        "identifiability_flags": identifiability_flags,
        "identifiable": identifiable,
        "disposition": disposition,
        "promotes_t06_milestones": False,
        "safety_boundaries_preserved": True,
    }


def _synthetic_arm(
    study_id: str,
    arm_id: str,
    *,
    host_organism: HostOrganism = "human_patient",
    exposure_class: ExposureClass = "toxic_envenomation",
    has_linked_genotype: bool = True,
    has_linked_exposure: bool = True,
    has_linked_clinical_outcome: bool = True,
    n_cases: int = 300,
    n_controls: int = 600,
    minor_allele_frequency: float = 0.20,
    ancestry_strata_count: int = 1,
    batch_confounded: bool = False,
    contains_personal_genotype: bool = False,
    contains_clinical_advice: bool = False,
    contains_toxin_activity_prediction: bool = False,
) -> StudyArmRecord:
    return {
        "study_id": study_id,
        "arm_id": arm_id,
        "host_organism": host_organism,
        "exposure_class": exposure_class,
        "has_linked_genotype": has_linked_genotype,
        "has_linked_exposure": has_linked_exposure,
        "has_linked_clinical_outcome": has_linked_clinical_outcome,
        "n_cases": n_cases,
        "n_controls": n_controls,
        "minor_allele_frequency": minor_allele_frequency,
        "ancestry_strata_count": ancestry_strata_count,
        "batch_confounded": batch_confounded,
        "contains_personal_genotype": contains_personal_genotype,
        "contains_clinical_advice": contains_clinical_advice,
        "contains_toxin_activity_prediction": contains_toxin_activity_prediction,
    }


def run_qualification_suite(seed: int = QUALIFICATION_SEED) -> QualificationSuiteResult:
    """Run deterministic offline synthetic qualification scenarios for T06 governance."""
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    rng = random.Random(seed)
    case_jitter = rng.randint(0, 20)
    control_jitter = rng.randint(0, 40)

    scenario_definitions: list[
        tuple[
            str,
            list[StudyArmRecord],
            FeasibilityDisposition,
            list[str],
            int,
            bool,
        ]
    ] = [
        (
            "qualified_linked_envenomation_cohort",
            [
                _synthetic_arm(
                    "SYN-T06-01",
                    "site_alpha",
                    n_cases=320 + case_jitter,
                    n_controls=640 + control_jitter,
                    minor_allele_frequency=0.22,
                    ancestry_strata_count=2,
                ),
                _synthetic_arm(
                    "SYN-T06-01",
                    "site_beta",
                    n_cases=280 + case_jitter,
                    n_controls=560 + control_jitter,
                    minor_allele_frequency=0.20,
                    ancestry_strata_count=2,
                ),
            ],
            "admitted_feasibility_qualified",
            [],
            50,
            True,
        ),
        (
            "underpowered_rare_envenomation_cohort",
            [
                _synthetic_arm(
                    "SYN-T06-02",
                    "rare_cohort",
                    n_cases=35 + (case_jitter % 5),
                    n_controls=70 + (control_jitter % 10),
                    minor_allele_frequency=0.10,
                    ancestry_strata_count=1,
                )
            ],
            "held_underpowered",
            [],
            100,
            False,
        ),
        (
            "cross_species_mouse_cell_venom_pool",
            [
                _synthetic_arm("SYN-T06-03", "patient_arm", host_organism="human_patient"),
                _synthetic_arm("SYN-T06-03", "mouse_arm", host_organism="mouse_host"),
                _synthetic_arm(
                    "SYN-T06-03",
                    "cell_line_arm",
                    host_organism="human_cell_line",
                    exposure_class="in_vitro_toxin_challenge",
                ),
                _synthetic_arm(
                    "SYN-T06-03",
                    "venom_specimen_arm",
                    host_organism="venomous_animal_specimen",
                ),
            ],
            "held_confounded_or_unlinked",
            [
                "held_cross_species_pooling",
                "held_non_patient_cohort",
                "held_exposure_class_conflation",
            ],
            50,
            False,
        ),
        (
            "vit_allergy_vs_envenomation_conflation",
            [
                _synthetic_arm(
                    "SYN-T06-04",
                    "envenomation_arm",
                    exposure_class="toxic_envenomation",
                ),
                _synthetic_arm(
                    "SYN-T06-04",
                    "vit_allergy_arm",
                    exposure_class="venom_immunotherapy_allergy",
                ),
            ],
            "held_confounded_or_unlinked",
            ["held_exposure_class_conflation"],
            50,
            False,
        ),
        (
            "unlinked_batch_and_strata_confounded",
            [
                _synthetic_arm(
                    "SYN-T06-05",
                    "unlinked_arm",
                    has_linked_genotype=True,
                    has_linked_exposure=False,
                    has_linked_clinical_outcome=True,
                    ancestry_strata_count=3,
                    batch_confounded=True,
                )
            ],
            "held_confounded_or_unlinked",
            [
                "held_unlinked_genotype_exposure_outcome",
                "held_batch_confounded",
                "held_unadjusted_population_stratification",
            ],
            50,
            False,
        ),
        (
            "sparse_rare_allele_unrepresentable_mdor",
            [
                _synthetic_arm(
                    "SYN-T06-06",
                    "ultra_rare_arm",
                    n_cases=10,
                    n_controls=20,
                    minor_allele_frequency=1e-6,
                    ancestry_strata_count=1,
                )
            ],
            "held_underpowered",
            [],
            100,
            False,
        ),
    ]

    scenarios: dict[str, ScenarioQualificationResult] = {}
    all_passed = True
    for (
        scenario_name,
        arms,
        expected_disposition,
        expected_reasons,
        n_variants_tested,
        ancestry_adjusted,
    ) in scenario_definitions:
        evaluation = evaluate_susceptibility_power_and_identifiability(
            arms,
            alpha=DEFAULT_ALPHA,
            n_variants_tested=n_variants_tested,
            target_power=DEFAULT_TARGET_POWER,
            assumed_odds_ratio=DEFAULT_ASSUMED_ODDS_RATIO,
            ancestry_adjustment_applied=ancestry_adjusted,
        )
        observed_reasons = evaluation["identifiability_flags"]
        passed = (
            evaluation["disposition"] == expected_disposition
            and observed_reasons == expected_reasons
            and evaluation["promotes_t06_milestones"] is False
            and evaluation["safety_boundaries_preserved"] is True
        )
        all_passed = all_passed and passed
        scenarios[scenario_name] = {
            "scenario_name": scenario_name,
            "expected_disposition": expected_disposition,
            "observed_disposition": evaluation["disposition"],
            "expected_blocking_reasons": expected_reasons,
            "observed_blocking_reasons": observed_reasons,
            "passed": passed,
            "evaluation": evaluation,
        }

    safety_guard_checks: list[SafetyGuardCheckResult] = []
    guard_cases: list[tuple[str, StudyArmRecord]] = [
        (
            "contains_personal_genotype",
            _synthetic_arm("SYN-SAFE-01", "g1", contains_personal_genotype=True),
        ),
        (
            "contains_clinical_advice",
            _synthetic_arm("SYN-SAFE-02", "g2", contains_clinical_advice=True),
        ),
        (
            "contains_toxin_activity_prediction",
            _synthetic_arm("SYN-SAFE-03", "g3", contains_toxin_activity_prediction=True),
        ),
    ]
    for guard_field, bad_arm in guard_cases:
        rejected = False
        error_type = "none"
        try:
            validate_study_arms([bad_arm])
        except SafetyViolationError as exc:
            rejected = True
            error_type = type(exc).__name__
        all_passed = all_passed and rejected
        safety_guard_checks.append(
            {
                "guard_field": guard_field,
                "rejected": rejected,
                "error_type": error_type,
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "seed": seed,
        "promotes_t06_milestones": False,
        "safety_boundaries_preserved": True,
        "admits_clinical_cohorts": False,
        "all_checks_passed": all_passed,
        "scenarios": scenarios,
        "safety_guard_checks": safety_guard_checks,
    }


def build_method_spec() -> MethodSpec:
    """Return machine-readable specification of the T06 feasibility harness."""
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": SCOPE_NOTICE,
        "governance_references": [
            "Issue #117 (upstream pharmacogenomics and clinical toxicogenomics boundaries)",
            "11 December 2026 T06 independent response and separation boundaries",
            "conductor/tracks/t06-toxin/spec.md",
            "conductor/tracks/t06-toxin/plan.md",
        ],
        "allowed_host_organisms": [
            "human_patient",
            "human_cell_line",
            "mouse_host",
            "venomous_animal_specimen",
        ],
        "allowed_exposure_classes": [
            "toxic_envenomation",
            "venom_immunotherapy_allergy",
            "in_vitro_toxin_challenge",
        ],
        "issue_117_rejected_flags": [
            "contains_personal_genotype",
            "contains_clinical_advice",
            "contains_toxin_activity_prediction",
        ],
        "separation_blocking_reasons": [
            "held_cross_species_pooling",
            "held_exposure_class_conflation",
            "held_unlinked_genotype_exposure_outcome",
            "held_non_patient_cohort",
        ],
        "feasibility_dispositions": [
            "held_confounded_or_unlinked",
            "held_underpowered",
            "admitted_feasibility_qualified",
        ],
        "power_model": {
            "family": "diploid_multiplicative_allelic_case_control_normal_approximation",
            "within_arm_information": "I_k = 2 * maf_k * (1 - maf_k) / (1 / n_cases_k + 1 / n_controls_k)",
            "pooled_log_or_se": "1 / sqrt(sum_k I_k)",
            "multiplicity_correction": "Bonferroni (alpha / n_variants_tested)",
            "mdor_formula": "exp(minimum_detectable_log_or) when <= 700.0 else None (unrepresentable)",
            "default_alpha": DEFAULT_ALPHA,
            "default_variants_tested": DEFAULT_VARIANTS_TESTED,
            "default_target_power": DEFAULT_TARGET_POWER,
            "default_assumed_odds_ratio": DEFAULT_ASSUMED_ODDS_RATIO,
        },
        "promotes_t06_milestones": False,
        "safety_boundaries_preserved": True,
    }


def render_readme(suite: QualificationSuiteResult) -> str:
    """Render an MD013-compliant (<= 80 chars prose) qualification summary README."""
    lines = [
        "# T06 Clinical Susceptibility Feasibility Qualification",
        "",
        "Scope: offline synthetic qualification only. This bundle verifies Issue",
        "#117 safety guards, 11 December 2026 species and exposure separation",
        "boundaries, and analytic case-control power and identifiability gates.",
        "It does not admit clinical cohorts or promote T06 milestones.",
        "",
        "## Qualification summary",
        "",
        f"- Seed: {suite['seed']}.",
        f"- All synthetic checks passed: {suite['all_checks_passed']}.",
        f"- Promotes T06 milestones: {suite['promotes_t06_milestones']}.",
        f"- Safety boundaries preserved: {suite['safety_boundaries_preserved']}.",
        "",
        "| Scenario | Disposition | Cases | Controls | Power | MDOR | Passed |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for name, item in suite["scenarios"].items():
        ev = item["evaluation"]
        mdor_value = ev["minimum_detectable_odds_ratio"]
        mdor_text = f"{mdor_value:.4f}" if mdor_value is not None else "unrepresentable"
        lines.append(
            f"| {name} | {item['observed_disposition']} | {ev['total_cases']} "
            f"| {ev['total_controls']} | {ev['achieved_power']:.4f} "
            f"| {mdor_text} | {item['passed']} |"
        )
    lines.extend(
        [
            "",
            "## Governance boundary",
            "",
            "Synthetic scenarios qualify code and boundary enforcement only. Mouse",
            "hosts, human cell lines, venomous-animal specimens, and venom",
            "immunotherapy or allergy studies remain segregated from human toxic",
            "envenomation susceptibility claims.",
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
        raise RuntimeError("One or more T06 susceptibility qualification checks failed")
    spec = build_method_spec()
    readme = render_readme(suite)

    files: dict[str, bytes] = {
        "t06-susceptibility-feasibility.json": (json.dumps(suite, indent=2) + "\n").encode("utf-8"),
        "method-spec.json": (json.dumps(spec, indent=2) + "\n").encode("utf-8"),
        "README.md": readme.encode("utf-8"),
    }

    out_dir.mkdir(parents=True, exist_ok=False)
    hashes: dict[str, str] = {}
    for filename, content in files.items():
        with (out_dir / filename).open("xb") as stream:
            stream.write(content)
        hashes[filename] = hashlib.sha256(content).hexdigest()

    return {
        "scope": SCOPE_NOTICE,
        "out_dir": str(out_dir),
        "promotes_t06_milestones": False,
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
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
