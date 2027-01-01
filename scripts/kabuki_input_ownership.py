"""Check the exact ownership of a public input qualification or package handoff."""

from collections.abc import Iterable
from typing import Any

from work_package_receiving_audit import ACTIVE_STATUSES, covers_path

T07 = "WP-T07-PERFORMANCE-RUST-01"
T08 = "WP-T08-MEDALLION-CONTRACTS-01"
RECORD = f"conductor/work-packages/{T07}.json"
ROUTE_PATHS = (
    ".github/workflows/kabuki-inputs-qualification.yml",
    ".github/workflows/kabuki-private-inputs.yml",
    "scripts/kabuki_enrichment_inputs.py",
    "scripts/kabuki_empirical_enrichment.py",
    "scripts/kabuki_hosted_runtime.py",
    "scripts/kabuki_enrichment_diagnostics.py",
    "scripts/performance_profile.py",
    "scripts/tests/replay_technical_array_repair.py",
    "scripts/tests/qualify_reference.R",
    "scripts/qualify_reference_inputs.py",
    "scripts/tests/test_qualify_reference_inputs.py",
    "scripts/acquisition_batch.py",
    "scripts/qualify_preprocessing.py",
    "scripts/qualify_limma.py",
    "scripts/bootstrap.py",
    "scripts/tests/test_kabuki_enrichment_diagnostics.py",
    "scripts/tests/test_kabuki_enrichment_resources.py",
    "scripts/tests/test_kabuki_enrichment_runtime.py",
    "scripts/tests/kabuki_enrichment_reference.R",
    "scripts/kabuki_input_ownership.py",
    "scripts/tests/test_kabuki_enrichment_inputs.py",
    "scripts/tests/test_kabuki_empirical_enrichment.py",
    "scripts/tests/test_kabuki_empirical_enrichment_processes.py",
    "scripts/tests/test_kabuki_input_ownership.py",
    "research/contracts/kabuki-enrichment-inputs-v1.json",
    "research/contracts/kabuki-enrichment-empirical-v1.json",
    "research/contracts/reactome-v98.json",
    "tools/sesame-rs/",
    "tools/hf-release/pyproject.toml",
    "tools/hf-release/uv.lock",
    "research/qualification/t07-empirical-consumer-2026-12-30/",
    "research/qualification/t07-private-input-route-2026-12-28/",
    "research/qualification/t07-supported-domain-2026-12-28/",
)
ASSURANCE = "WP-ASSURANCE-01"
PANEL = "WP-BIOMED-EMBEDDINGS-01"
VERIFICATION_PAIR = {".github/workflows/ci.yml", "scripts/hooks.py"}


def ownership(packages: Iterable[dict[str, Any]], paths: list[str]) -> dict[str, list[str]]:
    """Partition the complete change and keep both qualification contexts."""
    owners: dict[str, list[str]] = {T07: [], T08: []}
    handoff = RECORD in paths and not any(
        covers_path(scope, path) for path in paths for scope in ROUTE_PATHS
    )
    active = [
        (pkg["id"], [scope for w in pkg["writers"] for scope in w["paths"]])
        for pkg in packages
        if pkg["status"] in ACTIVE_STATUSES
    ]
    # T07 maintains several other package records. Both records must change
    # together under explicit T07 reservations to involve a sibling writer.
    records = {name for key, scopes in active if key == T07 for name in scopes if name in paths}
    for key, scopes in active:
        changed = [path for path in paths for scope in scopes if covers_path(scope, path)]
        if key not in (T07, T08) and not (handoff and RECORD in scopes):
            sibling = f"conductor/work-packages/{key}.json"
            if key not in (ASSURANCE, PANEL) or not {RECORD, sibling} <= records:
                continue
            if not changed or not set(changed) <= set(scopes):
                continue
            # With a route edit, Assurance can contribute only the two
            # verification pins together. It never receives the route.
            if not handoff and (key != ASSURANCE or set(changed) != VERIFICATION_PAIR):
                continue
        owners.setdefault(key, []).extend(changed)
    covered = [path for group in owners.values() for path in group]
    if not paths or sorted(covered) != paths or len(covered) != len(set(covered)):
        raise ValueError("Ownership partition must cover every changed path once")
    return owners
