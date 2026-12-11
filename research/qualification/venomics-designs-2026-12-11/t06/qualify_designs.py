"""Audit pinned public response designs; never fit expression or clinical outcomes.

Reuse the repository's exact categorical rank calculation. Human assay designs
are written only to the caller's private output directory, outside this checkout.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import sys
import tempfile
from collections import Counter
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
rank = import_module("post_qc_design").rank

RELEASE = "research/releases/2026-12-11-t06-response-originals/manifest.json"
MATRICES = {
    "GSE287744": ("GSE287744_NSC-MRV-mRNA_rawcounts.txt.gz",),
    "GSE248215": ("GSE248215_raw_counts.txt.gz", "GSE248215_normalized_data.txt.gz"),
    "GSE334138": ("GSE334138_gene_counts.txt.gz", "GSE334138_gene_tpm.txt.gz"),
    "GSE92866": ("GSE92866_series_matrix.txt.gz",),
}
CELLS = ["control_4", "low_4", "high_4", "control_24", "low_24", "high_24"]
Row = dict[str, Any]


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def samples(path: Path) -> list[Row]:
    """Project only declared design fields; do not copy contacts or clinical rows."""
    result: list[Row] = []
    selected = {
        "!Sample_title": "title",
        "!Sample_organism_ch1": "organism",
        "!Sample_platform_id": "platform",
    }
    current: Row | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("^SAMPLE = "):
            current = {"accession": line.split(" = ", 1)[1], "characteristics": {}}
            result.append(current)
        elif current is not None and " = " in line:
            key, value = line.split(" = ", 1)
            if key in selected:
                if selected[key] in current:
                    raise ValueError("duplicate selected sample field")
                current[selected[key]] = value
            elif key == "!Sample_characteristics_ch1":
                name, value = value.split(": ", 1)
                if name in current["characteristics"]:
                    raise ValueError("duplicate characteristic")
                current["characteristics"][name] = value
    for key in ("accession", "title"):
        if len({r[key] for r in result}) != len(result):
            raise ValueError("duplicate sample identity")
    return result


def table(
    path: Path, annotation_columns: int, encoding: str = "utf-8", nonnegative: bool = True
) -> tuple[list[str], Row]:
    """Inspect measurement integrity only; preserve fractional counts unchanged."""
    raw = gzip.decompress(path.read_bytes())
    text = raw.decode(encoding)
    if text.encode(encoding) != raw:
        raise ValueError("encoding round trip failed")
    if "!series_matrix_table_begin" in text:
        text = text.split("!series_matrix_table_begin\n", 1)[1]
        text = text.split("!series_matrix_table_end", 1)[0]
    reader = csv.reader(io.StringIO(text), delimiter="\t")
    header = next(reader)
    trailing = 0
    while header and not header[-1]:
        trailing += 1
        header.pop()
    names = header[annotation_columns:]
    if not names or len(set(names)) != len(names):
        raise ValueError("empty or duplicated measurement axis")
    sums = [Decimal(0) for _ in names]
    identifiers: list[str] = []
    annotation_ids: list[str] = []
    fractional = negative = zero_rows = rows = 0
    for row in reader:
        if trailing:
            if any(row[-trailing:]):
                raise ValueError("nonempty supposedly blank trailing columns")
            row = row[:-trailing]
        if len(row) != len(header):
            raise ValueError("nonrectangular measurement table")
        identifiers.append(row[0])
        if annotation_columns > 1:
            annotation_ids.append(row[1])
        values = [Decimal(value) for value in row[annotation_columns:]]
        if any(not v.is_finite() or (nonnegative and v < 0) for v in values):
            raise ValueError("invalid source measurement for declared scale")
        negative += sum(v < 0 for v in values)
        fractional += sum(v != v.to_integral_value() for v in values)
        zero_rows += all(v == 0 for v in values)
        sums = [a + b for a, b in zip(sums, values, strict=True)]
        rows += 1
    if "" in identifiers or len(set(identifiers)) != rows or any(s == 0 for s in sums):
        raise ValueError("missing/duplicated feature or zero measurement total")
    return names, {
        "features": rows,
        "assays": len(names),
        "unique_feature_keys": len(set(identifiers)),
        "secondary_annotation_distinct": len(set(annotation_ids)),
        "secondary_annotation_na": annotation_ids.count("NA"),
        "fractional_values": fractional,
        "negative_values": negative,
        "nonfinite_values": 0,
        "nonnegative_scale_required": nonnegative,
        "all_zero_feature_rows": zero_rows,
        "blank_trailing_columns": trailing,
        "sum_min": str(min(sums)),
        "sum_max": str(max(sums)),
        "encoding": encoding,
        "lossless_encoding_round_trip": True,
    }


def matrix(rows: list[Row], cells: list[str], unit: str | None = None) -> list[list[int]]:
    units = sorted({str(row[unit]) for row in rows}) if unit else []
    return [
        [int(row["cell"] == cell) for cell in cells]
        + [int(str(row[unit]) == level) for level in units[1:]]
        for row in rows
    ]


def summary(design: list[list[int]], contrasts: dict[str, list[int]]) -> Row:
    observed_rank = rank(design)
    return {
        "rows": len(design),
        "columns": len(design[0]),
        "rank": observed_rank,
        "residual_df": len(design) - observed_rank,
        "full_column_rank": observed_rank == len(design[0]),
        "contrasts_estimable": {
            name: rank([*design, contrast]) == observed_rank for name, contrast in contrasts.items()
        },
    }


def neural(rows: list[Row]) -> tuple[list[Row], Row]:
    design = []
    for row in rows:
        m = re.fullmatch(r"(A\d+)-NSC-(Control|MRV10µg/ml|MRV30µg/ml)-(04|24)h", row["title"])
        if m is None or row["organism"] != "Homo sapiens":
            raise ValueError("unexpected neural source title/organism")
        condition = {"Control": "control", "MRV10µg/ml": "low", "MRV30µg/ml": "high"}[m[2]]
        design.append(
            {
                "accession": row["accession"],
                "title": row["title"],
                "donor": m[1],
                "cell": f"{condition}_{int(m[3])}",
            }
        )
    units = sorted({row["donor"] for row in design})
    pairs = [(row["donor"], row["cell"]) for row in design]
    expected = {(unit, cell) for unit in units for cell in CELLS}
    if len(units) != 4 or len(pairs) != 24 or len(set(pairs)) != 24 or set(pairs) != expected:
        raise ValueError("incomplete or duplicate donor-by-condition design")
    model = matrix(design, CELLS, "donor")
    contrasts = {}
    for time in (4, 24):
        for condition in ("low", "high"):
            contrast = [0] * 9
            contrast[CELLS.index(f"{condition}_{time}")] = 1
            contrast[CELLS.index(f"control_{time}")] = -1
            contrasts[f"{condition}_{time}_versus_matched_vehicle"] = contrast
    result = summary(model, contrasts)
    result["source_reported_donors"] = 4
    result["donor_cell_counts"] = sorted(Counter(pairs).values())
    result["leave_one_donor_out"] = [
        summary(matrix([r for r in design if r["donor"] != unit], CELLS, "donor"), {})
        for unit in units
    ]
    result["paired_contrast_df_under_independent_donor_errors"] = 3
    # A hypothetical batch identical to condition demonstrates the identifiability limit.
    confounded = [row + row[:6] for row in model]
    result["hypothetical_condition_batch"] = summary(
        confounded, {name: vector + [0] * 6 for name, vector in contrasts.items()}
    )
    return design, result


def write_design(directory: Path, name: str, rows: list[Row]) -> Row:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = output.getvalue().encode("utf-8")
    (directory / name).write_bytes(raw)
    return {"name": name, "bytes": len(raw), "sha256": digest(raw), "rows": len(rows)}


def self_test() -> None:
    source = [
        {
            "accession": f"GSM{i}",
            "title": f"A{donor}-NSC-{condition}-{time}h",
            "organism": "Homo sapiens",
        }
        for i, (donor, condition, time) in enumerate(
            (d, c, t)
            for d in range(4)
            for c in ("Control", "MRV10µg/ml", "MRV30µg/ml")
            for t in ("04", "24")
        )
    ]
    _, result = neural(source)
    assert result["rank"] == 9 and result["residual_df"] == 15
    assert all(result["contrasts_estimable"].values())
    assert not any(result["hypothetical_condition_batch"]["contrasts_estimable"].values())
    for bad in (source[:-1], source[:-1] + [source[0]]):
        try:
            neural(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("missing or duplicated donor cell was accepted")
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "normalized.tsv.gz"
        path.write_bytes(gzip.compress(b"feature\ta\nb\t-0.5\n"))
        _, inspected = table(path, 1, nonnegative=False)
        assert inspected["negative_values"] == 1
        try:
            table(path, 1)
        except ValueError:
            pass
        else:
            raise AssertionError("negative count was accepted")


def audit(source: Path, private: Path) -> Row:
    if private.resolve().is_relative_to(ROOT):
        raise ValueError("sample designs must remain outside the checkout")
    manifest = json.loads((ROOT / RELEASE).read_text())
    pins = []
    for item in manifest["objects"]:
        if item["kind"] != "external_source":
            continue
        path = source / item["source_record"] / Path(item["path_in_repo"]).name
        raw = path.read_bytes()
        if len(raw) != item["size_bytes"] or digest(raw) != item["sha256"]:
            raise ValueError("source differs from published pin")
        pins.append(
            {
                "accession": item["source_record"],
                "file": path.name,
                "bytes": len(raw),
                "sha256": digest(raw),
            }
        )
    expected = {(acc, name) for acc, names in MATRICES.items() for name in names}
    expected.update(
        (acc, f"{acc}_{kind}_2026-12-11.txt") for acc in MATRICES for kind in ("series", "gsm")
    )
    if len(pins) != 14 or {(p["accession"], p["file"]) for p in pins} != expected:
        raise ValueError("expected six matrices and four exact series/sample metadata pairs")
    selected_matrices = {
        acc: sorted(p["file"] for p in pins if p["accession"] == acc and p["file"] in MATRICES[acc])
        for acc in MATRICES
    }
    private.mkdir(parents=True, exist_ok=False)
    result: Row = {
        "schema_version": 1,
        "review_date": "2026-12-11",
        "source_base": "d09702ba4de6bfa8e853c80622bd8f31a471a50e",
        "hub_revision": "5d6bc611a16e39b061c670f60611a05a3b187afe",
        "script_sha256": digest(Path(__file__).read_bytes()),
        "rank_source_sha256": digest((ROOT / "scripts/post_qc_design.py").read_bytes()),
        "source_pins": pins,
        "selected_measurement_files": selected_matrices,
        "studies": {},
        "private_designs": [],
        "self_checks": "passed",
        "n1_frozen": False,
        "scientific_fit_run": False,
    }
    for accession in ("GSE287744", "GSE248215", "GSE334138", "GSE92866"):
        directory = source / accession
        records = samples(directory / f"{accession}_gsm_2026-12-11.txt")
        measurements = {}
        for name in selected_matrices[accession]:
            path = directory / name
            names, qc = table(
                path,
                4 if accession in ("GSE287744", "GSE248215") else 1,
                "cp1252" if accession == "GSE287744" else "utf-8",
                nonnegative="normalized" not in path.name and "series_matrix" not in path.name,
            )
            expected = {r["accession" if accession == "GSE92866" else "title"] for r in records}
            if accession == "GSE248215":
                names = [name.removesuffix("-Counts") for name in names]
            if set(names) != expected:
                raise ValueError("measurement/sample axes differ")
            qc["exact_metadata_axis_match"] = True
            measurements[path.name] = qc
        study: Row = {"metadata_records": len(records), "measurements": measurements}
        if accession == "GSE287744":
            design, study["donor_plus_cell"] = neural(records)
        elif accession == "GSE248215":
            design = [
                {
                    "accession": r["accession"],
                    "title": r["title"],
                    "cell": r["characteristics"]["group"],
                }
                for r in records
            ]
            cells = sorted({r["cell"] for r in design})
            study["cell_counts"] = dict(sorted(Counter(r["cell"] for r in design).items()))
            study["group_model"] = summary(matrix(design, cells), {})
        elif accession == "GSE334138":
            design = []
            for r in records:
                title = r["title"]
                cell = "control" if title.startswith("NC") else re.sub(r"\d$", "", title)
                dates = re.findall(r"\d{4}-\d{2}-\d{2}", r["characteristics"]["treatment"])
                if len(dates) != 1:
                    raise ValueError("missing or ambiguous collection date")
                design.append(
                    {
                        "accession": r["accession"],
                        "title": title,
                        "cell": cell,
                        "collection_date": dates[0],
                    }
                )
            cells = sorted({r["cell"] for r in design})
            model = matrix(design, cells, "collection_date")
            contrasts = {}
            for cell in cells:
                if cell == "control":
                    continue
                contrast = [0] * len(model[0])
                contrast[cells.index(cell)] = 1
                contrast[cells.index("control")] = -1
                contrasts[cell + "_versus_control"] = contrast
            study["group_plus_observed_collection_date"] = summary(model, contrasts)
            study["cell_counts"] = dict(sorted(Counter(r["cell"] for r in design).items()))
        else:
            groups = Counter(re.sub(r"_\d+$", "", r["title"]) for r in records)
            prior = {
                r["characteristics"]["individual id"]
                for r in records
                if r["title"].startswith("priorVIT_")
            }
            after = {
                r["characteristics"]["individual id"]
                for r in records
                if r["title"].startswith("after12monthsVIT_")
            }
            paired = prior & after
            design = [
                {
                    "accession": r["accession"],
                    "title": r["title"],
                    "participant": r["characteristics"]["individual id"],
                    "cell": "prior" if r["title"].startswith("priorVIT_") else "after",
                }
                for r in records
                if r["characteristics"]["individual id"] in paired
            ]
            if len(design) != 2 * len(paired):
                raise ValueError("paired cohort includes extra observations")
            study["source_reported_people"] = len(
                {r["characteristics"]["individual id"] for r in records}
            )
            study["group_counts"] = dict(sorted(groups.items()))
            study["complete_pairs"] = len(paired)
            study["unmatched_after"] = len(after - prior)
            model = matrix(design, ["prior", "after"], "participant")
            study["paired_model"] = summary(
                model, {"after_minus_prior": [-1, 1] + [0] * (len(model[0]) - 2)}
            )
            blood_key = (
                "blood count (%) [neutrophils / lymohocytes / monocytes / eosinophils / basophils]"
            )
            study["paired_assays_with_blood_counts"] = sum(
                r["characteristics"][blood_key] != "NA"
                for r in records
                if r["characteristics"]["individual id"] in paired
            )
        result["private_designs"].append(write_design(private, accession + "-design.tsv", design))
        result["studies"][accession] = study
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--private-output", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    self_test()
    if args.self_test:
        print("donor completeness, exact rank and confounding checks passed")
        return
    if not all((args.source_root, args.private_output, args.receipt)):
        parser.error("source-root, private-output and receipt are required")
    result = audit(args.source_root, args.private_output)
    with args.receipt.open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print("Pinned source integrity and four design audits completed; no scientific fit")


if __name__ == "__main__":
    main()
