"""A received catalogue reaches the existing publisher only after exact validation."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/hf-release"))
sys.path.insert(0, str(ROOT / "scripts/tests"))

import catalogue as production  # noqa: E402
import test_searchright_catalogue_receive as fixtures  # noqa: E402


class MemoryHub:
    """Fake the remote transport, retaining the real manifest and publisher checks."""

    def __init__(self, cache):
        self.cache = cache
        self.parent = "1" * 40
        self.revision = "2" * 40
        self.objects = {}
        self.commits = []
        self.download_revisions = []

    def repo_info(self, repo_id, *, repo_type):
        if (repo_id, repo_type) != ("edithatogo/rare-omics-atlas", "dataset"):
            raise AssertionError("unexpected publication target")
        return SimpleNamespace(private=False, sha=self.parent)

    def get_paths_info(self, *, repo_id, paths, revision, repo_type, **kwargs):
        from huggingface_hub.hf_api import RepoFile

        if revision not in (self.parent, self.revision):
            raise AssertionError("readback is not pinned")
        return [
            RepoFile(
                path=path,
                size=len(self.objects[path]),
                lfs=None,
                oid=hashlib.sha1(
                    f"blob {len(self.objects[path])}\0".encode() + self.objects[path]
                ).hexdigest(),
            )
            for path in paths
            if path in self.objects
        ]

    def create_commit(self, **arguments):
        if arguments["parent_commit"] != self.parent:
            raise AssertionError("publication lost its observed parent")
        self.commits.append(arguments)
        for operation in arguments["operations"]:
            value = operation.path_or_fileobj
            self.objects[operation.path_in_repo] = (
                value if isinstance(value, bytes) else Path(value).read_bytes()
            )
        return SimpleNamespace(
            oid=self.revision,
            commit_url=f"https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/{self.revision}",
        )

    def download(self, repo_id, path, revision):
        self.download_revisions.append(revision)
        destination = self.cache / str(len(self.download_revisions))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(self.objects[path])
        return destination


class CataloguePublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        self.root = self.work / "checkout"
        self.root.mkdir()
        self.bundle = self.work / "bundle"
        self.export_path = self.work / "export.json"
        self.collection, self.export, self.profile = fixtures.inputs()
        paths = {
            *production.CODE_PATHS,
            "scripts/model_eval.py",
            "scripts/named_artifact_receiving.py",
        }
        for relative in paths:
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            original = ROOT / relative
            if original.is_file():
                shutil.copyfile(original, destination)
            else:
                destination.write_text("reviewed synthetic fixture\n")
        # Bind only the fixture location. Receiver regeneration, Git validation,
        # manifest preparation, parent-CAS and immutable readback remain real.
        self.catalogue = production
        location = mock.patch.object(self.catalogue, "ROOT", self.root)
        location.start()
        self.addCleanup(location.stop)
        self.receiver = self.catalogue.receiver
        self.publisher = self.catalogue.pub
        self.module_locations = (
            (self.catalogue, "tools/hf-release/catalogue.py"),
            (self.publisher, "tools/hf-release/publisher.py"),
            (self.receiver, "scripts/searchright_catalogue_receive.py"),
            (sys.modules["experiment_pipeline"], "scripts/experiment_pipeline.py"),
        )
        for module, relative in self.module_locations:
            location = mock.patch.object(module, "__file__", str(self.root / relative))
            location.start()
            self.addCleanup(location.stop)
        self.profile_path = self.root / self.catalogue.PROFILE
        self.collection_path = self.root / self.receiver.COLLECTION_PATH
        self.git("init", "-q")
        self.git("config", "user.name", "Catalogue fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.hub = MemoryHub(self.work / "readback")

    def git(self, *arguments):
        return subprocess.check_output(
            ["git", "-C", str(self.root), *arguments], stderr=subprocess.PIPE, text=True
        ).strip()

    def write_json(self, path, value):
        path.write_bytes(self.receiver.canonical(value) + b"\n")

    def make_bundle(self):
        self.write_json(self.profile_path, self.profile)
        self.write_json(self.collection_path, self.collection)
        self.write_json(self.export_path, self.export)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Reviewed synthetic catalogue fixture")
        self.revision = self.git("rev-parse", "HEAD")
        self.receiver.receive(
            self.export_path,
            self.receiver.digest(self.export_path.read_bytes()),
            fixtures.PRODUCER,
            self.profile_path,
            self.revision,
            self.bundle,
            repository_root=self.root,
        )

    def live_inputs(self):
        self.collection["policy"]["live_enabled"] = True
        for source in self.export["sources"]:
            source["request"]["policy"]["live_enabled"] = True
            source["receipt"]["policy"]["live_enabled"] = True
            source["receipt"]["execution_mode"] = "live"
            source["receipt"]["endpoint"] = {
                "geo": "https://eutils.ncbi.nlm.nih.gov",
                "omicsdi": "https://www.omicsdi.org",
                "datacite": "https://api.datacite.org",
            }[source["provider_id"]]

    def publish(self, *, upload=False, bundle=None):
        return self.catalogue.publish_catalogue(
            self.root, bundle or self.bundle, self.revision, upload, self.hub
        )

    def cli(self, receipt, *, upload=False):
        arguments = [
            "catalogue.py",
            "--root",
            str(self.root),
            "--bundle",
            str(self.bundle),
            "--source-revision",
            self.revision,
            "--receipt",
            str(receipt),
        ]
        if upload:
            arguments.append("--upload")
        output = io.StringIO()
        with (
            mock.patch.object(sys, "argv", arguments),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            try:
                code = self.catalogue.main()
            except SystemExit as error:
                code = error.code
        return code, output.getvalue()

    def test_recomputes_all_bundle_bytes_and_prepares_original_publisher_payloads(self):
        self.make_bundle()
        before = {path.name: path.read_bytes() for path in self.bundle.iterdir()}
        manifest, payloads = self.catalogue.validate_bundle(self.root, self.bundle, self.revision)
        self.assertLessEqual(len(manifest["release_id"]), 64)
        self.assertEqual(len(payloads), len(self.receiver.OUTPUTS) + 2)
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.bundle.iterdir()})
        self.assertTrue(all(payload.sha256 and payload.size_bytes for payload in payloads))
        self.assertTrue(all(obj["kind"] == "metadata" for obj in manifest["objects"]))

    def test_bounded_relationship_projection_survives_regeneration_and_publication(self):
        self.live_inputs()
        self.profile.update(taxonomy_ids=[], organism_labels=[])
        relations = [
            {
                "relation_type": "References",
                "identifier_type": "DOI",
                "identifier": f"10.1234/related-{index}",
            }
            for index in range(128)
        ]
        self.export["records"][2]["provider_metadata"].update(
            related_identifiers=relations,
            related_identifiers_total=129,
            related_identifiers_truncated=True,
        )
        self.make_bundle()
        _, payloads = self.catalogue.validate_bundle(self.root, self.bundle, self.revision)
        source = next(p for p in payloads if p.path_in_repo.endswith("/source-export.json"))
        catalogue = next(p for p in payloads if p.path_in_repo.endswith("/catalogue.jsonl"))
        source_bytes = (
            source.content.read_bytes() if isinstance(source.content, Path) else source.content
        )
        catalogue_bytes = (
            catalogue.content.read_bytes()
            if isinstance(catalogue.content, Path)
            else catalogue.content
        )
        self.assertEqual(source_bytes, self.export_path.read_bytes())
        rows = [json.loads(line) for line in catalogue_bytes.splitlines()]
        row = next(row for row in rows if row["provider_id"] == "datacite")
        self.assertEqual(row["related_identifiers"], relations)
        self.assertEqual(
            row["source_metadata"],
            {"related_identifiers_total": 129, "related_identifiers_truncated": True},
        )
        self.assertEqual(row["relationship_status"], "source_reported_incomplete_unverified")
        self.assertEqual(row["selection"], "candidate")
        self.assertIs(row["scientific_admission"], False)
        with mock.patch.object(self.publisher, "public_download", side_effect=self.hub.download):
            receipt = self.publish(upload=True)
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(self.hub.objects[catalogue.path_in_repo], catalogue_bytes)
        self.assertEqual(self.hub.objects[source.path_in_repo], source_bytes)
        self.assertIs(receipt["scientific_admission"], False)
        self.assertEqual(len(self.hub.commits), 1)

        # A newly hashed projection must still agree with the immutable source export.
        row["source_metadata"]["related_identifiers_truncated"] = False
        path = self.bundle / "catalogue.jsonl"
        path.write_bytes(b"".join(self.receiver.canonical(item) + b"\n" for item in rows))
        manifest_path = self.bundle / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        item = next(item for item in manifest["objects"] if item["source_path"] == path.name)
        item.update(
            size_bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )
        self.write_json(manifest_path, manifest)
        with self.assertRaisesRegex(ValueError, "deterministic receiving"):
            self.publish()
        self.assertEqual(len(self.hub.commits), 1)

    def test_inventory_missing_extra_directory_symlink_and_oversize_are_rejected(self):
        self.make_bundle()
        for number, change in enumerate(("missing", "extra", "directory", "symlink", "oversize")):
            with self.subTest(change=change):
                candidate = self.work / f"variant-{number}"
                shutil.copytree(self.bundle, candidate)
                selected = candidate / "catalogue.jsonl"
                if change == "missing":
                    selected.unlink()
                elif change == "extra":
                    (candidate / "unreviewed.txt").write_text("extra")
                elif change == "directory":
                    selected.unlink()
                    selected.mkdir()
                elif change == "symlink":
                    selected.unlink()
                    selected.symlink_to(self.bundle / "catalogue.jsonl")
                else:
                    with selected.open("wb") as stream:
                        stream.truncate(32 * 1024 * 1024 + 1)
                with self.assertRaises((OSError, ValueError)):
                    self.publish(bundle=candidate)
        alias = self.work / "bundle-alias"
        alias.symlink_to(self.bundle, target_is_directory=True)
        with self.assertRaises((OSError, ValueError)):
            self.publish(bundle=alias)

    def test_rehashing_a_tampered_projection_does_not_replace_receiver_evidence(self):
        self.make_bundle()
        path = self.bundle / "catalogue.jsonl"
        path.write_bytes(path.read_bytes() + b" \n")
        manifest_path = self.bundle / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        row = next(row for row in manifest["objects"] if row["source_path"] == path.name)
        row.update(
            size_bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )
        self.write_json(manifest_path, manifest)
        with self.assertRaisesRegex(ValueError, "deterministic receiving"):
            self.publish()

    def test_source_export_and_reviewed_profile_cannot_be_substituted(self):
        self.make_bundle()
        export = self.bundle / "source-export.json"
        original = export.read_bytes()
        altered = json.loads(original)
        altered["generated_at"] = "2026-12-19T00:00:00Z"
        self.write_json(export, altered)
        with self.assertRaisesRegex(ValueError, "deterministic receiving"):
            self.publish()
        export.write_bytes(original)
        for field, replacement in (("producer_revision", "f" * 40), ("terms_any", ["different"])):
            with self.subTest(field=field):
                self.write_json(self.profile_path, {**self.profile, field: replacement})
                with self.assertRaises(ValueError):
                    self.publish()
        self.write_json(self.profile_path, self.profile)
        changed = copy.deepcopy(self.collection)
        changed["requests"][0]["native_query"] = "different native query"
        self.write_json(self.collection_path, changed)
        with self.assertRaisesRegex(ValueError, "reviewed collection"):
            self.publish()

    def test_default_cli_dry_run_makes_no_hub_calls(self):
        self.make_bundle()
        path = self.work / "dry-run.json"
        with (
            mock.patch("huggingface_hub.HfApi") as api,
            mock.patch.object(self.publisher, "publish") as publish,
        ):
            code, output = self.cli(path)
        self.assertEqual(code, 0)
        api.assert_not_called()
        publish.assert_not_called()
        result = json.loads(path.read_bytes())
        self.assertEqual(result["status"], "dry_run_verified")
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(json.loads(output), result)

    def test_fixture_and_replay_receipts_cannot_publish(self):
        for mode in ("fixture", "replay"):
            with self.subTest(mode=mode):
                for source in self.export["sources"]:
                    source["receipt"]["execution_mode"] = mode
                if self.bundle.exists():
                    shutil.rmtree(self.bundle)
                    self.git("commit", "--allow-empty", "-q", "-m", "Next fixture case")
                # The reviewed profile is unchanged between these independent export cases.
                if not hasattr(self, "revision"):
                    self.make_bundle()
                else:
                    self.write_json(self.export_path, self.export)
                    self.revision = self.git("rev-parse", "HEAD")
                    self.receiver.receive(
                        self.export_path,
                        self.receiver.digest(self.export_path.read_bytes()),
                        fixtures.PRODUCER,
                        self.profile_path,
                        self.revision,
                        self.bundle,
                        repository_root=self.root,
                    )
                with self.assertRaisesRegex(ValueError, "not live publication"):
                    self.publish(upload=True)
        self.assertEqual(self.hub.commits, [])

    def test_all_partial_sources_hold_publication(self):
        self.live_inputs()
        for source in self.export["sources"]:
            source["status"] = "partial"
            source["receipt"]["warnings"] = ["record_budget_reached"]
        self.make_bundle()
        with self.assertRaisesRegex(ValueError, "at least one complete source"):
            self.publish(upload=True)
        self.assertEqual(self.hub.commits, [])

    def test_complete_source_with_independent_holds_uses_existing_no_overwrite_publisher(self):
        self.live_inputs()
        self.export["sources"][1]["status"] = "partial"
        self.export["sources"][1]["receipt"]["warnings"] = ["record_budget_reached"]
        failed = self.export["sources"][2]
        receipt_id = failed["receipt"]["receipt_id"]
        failed.update(status="failed", receipt=None, error_code="provider_error")
        self.export["records"] = [
            row for row in self.export["records"] if row["source_receipt_id"] != receipt_id
        ]
        self.make_bundle()
        with (
            mock.patch.object(self.publisher, "publish", wraps=self.publisher.publish) as publish,
            mock.patch.object(self.publisher, "public_download", side_effect=self.hub.download),
        ):
            receipt = self.publish(upload=True)
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(receipt["hub_commit"], self.hub.revision)
        self.assertIs(publish.call_args.kwargs["no_overwrite"], True)
        self.assertEqual(len(self.hub.commits), 1)
        self.assertEqual(set(self.hub.download_revisions), {self.hub.revision})
        self.assertFalse(receipt["scientific_admission"])
        self.hub.parent = self.hub.revision
        with mock.patch.object(self.publisher, "public_download", side_effect=self.hub.download):
            replay = self.publish(upload=True)
        self.assertEqual(replay["status"], "already_published_verified")
        self.assertEqual(len(self.hub.commits), 1)

    def test_readback_failure_retains_observed_commit_in_cli_receipt(self):
        self.live_inputs()
        self.make_bundle()
        path = self.work / "failed.json"
        with (
            mock.patch("huggingface_hub.HfApi", return_value=self.hub),
            mock.patch.object(
                self.publisher, "public_download", side_effect=OSError("PRIVATE_PROVIDER_DETAIL")
            ),
        ):
            code, output = self.cli(path, upload=True)
        self.assertEqual(code, 1)
        receipt = json.loads(path.read_bytes())
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["error_type"], "OSError")
        self.assertEqual(receipt["hub_commit"], self.hub.revision)
        self.assertEqual(receipt["source_revision"], self.revision)
        self.assertNotIn("PRIVATE_PROVIDER_DETAIL", output)
        self.assertEqual(len(self.hub.commits), 1)

    def test_receipt_path_cannot_overwrite_bundle_or_source_inputs(self):
        self.make_bundle()
        for destination in (self.bundle / "receipt.json", self.profile_path):
            with self.subTest(destination=destination.name):
                original = destination.read_bytes()
                with mock.patch("huggingface_hub.HfApi") as api:
                    code, _ = self.cli(destination)
                self.assertEqual(code, 2)
                self.assertEqual(destination.read_bytes(), original)
                api.assert_not_called()
        linked = self.work / "linked-receipt.json"
        linked.symlink_to(self.profile_path)
        original = self.profile_path.read_bytes()
        code, _ = self.cli(linked)
        self.assertEqual(code, 2)
        self.assertEqual(self.profile_path.read_bytes(), original)

    def test_upload_requires_running_code_and_clean_reviewed_checkout(self):
        self.live_inputs()
        self.make_bundle()
        self.catalogue.assert_catalogue_checkout(self.root, self.revision)
        path = self.root / "scripts/experiment_pipeline.py"
        path.write_text(path.read_text() + "\n# changed after review\n")
        with self.assertRaisesRegex(ValueError, "uncommitted changes"):
            self.publish(upload=True)
        self.git("restore", "--", "scripts/experiment_pipeline.py")
        with self.assertRaisesRegex(ValueError, "source revision differs"):
            self.catalogue.assert_catalogue_checkout(self.root, "f" * 40)
        other = self.work / "different-checkout"
        shutil.copytree(self.root, other)
        with self.assertRaises(ValueError):
            self.catalogue.publish_catalogue(other, self.bundle, self.revision, True, self.hub)
        # The original executing checkout also rejects a selected fixture checkout.
        with (
            mock.patch.object(self.catalogue, "ROOT", ROOT),
            self.assertRaisesRegex(ValueError, "code must belong to the reviewed checkout"),
        ):
            self.publish(upload=True)
        for module, relative in self.module_locations[1:3]:
            for location in (str(ROOT / relative), None):
                with (
                    self.subTest(imported_module=relative, location=location),
                    mock.patch.object(module, "__file__", location),
                    self.assertRaisesRegex(ValueError, "imported publication code is outside"),
                ):
                    self.catalogue.assert_catalogue_checkout(self.root, self.revision)
        self.assertEqual(self.hub.commits, [])

    def test_reviewed_checkout_rejects_invalid_untracked_linked_and_non_git_inputs(self):
        self.make_bundle()
        for revision in ("main", "", "F" * 40):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                self.catalogue.assert_catalogue_checkout(self.root, revision)

        selected = "scripts/searchright_catalogue_receive.py"
        self.git("rm", "--cached", "--", selected)
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            self.catalogue.assert_catalogue_checkout(self.root, self.revision)
        self.git("add", "--", selected)
        target = self.root / selected
        original = target.read_bytes()
        target.unlink()
        target.symlink_to(self.root / "scripts/experiment_pipeline.py")
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            self.catalogue.assert_catalogue_checkout(self.root, self.revision)
        target.unlink()
        target.write_bytes(original)

        # Tracked changes outside the fixed selected-path list also invalidate
        # the checkout; an unrelated untracked output is not a reviewed input.
        unrelated = self.root / "scripts/model_eval.py"
        original = unrelated.read_bytes()
        unrelated.write_bytes(original + b"\n# unreviewed tracked source\n")
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            self.catalogue.assert_catalogue_checkout(self.root, self.revision)
        unrelated.write_bytes(original)

        nongit = self.work / "not-a-git-checkout"
        shutil.copytree(self.root, nongit, ignore=shutil.ignore_patterns(".git"))
        with contextlib.ExitStack() as bindings:
            bindings.enter_context(mock.patch.object(self.catalogue, "ROOT", nongit))
            for module, relative in self.module_locations:
                bindings.enter_context(
                    mock.patch.object(module, "__file__", str(nongit / relative))
                )
            with self.assertRaises((ValueError, subprocess.CalledProcessError)):
                self.catalogue.assert_catalogue_checkout(nongit, self.revision)

    def test_existing_publisher_identity_retains_canonical_receiving_provenance(self):
        self.make_bundle()
        original = json.loads((self.bundle / "manifest.json").read_bytes())
        existing_identity = "https://github.com/edithatogo/rare-omics-atlas"
        self.assertEqual(original["source_repository"], existing_identity)
        received = json.loads((self.bundle / "receipt.json").read_bytes())
        self.assertEqual(received["pins"]["receiver_repository"], "edithatogo/rare-venomics")
        self.assertEqual(received["pins"]["producer_repository"], "edithatogo/searchright")
        published = self.publish()
        self.assertEqual(
            published["source_repository"], "https://github.com/edithatogo/rare-venomics"
        )
        self.assertEqual(published["publisher_source_repository"], existing_identity)
        for source in (None, existing_identity):
            with self.subTest(source=source):
                manifest = copy.deepcopy(original)
                if source is None:
                    manifest.pop("source_repository")
                else:
                    manifest["source_repository"] = source
                raw = self.receiver.canonical(manifest)
                accepted = self.publisher.read_manifest(raw)
                payloads = self.publisher.prepare(
                    accepted, raw, self.bundle, self.bundle, False, self.revision
                )
                provenance = next(
                    p for p in payloads if p.path_in_repo.endswith("/provenance.json")
                )
                value = json.loads(provenance.content)
                expected = existing_identity
                self.assertEqual(value["source_repository"], expected)
                self.assertEqual(value["source_commit_url"], f"{expected}/commit/{self.revision}")
                manifest_path = self.work / "alias-manifest.json"
                manifest_path.write_bytes(raw)
                receipt_path = self.work / "alias-receipt.json"
                argv = [
                    "publisher.py",
                    "--manifest",
                    str(manifest_path),
                    "--root",
                    str(self.bundle),
                    "--data-root",
                    str(self.bundle),
                    "--source-revision",
                    self.revision,
                    "--receipt",
                    str(receipt_path),
                ]
                with (
                    mock.patch.object(sys, "argv", argv),
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    self.assertEqual(self.publisher.main(), 0)
                actual_receipt = json.loads(receipt_path.read_bytes())
                self.assertEqual(actual_receipt["status"], "dry_run_verified")
                self.assertEqual(actual_receipt["source_repository"], expected)
        for unsupported in (
            "https://github.com/edithatogo/rare-venomics",
            "https://github.com/edithatogo/searchright",
        ):
            with self.subTest(source=unsupported):
                original["source_repository"] = unsupported
                with self.assertRaisesRegex(ValueError, "different GitHub"):
                    self.publisher.read_manifest(self.receiver.canonical(original))


if __name__ == "__main__":
    unittest.main()
