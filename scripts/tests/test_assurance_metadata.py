from __future__ import annotations

import copy
import hashlib
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assurance_metadata as module
from a08_biocroissant_validator import validate_croissant_document


class MetadataProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        registry = self.root / "research/experiments/pipeline.json"
        registry.parent.mkdir(parents=True)
        entries = []
        for name, mode in (("fixture-b", "publish"), ("fixture-a", "reuse")):
            manifest = {
                "schema_version": 1,
                "repo_id": module.pub.HUB_REPOSITORY,
                "release_id": name,
                "objects": [
                    {
                        "kind": "metadata",
                        "source_path": "research/public.json",
                        "path_in_repo": "metadata/" + name + ".json",
                        "size_bytes": 2,
                        "sha256": hashlib.sha256(b"{}").hexdigest(),
                        "redistribution_basis": "invented fixture",
                    }
                ],
            }
            path = "research/" + name + ".json"
            raw = json.dumps(manifest).encode()
            (self.root / path).write_bytes(raw)
            entry = {
                "id": name,
                "manifest": path,
                "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                "mode": mode,
                "consumer_stages": [],
            }
            if mode == "reuse":
                entry["revision"] = "c" * 40
            entries.append(entry)
        registry.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "dataset_repo_id": module.pub.HUB_REPOSITORY,
                    "experiment_id": "invented-metadata-test",
                    "input_releases": entries,
                }
            )
        )
        self.registry = registry
        self.refresh()

    def refresh(self):
        plan = module.pipeline.read_plan(self.root, "research/experiments/pipeline.json")
        self.receipt = {
            "schema_version": 1,
            "command": "inventory-inputs",
            "record_type": "pipeline_inventory",
            "status": "complete",
            "source_revision": "a" * 40,
            "hub_revision": "b" * 40,
            "plan_sha256": plan.sha256,
            "releases": [
                module.pipeline.input_receipt(plan, item, item.revision or "b" * 40, "a" * 40)
                for item in plan.releases
            ],
        }

        for row, item in zip(self.receipt["releases"], plan.releases, strict=True):
            objects = row["objects"].copy()
            if not item.legacy:
                objects.append(
                    {
                        "path_in_repo": module.pub.generated_paths(item.manifest)[0],
                        "size_bytes": len(item.content),
                        "sha256": hashlib.sha256(item.content).hexdigest(),
                    }
                )
            row["remote_objects"] = [
                {
                    "path_in_repo": o["path_in_repo"],
                    "size_bytes": o["size_bytes"],
                    "local_sha256": o["sha256"],
                    "observed_hash": o["sha256"],
                    "status": "verified",
                    "verification_method": "download_sha256",
                }
                for o in objects
            ]

    def project(self, receipt=None):
        return module.inventory(self.root, self.receipt if receipt is None else receipt)

    def test_counts_and_distinct_reuse_revision(self):
        result = self.project()
        self.assertEqual(result["release_count"], 2)
        self.assertEqual(result["declared_object_count"], 2)
        self.assertEqual([x["release_id"] for x in result["releases"]], ["fixture-a", "fixture-b"])
        self.assertEqual([x["hub_revision"] for x in result["releases"]], ["c" * 40, "b" * 40])
        self.assertEqual([x["declared_bytes"] for x in result["releases"]], [2, 2])
        for row in result["releases"]:
            self.assertIn("not established", row["scientific_admission"])
            self.assertIn("/blob/" + "a" * 40 + "/", row["manifest_url"])

    def test_missing_failed_stale_or_wrong_kind_not_received(self):
        for key, value in (
            ("record_type", "pipeline_publication"),
            ("status", "failed"),
            ("status", "unavailable"),
            ("plan_sha256", "0" * 64),
            ("source_revision", "main"),
            ("hub_revision", "main"),
        ):
            with (
                self.subTest(key=key, value=value),
                self.assertRaises(module.pub.ReleaseError),
            ):
                self.project({**self.receipt, key: value})

    def test_only_a_complete_input_inventory_can_be_projected(self):
        for key, value in (
            ("schema_version", True),
            ("schema_version", 1.0),
            ("schema_version", 2),
            ("command", "publish-inputs"),
            ("failure_type", "error"),
            ("failure_message", "error"),
            ("http_status", 503),
            ("hub_revision", "0" * 40),
        ):
            with (
                self.subTest(key=key, value=value),
                self.assertRaises(module.pub.ReleaseError),
            ):
                self.project({**self.receipt, key: value})
        altered = copy.deepcopy(self.receipt)
        altered["source_revision"] = "0" * 40
        for row in altered["releases"]:
            row["source_revision"] = altered["source_revision"]
        with self.assertRaises(module.pub.ReleaseError):
            self.project(altered)
        for field in ("command", "schema_version"):
            with self.assertRaises(module.pub.ReleaseError):
                self.project({k: v for k, v in self.receipt.items() if k != field})

    def test_every_registered_object_and_manifest_must_have_a_verified_observation(
        self,
    ):
        for slot in (0, 1):
            for change in (
                lambda r: r.pop("remote_objects"),
                lambda r: r["remote_objects"].pop(0),
                lambda r: r["remote_objects"].pop(1),
                lambda r: r["remote_objects"].append(r["remote_objects"][0]),
                lambda r: r["remote_objects"][0].update(observed_hash="f" * 64),
                lambda r: r["remote_objects"][0].update(verification_method="unknown"),
                lambda r: r["remote_objects"][0].update(status="unavailable"),
                lambda r: r["remote_objects"][1].update(local_sha256="a" * 64),
                lambda r: r["remote_objects"][0].update(size_bytes=2.0),
                lambda r: r["remote_objects"][0].pop("path_in_repo"),
                lambda r: r.update(schema_version=True),
                lambda r: r["objects"][0].update(size_bytes=2.0),
                lambda r: r["objects"][0].update(size_bytes=float("nan")),
                lambda r: r["remote_objects"][1].update(size_bytes=float("inf")),
                lambda r: r.update(failure_message="failure"),
                lambda r: r.update(failure_type="InputUnavailable"),
                lambda r: r.update(http_status=403),
                lambda r: r.update(release_id=[]),
                lambda r: r.pop("release_id"),
            ):
                altered = copy.deepcopy(self.receipt)
                change(altered["releases"][slot])
                with (
                    self.subTest(slot=slot, change=change),
                    self.assertRaises(module.pub.ReleaseError),
                ):
                    self.project(altered)
        row = self.receipt["releases"][0]
        row["remote_objects"].reverse()
        row["remote_objects"][1]["verification_method"] = "lfs_sha256"
        self.assertEqual(self.project()["declared_object_count"], 2)

    def test_cli_does_not_stage_output_for_a_missing_readback(self):
        self.receipt["releases"][1].pop("remote_objects")
        receipt = self.root / "broken.json"
        receipt.write_text(json.dumps(self.receipt))
        output = self.root / "unverified"
        with (
            patch.object(
                sys,
                "argv",
                [
                    "script",
                    "--receipt",
                    str(receipt),
                    "--root",
                    str(self.root),
                    "--out",
                    str(output),
                ],
            ),
            self.assertRaises(module.pub.ReleaseError),
        ):
            module.main()
        self.assertFalse(output.exists())

    def test_legacy_reuse_requires_payload_but_no_generated_manifest(self):
        plan = json.loads(self.registry.read_text())
        reuse = plan["input_releases"][1]
        path = self.root / reuse["manifest"]
        manifest = json.loads(path.read_text())
        del manifest["release_id"]
        manifest["stage_id"] = reuse["id"] = "2026-11-22-metadata-subset"
        path.write_text(json.dumps(manifest))
        reuse["manifest_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.registry.write_text(json.dumps(plan))
        self.refresh()
        self.assertEqual(self.project()["releases"][0]["release_id"], reuse["id"])
        self.receipt["releases"][1]["remote_objects"].clear()
        with self.assertRaises(module.pub.ReleaseError):
            self.project()

    def test_empty_family_and_even_a_registered_zero_reuse_pin_are_held(self):
        plan = json.loads(self.registry.read_text())
        plan["input_releases"][1]["revision"] = "0" * 40
        self.registry.write_text(json.dumps(plan))
        self.refresh()
        with self.assertRaises(module.pub.ReleaseError):
            self.project()
        plan["input_releases"].clear()
        self.registry.write_text(json.dumps(plan))
        self.refresh()
        with self.assertRaises(module.pub.ReleaseError):
            self.project()

    def test_full_release_family_is_required(self):
        for rows in (
            self.receipt["releases"][:1],
            self.receipt["releases"] * 2,
            [*self.receipt["releases"], {"release_id": "unregistered"}],
            "not-a-list",
        ):
            with self.subTest(rows=rows), self.assertRaises(module.pub.ReleaseError):
                self.project({**self.receipt, "releases": rows})

    def test_exact_evidence_fields_cannot_be_changed(self):
        row = self.receipt["releases"][0]
        for key in row:
            for value in (None, "changed"):
                altered = copy.deepcopy(self.receipt)
                altered["releases"][0][key] = value
                with (
                    self.subTest(key=key, value=value),
                    self.assertRaises(module.pub.ReleaseError),
                ):
                    self.project(altered)

    def test_selected_objects_and_registry_changes_are_rejected(self):
        altered = copy.deepcopy(self.receipt)
        altered["releases"][0]["objects"][0]["size_bytes"] += 1
        with self.assertRaises(module.pub.ReleaseError):
            self.project(altered)
        path = self.root / "research/fixture-a.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(module.pub.ReleaseError, "manifest changed"):
            self.project()

    def test_private_and_raw_fields_are_not_projected(self):
        altered = copy.deepcopy(self.receipt)
        altered["operator_note"] = "private invented note"
        altered["releases"][0]["private_note"] = "private invented note"
        result = self.project(altered)
        self.assertNotIn("private invented", json.dumps(result))
        document = module.croissant(result)
        self.assertNotIn("contentUrl", json.dumps(document))
        self.assertEqual(document["conformsTo"], "http://mlcommons.org/croissant/1.1")
        self.assertEqual(
            document["recordSet"][0]["data"],
            [{"releases/" + k: v for k, v in row.items()} for row in result["releases"]],
        )
        self.assertEqual(len(document["recordSet"][0]["field"]), 8)
        result["releases"][1]["private_note"] = "private invented note"
        self.assertEqual(module.croissant(result), document)
        self.assertIn("/" + "b" * 40 + "/LICENSES.md", document["license"])

    def test_inventory_context_keeps_the_mixed_biology_unassigned(self):
        result = self.project()
        previous = module.croissant(result)
        snapshot = json.dumps(previous, indent=2)
        document = module.croissant(result, inventory_context=True)
        terms = (
            "bioCroissant",
            "rightsBoundary",
            "codeLicense",
            "datasetRedistributionRights",
            "codeAndDataRightsSeparated",
            "admits_real_cohorts",
            "promotes_a08",
        )
        prefix = "https://huggingface.co/datasets/edithatogo/rare-omics-atlas#"
        self.assertEqual(
            document["@context"],
            {**previous["@context"], **{key: prefix + key for key in terms}},
        )
        self.assertTrue(set(terms).isdisjoint(previous["@context"]))
        self.assertEqual(
            {k: v for k, v in document.items() if k not in ("bioCroissant", "version", "@context")},
            {k: v for k, v in previous.items() if k != "@context"},
        )
        self.assertEqual(json.dumps(module.croissant(result), indent=2), snapshot)
        self.assertNotIn("version", previous)
        self.assertNotIn("bioCroissant", previous)
        bio = document["bioCroissant"]
        self.assertEqual(set(bio), {"rightsBoundary", "admits_real_cohorts", "promotes_a08"})
        self.assertIs(bio["admits_real_cohorts"], False)
        self.assertIs(bio["promotes_a08"], False)
        self.assertEqual(bio["rightsBoundary"]["codeLicense"], "Apache-2.0")
        self.assertIs(bio["rightsBoundary"]["codeAndDataRightsSeparated"], True)
        self.assertIn("no dataset rights", bio["rightsBoundary"]["datasetRedistributionRights"])
        self.assertTrue(validate_croissant_document(document, require_biocroissant=False).valid)
        strict = validate_croissant_document(document)
        self.assertFalse(strict.valid)
        self.assertEqual(
            sorted(f.code for f in strict.findings),
            [
                "missing_biocroissant_assay_type",
                "missing_biocroissant_organism",
                "missing_biocroissant_protocol_reference",
            ],
        )

    def test_inventory_version_covers_only_the_public_document(self):
        result = self.project()

        def export():
            return module.croissant(result, inventory_context=True)

        first = export()
        public = dict(first)
        version = public.pop("version")
        data = json.dumps(public, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(version, "1.0.0+sha256." + hashlib.sha256(data).hexdigest())
        result["releases"][0]["private_note"] = "internal annotation"
        result["readback_receipt_sha256"] = "e" * 64
        self.assertEqual(export(), first)
        result["releases"][0]["declared_bytes"] += 1
        self.assertNotEqual(export()["version"], version)

    def test_inventory_context_must_match_on_readback(self):
        current, prior = self.root / "current", self.root / "prior"
        option = "--inventory-context"
        self.run_cli("--out", prior)
        self.run_cli("--out", current, option)
        self.assertEqual(
            (current / "release-inventory.json").read_bytes(),
            (prior / "release-inventory.json").read_bytes(),
        )
        self.run_cli("--check", current, option)
        for folder, flags in ((prior, (option,)), (current, ())):
            with self.assertRaises(module.pub.ReleaseError):
                self.run_cli("--check", folder, *flags)
        path = current / "croissant.json"
        doc = json.loads(path.read_bytes())
        self.assertEqual(doc, module.croissant(self.project(), inventory_context=True))
        for field in ("admits_real_cohorts", "promotes_a08"):
            changed = copy.deepcopy(doc)
            changed["bioCroissant"][field] = True
            path.write_text(json.dumps(changed, indent=2) + "\n")
            with self.assertRaises(module.pub.ReleaseError):
                self.run_cli("--check", current, option)
            self.assertIs(json.loads(path.read_bytes())["bioCroissant"][field], True)

    def run_cli(self, option, destination, *flags):
        receipt = self.root / "receipt.json"
        receipt.write_text(json.dumps(self.receipt))
        argv = [
            "script",
            "--root",
            str(self.root),
            "--receipt",
            str(receipt),
            option,
            str(destination),
            *flags,
        ]
        with patch.object(sys, "argv", argv):
            module.main()

    def test_check_replays_the_exact_receipt_without_writing(self):
        output = self.root / "metadata"
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", output)
        self.assertFalse(output.exists())
        self.run_cli("--out", output)
        files = {p: p.read_bytes() for p in output.iterdir()}
        argv = [
            str(module.__file__),
            "--root",
            str(self.root),
            "--receipt",
            str(self.root / "receipt.json"),
            "--check",
            str(output),
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(Path, "write_bytes", side_effect=AssertionError),
            patch.object(Path, "write_text", side_effect=AssertionError),
        ):
            runpy.run_path(str(module.__file__), run_name="__main__")
        self.receipt["operator_note"] = "invented annotation"
        with self.assertRaisesRegex(module.pub.ReleaseError, "release-inventory.json"):
            self.run_cli("--check", output)
        self.receipt["status"] = "failed"
        with self.assertRaisesRegex(module.pub.ReleaseError, "complete matching"):
            self.run_cli("--check", output)
        self.assertEqual(files, {p: p.read_bytes() for p in output.iterdir()})

    def test_check_rejects_schema_valid_changes_to_either_or_both_files(self):
        folder = self.root / "pair"
        self.run_cli("--out", folder)
        inventory = folder / "release-inventory.json"
        document = folder / "croissant.json"
        original = inventory.read_bytes()
        published = document.read_bytes()
        for index, row in enumerate(self.project()["releases"]):
            for key, value in row.items():
                other = value + 1 if isinstance(value, int) else "x" + value[1:]
                self.assertNotEqual(other, value)
                a = json.loads(original)
                b = json.loads(published)
                a["releases"][index][key] = other
                b["recordSet"][0]["data"][index]["releases/" + key] = other
                for first, second in ((True, False), (False, True), (True, True)):
                    with self.subTest(index=index, key=key, inventory=first, document=second):
                        inventory.write_bytes(
                            (json.dumps(a, indent=2) + "\n").encode() if first else original
                        )
                        document.write_bytes(
                            (json.dumps(b, indent=2) + "\n").encode() if second else published
                        )
                        with self.assertRaises(module.pub.ReleaseError):
                            self.run_cli("--check", folder)
        inventory.write_bytes(original)
        document.write_bytes(published)
        self.run_cli("--check", folder)

    def test_check_requires_just_the_two_regular_files(self):
        folder = self.root / "pair"
        self.run_cli("--out", folder)
        document = folder / "croissant.json"
        notes = folder / "unreviewed.txt"
        notes.write_text("invented")
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", folder)
        notes.unlink()
        original = document.read_bytes()
        document.write_bytes(original + b" ")
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", folder)
        document.unlink()
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", folder)
        document.mkdir()
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", folder)

    @unittest.skipIf(
        sys.platform == "win32",
        "Creating symlinks on Windows can require additional rights",
    )
    def test_check_rejects_links_even_to_identical_content(self):
        folder = self.root / "pair"
        self.run_cli("--out", folder)
        alias = self.root / "alias"
        alias.symlink_to(folder, target_is_directory=True)
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", alias)
        path = folder / "croissant.json"
        copy_path = path.rename(self.root / "copy")
        path.symlink_to(copy_path)
        with self.assertRaises(module.pub.ReleaseError):
            self.run_cli("--check", folder)

    def test_export_checks_the_written_contents(self):
        target = self.root / "pair"
        write = Path.write_bytes

        def truncate(path, data):
            return write(path, data[:-1] if path.name == "croissant.json" else data)

        with (
            patch.object(Path, "write_bytes", truncate),
            self.assertRaisesRegex(module.pub.ReleaseError, "croissant.json"),
        ):
            self.run_cli("--out", target)
        self.assertTrue((target / "release-inventory.json").is_file())

    def test_cli_preserves_existing_outputs(self):
        receipt = self.root / "receipt.json"
        receipt.write_text(json.dumps(self.receipt))
        out = self.root / "derived"
        command = [
            sys.executable,
            str(Path(module.__file__)),
            "--root",
            str(self.root),
            "--receipt",
            str(receipt),
            "--out",
            str(out),
        ]
        with patch.object(sys, "argv", command[1:]):
            module.main()
        before = {path.name: path.read_bytes() for path in out.iterdir()}
        self.assertEqual(set(before), {"release-inventory.json", "croissant.json"})
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, {path.name: path.read_bytes() for path in out.iterdir()})


if __name__ == "__main__":
    unittest.main()
