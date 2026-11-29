"""Selected-source identity, disclosure and biological-unit regressions."""

import copy
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import venomics_metadata as metadata

CANARY = "fixture.contact@example.invalid"


def pubmed_fixture():
    records = {
        uid: {
            "uid": uid,
            "doctype": "citation",
            "title": f"Synthetic publication {uid}",
            "pubdate": "2026 Dec",
            "epubdate": "2026 Sep",
            "fulljournalname": "Synthetic journal",
            "articleids": [{"idtype": "pubmed", "value": uid}],
            "authors": [{"name": CANARY}],
            "abstract": CANARY,
        }
        for uid in metadata.PMIDS
    }
    records[metadata.PMIDS[0]]["articleids"].append({"idtype": "doi", "value": "10.0000/synthetic"})
    records[metadata.PMIDS[1]]["epubdate"] = ""
    return {"header": {"type": "esummary"}, "result": {"uids": list(metadata.PMIDS), **records}}


def crossref_fixture():
    return {
        "status": "ok",
        "message-type": "work",
        "message": {
            "DOI": metadata.UQ_DOI,
            "type": "dissertation",
            "title": ["Synthetic thesis about venom"],
            "degree": ["PhD Thesis"],
            "publisher": "Synthetic university",
            "author": [{"family": CANARY}],
            "abstract": CANARY,
        },
    }


def biosample_fixture(filename):
    ids, taxid, organism, project = metadata.ANIMAL_SOURCES[filename]
    root = ET.Element("BioSampleSet")
    for index, accession in enumerate(ids):
        sample = ET.SubElement(
            root,
            "BioSample",
            access="public",
            accession=accession,
            id=str(int(accession[4:])),
        )
        identifiers = ET.SubElement(sample, "Ids")
        ET.SubElement(identifiers, "Id", db="BioSample", is_primary="1").text = accession
        ET.SubElement(identifiers, "Id", db_label="Sample name").text = CANARY
        description = ET.SubElement(sample, "Description")
        taxon = ET.SubElement(description, "Organism", taxonomy_id=taxid, taxonomy_name=organism)
        ET.SubElement(taxon, "OrganismName").text = organism
        ET.SubElement(description, "Comment").text = CANARY
        ET.SubElement(sample, "Status", status="live")
        attributes = ET.SubElement(sample, "Attributes")
        tissues = (
            ["gastric cirri", "ovaries", "tentacle", "rhopalium", "pooled larvae"]
            if project == "312373"
            else ["testis", "15 polyps, complete", "7 juvenile jellyfish, complete"]
        )
        values = {"tissue": tissues[index], "dev_stage": "source literal", "contact": CANARY}
        if project == "312373":
            values.update(sex="not applicable", specimen_voucher="SYNTHETIC:VOUCHER:1")
        for key, value in values.items():
            ET.SubElement(
                attributes, "Attribute", attribute_name=key, harmonized_name=key
            ).text = value
        links = ET.SubElement(sample, "Links")
        ET.SubElement(
            links, "Link", target="bioproject", type="entrez", label=f"PRJNA{project}"
        ).text = project
    return root


