"""Qualify one pinned Crotalus source crosswalk offline; never admit inference.

Only specimen and geography fields are consumed from the peptide table.
Original identifiers, aliases and assay rows are private outputs. Publication
selects only the aggregate receipt, source identities and repository code.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import TypedDict, cast

from venomics_metadata import MAX_BYTES, Record, items, json_source, read_source, record, text

SOURCE_ID = "dowell-2025-crotalus-atrox-individual-source"
DOI = "10.1371/journal.pone.0319316"
BIOPROJECT = "PRJNA1142048"
STUDY = "SRP532930"
ROOT = Path(__file__).resolve().parents[1]

PEPTIDE_HEADER = (
    "Protein.accession.numbers",
    "Protein.identification.probability",
    "Exclusive.unique.peptide.count",
    "Exclusive.unique.spectrum.count",
    "Percentage.of.total.spectra",
    "Percentage.sequence.coverage",
    "Peptide.sequence",
    "Peptide.start.index",
    "Peptide.stop.index",
    "Assigned",
    "Other.Proteins",
    "shortIDs",
    "peptideID",
    "specimenID",
    "geoID",
)
UPPER_HEADER = ("", "", "venom_gland_RNA", "venom_gland_RNA", "Genomic_DNA", "Genomic_DNA")
LOWER_HEADER = (
    "geo_ID",
    "specimen_ID",
    "isoseq_PB",
    "paired_end_ILL",
    "DVbaits_targeted_capture_seq_PB",
    "IObaits_targeted_capture_seq_PB",
)
ASSAYS = LOWER_HEADER[2:]
SELECTED_METADATA = (
    "accession",
    "study",
    "bioproject_accession",
    "biosample_accession",
    "sample_name",
    "library_ID",
    "library_strategy",
    "library_source",
    "library_selection",
    "library_layout",
    "platform",
    "instrument_model",
    "object_status",
)
ASSAY_EXPECTED = (
    ("TRANSCRIPTOMIC", "RNA-Seq", "single", "PACBIO_SMRT", "vg_RNA", "vg_ISO"),
    ("TRANSCRIPTOMIC", "RNA-Seq", "paired", "ILLUMINA", "vg_RNA", "vg_PE"),
    ("GENOMIC", "Targeted-Capture", "single", "PACBIO_SMRT", "bd_DNA", "dv_DNA"),
    ("GENOMIC", "Targeted-Capture", "single", "PACBIO_SMRT", "bd_DNA", "io_DNA"),
)


class Assay(TypedDict):
    source_column_group: str
    source_column_name: str
    source_literal: str
    accession: str | None
    state: str
    metadata: dict[str, str] | None
    submission_line: int | None


class Specimen(TypedDict):
    source_specimen_id: str
    peptide_specimen_id: str
    alias_basis: str
    source_geo_id: str
    crosswalk_line: int
    peptide_source_rows: int
    assays: list[Assay]


def fail(message: str) -> None:
    raise ValueError(message)


def table(raw: bytes, delimiter: str) -> list[list[str]]:
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=delimiter, strict=True))
    if len(rows) < 2 or any(not row for row in rows):
        fail("Empty source table or empty record")
    if any(len(row) != len(rows[0]) for row in rows):
        fail("Ragged source table")
    return rows


def build(
    raws: dict[str, bytes], aliases: dict[str, str]
) -> tuple[dict[str, object], list[Specimen]]:
    peptide = table(raws["peptides"], "\t")
    if tuple(peptide[0]) != PEPTIDE_HEADER:
        fail("Peptide table header differs")
    # Consume only source identifiers and geography. All measurement and sequence
    # columns are deliberately ignored.
    peptide_rows: Counter[tuple[str, str]] = Counter()
    peptide_original: dict[str, str] = {}
    observed_aliases: set[str] = set()
    for row in peptide[1:]:
        original, geo = row[-2:]
        if any(not value or value != value.strip() for value in (original, geo)):
            fail("Missing peptide source identity")
        canonical = aliases.get(original, original)
        if original in aliases:
            observed_aliases.add(original)
        if canonical in peptide_original and peptide_original[canonical] != original:
            fail("Multiple peptide literals collapse to one specimen identity")
        peptide_original[canonical] = original
        peptide_rows[(canonical, geo)] += 1
    if observed_aliases != set(aliases):
        fail("Declared alias coverage differs")

    crosswalk = table(raws["crosswalk"], ",")
    if (
        len(crosswalk) < 3
        or tuple(crosswalk[0]) != UPPER_HEADER
        or tuple(crosswalk[1]) != LOWER_HEADER
    ):
        fail("Two-level crosswalk header differs")
    metadata_table = table(raws["submission"], ",")
    header = metadata_table[0]
    if len(set(header)) != len(header) or not set(SELECTED_METADATA).issubset(header):
        fail("Missing or duplicate submission header")
    metadata: dict[str, tuple[dict[str, str], int]] = {}
    for line, values in enumerate(metadata_table[1:], 2):
        row = dict(zip(header, values, strict=True))
        selected = {key: row[key] for key in SELECTED_METADATA}
        accession = selected["accession"]
        if re.fullmatch(r"SRR[1-9][0-9]*", accession) is None or accession in metadata:
            fail("Invalid or duplicate submission run")
        if any(not value or value != value.strip() for value in selected.values()):
            fail("Blank or padded required submission identity")
        if selected["bioproject_accession"] != BIOPROJECT or selected["study"] != "SRP532930":
            fail("Submission project or study differs")
        if re.fullmatch(r"SAMN[1-9][0-9]*", selected["biosample_accession"]) is None:
            fail("Invalid BioSample identity")
        metadata[accession] = selected, line

    records: list[Specimen] = []
    seen_specimens: set[str] = set()
    seen_runs: set[str] = set()
    biosample_owner: dict[str, tuple[str, str]] = {}
    known_by_assay = [0, 0, 0, 0]
    for line, source in enumerate(crosswalk[2:], 3):
        geo, specimen, *run_literals = source
        if (
            any(not value or value != value.strip() for value in (specimen, geo))
            or specimen in seen_specimens
        ):
            fail("Missing or duplicate crosswalk specimen")
        seen_specimens.add(specimen)
        if (specimen, geo) not in peptide_rows:
            fail("Crosswalk specimen/geography absent from peptide source")
        assay_rows: list[Assay] = []
        for column, literal in enumerate(run_literals):
            assay: Assay = {
                "source_column_group": UPPER_HEADER[column + 2],
                "source_column_name": ASSAYS[column],
                "source_literal": literal,
                "accession": literal or None,
                "state": "source_not_supplied_unknown"
                if not literal
                else "source_accession_present",
                "metadata": None,
                "submission_line": None,
            }
            if literal:
                if literal in seen_runs:
                    fail("Run assigned to multiple source assay slots")
                seen_runs.add(literal)
                if literal not in metadata:
                    fail("Crosswalk run missing from submission metadata")
                selected, submission_line = metadata[literal]
                kind, strategy, layout, platform, sample_suffix, library_suffix = ASSAY_EXPECTED[
                    column
                ]
                expected = {
                    "library_source": kind,
                    "library_strategy": strategy,
                    "library_layout": layout,
                    "platform": platform,
                    "sample_name": f"atx{specimen}{sample_suffix}",
                    "library_ID": f"atx{specimen}{library_suffix}",
                    "library_selection": "PolyA"
                    if kind == "TRANSCRIPTOMIC"
                    else "Hybrid Selection",
                }
                if any(selected[key] != value for key, value in expected.items()):
                    fail("Submission assay or specimen identity contradicts crosswalk")
                biosample = selected["biosample_accession"]
                owner = (specimen, kind)
                if biosample in biosample_owner and biosample_owner[biosample] != owner:
                    fail("BioSample crosses source specimen or material class")
                biosample_owner[biosample] = owner
                assay.update(metadata=selected, submission_line=submission_line)
                known_by_assay[column] += 1
            assay_rows.append(assay)
        records.append(
            {
                "source_specimen_id": specimen,
                "peptide_specimen_id": peptide_original[specimen],
                "alias_basis": "explicit_reviewed_alias"
                if peptide_original[specimen] in aliases
                else "literal_identity",
                "source_geo_id": geo,
                "crosswalk_line": line,
                "peptide_source_rows": peptide_rows[(specimen, geo)],
                "assays": assay_rows,
            }
        )
    if seen_runs != metadata.keys():
        fail("Submission and crosswalk run membership differs")
    if seen_specimens != peptide_original.keys() or len(peptide_rows) != len(seen_specimens):
        fail("Specimen/geography coverage is incomplete or ambiguous")

    has_rna = [any(a["accession"] for a in row["assays"][:2]) for row in records]
    has_dna = [any(a["accession"] for a in row["assays"][2:]) for row in records]
    linked = [rna or dna for rna, dna in zip(has_rna, has_dna, strict=True)]
    aggregate: dict[str, object] = {
        "source_specimen_labels": len(records),
        "peptide_rows": len(peptide) - 1,
        "sequencing_linked_source_labels": sum(linked),
        "unique_runs": len(seen_runs),
        "unique_biosamples": len(biosample_owner),
        "instrument_models": dict(Counter(row[0]["instrument_model"] for row in metadata.values())),
        "known_assay_slots": len(seen_runs),
        "unknown_assay_slots": 4 * len(records) - len(seen_runs),
        "known_slots_by_assay": known_by_assay,
        "unknown_slots_by_assay": [len(records) - n for n in known_by_assay],
        "source_labels_with_rna": sum(has_rna),
        "source_labels_with_dna": sum(has_dna),
        "source_labels_with_both": sum(
            rna and dna for rna, dna in zip(has_rna, has_dna, strict=True)
        ),
        "source_labels_without_sequencing_accession": linked.count(False),
        "clinical_pairs_added": 0,
        "independent_animal_count": None,
        "analysis_admitted": False,
    }
    return aggregate, records


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def unlinked(path: Path) -> None:
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("Linked source or destination is not accepted")


def checked_bytes(path: Path, expected_sha256: str) -> tuple[bytes, Record]:
    if re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is None:
        raise ValueError("Invalid expected SHA-256")
    unlinked(path)
    if not path.is_file():
        raise ValueError("Source must be a regular file")
    raw, identity = read_source(path)
    if digest(raw) != expected_sha256:
        raise ValueError("Expected source byte identity differs")
    return raw, identity


def pinned(source_dir: Path, value: object) -> tuple[bytes, Record]:
    pin = record(value)
    name = text(pin.get("file"))
    if name in (".", "..") or "/" in name or "\\" in name:
        raise ValueError("Source name must be a single path component")
    size = pin.get("size_bytes")
    if type(size) is not int or not 0 < size <= MAX_BYTES:
        raise ValueError("Invalid expected source size")
    raw, identity = checked_bytes(source_dir / name, text(pin.get("sha256")))
    if len(raw) != size:
        raise ValueError("Expected source size differs")
    return raw, identity


def reviewed_aliases(raw: bytes) -> tuple[dict[str, str], Record]:
    source = json_source(raw)
    if type(source.get("schema_version")) is not int or source["schema_version"] != 1:
        raise ValueError("Unsupported alias schema")
    text(source.get("review_basis"))
    aliases: dict[str, str] = {}
    for item in items(source.get("associations")):
        association = record(item)
        original, target = text(association.get("source")), text(association.get("target"))
        text(association.get("basis"))
        if (
            original != original.strip()
            or target != target.strip()
            or original == target
            or original in aliases
            or target in aliases.values()
        ):
            raise ValueError("Duplicate or ambiguous reviewed alias")
        aliases[original] = target
    if set(aliases).intersection(aliases.values()):
        raise ValueError("Alias chains are not accepted")
    return aliases, source


def provider_identity(source: Record, raw: bytes, provider_raw: bytes) -> Record:
    provider = json_source(provider_raw)
    article, file_id = source.get("article_id"), source.get("file_id")
    if type(article) is not int or type(file_id) is not int or article <= 0 or file_id <= 0:
        raise ValueError("Invalid provider identifiers")
    if (
        type(provider.get("id")) is not int
        or provider["id"] != article
        or type(provider.get("version")) is not int
        or provider["version"] != 1
        or provider.get("doi") != f"10.6084/m9.figshare.{article}.v1"
    ):
        raise ValueError("Provider object or version differs")
    files = items(provider.get("files"))
    if len(files) != 1:
        raise ValueError("Provider file inventory differs")
    file = record(files[0])
    pin = record(source.get("raw"))
    url = f"https://ndownloader.figshare.com/files/{file_id}"
    if (
        type(file.get("id")) is not int
        or file["id"] != file_id
        or file.get("name") != pin.get("file")
        or type(file.get("size")) is not int
        or file["size"] != len(raw)
        or file.get("download_url") != url
    ):
        raise ValueError("Provider file identity differs")
    # Provider MD5 is an additional transport check; expected SHA-256 binds bytes.
    if hashlib.md5(raw, usedforsecurity=False).hexdigest() != file.get("computed_md5"):
        raise ValueError("Provider checksum differs")
    license_value = provider.get("license")
    if license_value != {"value": None, "name": None, "url": None}:
        raise ValueError("License evidence changed; review a new source contract")
    return {
        "provider_article_id": article,
        "provider_file_id": file_id,
        "provider_version": 1,
        "source_url": url,
        "source_doi": provider["doi"],
        "provider_md5_verified": True,
        "data_license": license_value,
        "raw_mirroring": "held_source_specific_reuse_terms_unresolved",
    }


def qualify(contract_path: Path, contract_sha256: str, source_dir: Path) -> tuple[Record, Record]:
    contract_raw, contract_identity = checked_bytes(contract_path, contract_sha256)
    contract = json_source(contract_raw)
    if (
        type(contract.get("schema_version")) is not int
        or contract["schema_version"] != 1
        or contract.get("source_id") != SOURCE_ID
        or contract.get("article_doi") != DOI
        or contract.get("bioproject") != BIOPROJECT
        or contract.get("study") != STUDY
    ):
        raise ValueError("Source contract identity differs")
    raws: dict[str, bytes] = {}
    sources: list[Record] = []
    for value in items(contract.get("sources")):
        source = record(value)
        role = text(source.get("role"))
        if role not in ("peptides", "crosswalk", "submission") or role in raws:
            raise ValueError("Unknown or duplicate source role")
        raw, raw_identity = pinned(source_dir, source.get("raw"))
        metadata_raw, metadata_identity = pinned(source_dir, source.get("provider_metadata"))
        provider = provider_identity(source, raw, metadata_raw)
        sources.append(
            {
                "role": role,
                "raw_source": raw_identity,
                "provider_metadata": metadata_identity,
                **provider,
            }
        )
        raws[role] = raw
    if set(raws) != {"peptides", "crosswalk", "submission"}:
        raise ValueError("Incomplete source role set")
    alias_raw, alias_identity = pinned(source_dir, contract.get("aliases"))
    aliases, alias_review = reviewed_aliases(alias_raw)
    aggregate, records = build(raws, aliases)
    common: Record = {
        "schema_version": 1,
        "source_id": SOURCE_ID,
        "article_doi": DOI,
        "source_contract": contract_identity,
        "analysis_admitted": False,
        "clinical_pairs_added": 0,
    }
    private: Record = {
        **common,
        "scope": "Private source-label and assay identity projection only",
        "alias_review": alias_review,
        "records": records,
    }
    summary: Record = {
        **common,
        "scope": "Source-linked identity/cardinality qualification only",
        "source_objects": sources,
        "alias_input": alias_identity,
        "alias_count": len(aliases),
        "alias_policy": "Only explicit reviewed aliases; original literals retained privately",
        "counts": aggregate,
        "assay_columns": list(ASSAYS),
        "blank_assay_semantics": "Unknown/not supplied; never a negative assay or zero measurement",
        "consumed_peptide_fields": ["specimenID", "geoID"],
        "ignored_peptide_fields": list(PEPTIDE_HEADER[:-2]),
        "independence": "Table identities alone do not establish independent animals; see the separate primary-paper assessment",
        "submission_status": "Deposited submission metadata, not a current SRA live-status check",
        "raw_mirroring": "held_source_specific_reuse_terms_unresolved",
        "biological_or_sequence_analysis_performed": False,
    }
    return summary, private


def fresh_private_directory(output: Path) -> None:
    unlinked(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError("A fresh output directory with an existing parent is required")
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Source-derived outputs must stay outside the Git worktree")


def run(contract: Path, contract_sha256: str, source_dir: Path, output: Path) -> Record:
    fresh_private_directory(output)
    summary, private = qualify(contract, contract_sha256, source_dir)
    fresh_private_directory(output)
    output.mkdir(mode=0o700)
    outputs: list[Record] = []
    for name, value in (("crosswalk-summary.json", summary), ("crosswalk.private.json", private)):
        raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
        path = output / name
        with path.open("xb") as stream:
            stream.write(raw)
        path.chmod(0o600)
        outputs.append({"file": name, "size_bytes": len(raw), "sha256": digest(raw)})
    receipt: Record = {
        "schema_version": 1,
        "status": "source_identity_qualified",
        "script_sha256": digest(Path(__file__).read_bytes()),
        "helper_sha256": digest((ROOT / "scripts/venomics_metadata.py").read_bytes()),
        "source_contract_sha256": contract_sha256,
        "outputs": outputs,
        "analysis_admitted": False,
        "publication_performed": False,
    }
    receipt_path = output / "execution-receipt.json"
    pending = output / "execution-receipt.pending"
    with pending.open("x") as stream:
        stream.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    pending.chmod(0o600)
    pending.rename(receipt_path)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--contract-sha256", required=True)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = run(
            cast(Path, args.contract),
            cast(str, args.contract_sha256),
            cast(Path, args.source_dir),
            cast(Path, args.output),
        )
    except (OSError, ValueError, csv.Error):
        print("Source qualification failed; no completed receipt is asserted", file=sys.stderr)
        return 2
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
