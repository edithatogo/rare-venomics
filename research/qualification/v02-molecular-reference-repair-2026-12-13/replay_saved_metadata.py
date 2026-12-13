"""Reconcile the retained PR235 metadata with the exact accepted private comparison.

This does not reissue the old HTTP requests or reconstruct their raw bodies.
"""

import argparse
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--received-comparison", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    module_path = root / "scripts/v02_molecular_reference.py"
    module_raw = module_path.read_bytes()
    spec = importlib.util.spec_from_file_location("molecular_reference", module_path)
    module = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    historical = root / "research/qualification/v02-molecular-reference-2026-12-13"
    snapshot_path = historical / "morbakka-cubozoa-audit.json"
    snapshot_raw = snapshot_path.read_bytes()
    snapshot = json.loads(snapshot_raw)
    pins, inputs = module.load_received_morbakka_inventory(
        root, received_comparison=args.received_comparison
    )
    nuc = snapshot["ncbi_taxa"]["Morbakka"]["nuccore"]
    result = module.reconcile_morbakka_records(nuc["records"], nuc["total_count"], pins)
    if module_path.read_bytes() != module_raw:
        raise ValueError("Helper code changed during replay")
    for path, raw in (
        (snapshot_path, snapshot_raw),
        (historical / "provenance.json", (historical / "provenance.json").read_bytes()),
        (module_path, module_raw),
        (Path(__file__), Path(__file__).read_bytes()),
    ):
        inputs.append(module.input_identity(str(path.relative_to(root)), raw))
    report = {
        "schema_version": 2,
        "record_type": "saved_query_metadata_reconciliation",
        "executed_at_utc": datetime.now(UTC).isoformat(),
        "source_snapshot_head": "2a9bea495a5b042b39663416052ec7fa78d9837c",
        "fresh_http_requests": 0,
        "raw_http_bodies_available_in_snapshot": False,
        "inputs": inputs,
        "record_count": len(nuc["records"]),
        "reported_query_count": nuc["total_count"],
        "query": '"Morbakka"[Organism]',
        "database": "nuccore",
        **result,
        "limits": [
            "Expected lengths use the exact previously accepted source result, not this query.",
            "Count completeness is observed in saved metadata; original search ID bodies were not re-read.",
            "All16 accession/length matches are source QA, not16 independent animals.",
            "The cited chromosome8 identity, specimen/date context and clinical linkage remain unresolved.",
            "No sequence alignment, functional inference, clinical analysis or novelty claim.",
        ],
    }
    if args.output.exists():
        raise ValueError("Do not overwrite a retained reconciliation")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "pins": len(pins),
                "matched": sum(
                    x["matches_pin"] is True
                    for x in result["pinned_accession_reconciliation"].values()
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
