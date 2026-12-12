#!/usr/bin/env python3
"""Audit exact public source keys; emit aggregate counts, never clinical rows."""

import argparse
import collections
import csv
import hashlib
import importlib.util
import io
import json
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROTOCOL_HASH = "19a9f0da6463c2313156ff46309a2ae3a8a9323a1e91d4c5d510d90c2c8b7a51"
HELPER_REL = (
    "research/qualification/venomics-curation-2026-12-11/v01/eatlas_structured_qc_amendment_1.py"
)
HELPER_HASH = "13369e3d0477722f308da6a9107d2efc5866a71c0b0ae2efc29cc4fec7fdbefb"
FIELDS = (
    "id",
    "occurrenceID",
    "catalogNumber",
    "recordNumber",
    "basisOfRecord",
    "eventID",
    "organismID",
    "individualCount",
    "organismQuantity",
    "organismQuantityType",
    "associatedOccurrences",
    "materialSampleID",
    "year",
    "month",
)
IDS = FIELDS[:4]
NS = "{http://rs.tdwg.org/dwc/text/}"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, expected_hash, expected_bytes=None):
    if path.is_symlink():
        raise ValueError("Source symlink is not accepted")
    data = path.read_bytes()
    if digest(data) != expected_hash or (
        expected_bytes is not None and len(data) != expected_bytes
    ):
        raise ValueError("Source byte identity mismatch")
    return data


def indexed(rows, field):
    result = {row[field].strip(): row for row in rows}
    if len(result) != len(rows) or "" in result:
        raise ValueError("Source keys must be complete and unique")
    return result


