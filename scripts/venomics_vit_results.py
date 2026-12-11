"""Frozen finite-deposit paired whole-blood RMA summaries for GSE92866.

Separate venom allergy/immunotherapy endpoint. No RNA-seq transform, population
inference, composition adjustment or causal treatment interpretation.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import math
import re
import statistics
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
QUALIFIER = "research/qualification/venomics-designs-2026-12-11/t06/qualify_designs.py"
QUALIFIER_SHA256 = "7955a39f38b23e0fd1ec9d88433699aaa7d8f81cdc69391ab79f3a8a15328ebd"
RANK_SHA256 = "b9bbad7e63a77db15f498d73ea1cc3ecadfe8b654e2c7c140ec0b40f478d78d9"
SOURCE_PINS = {
    "GSE92866/GSE92866_series_matrix.txt.gz": (
        8675215,
        "cdc6ec7d12e65503bbf63dea55dfa0a2a674dab3b239c57e548689fd11011727",
    ),
    "GSE92866/GSE92866_gsm_2026-12-11.txt": (
        214988,
        "2ec3626d975975a17c5547a4cc6367f18d639384c5cae0e1bb1a7aeace3e310f",
    ),
    "GSE92866/GSE92866_series_2026-12-11.txt": (
        4127,
        "69d884e4f0f8b802a1f5c11901a6ff7db81dd8e2ca4aaf56e77eda7abd62ded0",
    ),
}
GROUP_COUNTS = {
    "priorVIT": 11,
    "after12monthsVIT": 12,
    "control": 12,
    "after1MonthVIT": 12,
    "beekeeper": 12,
}
ZERO_TOLERANCE = 1e-12
Row = dict[str, Any]


@dataclass(frozen=True)
class Feature:
    key: str
    values: tuple[Decimal, ...]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def qualifier() -> Any:
    path = ROOT / QUALIFIER
    if (
        digest(path.read_bytes()) != QUALIFIER_SHA256
        or digest((ROOT / "scripts/post_qc_design.py").read_bytes()) != RANK_SHA256
    ):
        raise ValueError("received source qualifier/rank helper changed")
    spec = importlib.util.spec_from_file_location("received_vit_qualifier", path)
    if spec is None or spec.loader is None:
        raise ValueError("qualifier unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def paired_design(records: Sequence[Row]) -> tuple[list[Row], Row]:
    if len(records) != 59 or len({r["accession"] for r in records}) != 59:
        raise ValueError("expected 59 unique source assays")
    groups: Counter[str] = Counter()
    slots: dict[tuple[str, str], Row] = {}
    people: set[str] = set()
    for r in records:
        match = re.fullmatch(
            r"(priorVIT|after12monthsVIT|control|after1MonthVIT|beekeeper)_(\d+)", r["title"]
        )
        if (
            match is None
            or match[2] != r["characteristics"]["individual id"]
            or r.get("organism") != "Homo sapiens"
            or r.get("platform") != "GPL22841"
        ):
            raise ValueError("source identity/group/organism/platform conflict")
        group, person = match.groups()
        slot = (person, group)
        if slot in slots:
            raise ValueError("duplicated person visit")
        slots[slot] = r
        groups[group] += 1
        people.add(person)
    if dict(groups) != GROUP_COUNTS or len(people) != 48:
        raise ValueError("source inventory changed")
    prior = {p for p, g in slots if g == "priorVIT"}
    after = {p for p, g in slots if g == "after12monthsVIT"}
    if not prior < after or len(prior) != 11 or len(after - prior) != 1:
        raise ValueError("paired participant family changed")
    other = {p for p, g in slots if g not in ("priorVIT", "after12monthsVIT")}
    if other & (prior | after) or len(other) != 36:
        raise ValueError("unrelated groups overlap paired participants")
    design: list[Row] = []
    for person in sorted(prior, key=int):
        for group, cell in [("priorVIT", "prior"), ("after12monthsVIT", "after")]:
            r = slots[(person, group)]
            design.append({"accession": r["accession"], "participant": person, "cell": cell})
    return design, {
        "assays": 59,
        "reported_participants": 48,
        "group_counts": dict(sorted(groups.items())),
        "complete_pairs": 11,
        "paired_assays": 22,
        "unmatched_after_arrays": 1,
        "other_group_arrays": 36,
        "inventory_only_arrays": 37,
    }


def read_matrix(source: Path) -> tuple[list[str], list[Feature]]:
    text = gzip.decompress((source / "GSE92866/GSE92866_series_matrix.txt.gz").read_bytes()).decode(
        "utf-8"
    )
    block = text.split("!series_matrix_table_begin\n", 1)[1].split("!series_matrix_table_end", 1)[0]
    reader = csv.reader(io.StringIO(block), delimiter="\t")
    header = next(reader)
    if header[0] != "ID_REF" or len(header) != 60 or len(set(header[1:])) != 59:
        raise ValueError("unexpected matrix axis")
    features: list[Feature] = []
    seen: set[str] = set()
    for row in reader:
        if len(row) != 60 or re.fullmatch(r"[0-9]+_at", row[0]) is None or row[0] in seen:
            raise ValueError("nonrectangular, duplicated or unannotated feature")
        values = tuple(Decimal(v) for v in row[1:])
        if any(not v.is_finite() for v in values):
            raise ValueError("nonfinite RMA expression")
        seen.add(row[0])
        features.append(Feature(row[0], values))
    if len(seen) != 18487:
        raise ValueError("incomplete source feature family")
    return header[1:], features


def sign(value: float) -> str:
    return "zero" if abs(value) <= ZERO_TOLERANCE else ("positive" if value > 0 else "negative")


def summarize(differences: Sequence[float]) -> Row:
    if len(differences) != 11 or any(not math.isfinite(v) for v in differences):
        raise ValueError("expected eleven finite person differences")
    values = tuple(differences)
    mean = statistics.fmean(values)
    loo = [statistics.fmean(values[:i] + values[i + 1 :]) for i in range(11)]
    signs = Counter(sign(v) for v in values)
    ls = {sign(v) for v in loo}
    return {
        "mean": mean,
        "median": statistics.median(values),
        "minimum": min(values),
        "maximum": max(values),
        "range": max(values) - min(values),
        "positive_people": signs["positive"],
        "zero_people": signs["zero"],
        "negative_people": signs["negative"],
        "loo_mean_minimum": min(loo),
        "loo_mean_maximum": max(loo),
        "loo_max_absolute_shift": max(abs(v - mean) for v in loo),
        "loo_sign_stable": len(ls) == 1 and sign(mean) in ls,
        "loo_sign_reversal": any({sign(mean), s} == {"positive", "negative"} for s in ls),
    }


def analyze_matrix(
    names: Sequence[str],
    features: Sequence[Feature],
    design: Sequence[Row],
    *,
    include_private: bool = False,
) -> tuple[list[Row], list[Row], Row]:
    if len(names) != 59 or len(set(names)) != 59 or not features:
        raise ValueError("expected 59 distinct assays and a nonempty feature family")
    people = sorted({str(r["participant"]) for r in design}, key=int)
    slots = [(str(r["participant"]), r["cell"]) for r in design]
    if (
        len(people) != 11
        or len(slots) != 22
        or set(slots) != {(p, c) for p in people for c in ("prior", "after")}
    ):
        raise ValueError("incomplete or duplicated paired design")
    accessions = [r["accession"] for r in design]
    if len(set(accessions)) != 22 or not set(accessions) <= set(names):
        raise ValueError("design/matrix assay mismatch")
    if len({f.key for f in features}) != len(features) or any(not f.key for f in features):
        raise ValueError("missing/duplicated source key")
    mapping = {(str(r["participant"]), r["cell"]): names.index(r["accession"]) for r in design}
    result: list[Row] = []
    private: list[Row] = []
    for feature in features:
        if len(feature.values) != 59 or any(not v.is_finite() for v in feature.values):
            raise ValueError("invalid continuous RMA table")
        # Values already are author-normalised log2 RMA. Subtract only; no further
        # normalisation, count transform, clipping, expression filter or imputation.
        with localcontext() as context:
            context.prec = 50
            differences = [
                float(feature.values[mapping[(p, "after")]] - feature.values[mapping[(p, "prior")]])
                for p in people
            ]
        result.append(
            {
                "feature_key": feature.key,
                "contrast": "after12months_minus_prior",
                **summarize(differences),
            }
        )
        if include_private:
            for i, p in enumerate(people):
                private.append(
                    {
                        "feature_key": feature.key,
                        "participant": p,
                        "difference": differences[i],
                        "loo_mean": statistics.fmean(differences[:i] + differences[i + 1 :]),
                    }
                )
    directions = Counter(sign(r["mean"]) for r in result)
    summary: Row = {
        "deposited_features": len(features),
        "eligible_features": len(result),
        "excluded_features": 0,
        "contrast": "after12months_minus_prior",
        "mean_direction_counts": {k: directions[k] for k in ("negative", "zero", "positive")},
        "all_eleven_positive": sum(r["positive_people"] == 11 for r in result),
        "all_eleven_zero": sum(r["zero_people"] == 11 for r in result),
        "all_eleven_negative": sum(r["negative_people"] == 11 for r in result),
        "both_positive_and_negative_people": sum(
            r["positive_people"] > 0 and r["negative_people"] > 0 for r in result
        ),
        "loo_sign_stable": sum(r["loo_sign_stable"] for r in result),
        "loo_sign_reversal": sum(r["loo_sign_reversal"] for r in result),
        "median_absolute_mean": statistics.median(abs(r["mean"]) for r in result),
        "median_person_range": statistics.median(r["range"] for r in result),
        "median_loo_max_absolute_shift": statistics.median(
            r["loo_max_absolute_shift"] for r in result
        ),
    }
    return result, private, summary


def write_csv(path: Path, rows: Sequence[Row], fields: Sequence[str]) -> Row:
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": digest(raw), "rows": len(rows)}


def run(
    source: Path,
    protocol_path: Path,
    frozen_protocol_sha256: str,
    output: Path,
    private_output: Path | None = None,
) -> Row:
    raw_protocol = protocol_path.read_bytes()
    if digest(raw_protocol) != frozen_protocol_sha256:
        raise ValueError("frozen protocol hash mismatch")
    protocol = json.loads(raw_protocol)
    if protocol.get("accession") != "GSE92866" or protocol.get("decision") != "benchmark_only":
        raise ValueError("incorrect protocol scope")
    declared = {p["relative_path"]: (p["bytes"], p["sha256"]) for p in protocol["source"]["pins"]}
    if declared != SOURCE_PINS:
        raise ValueError("protocol source family differs from fixed consumer inputs")
    pins: list[Row] = []
    for name, (size, sha) in SOURCE_PINS.items():
        raw = (source / name).read_bytes()
        if len(raw) != size or digest(raw) != sha:
            raise ValueError("source differs from pinned original")
        pins.append({"relative_path": name, "bytes": size, "sha256": sha})
    if private_output is not None and private_output.resolve().is_relative_to(ROOT):
        raise ValueError("person-level output must remain outside checkout")
    helper = qualifier()
    records = helper.samples(source / "GSE92866/GSE92866_gsm_2026-12-11.txt")
    design, inventory = paired_design(records)
    names, features = read_matrix(source)
    if set(names) != {r["accession"] for r in records}:
        raise ValueError("all-assay metadata axis differs")
    model = helper.matrix(design, ["prior", "after"], "participant")
    dr = helper.summary(model, {"after_minus_prior": [-1, 1] + [0] * (len(model[0]) - 2)})
    if (dr["rows"], dr["columns"], dr["rank"], dr["residual_df"]) != (22, 12, 12, 10) or not dr[
        "contrasts_estimable"
    ]["after_minus_prior"]:
        raise ValueError("paired design changed")
    results, private, summary = analyze_matrix(
        names, features, design, include_private=private_output is not None
    )
    output.mkdir(parents=True, exist_ok=False)
    objects = [
        write_csv(
            output / "feature-response.csv",
            results,
            ["feature_key", "contrast", *summarize([0.0] * 11)],
        ),
        write_csv(output / "excluded-features.csv", [], ["feature_key", "reason"]),
    ]
    private_object = None
    if private_output is not None:
        private_output.mkdir(parents=True, exist_ok=False, mode=0o700)
        p = private_output / "person-differences.csv"
        private_object = write_csv(
            p, private, ["feature_key", "participant", "difference", "loo_mean"]
        )
        p.chmod(0o600)
    receipt = {
        "schema_version": 1,
        "scope": "finite_deposit_paired_venom_allergy_immunotherapy_RMA_benchmark",
        "protocol_sha256": frozen_protocol_sha256,
        "consumer_sha256": digest(Path(__file__).read_bytes()),
        "qualifier_sha256": QUALIFIER_SHA256,
        "rank_helper_sha256": RANK_SHA256,
        "source_pins": pins,
        "inventory": inventory,
        "paired_design": dr,
        "results": summary,
        "public_objects": objects,
        "private_object": private_object,
        "population_inference": False,
        "clinical_efficacy_estimate": False,
        "natural_envenomation_estimate": False,
        "cell_composition_adjustment": False,
        "new_RMA_normalisation": False,
        "causal_claim": False,
    }
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--frozen-protocol-sha256", required=True)
    parser.add_argument("--public-output", type=Path, required=True)
    parser.add_argument("--private-output", type=Path)
    args = parser.parse_args()
    try:
        receipt = run(
            args.source_root,
            args.protocol,
            args.frozen_protocol_sha256,
            args.public_output,
            args.private_output,
        )
    except (OSError, ValueError) as error:
        print(f"VIT benchmark failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps(receipt["results"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
