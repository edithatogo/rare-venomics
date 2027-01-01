"""Check the dated GSE299394 export and its strict read-only comparison."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a08_biocroissant_validator as validator
import assurance_metadata as metadata

ROOT = Path(__file__).resolve().parents[2]
QUALIFICATION = ROOT / "research/qualification"
SILVER = QUALIFICATION / "methylation-silver-2026-12-26"
PROFILE = QUALIFICATION / "release-metadata-readback-2026-12-27/cell-line-metadata.json"
REVISION = "e1ed5656abb5892102b2dc56f1bd9d7a497017cb"
NORMALIZATION = "e3dc8fe686638211a99181445e7846890d65905f782a8aee62bbf1d3b7231db2"
FOLDER = f"silver/methylation/gse299394/{NORMALIZATION}/"


class CellLineExport(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "out"
        review = PROFILE.with_name("cell-line-review.json")
        inputs = json.loads(review.read_bytes())["reviewed_inputs"]
        self.published = PROFILE.with_name("cell-line-publication-2027-01-01.json")
        self.required = [self.published, review, PROFILE, *(ROOT / name for name in inputs)]
        for source in self.required:
            path = self.root / source.relative_to(ROOT)
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, path)

    def export(self, mode: str, *extra: str) -> None:
        argv = ["script", "--root", str(self.root), "--cell-line", "GSE299394", mode, str(self.out)]
        with patch.object(sys, "argv", [*argv, *extra]):
            metadata.main()

    def test_historical_review_references_are_intact(self) -> None:
        review = json.loads(PROFILE.with_name("cell-line-review.json").read_bytes())
        sources = {
            **review["reviewed_inputs"],
            **review["reviewed_sources"],
            str(PROFILE.with_suffix(".md").relative_to(ROOT)): review["documentation_sha256"],
        }
        self.assertEqual(len(sources), 10)
        for name, digest in sources.items():
            with self.subTest(name=name):
                path = ROOT / name
                self.assertEqual(path, path.resolve())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)

    def test_explicit_terms_preserve_the_exact_three_tables(self) -> None:
        self.export("--out")
        self.export("--check")
        target = self.out / "croissant.json"
        self.assertEqual(list(self.out.iterdir()), [target])
        got = json.loads(target.read_bytes())
        report = validator.validate_croissant_document(
            got, require_version=True, require_biocroissant=True
        )
        self.assertTrue(report.valid, report.findings)
        version = got.pop("version")
        body = json.dumps(got, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(version, "1.0.0+sha256." + hashlib.sha256(body).hexdigest())
        profile = json.loads(PROFILE.read_bytes())
        profile.pop("version")
        context = got.pop("@context")
        expected = profile.pop("@context")
        self.assertEqual(got.pop("datePublished"), "2026-12-26")
        self.assertEqual(got, profile)
        expected["datePublished"] = {
            "@id": "sc:datePublished",
            "@type": "http://www.w3.org/2001/XMLSchema#date",
        }
        terms = (
            "bioCroissant",
            "organism",
            "scientificName",
            "ncbiTaxonId",
            "assayType",
            "protocolReference",
            "rightsBoundary",
            "codeLicense",
            "datasetRedistributionRights",
            "codeAndDataRightsSeparated",
            "admits_real_cohorts",
            "promotes_a08",
        )
        for key in terms:
            iri = "https://huggingface.co/datasets/edithatogo/rare-omics-atlas#" + key
            if key in {"scientificName", "ncbiTaxonId", "protocolReference", "codeLicense"}:
                kind = "anyURI" if key == "protocolReference" else "string"
                expected[key] = {"@id": iri, "@type": "http://www.w3.org/2001/XMLSchema#" + kind}
            else:
                expected[key] = iri
        self.assertEqual(context, expected)

    def test_publication_date_is_tied_to_the_same_five_files(self) -> None:
        dated = json.loads(self.published.read_bytes())
        event = dated["publisher"]
        receipt = (SILVER / "publication-receiving.json").read_bytes()
        self.assertEqual(dated["publication_record_sha256"], hashlib.sha256(receipt).hexdigest())
        run = json.loads(receipt)
        producer = run["producer"]
        self.assertEqual(event["id"], producer["run_id"])
        self.assertEqual(event["run_attempt"], producer["attempt"])
        self.assertEqual(event["head_sha"], producer["checkout"])
        self.assertEqual(event["path"], run["workflow"])
        self.assertEqual(event["conclusion"], "success")
        self.assertEqual(dated["release_date"], dated["commit_utc"][:10])
        stamp = datetime.fromisoformat(dated["commit_utc"])
        self.assertLessEqual(datetime.fromisoformat(event["run_started_at"]), stamp)
        self.assertLessEqual(stamp, datetime.fromisoformat(event["updated_at"]))
        self.assertEqual(dated["directory"], FOLDER)
        self.assertEqual(dated["commit"], REVISION)
        self.assertEqual(dated["dataset"], run["hub_repository"])
        self.assertEqual(dated["release"], run["publication"]["release_id"])
        scans = dated["paths_info"]
        self.assertEqual(scans["parent"]["revision"], run["publication"]["hub_parent_commit"])
        self.assertEqual(scans["published"]["revision"], REVISION)
        self.assertEqual(
            {k: r["paths_found"] for k, r in scans.items()},
            {"parent": 0, "published": 5, "current": 5},
        )
        observed = {
            q["path_in_repo"].removeprefix(FOLDER): (
                q["observed_hash"],
                q["size_bytes"],
                q["verification_method"],
            )
            for q in run["publication"]["remote_objects"]
            if q["path_in_repo"].startswith(FOLDER)
        }
        self.assertEqual(
            observed,
            {k: (v["sha256"], v["size_bytes"], v["method"]) for k, v in dated["files"].items()},
        )
        for key in (
            "participant_measurements",
            "scientific_admission",
            "promotes_a08",
            "table_payloads_retrieved",
        ):
            self.assertIs(dated[key], False)

    def test_all_reviewed_inputs_are_needed_before_writing(self) -> None:
        for source in self.required:
            path = self.root / source.relative_to(ROOT)
            for fault in ("absent", "different", "linked"):
                with self.subTest(source=source.name, fault=fault):
                    path.unlink()
                    if fault == "different":
                        path.write_bytes(source.read_bytes() + b" ")
                    elif fault == "linked":
                        path.symlink_to(source)
                    with self.assertRaises(metadata.pub.ReleaseError):
                        self.export("--out")
                    self.assertFalse(self.out.exists())
                    path.unlink(missing_ok=True)
                    shutil.copyfile(source, path)

    def test_source_is_checked_again_when_reading(self) -> None:
        self.export("--out")
        target = self.out / "croissant.json"
        before = target.read_bytes()
        (self.root / PROFILE.relative_to(ROOT)).write_bytes(b"{}")
        with self.assertRaises(metadata.pub.ReleaseError):
            self.export("--check")
        self.assertEqual(target.read_bytes(), before)

    def test_version_cannot_authorize_a_changed_record(self) -> None:
        self.export("--out")
        target = self.out / "croissant.json"
        record = json.loads(target.read_bytes())
        record["@context"]["admits_real_cohorts"] = "https://schema.org/admits_real_cohorts"
        record.pop("version")
        body = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
        record["version"] = "1.0.0+sha256." + hashlib.sha256(body).hexdigest()
        altered = (json.dumps(record, indent=2) + "\n").encode()
        target.write_bytes(altered)
        with self.assertRaises(metadata.pub.ReleaseError):
            self.export("--check")
        self.assertEqual(target.read_bytes(), altered)

    def test_modes_cannot_be_mixed(self) -> None:
        for flags in (("--receipt", "inventory.json"), ("--inventory-context",)):
            with (
                self.subTest(flags=flags),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as exc,
            ):
                self.export("--out", *flags)
            self.assertEqual(exc.exception.code, 2)
            self.assertFalse(self.out.exists())
        self.export("--out")
        (self.out / "release-inventory.json").write_bytes(b"{}")
        with self.assertRaises(metadata.pub.ReleaseError):
            self.export("--check")
