"""Project received release metadata without admitting data or publishing anything."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import bronze_reconcile as bronze
from cohort_input_inventory import same

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/hf-release"))
import pipeline
import publisher as pub

Record = dict[str, Any]
HUB = "https://huggingface.co/datasets/" + pub.HUB_REPOSITORY
# mlcroissant 1.1.1, source 5d3c11907c9264a1bc4d2d37b5c38b21c99dfa18.
CONTEXT: Record = {
    "@language": "en",
    "@vocab": "https://schema.org/",
    "arrayShape": "cr:arrayShape",
    "citeAs": "cr:citeAs",
    "column": "cr:column",
    "conformsTo": "dct:conformsTo",
    "containedIn": "cr:containedIn",
    "cr": "http://mlcommons.org/croissant/",
    "rai": "http://mlcommons.org/croissant/RAI/",
    "data": {"@id": "cr:data", "@type": "@json"},
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "dct": "http://purl.org/dc/terms/",
    "description": {"@container": "@language"},
    "equivalentProperty": "cr:equivalentProperty",
    "examples": {"@id": "cr:examples", "@type": "@json"},
    "extract": "cr:extract",
    "field": "cr:field",
    "fileProperty": "cr:fileProperty",
    "fileObject": "cr:fileObject",
    "fileSet": "cr:fileSet",
    "format": "cr:format",
    "includes": "cr:includes",
    "isArray": "cr:isArray",
    "isLiveDataset": "cr:isLiveDataset",
    "jsonPath": "cr:jsonPath",
    "key": "cr:key",
    "md5": "cr:md5",
    "name": {"@container": "@language"},
    "parentField": "cr:parentField",
    "path": "cr:path",
    "recordSet": "cr:recordSet",
    "references": "cr:references",
    "regex": "cr:regex",
    "repeated": "cr:repeated",
    "replace": "cr:replace",
    "samplingRate": "cr:samplingRate",
    "sc": "https://schema.org/",
    "separator": "cr:separator",
    "source": "cr:source",
    "subField": "cr:subField",
    "transform": "cr:transform",
}


def inventory(root: Path, receipt: Record) -> Record:
    """Validate a prior read-only pipeline receipt against its unchanged registry.

    This binds supplied evidence; it does not authenticate a provider or re-download
    original objects. The existing pipeline is responsible for actual read-back.
    """
    plan = pipeline.read_plan(root, "research/experiments/pipeline.json")
    failures = {"failure_type", "failure_message", "http_status"}
    if (
        type(receipt.get("schema_version")) is not int
        or receipt["schema_version"] != 1
        or receipt.get("command") != "inventory-inputs"
        or failures & receipt.keys()
        or receipt.get("record_type") != "pipeline_inventory"
        or receipt.get("status") != "complete"
        or receipt.get("plan_sha256") != plan.sha256
    ):
        raise pub.ReleaseError("complete matching pipeline inventory required")
    try:
        source = bronze.revision(receipt.get("source_revision"))
        revision = bronze.revision(receipt.get("hub_revision"))
        by_id = bronze.index(receipt.get("releases"), "release_id")
    except (KeyError, ValueError) as exc:
        raise pub.ReleaseError("invalid inventory identity") from exc
    if not by_id or set(by_id) != {item.id for item in plan.releases}:
        raise pub.ReleaseError("release evidence is duplicated, missing or extra")
    rows: list[Record] = []
    for item in sorted(plan.releases, key=lambda release: release.id):
        observed = by_id[item.id]
        selected = item.manifest["objects"]
        # Keep operator annotations out of the public rows. Bind every typed input
        # field and the complete remote payload set, including generated manifests.
        try:
            pin = bronze.revision(item.revision or revision)
            expected = pipeline.input_receipt(plan, item, pin, source)
            received = {key: observed.get(key) for key in expected}
            if failures & observed.keys() or not same(received, expected):
                raise ValueError("release evidence differs from the exact source contract")
            bronze.check_readback(item, observed, None)
        except (KeyError, ValueError) as exc:
            raise pub.ReleaseError("invalid release evidence or readback") from exc
        rows.append(
            {
                "release_id": item.id,
                "manifest_sha256": pipeline.digest(item.content),
                "manifest_url": f"{pub.REPOSITORY}/blob/{source}/{item.path}",
                "hub_revision": pin,
                "object_count": len(selected),
                "declared_bytes": sum(obj["size_bytes"] for obj in selected),
                "rights": "source-specific; consult the manifest and retained notices",
                "scientific_admission": "not established by transfer or this inventory",
            }
        )
    return {
        "schema_version": 1,
        "record_type": "received_release_metadata_projection",
        "source_revision": source,
        "plan_sha256": plan.sha256,
        "hub_revision": revision,
        "release_count": len(rows),
        "declared_object_count": sum(row["object_count"] for row in rows),
        "count_unit": "manifest entries; repeated paths are not unique files or people",
        "readback_receipt_sha256": pipeline.digest(
            json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode()
        ),
        "readback_receipt_digest_encoding": "parsed JSON, sorted keys, compact UTF-8",
        "releases": rows,
    }


def croissant(value: Record, *, inventory_context: bool = False) -> Record:
    """Emit an inline metadata RecordSet; no raw data URL or loader is introduced."""
    fields = (
        ("release_id", "Text"),
        ("manifest_sha256", "Text"),
        ("manifest_url", "URL"),
        ("hub_revision", "Text"),
        ("object_count", "Integer"),
        ("declared_bytes", "Integer"),
        ("rights", "Text"),
        ("scientific_admission", "Text"),
    )
    document: Record = {
        "@context": CONTEXT,
        "@type": "sc:Dataset",
        "name": "Rare Omics Atlas release metadata",
        "description": (
            "Metadata-only inventory of received source-bound releases. Counts are "
            "manifest entries, not distinct files, assays or people. Source data and "
            "clinical or scientific admission are outside this metadata projection."
        ),
        "url": HUB + "/tree/" + value["hub_revision"],
        "identifier": value["hub_revision"],
        "citeAs": "Rare Omics Atlas release metadata; consume the cited immutable Hub revision.",
        "license": HUB + "/blob/" + value["hub_revision"] + "/LICENSES.md",
        "conformsTo": "http://mlcommons.org/croissant/1.1",
        "recordSet": [
            {
                "@type": "cr:RecordSet",
                "@id": "releases",
                "name": "releases",
                "description": "Exact registered release metadata; no raw observations.",
                "field": [
                    {
                        "@type": "cr:Field",
                        "@id": "releases/" + name,
                        "name": name,
                        "dataType": "sc:" + kind,
                    }
                    for name, kind in fields
                ],
                "data": [
                    {"releases/" + key: row[key] for key, _ in fields} for row in value["releases"]
                ],
            }
        ],
    }
    if inventory_context:
        # The inventory has no shared organism, assay or protocol.
        rights = {
            "codeLicense": "Apache-2.0",
            "datasetRedistributionRights": (
                "The code license grants no dataset rights. Consult each source's terms "
                "and the notices for its release before redistribution."
            ),
            "codeAndDataRightsSeparated": True,
        }
        extension = {
            "rightsBoundary": rights,
            "admits_real_cohorts": False,
            "promotes_a08": False,
        }
        contextualize(document, extension)
    return document


def contextualize(document: Record, extension: Record) -> None:
    """Keep project terms out of Schema.org and bind the version to the visible metadata."""
    terms = (
        "bioCroissant",
        *extension,
        *extension["rightsBoundary"],
        *extension.get("organism", {}),
    )
    context: Record = {**CONTEXT, **{key: f"{HUB}#{key}" for key in terms}}
    if "organism" in extension:
        # The publication date and identifiers are independent of the default language.
        xsd = "http://www.w3.org/2001/XMLSchema#"
        context["datePublished"] = {"@id": "sc:datePublished", "@type": xsd + "date"}
        for key in ("ncbiTaxonId", "scientificName", "codeLicense", "protocolReference"):
            datatype = "anyURI" if key == "protocolReference" else "string"
            context[key] = {"@id": context[key], "@type": xsd + datatype}
    document["@context"] = context
    document["bioCroissant"] = extension
    document.pop("version", None)
    body = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
    document["version"] = "1.0.0+sha256." + pipeline.digest(body)


def cell_line_metadata(root: Path) -> Record:
    """Reissue only the reviewed GSE299394 table identities with explicit JSON-LD terms."""
    root = root.resolve()
    folder = "research/qualification/release-metadata-readback-2026-12-27/"

    def checked(name: str, expected: str) -> bytes:
        path = root / name
        if not path.is_file() or path.resolve() != path:
            raise pub.ReleaseError(f"missing or linked cell-line source: {name}")
        raw = path.read_bytes()
        if pipeline.digest(raw) != expected:
            raise pub.ReleaseError(f"cell-line source changed: {name}")
        return raw

    review = pipeline.load_json(
        checked(
            folder + "cell-line-review.json",
            "d766c552b8fcee892019316892cb7d5f1bbb6339a267eae60794b6485ce35c3f",
        )
    )
    for name, digest in review["reviewed_inputs"].items():
        checked(name, digest)
    profile = folder + "cell-line-metadata.json"
    document = pipeline.load_json(checked(profile, review["reviewed_sources"][profile]))
    published = pipeline.load_json(
        checked(
            folder + "cell-line-publication-2027-01-01.json",
            "0645522f27dcf93500efd50cada84a5155581b4e0f2f6673ea32f5dcd212724b",
        )
    )
    document["datePublished"] = published["release_date"]
    contextualize(document, document["bioCroissant"])
    return document


def check_export(directory: Path, expected: dict[str, bytes]) -> None:
    """Require exactly the files and bytes produced by the selected export."""
    if (
        directory.is_symlink()
        or not directory.is_dir()
        or {p.name for p in directory.iterdir()} != expected.keys()
    ):
        raise pub.ReleaseError("expected only the requested metadata files")
    for name, data in expected.items():
        path = directory / name
        if (
            path.is_symlink()
            or not path.is_file()
            or path.stat().st_size != len(data)
            or path.read_bytes() != data
        ):
            raise pub.ReleaseError(f"{name} differs from the verified receipt")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--receipt", type=Path, help="Verified pipeline input inventory")
    source.add_argument(
        "--cell-line",
        choices=("GSE299394",),
        help="Export only the three reviewed Silver table identities for this cell line",
    )
    parser.add_argument(
        "--inventory-context",
        action="store_true",
        help="Include the metadata version, source rights and admission limits in the export or check",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="Write and check a new metadata directory")
    mode.add_argument("--check", type=Path, help="Compare an existing export without writing")
    args = parser.parse_args()
    if args.cell_line:
        if args.inventory_context:
            parser.error("--inventory-context requires --receipt")
        documents = {"croissant.json": cell_line_metadata(args.root)}
    else:
        value = inventory(args.root, pipeline.load_json(args.receipt.read_bytes()))
        documents = {
            "release-inventory.json": value,
            "croissant.json": croissant(value, inventory_context=args.inventory_context),
        }
    files = {name: (json.dumps(doc, indent=2) + "\n").encode() for name, doc in documents.items()}
    if args.check is not None:
        check_export(args.check, files)
        return
    args.out.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (args.out / name).write_bytes(data)
    check_export(args.out, files)


if __name__ == "__main__":
    main()