class VenomicsMetadata(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "pubmed-summary.json").write_text(json.dumps(pubmed_fixture()))
        (self.root / "uq-crossref.json").write_text(json.dumps(crossref_fixture()))
        for filename in metadata.ANIMAL_SOURCES:
            (self.root / filename).write_bytes(ET.tostring(biosample_fixture(filename)))

    def invoke(self, output):
        with (
            patch.object(
                sys,
                "argv",
                ["venomics_metadata.py", "--source-dir", str(self.root), "--output", str(output)],
            ),
            redirect_stderr(io.StringIO()),
        ):
            return metadata.main()

    def test_safe_projection_preserves_units_and_source_type(self):
        result = metadata.project(self.root)
        self.assertEqual(result["counts"]["bibliographic_metadata_records"], 6)
        self.assertEqual(result["counts"]["biosample_metadata_records"], 8)
        self.assertIsNone(result["counts"]["independent_animal_count"])
        self.assertIsNone(result["counts"]["independent_participant_count"])
        self.assertFalse(result["analysis_admitted"])
        self.assertEqual(result["uq_resource"]["resource_type"], "dissertation")
        self.assertNotIn("genome", result["uq_resource"])
        samples = result["biosamples"]
        self.assertEqual(len({row["specimen_voucher"] for row in samples[:5]}), 1)
        self.assertEqual(samples[4]["tissue"], "pooled larvae")
        self.assertEqual(samples[6]["tissue"], "15 polyps, complete")
        self.assertEqual(samples[7]["tissue"], "7 juvenile jellyfish, complete")
        self.assertIsNone(samples[6]["sex"])
        self.assertEqual(samples[4]["sex"], "not applicable")
        self.assertIsNone(result["publications"][1]["electronic_publication_date"])
        self.assertIsNone(result["publications"][1]["doi"])
        self.assertNotIn(CANARY, json.dumps(result))
        for source in result["source_files"]:
            self.assertEqual(source["size_bytes"], (self.root / source["file"]).stat().st_size)
            self.assertEqual(len(source["raw_response_sha256"]), 64)

    def test_pubmed_wrong_missing_duplicate_and_conflicting_ids(self):
        for kind in ("missing", "duplicate", "wrong", "extra", "record", "article", "doi", "type"):
            source = pubmed_fixture()
            result = source["result"]
            entry = result[metadata.PMIDS[0]]
            if kind == "missing":
                result["uids"].pop()
            elif kind == "duplicate":
                result["uids"][-1] = result["uids"][0]
            elif kind == "wrong":
                result["uids"][-1] = "999"
            elif kind == "extra":
                result["999"] = entry
            elif kind == "record":
                entry["uid"] = "999"
            elif kind == "article":
                entry["articleids"][0]["value"] = "999"
            elif kind == "doi":
                entry["articleids"].append({"idtype": "doi", "value": "10.0000/second"})
            else:
                source["header"]["type"] = "error"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                metadata.publications(json.dumps(source).encode())

    def test_crossref_identity_type_and_success(self):
        original = crossref_fixture()
        variants = []
        for key, value in (("DOI", "10.0000/wrong"), ("type", "dataset"), ("title", [])):
            source = copy.deepcopy(original)
            source["message"][key] = value
            variants.append(source)
        source = copy.deepcopy(original)
        source["status"] = "failed"
        variants.append(source)
        for source in variants:
            with self.subTest(source=source), self.assertRaises(ValueError):
                metadata.uq_resource(json.dumps(source).encode())

    def test_biosample_identity_public_status_and_ambiguous_fields(self):
        filename = next(iter(metadata.ANIMAL_SOURCES))
        for kind in (
            "missing",
            "duplicate",
            "accession",
            "primary",
            "taxid",
            "organism",
            "project",
            "private",
            "withdrawn",
            "attribute",
            "missing_field",
            "wrong_root",
        ):
            root = biosample_fixture(filename)
            sample = root[0]
            if kind == "missing":
                root.remove(root[-1])
            elif kind == "duplicate":
                root[-1] = copy.deepcopy(sample)
            elif kind == "accession":
                sample.set("accession", "SAMN00000000")
            elif kind == "primary":
                sample.find("./Ids/Id").text = "SAMN00000000"
            elif kind == "taxid":
                sample.find("./Description/Organism").set("taxonomy_id", "9606")
            elif kind == "organism":
                sample.find("./Description/Organism/OrganismName").text = "Homo sapiens"
            elif kind == "project":
                sample.find("./Links/Link").text = "999"
            elif kind == "private":
                sample.set("access", "controlled")
            elif kind == "withdrawn":
                sample.find("./Status").set("status", "withdrawn")
            elif kind == "attribute":
                sample.find("./Attributes").append(copy.deepcopy(sample.find("./Attributes")[0]))
            elif kind == "missing_field":
                sample.remove(sample.find("./Status"))
            else:
                root.tag = "Error"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                metadata.biosamples(ET.tostring(root), filename)

    def test_malformed_duplicate_json_keys_and_unsafe_xml(self):
        for raw in (b"{", b"[]", b'{"duplicate":1,"duplicate":2}', b'{"number":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                metadata.publications(raw)
        for raw in (b"<BioSampleSet>", b"<!DOCTYPE x><x/>", b'<!ENTITY x "boom"><x/>'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                metadata.biosamples(raw, next(iter(metadata.ANIMAL_SOURCES)))
        for value, function in ((None, metadata.text), ({}, metadata.items)):
            with self.assertRaises(ValueError):
                function(value)

    def test_failure_has_no_output_and_existing_output_is_untouched(self):
        output = self.root / "projection.json"
        self.assertEqual(self.invoke(output), 0)
        original = output.read_bytes()
        self.assertEqual(self.invoke(output), 2)
        self.assertEqual(output.read_bytes(), original)
        output.unlink()
        for raw in (b"", b"x" * (metadata.MAX_BYTES + 1), b"\xff", b"{}"):
            (self.root / "uq-crossref.json").write_bytes(raw)
            self.assertEqual(self.invoke(output), 2)
            self.assertFalse(output.exists())
        (self.root / "uq-crossref.json").unlink()
        self.assertEqual(self.invoke(output), 2)
        self.assertFalse(output.exists())

    def test_unencodable_text_and_incomplete_last_source_leave_no_output(self):
        output = self.root / "projection.json"
        source = pubmed_fixture()
        source["result"][metadata.PMIDS[0]]["title"] = "\ud800"
        (self.root / "pubmed-summary.json").write_text(json.dumps(source))
        self.assertEqual(self.invoke(output), 2)
        self.assertFalse(output.exists())
        (self.root / "pubmed-summary.json").write_text(json.dumps(pubmed_fixture()))
        (self.root / "animal-biosamples-morbakka.xml").write_text("<BioSampleSet/>")
        self.assertEqual(self.invoke(output), 2)
        self.assertFalse(output.exists())

    def test_failed_output_write_is_removed(self):
        output = self.root / "projection.json"
        output.write_bytes(b"simulated partial write")
        with (
            patch.object(metadata, "project", return_value={}),
            patch.object(Path, "open") as opened,
        ):
            opened.return_value.__enter__.return_value.write.side_effect = OSError("write failure")
            self.assertEqual(self.invoke(output), 2)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
