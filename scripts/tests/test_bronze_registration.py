"""Exercise the storage review diff on public control files and invented notices only."""

from __future__ import annotations

import ast
import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bronze_registration as registration

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    return json.loads(path.read_bytes())


def encoded(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    return dict(size_bytes=path.stat().st_size, sha256=digest(path.read_bytes()))


class BronzeRegistrationTests(unittest.TestCase):
    revision = "8" * 40

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.plan = self.root / registration.PLAN
        self.study = self.root / registration.STUDY
        self.workflow = self.root / registration.WORKFLOW
        self.control = self.root / registration.INVENTORY_PATH
        self.current = registration.workflow_catalogue(ROOT).relative_to(ROOT)
        self.profile = registration.reviews.CATALOGUE_REVIEWS[self.current.as_posix()][0]
        self.names = [
            registration.PLAN,
            registration.STUDY,
            registration.INVENTORY_PATH,
            registration.READER,
            registration.GUIDE,
            registration.WORKFLOW,
            registration.PUBLISHER,
            registration.T08,
            registration.T09,
            self.current.as_posix(),
            self.profile,
            registration.reviews.PROFILE,
            read(ROOT / self.profile)["catalogue_replay"]["path"],
        ]
        self.names.extend(r["manifest"] for r in read(ROOT / registration.PLAN)["input_releases"])
        for name in self.names:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        self.frozen = {p: (self.root / p).read_bytes() for p in self.names}
        self.proposals = []
        for k, owner in enumerate(
            ["T09.hf_publication", "V01.source_metadata", "V02.animal_evidence"]
        ):
            key = f"test-storage-{k}"
            name = f"research/releases/{key}"
            path = self.root / name / "manifest.json"
            path.parent.mkdir(parents=True)
            content = f"Invented public storage note {k}.\n".encode()
            body = dict(
                schema_version=1,
                release_id=key,
                repo_id="edithatogo/rare-omics-atlas",
                publication=False,
                scientific_admission=False,
                objects=[
                    dict(
                        kind="metadata",
                        path_in_repo=f"bronze/{key}/notice.txt",
                        source_path=f"{name}/notice.txt",
                        sha256=digest(content),
                        size_bytes=len(content),
                        redistribution_basis="invented note",
                    )
                ],
            )
            if k != 1:
                body["release_registered"] = True
            if k != 0:
                body["preparation_status"] = "source_qualified_awaiting_publication"
            path.write_bytes(encoded(body))
            # No source payload is needed to prepare a review.
            self.proposals.append((key, digest(path.read_bytes()), owner))

    def prepare(self, rows=None):
        return registration.prepare(
            self.root, self.revision, self.proposals if rows is None else rows
        )

    def apply_diff(self, diff):
        for extra in (["--check"], []):
            subprocess.run(
                ["git", "apply", "--whitespace=error-all", *extra, "-"],
                cwd=self.root,
                env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                input=diff.encode(),
                capture_output=True,
                check=True,
            )

    def fixture(self, index=0):
        return self.root / f"research/releases/test-storage-{index}/manifest.json"

    def test_three_stream_diff_is_repeatable_and_binds_only_reviewed_controls(self):
        original = read(self.plan)
        definitions = read(self.study)
        before = read(self.control)
        old_catalogue = read(self.root / self.current)
        old_profile = read(self.root / self.profile)
        with patch("socket.socket.connect", side_effect=AssertionError("unexpected request")):
            result = self.prepare()
            self.assertEqual(result, self.prepare())
        for name, raw in self.frozen.items():
            self.assertEqual((self.root / name).read_bytes(), raw)
        self.assertNotIn("Invented public storage note", result)
        self.apply_diff(result)
        plan = read(self.plan)
        added = plan["input_releases"][-3:]
        plan["input_releases"] = plan["input_releases"][:-3]
        self.assertEqual(plan, original)
        control = read(self.control)
        extra = control["disposition_index"]["additional_releases"]
        for (key, sha, owner), row, record in zip(self.proposals, added, extra[-3:], strict=True):
            minimal = dict(
                id=key,
                manifest=f"research/releases/{key}/manifest.json",
                manifest_sha256=sha,
                mode="publish",
            )
            self.assertEqual(row, dict(**minimal, owner_milestone=owner, consumer_stages=[]))
            self.assertEqual(record, dict(**minimal, registered_objects=1, bronze_objects=1))
        del extra[-3:]
        self.assertEqual(control, before)
        sha = pin(self.plan)["sha256"]
        (bound,) = [r for r in definitions["evidence"] if r["path"] == registration.PLAN]
        bound["sha256"] = sha
        self.assertEqual(read(self.study), definitions)
        self.assertIn(
            'STUDY_PLAN_SHA256 = "' + pin(self.study)["sha256"] + '"',
            (self.root / registration.READER).read_text(),
        )
        # Read the proposed literal registry without importing or executing the staged publisher.
        module = ast.parse((self.root / registration.PUBLISHER).read_text())
        (node,) = [
            a
            for a in module.body
            if isinstance(a, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "CATALOGUE_REVIEWS" for t in a.targets)
        ]
        editions = ast.literal_eval(node.value)
        self.assertEqual(len(editions), len(registration.reviews.CATALOGUE_REVIEWS) + 1)
        for prior_path, prior in registration.reviews.CATALOGUE_REVIEWS.items():
            self.assertEqual(editions[prior_path], prior)
        with patch.object(registration.reviews, "CATALOGUE_REVIEWS", editions):
            active = registration.workflow_catalogue(self.root)
        self.assertNotEqual(active, self.root / self.current)
        self.assertEqual(read(self.root / self.current), old_catalogue)
        self.assertEqual(read(self.root / self.profile), old_profile)
        self.assertIn(pin(active)["sha256"], (self.root / registration.GUIDE).read_text())
        new = read(active)
        context = new["receiving_context"]
        proof = active.with_name(context["source_receiving"])
        report = read(proof)
        self.assertFalse(context["fresh_network_observation"])
        for flag in ("fresh_network_observation", "scientific_admission", "publication_performed"):
            self.assertIs(report[flag], False)
        self.assertEqual(report["source_revision"], self.revision)
        self.assertEqual(
            report["previous_catalogue"]["sha256"], digest(self.frozen[self.current.as_posix()])
        )
        self.assertEqual(report["current_catalogue"]["sha256"], pin(active)["sha256"])
        self.assertEqual(report["storage_only"], added)
        for key in ("source_revision", "receiving_context"):
            new.pop(key)
            old_catalogue.pop(key)
        (old_pin,) = [s for s in old_catalogue["source_bindings"] if s["path"] == registration.PLAN]
        old_pin["sha256"] = sha
        self.assertEqual(new, old_catalogue)
        publisher = (self.root / registration.PUBLISHER).read_text()
        profile = next(active.parent.glob(f"catalogue-{sha[:16]}-profile.json"))
        amended = read(profile)
        self.assertIn(pin(profile)["sha256"], publisher)
        self.assertIn(active.relative_to(self.root).as_posix(), publisher)
        self.assertIn(registration.reviews.CATALOGUE_REVIEWS[self.current.as_posix()][1], publisher)
        self.assertEqual(amended["catalogue_replay"]["sha256"], pin(proof)["sha256"])
        self.assertEqual(amended["previous_identity"], old_profile["previous_identity"])
        self.assertEqual(
            amended["required_pins"],
            {p.relative_to(self.root).as_posix(): pin(p) for p in (self.plan, self.study, active)},
        )
        for name in (registration.T08, registration.T09):
            wp = read(self.root / name)
            pins = {r["path"]: r["sha256"] for r in wp["evidence"]}
            self.assertEqual(len(pins), len(wp["evidence"]))
            for path, hash_value in pins.items():
                actual = self.root / path
                if actual.is_file():
                    self.assertEqual(pin(actual)["sha256"], hash_value)
            if name == registration.T09:
                for path in (profile, proof, active):
                    self.assertIn(path.relative_to(self.root).as_posix(), pins)
        with self.assertRaises(ValueError):
            self.prepare()

    def test_no_directory_discovery_and_command_line_is_read_only(self):
        release = self.proposals[0]
        expected = self.prepare([release])
        self.assertNotIn(self.proposals[1][0], expected)
        with (
            patch.object(registration, "ROOT", self.root),
            patch.object(
                registration.subprocess,
                "check_output",
                return_value=(self.revision + "\n").encode(),
            ),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            self.assertEqual(registration.main(["--add", *release]), 0)
            self.assertEqual(out.getvalue(), expected)
        with (
            patch.object(registration, "ROOT", self.root),
            patch.object(
                registration.subprocess,
                "check_output",
                return_value=(self.revision + "\n").encode(),
            ),
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            self.assertNotEqual(registration.main(["--add", "../bad", release[1], release[2]]), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertNotIn(str(self.root), err.getvalue())

    def refuses(self, rows=None):
        with self.assertRaises((ValueError, registration.pub.ReleaseError)):
            self.prepare(rows)

    def test_storage_only_registration_cannot_extend_an_active_study_role(self):
        new = self.fixture()
        proposal = read(new)
        key, _, owner = self.proposals[0]
        for accession in ("GSE97362", "GSE116300"):
            with self.subTest(accession=accession):
                proposal["objects"][0]["accession"] = accession
                new.write_bytes(encoded(proposal))
                self.refuses([self.proposals[-1], (key, pin(new)["sha256"], owner)])
                self.assertEqual(self.plan.read_bytes(), self.frozen[registration.PLAN])
        proposal["objects"][0]["accession"] = "GSE9999999999"
        new.write_bytes(encoded(proposal))
        self.assertIn(key, self.prepare([(key, pin(new)["sha256"], owner)]))

    def test_proposed_manifests_and_plan_must_fit_the_study_reader(self):
        import experiment_pipeline as consumer

        key, _, owner = self.proposals[0]
        notice = self.fixture()
        raw = notice.read_bytes().ljust(consumer.MAX_JSON)
        notice.write_bytes(raw)
        approved = [(key, digest(raw), owner)]
        self.assertIn(key, self.prepare(approved))
        notice.write_bytes(raw + b" ")
        with self.subTest("oversized selected manifest"):
            self.refuses([(key, pin(notice)["sha256"], owner)])
        notice.write_bytes(raw)

        # Model a large batch that pushes only the encoded successor past the limit.
        def grow(value):
            body = encoded(value)
            return body.ljust(consumer.MAX_JSON + 1) if "input_releases" in value else body

        with self.subTest("oversized successor plan"), patch.object(registration, "encode", grow):
            self.refuses(approved)
        self.assertEqual(self.plan.read_bytes(), self.frozen[registration.PLAN])

    def test_reject_wrong_identity_owner_or_nonexact_registration(self):
        item = self.proposals[0]
        for rows in (
            [],
            [item, item],
            [(*item[:2], "T02.results")],
            [("../escape", *item[1:])],
            [(item[0], "0" * 64, item[2])],
            [("bad id", *item[1:])],
        ):
            with self.subTest(rows=rows):
                self.refuses(rows)
        old = read(self.plan)["input_releases"][0]
        self.refuses([(old["id"], old["manifest_sha256"], "T09.hf_publication")])
        with self.assertRaises(registration.pub.ReleaseError):
            registration.prepare(self.root, "0" * 40, self.proposals)
        path = self.fixture()
        saved = read(path)
        target = saved["objects"][0]
        old_obj = read(self.root / old["manifest"])["objects"][0]
        for field, value in (
            ("release_registered", 1),
            ("release_registered", False),
            ("release_registered", None),
            ("preparation_status", "inactive_draft"),
            ("publication", True),
            ("scientific_admission", True),
            ("publication_verified", 0),
            ("complete_dataset_backup", True),
            ("release_id", "another"),
            ("consumer_stages", ["E0"]),
            ("schema_version", True),
            ("objects", [dict(target, path_in_repo="silver/result.json")]),
            ("objects", [dict(target, path_in_repo=old_obj["path_in_repo"])]),
            ("objects", [dict(target, path_in_repo="bronze/README.md")]),
            ("objects", [dict(target, sha256="0" * 64)]),
            ("objects", [dict(target, size_bytes=0)]),
            ("objects", [dict(target, redistribution_basis=" ")]),
            ("objects", [target, dict(target, path_in_repo="bronze/test-storage-0/NOTICE.txt")]),
        ):
            with self.subTest(field=field, value=value):
                path.write_bytes(encoded({**saved, field: value}))
                self.refuses([(item[0], pin(path)["sha256"], item[2])])
        del saved["release_registered"]
        path.write_bytes(encoded(saved))
        self.refuses([(item[0], pin(path)["sha256"], item[2])])
        path.write_bytes(path.read_bytes().replace(b"{", b'{"schema_version": 1,', 1))
        self.refuses([(item[0], pin(path)["sha256"], item[2])])
        path.rename(path.with_suffix(".link"))
        path.symlink_to(path.with_suffix(".link"))
        self.refuses()

    def test_active_controls_are_required_even_with_new_manifest_hashes(self):
        for path in (
            self.plan,
            self.study,
            self.root / self.current,
            self.root / self.profile,
            self.root / registration.READER,
            self.root / registration.GUIDE,
            self.root / registration.PUBLISHER,
            self.workflow,
            self.root / registration.T08,
            self.root / registration.T09,
        ):
            prior = path.read_bytes()
            corrupt = prior + b" "
            if path == self.workflow:
                corrupt = prior + prior
            if path == self.root / registration.READER:
                corrupt = prior.replace(b"STUDY_PLAN_SHA256 =", b"OTHER =")
            if path == self.root / registration.GUIDE:
                corrupt = prior.replace(b"catalogue_sha=", b"old_sha=")
            if path == self.root / registration.PUBLISHER:
                corrupt = prior.replace(b"CATALOGUE_REVIEWS =", b"STALE =")
            if path in (self.root / registration.T08, self.root / registration.T09):
                data = read(path)
                next(r for r in data["evidence"] if r["path"] == registration.READER)["sha256"] = (
                    "f" * 64
                )
                corrupt = encoded(data)
            with self.subTest(path=path):
                self.assertNotEqual(prior, corrupt)
                try:
                    path.write_bytes(corrupt)
                    self.refuses()
                finally:
                    path.write_bytes(prior)
        replacement = self.prepare()
        (name,) = [
            s.split(" b/")[-1]
            for s in replacement.splitlines()
            if s.startswith("diff --git ") and s.endswith("-receiving.json")
        ]
        (self.root / name).write_text("do not overwrite")
        self.refuses()

    def test_inconsistent_sources_and_graph_records_fail_before_output(self):
        for changed, tag in (
            (self.root / "research/study-evidence/studies.json", "evidence"),
            (self.root / self.current, "source_bindings"),
        ):
            old = read(changed)
            for edit in ("missing", "duplicate", "wrong"):
                data = copy.deepcopy(old)
                r = next(q for q in data[tag] if q["path"] == registration.PLAN)
                if edit == "wrong":
                    r["sha256"] = "1" * 64
                elif edit == "duplicate":
                    data[tag].append(dict(r))
                else:
                    data[tag].remove(r)
                with self.subTest(tag=tag, edit=edit), self.assertRaises(ValueError):
                    registration.advance(
                        data[tag], registration.PLAN, pin(self.plan)["sha256"], "e" * 64
                    )

    def test_review_cannot_rewrite_an_approved_source_file(self):
        key, _, owner = self.proposals[0]
        path = self.fixture()
        note = read(path)
        for kind in ("metadata", "retained_artifact"):
            for control in (
                registration.PLAN,
                registration.PUBLISHER,
                registration.WORKFLOW,
                registration.T08,
            ):
                with self.subTest(control=control, kind=kind):
                    note["objects"][0].update(
                        kind=kind, source_path=control, **pin(self.root / control)
                    )
                    path.write_bytes(encoded(note))
                    self.refuses([(key, pin(path)["sha256"], owner)])

    def test_file_directory_and_generated_paths_do_not_alias(self):
        key, _, owner = self.proposals[0]
        note = read(self.fixture())
        example = note["objects"][0]
        reserved = f"releases/{key}/manifest.json"
        for first, second in (
            ("bronze/overlap", "bronze/overlap/note"),
            ("bronze/case/note", "bronze/Case"),
            ("bronze/good", reserved + "/child"),
            ("bronze/good", f"releases/{key}/PROVENANCE.json/child"),
        ):
            with self.subTest(first=first, second=second):
                note["objects"] = [
                    dict(example, path_in_repo=first),
                    dict(example, path_in_repo=second),
                ]
                path = self.fixture()
                path.write_bytes(encoded(note))
                self.refuses([(key, pin(path)["sha256"], owner)])
        earlier = next(
            obj["path_in_repo"]
            for r in read(self.plan)["input_releases"]
            for obj in read(self.root / r["manifest"])["objects"]
            if obj["path_in_repo"].startswith("bronze/")
            and obj["path_in_repo"] != "bronze/README.md"
        )
        path = self.fixture()
        for name in (earlier + "/new-file", "bronze/test-storage-1/notice.txt/nested"):
            note["objects"] = [dict(example, path_in_repo=name)]
            path.write_bytes(encoded(note))
            for choices in (
                [(key, pin(path)["sha256"], owner), self.proposals[1]],
                [self.proposals[1], (key, pin(path)["sha256"], owner)],
            ):
                with self.subTest(path=name, first=choices[0][0]):
                    self.refuses(choices)

    def test_preceding_receipt_must_survive_the_amendment(self):
        locator = read(self.root / self.profile)["catalogue_replay"]
        receipt = self.root / locator["path"]
        original = receipt.read_bytes()
        receipt.unlink()
        with self.subTest(condition="absent"):
            self.refuses()
        receipt.write_bytes(original + b" ")
        with self.subTest(condition="changed"):
            self.refuses()
        receipt.write_bytes(original)
        self.assertTrue(self.prepare())
        self.assertEqual(pin(receipt)["sha256"], locator["sha256"])

    def selection(self, index, objects):
        key, _, owner = self.proposals[index]
        path = self.fixture(index)
        notice = read(path)
        notice["objects"] = objects
        registration.pub.validate_manifest(notice)
        path.write_bytes(encoded(notice))
        return key, pin(path)["sha256"], owner

    def test_one_source_path_cannot_declare_incompatible_bytes(self):
        first = read(self.fixture())["objects"][0]
        second = dict(first, path_in_repo="bronze/storage-second/note", kind="retained_artifact")
        prior = next(
            o
            for r in read(self.plan)["input_releases"]
            for o in read(self.root / r["manifest"])["objects"]
            if o["kind"] == "metadata" and o["size_bytes"] > 0
        )
        self.assertTrue(self.prepare([self.selection(0, [first, second])]))
        same = self.selection(0, [first])
        self.assertTrue(self.prepare([same, self.selection(1, [second])]))
        for change in (
            dict(size_bytes=first["size_bytes"] + 1),
            dict(sha256="7" * 64),
            dict(source_path=first["source_path"].upper()),
            dict(source_path=first["source_path"] + "/file"),
        ):
            other = dict(second, **change)
            with self.subTest(change=change):
                self.refuses([self.selection(0, [first, other])])
                one = self.selection(0, [first])
                two = self.selection(1, [other])
                self.refuses([one, two])
                self.refuses([two, one])
        wrong = dict(second, source_path=prior["source_path"], size_bytes=prior["size_bytes"] + 1)
        self.refuses([self.selection(1, [wrong])])

    def test_each_download_needs_a_distinct_cache_file(self):
        first = dict(read(self.fixture())["objects"][0])
        del first["source_path"]
        first.update(
            kind="external_source",
            cache_path="invented/licenses/first",
            source_url=registration.pub.CPIC_PREFIX + "LICENSE.md",
            git_blob="5" * 40,
        )
        second = dict(
            first, path_in_repo="bronze/storage-second/note", cache_path="invented/licenses/second"
        )
        with patch("socket.socket.connect", side_effect=AssertionError("unexpected request")):
            self.assertTrue(self.prepare([self.selection(0, [first, second])]))
            self.assertTrue(self.prepare([self.selection(0, [first]), self.selection(1, [second])]))
        for target in (
            first["cache_path"],
            first["cache_path"].upper(),
            "invented/licenses",
            first["cache_path"] + "/next",
        ):
            with self.subTest(target=target):
                other = dict(second, cache_path=target, sha256="7" * 64)
                self.refuses([self.selection(0, [first, other])])
                a = self.selection(0, [first])
                b = self.selection(1, [other])
                self.refuses([a, b])
                self.refuses([b, a])
        prior = next(
            o["cache_path"]
            for r in read(self.plan)["input_releases"]
            for o in read(self.root / r["manifest"])["objects"]
            if "cache_path" in o
        )
        for cache in (prior, prior.upper() + "/file"):
            with self.subTest(prior=cache):
                self.refuses([self.selection(0, [dict(first, cache_path=cache)])])