def occurrence(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != 3 or set(names) != {"occurrence.txt", "meta.xml", "eml.xml"}:
            raise ValueError("Unexpected or duplicate archive members")
        if any(x.file_size > 2_000_000 or x.flag_bits & 1 for x in archive.infolist()):
            raise ValueError("Archive size or encryption outside contract")
        if archive.testzip() is not None:
            raise ValueError("Archive CRC failure")
        metadata = archive.read("meta.xml")
        if b"<!DOCTYPE" in metadata.upper() or b"<!ENTITY" in metadata.upper():
            raise ValueError("External XML declarations are not accepted")
        core = ET.fromstring(metadata).find(NS + "core")
        expected = {
            "encoding": "UTF-8",
            "fieldsTerminatedBy": "\\t",
            "linesTerminatedBy": "\\n",
            "fieldsEnclosedBy": "",
            "ignoreHeaderLines": "1",
            "rowType": "http://rs.tdwg.org/dwc/terms/Occurrence",
        }
        if core is None or core.attrib != expected:
            raise ValueError("Unreviewed occurrence text contract")
        if core.findtext(NS + "files/" + NS + "location") != "occurrence.txt":
            raise ValueError("Unexpected occurrence member")
        id_element = core.find(NS + "id")
        if id_element is None or id_element.attrib != {"index": "0"}:
            raise ValueError("Unexpected identifier position")
        raw = archive.read("occurrence.txt")
        reader = csv.reader(
            io.StringIO(raw.decode("utf-8"), newline=""),
            delimiter="\t",
            quoting=csv.QUOTE_NONE,
        )
        header = next(reader)
        if len(set(header)) != len(header) or not set(IDS + ("basisOfRecord",)) <= set(header):
            raise ValueError("Missing or duplicate source fields")
        schema = {0: "id"}
        for field in core.findall(NS + "field"):
            index = int(field.attrib["index"])
            if index in schema:
                raise ValueError("Duplicate schema index")
            schema[index] = field.attrib["term"].rsplit("/", 1)[-1]
        if schema != dict(enumerate(header)):
            raise ValueError("Source columns disagree with declared schema")
        positions = [(header.index(name), name) for name in FIELDS if name in header]
        rows = []
        for row in reader:
            if len(row) != len(header) or len(rows) >= 5000:
                raise ValueError("Source width or count outside contract")
            selected = dict.fromkeys(FIELDS)
            selected.update({name: row[index].strip() for index, name in positions})
            rows.append(selected)
        return indexed(rows, "id"), {
            "rows": len(rows),
            "columns": len(header),
            "occurrence_member_sha256": digest(raw),
            "metadata_member_sha256": digest(metadata),
            "absent_selected_fields": sorted(set(FIELDS) - set(header)),
        }


def compare(left, right, helper):
    shared = set(left) & set(right)
    result = {
        "shared_keys": len(shared),
        "left_only": len(set(left) - set(right)),
        "right_only": len(set(right) - set(left)),
    }
    for field, normalize in (
        ("EVENT_TYPE", str.strip),
        ("YEAR", helper.integer),
        ("MONTH", helper.month),
    ):
        result[field + "_disagreements"] = sum(
            normalize(left[k][field]) != normalize(right[k][field]) for k in shared
        )
    return result


def run(repo, source):
    protocol = json.loads(checked(BASE / "linkage-protocol-amendment-1.json", PROTOCOL_HASH))
    helper_path = repo / HELPER_REL
    checked(helper_path, HELPER_HASH)
    spec = importlib.util.spec_from_file_location("received_eatlas_qc", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.BASE = source
    prior_protocol_path = helper_path.parent / "eatlas-structured-qc-protocol-amendment-1.json"
    prior = json.loads(
        checked(
            prior_protocol_path,
            "b6a8cc3989325e2f29f3f5f5a10a8ec90889518d94a72e0705a566faad12f510",
        )
    )
    new = protocol["source_inputs"][-1]
    inputs = prior["inputs"] + [
        {
            "path": new["file"],
            "sha256": new["sha256"],
            "bytes": new["bytes"],
            "member": new["member"],
            "member_sha256": new["member_sha256"],
            "encoding": "cp1252",
        }
    ]
    originals, original_summary = {}, {}
    for item in inputs:
        rows, header = helper.read_selected(item, set(protocol["allowed_original_fields"]))
        originals[item["path"]] = indexed(rows, "CSIRO_ID")
        original_summary[item["path"]] = {
            "rows": len(rows),
            "columns": len(header),
            "source_categories": dict(
                collections.Counter(
                    row["EVENT_TYPE"]
                    if row["EVENT_TYPE"] in {"sting", "specimen", "salp"}
                    else "other"
                    for row in rows
                )
            ),
        }
    expanded = originals["expanded-original.zip"]
    versions, summaries = {}, {}
    for item in protocol["source_inputs"][:-1]:
        rows, summary = occurrence(checked(source / item["file"], item["sha256"], item["bytes"]))
        versions[item["file"]] = rows
        absent = summary["absent_selected_fields"]
        summary["fields"] = {
            f: {
                "present": f not in absent,
                "nonempty": sum(bool(r[f]) for r in rows.values()) if f not in absent else None,
                "distinct_nonempty": len({r[f] for r in rows.values() if r[f]})
                if f not in absent
                else None,
            }
            for f in FIELDS
        }
        summary["source_key_intersection"] = {
            f: len({r[f] for r in rows.values()} & set(expanded)) for f in IDS
        }
        summary["same_row_identifier_agreement"] = {
            f: sum(r[f] == r["id"] for r in rows.values()) for f in IDS
        }
        summary["source_types_mapped_to_HumanObservation"] = {
            category: sum(
                expanded[k]["EVENT_TYPE"] == category and r["basisOfRecord"] == "HumanObservation"
                for k, r in rows.items()
                if k in expanded
            )
            for category in ("sting", "specimen", "salp")
        }
        summaries[item["file"]] = summary
    current = versions["csiro-ipt-current.zip"]
    changes = {}
    for name, rows in versions.items():
        shared = set(current) & set(rows)
        absent = summaries[name]["absent_selected_fields"]
        changes[name] = {
            "shared_keys": len(shared),
            "archived_only": len(set(rows) - set(current)),
            "current_only": len(set(current) - set(rows)),
            "fields_not_comparable": absent,
            "selected_field_disagreements": {
                f: sum(rows[k][f] != current[k][f] for k in shared)
                for f in FIELDS
                if f not in absent
            },
        }
    historical = originals["historical-original-20171018.zip"]
    return {
        "schema_version": 1,
        "protocol_sha256": PROTOCOL_HASH,
        "helper_sha256": HELPER_HASH,
        "source_objects": protocol["source_inputs"],
        "original_sources": original_summary,
        "historical_original_vs_service": compare(
            historical, originals["historical-service.csv"], helper
        ),
        "historical_original_vs_expanded": compare(historical, expanded, helper),
        "occurrence_sources": summaries,
        "occurrence_version_comparison": changes,
        "scope": (
            "Exact source-record linkage only; no person/event deduplication, "
            "clinical text or effect estimation."
        ),
        "original_excel_bytes_recovered": False,
        "official_excel_to_csv_export_recovered": True,
        "scientific_admission": False,
    }


def self_test(source):
    raw = checked(
        source / "csiro-ipt-current.zip",
        "aaea0cb8c1fb297c6209b890266343c894a56833f4b84ed266fb2f3a1e413ee7",
        52224,
    )
    rows, _ = occurrence(raw)
    assert len(rows) == 1081 and all(set(row) == set(FIELDS) for row in rows.values())
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        metadata = archive.read("meta.xml")
    schema = ET.fromstring(metadata).find(NS + "core")
    labels = {0: "id"}
    for field in schema.findall(NS + "field"):
        labels[int(field.attrib["index"])] = field.attrib["term"].rsplit("/", 1)[-1]
    header = [labels[index] for index in range(len(labels))]
    table = io.StringIO(newline="")
    writer = csv.writer(table, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE)
    writer.writerow(header)
    for synthetic_id in ("invented-1", "invented-2"):
        invented = dict.fromkeys(header, "")
        invented.update(
            id=synthetic_id,
            occurrenceID=synthetic_id,
            catalogNumber=synthetic_id,
            basisOfRecord="HumanObservation",
        )
        writer.writerow([invented[field] for field in header])
    members = {
        "occurrence.txt": table.getvalue().encode(),
        "meta.xml": metadata,
        "eml.xml": b"<eml/>",
    }
    fixture = io.BytesIO()
    with zipfile.ZipFile(fixture, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    assert set(occurrence(fixture.getvalue())[0]) == {"invented-1", "invented-2"}
    rejected = []
    for mutation in (
        "duplicate_key",
        "row_width",
        "schema",
        "external_xml",
        "extra_member",
    ):
        changed = dict(members)
        if mutation == "duplicate_key":
            changed["occurrence.txt"] += changed["occurrence.txt"].splitlines(keepends=True)[1]
        elif mutation == "row_width":
            changed["occurrence.txt"] += b"one\tcolumn\n"
        elif mutation == "schema":
            changed["meta.xml"] = changed["meta.xml"].replace(b'index="1"', b'index="0"', 1)
        elif mutation == "external_xml":
            changed["meta.xml"] = (
                b'<!DOCTYPE archive SYSTEM "file:///not-read">' + changed["meta.xml"]
            )
        else:
            changed["../unexpected"] = b"synthetic"
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            for name, data in changed.items():
                archive.writestr(name, data)
        try:
            occurrence(stream.getvalue())
        except ValueError:
            rejected.append(mutation)
        else:
            raise AssertionError("Malformed archive was accepted")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "invented.zip"
        path.write_bytes(fixture.getvalue())
        try:
            checked(path, "0" * 64)
        except ValueError:
            rejected.append("wrong_hash")
        else:
            raise AssertionError("Wrong source hash was accepted")
    return {
        "actual_source_projection": "passed",
        "invented_positive_fixture": "passed",
        "malformed_control_rows": "entirely_invented",
        "rejected_mutations": rejected,
        "clinical_values_or_identifiers_emitted": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.repo_root, args.source_root)
    result["falsification"] = self_test(args.source_root)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "sha256": digest(args.output.read_bytes()),
                "source_only": True,
                "falsification": result["falsification"],
            }
        )
    )


if __name__ == "__main__":
    main()
