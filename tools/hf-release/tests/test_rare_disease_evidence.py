"""Public planning retention with invented provider records and offline boundaries.

The integration fixture replays only checked-in public catalogue metadata. Git,
provider transport and Hub writes are offline doubles; the actual current graph,
freeze, batch, archive and publisher readback verifiers remain active.
"""

from __future__ import annotations

import copy
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

from huggingface_hub.hf_api import RepoFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rare_disease_evidence as evidence  # noqa: E402
from bronze_registration import workflow_catalogue  # noqa: E402

PRODUCER = "a" * 40
PUBLISHER = "b" * 40
TREE = "c" * 40
HUB_PARENT = "d" * 40
HUB_COMMIT = "e" * 40
CATALOGUE = workflow_catalogue(evidence.ROOT)


def profile_fixture():
    return {
        "schema_version": 1,
        "profile_id": "rare_disease_public_planning_v1",
        "status": "approved_public_metadata",
        "redistribution_basis": "Invented public metadata test; no publication authority.",
        "source_paths": ["research/fixture.json", "scripts/fixture.py"],
        "permitted_control_paths": [],
        "notice_paths": ["LICENSE", "research/NOTICE.md"],
        "artifact_members": sorted(evidence.OUTER | {"rare-disease-plan/output-manifest.json"}),
        "discovery": {
            "minimum_run_id": 123,
            "created_since": "2026-12-20T00:00:00Z",
            "max_runs": 4,
        },
        "seed": {
            "run_id": 123,
            "run_attempt": 1,
            "source_revision": PRODUCER,
            "artifact_id": 456,
            "artifact_name": "rare-disease-plan-123-1",
            "size_bytes": 1234,
            "sha256": "f" * 64,
            "output_manifest_sha256": "0" * 64,
        },
        "review": {"path": "research/fixture-review.json", "sha256": "1" * 64},
    }


def review_fixture(profile, *, sources=None, notices=None, members=None):
    def invented(names):
        return [{"path": name, "bytes": 1, "sha256": "1" * 64} for name in names]

    seed = profile["seed"]
    return {
        "status": "approved_public_metadata_profile",
        "profile_id": evidence.PROFILE_ID,
        "scope": "public_planning_only",
        "reviewed_members": len(profile["artifact_members"]),
        "future_run_profile": {"allowed_archive_member_paths": profile["artifact_members"]},
        "permitted_control_paths": profile["permitted_control_paths"],
        "preservation_contract": {
            "source_files": invented(profile["source_paths"]) if sources is None else sources,
            "required_notices": invented(profile["notice_paths"]) if notices is None else notices,
            "original_member_records": (
                invented(profile["artifact_members"]) if members is None else members
            ),
        },
        "seed": {
            **{
                key: seed[key]
                for key in (
                    "run_id",
                    "run_attempt",
                    "source_revision",
                    "artifact_id",
                    "artifact_name",
                )
            },
            "archive_bytes": seed["size_bytes"],
            "archive_sha256": seed["sha256"],
            "output_manifest": {"sha256": seed["output_manifest_sha256"]},
        },
    }


def provider_run(**changes):
    return {
        "id": 123,
        "run_attempt": 1,
        "workflow_id": 458961521,
        "path": ".github/workflows/rare-disease-orchestration.yml",
        "head_sha": PRODUCER,
        "head_branch": "main",
        "event": "workflow_dispatch",
        "status": "completed",
        "conclusion": "success",
        "created_at": "2026-12-20T01:28:05Z",
        "repository": {
            "id": 1467227964,
            "full_name": "edithatogo/rare-venomics",
            "private": False,
        },
        "head_repository": {
            "id": 1467227964,
            "full_name": "edithatogo/rare-venomics",
            "private": False,
        },
        **changes,
    }


def provider_artifact(profile=None, run=None, **changes):
    profile = profile_fixture() if profile is None else profile
    run = provider_run() if run is None else run
    return {
        "id": profile["seed"]["artifact_id"],
        "name": f"rare-disease-plan-{run['id']}-{run['run_attempt']}",
        "size_in_bytes": profile["seed"]["size_bytes"],
        "digest": "sha256:" + profile["seed"]["sha256"],
        "expired": False,
        "workflow_run": {
            "id": run["id"],
            "repository_id": 1467227964,
            "head_repository_id": 1467227964,
            "head_sha": run["head_sha"],
        },
        **changes,
    }


def make_zip(files, *, special=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in files.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            if special is not None:
                special(info)
            archive.writestr(info, raw)
    return stream.getvalue()


def git_identity(command, **_kwargs):
    if any(name in command for name in ("status", "ls-files", "diff")):
        return ""
    if command[-1] == "HEAD^{tree}":
        return TREE
    if "rev-parse" in command:
        return PRODUCER
    raise AssertionError(f"Unexpected fixture process: {command!r}")


def git_process(command, **_kwargs):
    if command[0] != "git":
        raise AssertionError(f"Unexpected fixture process: {command!r}")
    return subprocess.CompletedProcess(command, 0, git_identity(command), "")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(evidence.canonical(value))


class ProfileAndProviderTests(unittest.TestCase):
    def test_checked_profile_and_synthetic_profile_are_finite_public_metadata(self):
        actual = evidence.read_profile((evidence.ROOT / evidence.PROFILE).read_bytes())
        self.assertEqual(actual["status"], "approved_public_metadata")
        self.assertEqual(len(actual["artifact_members"]), 61)
        self.assertEqual(len(actual["source_paths"]), 62)
        self.assertEqual(
            evidence.read_profile(evidence.canonical(profile_fixture())), profile_fixture()
        )

    def test_json_rejects_duplicate_nested_keys_nonfinite_arrays_and_oversized_documents(self):
        for raw in (
            b'{"x":1,"x":2}',
            b'{"nested":{"x":1,"x":2}}',
            b'{"x":NaN}',
            b'{"x":Infinity}',
            b"[]",
            b"null",
        ):
            with self.subTest(raw=raw), self.assertRaises(evidence.pub.ReleaseError):
                evidence.document(raw)
        with patch.object(evidence, "MAX_MEMBER", 8):
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.document(b'{"long": "metadata"}')
        self.assertEqual(evidence.document(b'{"x":1}'), {"x": 1})

    def test_file_reader_rejects_missing_and_linked_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "public.json"
            write_json(path, {"public": True})
            self.assertEqual(evidence.read_json(path), {"public": True})
            linked = root / "linked.json"
            linked.symlink_to(path)
            for invalid in (root / "missing.json", linked, root):
                with self.subTest(path=invalid), self.assertRaises(evidence.pub.ReleaseError):
                    evidence.read_json(invalid)

    def test_path_inventory_rejects_ambiguity_aliases_empty_and_excessive_members(self):
        for value in (
            [],
            "source.json",
            [True],
            ["../outside"],
            ["/absolute"],
            ["a//b"],
            ["a", "A"],
            ["a", "a"],
        ):
            with self.subTest(value=value), self.assertRaises(evidence.pub.ReleaseError):
                evidence.path_list(value)
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.path_list(["one", "two"], maximum=1)
        self.assertEqual(evidence.path_list(["public/file.json"]), ["public/file.json"])

    def test_profile_holds_invalid_status_rights_discovery_seed_and_member_scope(self):
        mutations = (
            lambda p: p.update(schema_version=True),
            lambda p: p.update(schema_version=2),
            lambda p: p.update(profile_id="different"),
            lambda p: p.update(status="candidate"),
            lambda p: p.update(redistribution_basis=" "),
            lambda p: p.update(permitted_control_paths="unreviewed"),
            lambda p: p.update(permitted_control_paths=["scripts/unknown.py"]),
            lambda p: p.update(permitted_control_paths=["scripts/fixture.py"] * 2),
            lambda p: p.update(notice_paths=["research/NOTICE.md"]),
            lambda p: p.update(notice_paths=["LICENSE", "research/private.json"]),
            lambda p: p["artifact_members"].remove("rare-disease-summary-index.json"),
            lambda p: p["artifact_members"].append("native/results.parquet"),
            lambda p: p["discovery"].update(minimum_run_id=True),
            lambda p: p["discovery"].update(max_runs=101),
            lambda p: p["discovery"].update(max_runs=0),
            lambda p: p["discovery"].update(created_since="today"),
            lambda p: p["seed"].update(run_id=124),
            lambda p: p["seed"].update(run_attempt=True),
            lambda p: p["seed"].update(artifact_id=0),
            lambda p: p["seed"].update(size_bytes=evidence.MAX_ARCHIVE + 1),
            lambda p: p["seed"].update(source_revision="main"),
            lambda p: p["seed"].update(sha256="wrong"),
            lambda p: p["seed"].update(output_manifest_sha256="wrong"),
            lambda p: p["seed"].update(artifact_name="rare-disease-plan-123-2"),
            lambda p: p["review"].update(path="../review.json"),
            lambda p: p["review"].update(sha256="wrong"),
        )
        for index, mutate in enumerate(mutations):
            candidate = profile_fixture()
            mutate(candidate)
            with (
                self.subTest(case=index),
                self.assertRaises((ValueError, evidence.pub.ReleaseError)),
            ):
                evidence.read_profile(evidence.canonical(candidate))

    def test_attribution_already_in_frozen_sources_is_retained_once(self):
        profile = profile_fixture()
        profile["source_paths"].append("research/NOTICE.md")
        self.assertEqual(evidence.read_profile(evidence.canonical(profile)), profile)

    def test_provider_run_is_public_same_repository_successful_manual_main(self):
        profile = profile_fixture()
        self.assertEqual(evidence.validate_run(provider_run(), profile), provider_run())
        for key, value in (
            ("id", True),
            ("id", 122),
            ("run_attempt", 0),
            ("run_attempt", 101),
            ("run_attempt", True),
            ("workflow_id", 1),
            ("path", ".github/workflows/other.yml"),
            ("head_sha", "main"),
            ("head_branch", "contribution"),
            ("event", "pull_request"),
            ("event", "schedule"),
            ("status", "in_progress"),
            ("conclusion", "failure"),
        ):
            with self.subTest(key=key, value=value):
                with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                    evidence.validate_run(provider_run(**{key: value}), profile)
        for field in ("repository", "head_repository"):
            for change in (
                {"id": 1},
                {"id": True},
                {"full_name": "elsewhere/rare-venomics"},
                {"private": True},
            ):
                run = provider_run()
                run[field].update(change)
                with self.subTest(field=field, change=change):
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.validate_run(run, profile)

    def test_bounded_discovery_keeps_future_successes_and_omits_failed_or_older_runs(self):
        runs = [
            provider_run(id=124, run_attempt=2, head_sha=PUBLISHER),
            provider_run(id=121),
            provider_run(id=125, conclusion="failure"),
            provider_run(),
        ]

        def response(endpoint):
            if endpoint == "actions/runs/124/attempts/1":
                return provider_run(id=124, run_attempt=1, head_sha=PUBLISHER, conclusion="failure")
            return {"total_count": 4, "workflow_runs": runs}

        exclusions = []
        with patch.object(evidence, "read_api", side_effect=response) as read:
            result = evidence.discover_runs(profile_fixture(), exclusions=exclusions)
        self.assertEqual(
            {(row["run_id"], row["run_attempt"]) for row in exclusions},
            {(124, 1), (125, 1)},
        )
        self.assertEqual([(row["id"], row["run_attempt"]) for row in result], [(123, 1), (124, 2)])
        endpoint = read.call_args_list[0].args[0]
        self.assertIn("actions/workflows/458961521/runs?", endpoint)
        self.assertIn("event=workflow_dispatch", endpoint)
        self.assertIn("created=%3E%3D2026-12-20T00%3A00%3A00Z", endpoint)
        self.assertIn("per_page=100", endpoint)

    def test_discovery_binds_each_attempt_to_one_revision_and_integer_workflow(self):
        valid = provider_run(id=124)
        invalid = [
            dict(valid, workflow_id=float(valid["workflow_id"])),
            dict(valid, head_sha=PUBLISHER),
            dict(valid, head_sha=PUBLISHER, conclusion="failure"),
        ]
        for i, row in enumerate(invalid):
            for earlier in (False, True):
                if not earlier and i:
                    continue
                latest = provider_run(id=124, run_attempt=2) if earlier else row
                listing = {"total_count": 2, "workflow_runs": [provider_run(), latest]}
                excluded = []
                with (
                    self.subTest(case=i, earlier=earlier),
                    patch.object(evidence, "read_api", side_effect=[listing, row]),
                ):
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.discover_runs(profile_fixture(), exclusions=excluded)
                    self.assertFalse(excluded)

    def test_zero_source_is_neither_a_success_nor_an_exclusion(self):
        profile = profile_fixture()
        for status, conclusion in (
            ("completed", "success"),
            ("completed", "failure"),
            ("queued", None),
        ):
            with self.subTest(status=status, conclusion=conclusion):
                invalid = provider_run(
                    id=124, status=status, conclusion=conclusion, head_sha="0" * 40
                )
                listing = {"total_count": 2, "workflow_runs": [provider_run(), invalid]}
                exclusions = []
                with patch.object(evidence, "read_api", return_value=listing):
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.discover_runs(profile, exclusions=exclusions)
                self.assertEqual(exclusions, [])

    def test_frozen_exclusions_keep_failed_pending_unavailable_and_out_of_scope_runs(self):
        discovery = profile_fixture()["discovery"]
        selected = {(123, 1)}
        failed = dict(
            run_id=124,
            run_attempt=1,
            reason="producer_not_completed_successfully",
            status="completed",
            conclusion="failure",
        )
        pending = dict(failed, run_attempt=2, status="queued", conclusion=None)
        outside = dict(
            run_id=125,
            run_attempt=1,
            reason="producer_mode_outside_public_planning_profile",
            retention="not_permitted_by_profile",
        )
        unavailable = dict(
            run_id=126,
            run_attempt=1,
            reason="provider_requalification_required",
            failure_type="ProviderUnavailable",
            retention="unavailable",
        )
        dry = dict(hub_parent_commit=HUB_PARENT, retained_recoveries={}, coverage_complete=False)
        for last in (
            outside,
            unavailable,
            dict(unavailable, failure_type="TimeoutExpired"),
            dict(unavailable, failure_type="CalledProcessError"),
        ):
            rows = [failed, pending, last]
            with self.subTest(exclusion=last):
                self.assertEqual(
                    evidence.frozen_holds(dict(dry, exclusions=rows), selected, discovery),
                    ({}, rows),
                )
        invalid = [
            [dict(failed, conclusion="success")],
            [dict(pending, conclusion="skipped")],
            [dict(failed, run_id=123)],
            [dict(failed, run_id=122)],
            [dict(outside, run_id=123)],
            [dict(outside, retention="unavailable")],
            [dict(unavailable, retention="immutable_copy_available")],
            [dict(unavailable, run_attempt=101)],
            [failed, pending, outside, unavailable],
        ]
        for i, rows in enumerate(invalid):
            with self.subTest(case=i), self.assertRaises(evidence.pub.ReleaseError):
                evidence.frozen_holds(dict(dry, exclusions=rows), selected, discovery)

    def test_frozen_attempts_cannot_drop_earlier_failures(self):
        discovery = profile_fixture()["discovery"]
        prior = dict(
            run_id=124,
            run_attempt=1,
            reason="producer_not_completed_successfully",
            status="completed",
            conclusion="failure",
        )
        selected = {(123, 1), (124, 2)}
        dry = dict(
            hub_parent_commit=HUB_PARENT,
            retained_recoveries={},
            exclusions=[prior],
            coverage_complete=False,
        )
        self.assertEqual(evidence.frozen_holds(dry, selected, discovery), ({}, [prior]))
        for rows in ([], [dict(prior, run_id=125)], [dict(prior, run_attempt=3)]):
            with self.subTest(rows=rows), self.assertRaises(evidence.pub.ReleaseError):
                partial = dict(dry, exclusions=rows, coverage_complete=not rows)
                evidence.frozen_holds(partial, selected, discovery)
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.frozen_holds(
                dict(dry, exclusions=[prior, dict(prior, run_attempt=3)]), {(123, 1)}, discovery
            )

    def test_unreported_or_inconsistent_attempts_are_not_exclusions(self):
        profile = profile_fixture()
        partial = {"id": 124, "run_attempt": 1}
        good = provider_run(id=124, conclusion="failure")
        pending = provider_run(id=124, status="queued", conclusion=None)
        invalid = [
            partial,
            {k: v for k, v in good.items() if k != "status"},
            {k: v for k, v in good.items() if k != "conclusion"},
            {k: v for k, v in pending.items() if k != "conclusion"},
            dict(good, status=None),
            dict(good, conclusion=None),
            dict(good, conclusion="unknown"),
            dict(good, status="in_progress"),
            dict(pending, status="unspecified"),
            dict(pending, status=[]),
            dict(good, conclusion={}),
            dict(good, workflow_id=100),
            dict(good, head_repository=None),
            dict(good, head_branch="review"),
            dict(good, event="schedule"),
            dict(good, head_sha="unknown"),
        ]
        for earlier in (False, True):
            for n, row in enumerate(invalid):
                latest = provider_run(id=124, run_attempt=2) if earlier else row
                listing = {"total_count": 2, "workflow_runs": [provider_run(), latest]}
                candidates = [listing, row] if earlier else [listing]
                excluded = []
                with (
                    self.subTest(earlier=earlier, case=n),
                    patch.object(evidence, "read_api", side_effect=candidates),
                ):
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.discover_runs(profile, exclusions=excluded)
                    self.assertFalse(excluded)

    def test_explicit_pending_and_unsuccessful_attempts_keep_their_reported_disposition(self):
        states = [(k, None) for k in ("queued", "in_progress", "requested", "waiting", "pending")]
        states.extend(
            ("completed", k)
            for k in (
                "failure",
                "timed_out",
                "cancelled",
                "neutral",
                "skipped",
                "stale",
                "action_required",
                "startup_failure",
            )
        )
        for status, conclusion in states:
            for earlier in (False, True):
                row = provider_run(id=124, status=status, conclusion=conclusion)
                second = provider_run(id=124, run_attempt=2) if earlier else row
                listing = {"total_count": 2, "workflow_runs": [provider_run(), second]}
                excluded = []
                with (
                    self.subTest(status=status, conclusion=conclusion, earlier=earlier),
                    patch.object(evidence, "read_api", side_effect=[listing, row]),
                ):
                    result = evidence.discover_runs(profile_fixture(), exclusions=excluded)
                    self.assertEqual(
                        [(x["id"], x["run_attempt"]) for x in result],
                        [(123, 1), (124, 2)] if earlier else [(123, 1)],
                    )
                    self.assertEqual(
                        excluded,
                        [
                            dict(
                                run_id=124,
                                run_attempt=1,
                                status=status,
                                conclusion=conclusion,
                                reason="producer_not_completed_successfully",
                            )
                        ],
                    )

    def test_discovery_never_silently_truncates_duplicates_or_admits_foreign_rows(self):
        invalid = (
            {"total_count": 1, "workflow_runs": []},
            {"total_count": 5, "workflow_runs": [provider_run()] * 5},
            {"total_count": True, "workflow_runs": [provider_run()]},
            {"total_count": 2, "workflow_runs": [provider_run(), provider_run()]},
            {"total_count": 1, "workflow_runs": [None]},
            {"total_count": 1, "workflow_runs": [provider_run(event="pull_request")]},
        )
        for listing in invalid:
            with (
                self.subTest(listing=listing),
                patch.object(evidence, "read_api", return_value=listing),
            ):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.discover_runs(profile_fixture())
        with patch.object(
            evidence, "read_api", return_value={"total_count": 0, "workflow_runs": []}
        ):
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.discover_runs(profile_fixture())

    def test_earlier_attempt_must_belong_to_the_requested_run_even_when_excluded(self):
        listing = {
            "total_count": 2,
            "workflow_runs": [provider_run(), provider_run(id=124, run_attempt=2)],
        }
        for change in (
            dict(id=123),
            dict(run_attempt=2),
            dict(id=125, conclusion="failure"),
            dict(run_attempt=True, conclusion="failure"),
        ):
            earlier = provider_run(**{"id": 124, "run_attempt": 1, **change})
            with (
                self.subTest(change=change),
                patch.object(evidence, "read_api", side_effect=[listing, earlier]),
            ):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.discover_runs(profile_fixture())

    def test_artifact_identity_is_complete_and_seed_cannot_be_replaced(self):
        profile = profile_fixture()
        with patch.object(
            evidence,
            "read_api",
            return_value={"total_count": 1, "artifacts": [provider_artifact(profile)]},
        ):
            source = evidence.source_artifact(provider_run(), profile)
        self.assertEqual(source["artifact_id"], 456)
        self.assertEqual(source["head_revision"], PRODUCER)
        self.assertEqual(source["sha256"], profile["seed"]["sha256"])
        self.assertEqual(source["zip_members"], {})
        future = provider_run(id=124, run_attempt=2, head_sha=PUBLISHER)
        with patch.object(
            evidence,
            "read_api",
            return_value={"total_count": 1, "artifacts": [provider_artifact(profile, future)]},
        ):
            self.assertEqual(evidence.source_artifact(future, profile)["run_id"], 124)

    def test_artifact_listing_requires_valid_records_even_beside_a_matching_artifact(self):
        profile = profile_fixture()
        good = provider_artifact(profile)
        for extra in (None, [], {}, {"name": None}, {"name": ""}):
            listing = {"total_count": 2, "artifacts": [extra, good]}
            with (
                self.subTest(extra=extra),
                patch.object(evidence, "read_api", return_value=listing),
            ):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.source_artifact(provider_run(), profile)
        listing = {"total_count": 2, "artifacts": [{"name": "other"}, good]}
        with patch.object(evidence, "read_api", return_value=listing):
            self.assertEqual(evidence.source_artifact(provider_run(), profile)["artifact_id"], 456)

    def test_artifact_partial_listing_expiry_foreign_source_and_seed_drift_reject(self):
        profile = profile_fixture()
        good = provider_artifact(profile)
        invalid = [
            {"total_count": 1, "artifacts": []},
            {"total_count": True, "artifacts": [good]},
            {"total_count": 2, "artifacts": [good, good]},
            {"total_count": 1, "artifacts": [{**good, "name": "other"}]},
        ]
        for key, value in (
            ("id", True),
            ("id", 0),
            ("id", 457),
            ("size_in_bytes", 0),
            ("size_in_bytes", evidence.MAX_ARCHIVE + 1),
            ("size_in_bytes", True),
            ("digest", None),
            ("digest", "sha256:bad"),
            ("digest", "sha256:" + "2" * 64),
            ("expired", True),
        ):
            invalid.append({"total_count": 1, "artifacts": [{**good, key: value}]})
        for key, value in (
            ("id", 124),
            ("repository_id", 1),
            ("head_repository_id", 1),
            ("head_sha", PUBLISHER),
        ):
            row = copy.deepcopy(good)
            row["workflow_run"][key] = value
            invalid.append({"total_count": 1, "artifacts": [row]})
        for listing in invalid:
            with (
                self.subTest(listing=listing),
                patch.object(evidence, "read_api", return_value=listing),
            ):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.source_artifact(provider_run(), profile)

    def test_provider_api_is_read_only_bounded_and_uses_the_fixed_repository(self):
        with patch.object(
            evidence.subprocess, "check_output", return_value=b'{"total_count":0}'
        ) as execute:
            self.assertEqual(evidence.read_api("actions/runs"), {"total_count": 0})
        self.assertEqual(
            execute.call_args.args[0],
            ["gh", "api", "repos/edithatogo/rare-venomics/actions/runs"],
        )
        self.assertEqual(execute.call_args.kwargs["timeout"], 30)
        with patch.object(evidence.subprocess, "check_output", return_value=b'{"x":1,"x":2}'):
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.read_api("actions/runs")


class SourcePinAndArchiveTests(unittest.TestCase):
    def pins(self):
        first, second = b"invented public metadata", b"# Invented source; never executed.\n"
        frozen = {
            "source_files": [
                {
                    "path": "research/fixture.json",
                    "bytes": len(first),
                    "sha256": evidence.digest(first),
                },
                {
                    "path": "scripts/fixture.py",
                    "bytes": len(second),
                    "sha256": evidence.digest(second),
                },
            ]
        }
        code = {
            "code": {
                "files": [
                    {
                        "path": "scripts/fixture.py",
                        "size_bytes": len(second),
                        "sha256": evidence.digest(second),
                    }
                ]
            }
        }
        return frozen, code

    def test_frozen_bytes_and_code_size_bytes_form_one_sorted_verified_union(self):
        frozen, code = self.pins()
        pins = evidence.source_pins(frozen, code, profile_fixture())
        self.assertEqual(list(pins), ["research/fixture.json", "scripts/fixture.py"])
        self.assertEqual(
            pins["scripts/fixture.py"],
            {key: value for key, value in code["code"]["files"][0].items() if key != "path"},
        )

    def test_disagreeing_size_hash_unknown_path_or_missing_source_cannot_enter_union(self):
        for kind in ("size", "hash", "unknown", "missing", "empty", "traversal", "bad-digest"):
            frozen, code = self.pins()
            if kind == "size":
                code["code"]["files"][0]["size_bytes"] += 1
            elif kind == "hash":
                code["code"]["files"][0]["sha256"] = "f" * 64
            elif kind == "unknown":
                code["code"]["files"][0]["path"] = "scripts/new.py"
            elif kind == "missing":
                frozen["source_files"].pop(0)
            elif kind == "empty":
                code["code"]["files"] = []
            elif kind == "traversal":
                frozen["source_files"][0]["path"] = "../outside"
            else:
                frozen["source_files"][0]["sha256"] = "unverified"
            with (
                self.subTest(kind=kind),
                self.assertRaises((ValueError, evidence.pub.ReleaseError)),
            ):
                evidence.source_pins(frozen, code, profile_fixture())

    def test_source_inventory_rejects_non_records_and_incomplete_file_identities(self):
        for group in ("source_files", "code"):
            for condition in ("not a row", "path", "sha256", "size"):
                frozen, code = self.pins()
                rows = frozen["source_files"] if group == "source_files" else code["code"]["files"]
                if condition == "not a row":
                    rows[0] = None
                elif condition == "size":
                    del rows[0]["bytes" if group == "source_files" else "size_bytes"]
                else:
                    del rows[0][condition]
                with (
                    self.subTest(group=group, condition=condition),
                    self.assertRaises(evidence.pub.ReleaseError),
                ):
                    evidence.source_pins(frozen, code, profile_fixture())

    def test_metadata_size_limits_apply_to_unique_source_union(self):
        for size in (-1, True, evidence.MAX_MEMBER + 1):
            frozen, code = self.pins()
            frozen["source_files"][0]["bytes"] = size
            with self.subTest(size=size), self.assertRaises(evidence.pub.ReleaseError):
                evidence.source_pins(frozen, code, profile_fixture())
        frozen, code = self.pins()
        unique_size = sum(row["bytes"] for row in frozen["source_files"])
        with patch.object(evidence, "MAX_SOURCE", unique_size):
            self.assertEqual(len(evidence.source_pins(frozen, code, profile_fixture())), 2)
        with patch.object(evidence, "MAX_SOURCE", unique_size - 1):
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.source_pins(frozen, code, profile_fixture())

    def extract(self, root, raw, names):
        archive = root / "artifact.zip"
        archive.write_bytes(raw)
        source = {"zip_members": {}}
        evidence.extract_archive(
            archive, root / "bundle", source, {"artifact_members": list(names)}
        )
        return source

    def test_archive_retains_every_original_member_and_exact_bytes(self):
        files = {"rare-disease-plan/public.json": b'{"held":true}\n', "outer.json": b"{}\n"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.extract(root, make_zip(files), files)
            self.assertEqual(source["zip_members"], {name: len(raw) for name, raw in files.items()})
            for name, raw in files.items():
                self.assertEqual((root / "bundle" / name).read_bytes(), raw)
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.extract_archive(
                    root / "artifact.zip",
                    root / "bundle",
                    source,
                    {"artifact_members": list(files)},
                )

    def test_archive_missing_extra_alias_link_and_directory_members_reject_before_extraction(self):
        cases = (
            ({"public.json": b"{}"}, ["other.json"], None),
            ({"public.json": b"{}", "extra.json": b"{}"}, ["public.json"], None),
            ({"Public.json": b"{}", "public.json": b"{}"}, ["Public.json", "public.json"], None),
            ({"../public.json": b"{}"}, ["../public.json"], None),
            (
                {"public.json": b"{}"},
                ["public.json"],
                lambda info: setattr(info, "external_attr", (stat.S_IFLNK | 0o777) << 16),
            ),
            (
                {"public.json": b"{}"},
                ["public.json"],
                lambda info: setattr(info, "external_attr", (stat.S_IFDIR | 0o755) << 16),
            ),
        )
        for files, names, special in cases:
            with self.subTest(names=names), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaises(evidence.pub.ReleaseError):
                    self.extract(root, make_zip(files, special=special), names)
                self.assertFalse((root / "bundle").exists())

    def test_duplicate_and_encrypted_archive_members_are_not_received(self):
        duplicate = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(duplicate, "w") as archive:
                archive.writestr("public.json", b"{}")
                archive.writestr("public.json", b"{}")
        encrypted = bytearray(make_zip({"public.json": b"{}"}))
        central = encrypted.index(b"PK\x01\x02")
        encrypted[central + 8] |= 1
        encrypted[6] |= 1
        for raw, names in (
            (duplicate.getvalue(), ["public.json", "public.json"]),
            (bytes(encrypted), ["public.json"]),
        ):
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with self.assertRaises(evidence.pub.ReleaseError):
                    self.extract(root, raw, names)
                self.assertFalse((root / "bundle").exists())

    def test_member_and_expanded_limits_reject_before_allocating_output(self):
        files = {"one.json": b"12345", "two.json": b"67890"}
        for name, bound in (("MAX_MEMBER", 4), ("MAX_UNPACKED", 9)):
            with self.subTest(bound=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with (
                    patch.object(evidence, name, bound),
                    self.assertRaises(evidence.pub.ReleaseError),
                ):
                    self.extract(root, make_zip(files), files)
                self.assertFalse((root / "bundle").exists())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(evidence.pub.ReleaseError):
                self.extract(root, make_zip({"empty.json": b""}), ["empty.json"])


def observations(payloads):
    return [
        {
            "path_in_repo": item.path_in_repo,
            "size_bytes": item.size_bytes,
            "local_sha256": item.sha256,
            "verification_method": "lfs_sha256",
            "observed_hash": item.sha256,
            "status": "verified",
        }
        for item in payloads
    ]


def verified_cohort(selection):
    provenance = evidence.pub.release_payloads(
        selection.release.manifest,
        selection.release.content,
        selection.expected[:-1],
        PRODUCER,
    )[-1]
    return {
        **evidence.cohort_inputs.base_record(selection, HUB_PARENT, PRODUCER),
        "status": "cohort_verified",
        "remote_objects": observations(selection.selected),
        "shared_remote_objects": observations([*selection.shared, provenance]),
        "provenance": {
            **evidence.cohort_inputs.pins([provenance])[0],
            "content": provenance.content.decode(),
        },
    }


class OfflineHub:
    """Immutable LFS metadata and public readback bytes; never contacts the Hub."""

    def __init__(self):
        self.revision = HUB_PARENT
        self.private = False
        self.files = {}
        self.reads = []

    def repo_info(self, repo_id, *, repo_type):
        assert repo_id == "edithatogo/rare-omics-atlas" and repo_type == "dataset"
        return types.SimpleNamespace(sha=self.revision, private=self.private)

    def get_paths_info(self, repo_id=None, paths=None, *, repo_type, revision):
        assert repo_id == "edithatogo/rare-omics-atlas" and repo_type == "dataset"
        assert revision == self.revision
        self.reads.append((revision, list(paths)))
        records = []
        for name in paths:
            if name in self.files:
                records.append(
                    RepoFile(
                        path=name,
                        size=len(self.files[name]),
                        oid="f" * 40,
                        lfs={
                            "oid": evidence.digest(self.files[name]),
                            "size": len(self.files[name]),
                            "pointerSize": 132,
                        },
                    )
                )
            elif any(path.startswith(name + "/") for path in self.files):
                records.append(types.SimpleNamespace(path=name))
        return records

    def list_repo_tree(self, repo_id, *, path_in_repo, recursive, repo_type, revision):
        assert repo_id == "edithatogo/rare-omics-atlas" and repo_type == "dataset"
        assert recursive and revision == self.revision
        return [
            types.SimpleNamespace(path=path)
            for path in sorted(self.files)
            if path.startswith(path_in_repo + "/")
        ]


class PublicBundleFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.baseline = Path(cls.workspace.name).resolve() / "bundle"
        cls.baseline.mkdir()
        _config, cohorts, releases = evidence.orchestration.source_selection(evidence.ROOT)
        plan = evidence.pipeline.read_plan(evidence.ROOT, evidence.orchestration.PLAN)
        cohort_releases = {
            row["accession"]: row["disposition"]["originals"]["release_id"] for row in cohorts
        }
        selected = evidence.cohort_inputs.plan_selections(plan, HUB_PARENT, cohort_releases)
        scoped = [verified_cohort(selection) for selection in selected.values()]
        registered = {release.id: release for release in plan.releases}
        whole = {
            "schema_version": 1,
            "record_type": "pipeline_inventory",
            "command": "inventory-inputs",
            "status": "complete",
            "source_revision": PRODUCER,
            "plan_sha256": plan.sha256,
            "hub_revision": HUB_PARENT,
            "releases": [
                {
                    **evidence.pipeline.input_receipt(plan, registered[name], HUB_PARENT, PRODUCER),
                    "remote_objects": observations(
                        evidence.pipeline.expectations(
                            plan, registered[name], evidence.ROOT / "unused-source-cache"
                        )
                    ),
                }
                for name in sorted(releases)
            ],
            "known_outputs": [],
        }
        whole_path = cls.baseline / "rare-disease-hub-inventory.json.whole-release.json"
        write_json(whole_path, whole)
        inventory = {
            **whole,
            "cohort_inputs": scoped,
            "whole_release_receipt_sha256": evidence.digest(whole_path.read_bytes()),
        }
        inventory_path = cls.baseline / "rare-disease-hub-inventory.json"
        write_json(inventory_path, inventory)
        run = cls.baseline / "rare-disease-plan"
        with (
            patch.object(evidence.subprocess, "check_output", side_effect=git_identity),
            patch.object(evidence.subprocess, "run", side_effect=git_process),
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
        ):
            evidence.orchestration.run(
                evidence.ROOT,
                run,
                inventory=inventory_path,
                catalogue=CATALOGUE,
                catalogue_sha256=evidence.digest(CATALOGUE.read_bytes()),
            )
            cls.manifest = evidence.batch.finalize_orchestration(
                evidence.ROOT, run, "rd-plan-123-1"
            )
        evidence.batch.build_index([run], cls.baseline / "rare-disease-summary-index.json")
        cls.frozen = evidence.read_json(run / "frozen-inventory.json")
        cls.files = {
            path.relative_to(cls.baseline).as_posix(): path.read_bytes()
            for path in sorted(cls.baseline.rglob("*"))
            if path.is_file()
        }
        cls.zipped = make_zip(cls.files)
        cls.profile = profile_fixture()
        cls.profile["source_paths"] = sorted(row["path"] for row in cls.frozen["source_files"])
        selected_notices = {
            obj["source_path"]
            for selection in selected.values()
            for obj in selection.release.manifest["objects"]
            if obj["kind"] == "metadata" and obj["source_path"].endswith("NOTICE.md")
        }
        cls.profile["notice_paths"] = sorted({"LICENSE"} | selected_notices)
        cls.profile["artifact_members"] = sorted(cls.files)
        cls.profile["seed"].update(
            size_bytes=len(cls.zipped),
            sha256=evidence.digest(cls.zipped),
            output_manifest_sha256=evidence.digest(
                cls.files["rare-disease-plan/output-manifest.json"]
            ),
        )
        cls.additional_source_paths = {release.path for release in plan.releases}
        cls.additional_source_paths.update(selected_notices)
        cls.additional_source_paths.update(
            obj["source_path"]
            for name in releases
            for obj in registered[name].manifest["objects"]
            if obj["kind"] in {"metadata", "retained_artifact"}
        )
        cls.review = review_fixture(
            cls.profile,
            sources=cls.frozen["source_files"],
            notices=[
                {
                    "path": name,
                    "bytes": (evidence.ROOT / name).stat().st_size,
                    "sha256": evidence.digest((evidence.ROOT / name).read_bytes()),
                }
                for name in cls.profile["notice_paths"]
            ],
            members=[
                {"path": name, "bytes": len(raw), "sha256": evidence.digest(raw)}
                for name, raw in sorted(cls.files.items())
            ],
        )
        cls.profile["review"]["sha256"] = evidence.digest(evidence.canonical(cls.review))

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "publisher"
        self.root.mkdir()
        write_json(self.root / evidence.PROFILE, self.profile)
        write_json(self.root / self.profile["review"]["path"], self.review)
        self.profile = copy.deepcopy(self.profile)
        self.source = {
            "artifact_id": 456,
            "artifact_name": "rare-disease-plan-123-1",
            "repository": "edithatogo/rare-venomics",
            "repository_id": 1467227964,
            "run_id": 123,
            "run_attempt": 1,
            "head_revision": PRODUCER,
            "checkout_revision": PRODUCER,
            "source_path": "artifact.zip",
            "size_bytes": len(self.zipped),
            "sha256": evidence.digest(self.zipped),
            "zip_members": {},
        }
        self.work = self.base / "work"
        self.hub = OfflineHub()
        self.commits = []
        self.transfers = []
        self.git_calls = []
        self.source_change = None

    def copy_bundle(self, name="bundle"):
        result = self.base / name
        shutil.copytree(self.baseline, result)
        return result

    def offline_git(self, root, *arguments):
        self.git_calls.append((root, arguments))
        if arguments[:2] == ("merge-base", "--is-ancestor"):
            self.assertIn(arguments[2], (PRODUCER, PUBLISHER))
            self.assertEqual(arguments[3], "HEAD")
        elif arguments[:2] == ("worktree", "add"):
            self.assertEqual(arguments[2], "--detach")
            self.assertEqual(arguments[4], PRODUCER)
            checkout = Path(arguments[3])
            checkout.mkdir()
            names = (
                set(self.profile["source_paths"] + self.profile["notice_paths"])
                | self.additional_source_paths
            )
            for name in sorted(names):
                target = checkout / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((evidence.ROOT / name).read_bytes())
            if self.source_change is not None:
                self.source_change(checkout)
        elif arguments[:2] == ("worktree", "remove"):
            self.assertEqual(arguments[2], "--force")
            shutil.rmtree(Path(arguments[3]))
        else:
            raise AssertionError(f"Unexpected source operation: {arguments!r}")
        return ""

    def api_response(self, endpoint):
        if endpoint.startswith("actions/workflows/"):
            return {"total_count": 1, "workflow_runs": [provider_run()]}
        if endpoint == "actions/runs/123/attempts/1":
            return provider_run()
        if endpoint == "actions/runs/123/artifacts?per_page=100":
            return {"total_count": 1, "artifacts": [provider_artifact(self.profile)]}
        raise AssertionError(f"Unexpected provider endpoint: {endpoint}")

    def download(self, source, destination):
        self.assertEqual(source["artifact_id"], 456)
        self.transfers.append(source["artifact_id"])
        destination.write_bytes(self.zipped)

    def public_download(self, repo_id, path, revision):
        self.assertEqual(repo_id, "edithatogo/rare-omics-atlas")
        self.assertEqual(revision, self.hub.revision)
        cache = self.base / "public-cache" / evidence.digest(path.encode())
        cache.parent.mkdir(exist_ok=True)
        cache.write_bytes(self.hub.files[path])
        return cache

    def commit(self, api, repo, release, parent, additions, all_payloads, receipt):
        self.assertIs(api, self.hub)
        self.assertEqual(repo, "edithatogo/rare-omics-atlas")
        self.assertEqual(parent, self.hub.revision)
        self.assertEqual(release, "rare-disease-planning-" + PUBLISHER)
        self.assertEqual({item.path_in_repo for item in additions} & set(self.hub.files), set())
        self.commits.append(
            {
                "parent": parent,
                "additions": evidence.payload_inventory(additions),
                "all_payloads": evidence.payload_inventory(all_payloads),
            }
        )
        for item in additions:
            raw = item.content.read_bytes() if isinstance(item.content, Path) else item.content
            self.assertEqual((len(raw), evidence.digest(raw)), (item.size_bytes, item.sha256))
            self.hub.files[item.path_in_repo] = raw
        self.hub.revision = HUB_COMMIT
        receipt.update(
            status="published_verified",
            hub_commit=HUB_COMMIT,
            remote_objects=evidence.pub.verify_remote(self.hub, repo, HUB_COMMIT, all_payloads),
        )

    def preserve(self, *, upload=False, expected=None, **patches):
        receipt = {"scientific_admission": False}
        with (
            patch.object(
                evidence, "require_source", side_effect=patches.get("source_guard")
            ) as guard,
            patch.object(evidence, "read_api", side_effect=patches.get("api", self.api_response)),
            patch.object(evidence, "git", side_effect=self.offline_git),
            patch.object(evidence.subprocess, "check_output", side_effect=git_identity),
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
            patch.object(
                evidence.replay,
                "download_artifact",
                side_effect=patches.get("download", self.download),
            ),
            patch.object(
                evidence.gate, "wait_for_strict", return_value={"status": "success"}
            ) as strict,
            patch.object(
                evidence.pub,
                "commit_verified_payloads",
                side_effect=patches.get("commit", self.commit),
            ) as commit,
            patch.object(
                evidence.pub,
                "public_download",
                side_effect=patches.get("public_download", self.public_download),
            ),
        ):
            evidence.preserve(
                self.root,
                self.work,
                PUBLISHER,
                upload,
                receipt,
                expected_dry_run=expected,
                read_client=self.hub,
                write_client=self.hub,
            )
        return receipt, guard.call_count, strict.call_count, commit.call_count

    def dry_receipt(self):
        receipt, guards, strict, commits = self.preserve()
        self.assertEqual((guards, strict, commits), (1, 0, 0))
        path = self.base / "dry.json"
        write_json(path, receipt)
        self.assertFalse(self.work.exists())
        return path


class BundleReceivingTests(PublicBundleFixture):
    def test_catalogue_amendment_preserves_historical_and_exact_successor_only(self):
        root = evidence.ROOT
        profile = evidence.read_profile((root / evidence.PROFILE).read_bytes())
        contract = evidence.reviewed_contract(root, profile)
        original = {"source_files": contract["source_files"]}
        old = evidence.source_pins(
            original,
            {
                "code": {
                    "files": [
                        dict(
                            original["source_files"][0],
                            size_bytes=original["source_files"][0]["bytes"],
                        )
                    ]
                }
            },
            profile,
        )
        self.assertEqual(set(old), set(profile["source_paths"]))
        pins = evidence.source_pins(self.frozen, self.manifest, profile)
        successor = CATALOGUE.relative_to(root).as_posix()
        predecessor = CATALOGUE.with_name("reconciliation-cpic.json").relative_to(root).as_posix()
        self.assertEqual(set(old) - set(pins), {predecessor})
        self.assertEqual(set(pins) - set(old), {successor})
        for name in [
            successor,
            "research/experiments/pipeline.json",
            "research/study-evidence/studies.json",
        ]:
            changed = copy.deepcopy(self.frozen)
            manifest = copy.deepcopy(self.manifest)
            for item in changed["source_files"] + manifest["code"]["files"]:
                if item["path"] == name:
                    item["sha256"] = "f" * 64
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(evidence.pub.ReleaseError, "catalogue"),
            ):
                evidence.source_pins(changed, manifest, profile)
        both = copy.deepcopy(self.frozen)
        both["source_files"].append(
            next(item for item in contract["source_files"] if item["path"] == predecessor)
        )
        with self.assertRaisesRegex(evidence.pub.ReleaseError, "profile"):
            evidence.source_pins(both, self.manifest, profile)
        # Exercise each earlier approved control triple and reject mixed editions.
        registered = set(evidence.CATALOGUE_REVIEWS)
        for retained in (
            "reconciliation-supplements.json",
            "reconciliation-storage.json",
            "reconciliation-inventory.json",
            "reconciliation-metabolights-raw.json",
        ):
            self.assertIn(CATALOGUE.with_name(retained).relative_to(root).as_posix(), registered)
        for earlier in sorted(registered - {successor}):
            path, _ = evidence.CATALOGUE_REVIEWS[earlier]
            previous = evidence.read_json(root / path)["required_pins"]
            prior = copy.deepcopy(self.frozen)
            prior_manifest = copy.deepcopy(self.manifest)
            for row in prior["source_files"] + prior_manifest["code"]["files"]:
                if row["path"] == successor:
                    row["path"] = earlier
                if row["path"] in previous:
                    pin = previous[row["path"]]
                    row["bytes" if "bytes" in row else "size_bytes"] = pin["size_bytes"]
                    row["sha256"] = pin["sha256"]
            historical = evidence.source_pins(prior, prior_manifest, profile)
            self.assertEqual(set(historical) - set(old), {earlier})
            self.assertTrue(all(historical[key] == value for key, value in previous.items()))
            mixed = copy.deepcopy(self.frozen)
            mixed["source_files"].append(
                next(r for r in prior["source_files"] if r["path"] == earlier)
            )
            with self.assertRaisesRegex(evidence.pub.ReleaseError, "mixed catalogue"):
                evidence.source_pins(mixed, self.manifest, profile)
            mismatch = copy.deepcopy(prior)
            next(r for r in mismatch["source_files"] if r["path"] == earlier)["path"] = successor
            with self.assertRaisesRegex(evidence.pub.ReleaseError, "catalogue"):
                evidence.source_pins(mismatch, prior_manifest, profile)
        with (
            patch.dict(
                evidence.CATALOGUE_REVIEWS,
                {successor: (evidence.CATALOGUE_REVIEWS[successor][0], "0" * 64)},
            ),
            self.assertRaisesRegex(evidence.pub.ReleaseError, "amendment"),
        ):
            evidence.source_pins(self.frozen, self.manifest, profile)
        with self.assertRaisesRegex(evidence.pub.ReleaseError, "amendment"):
            evidence.source_pins(self.frozen, self.manifest, dict(profile, status="changed"))

    def test_successor_receipt_includes_exact_amendment_and_preserves_seed_profile(self):
        root = evidence.ROOT
        raw = (root / evidence.PROFILE).read_bytes()
        profile = evidence.read_profile(raw)
        self.additional_source_paths = self.additional_source_paths | set(profile["notice_paths"])
        with (
            patch.object(evidence, "git", side_effect=self.offline_git),
            patch.object(evidence.subprocess, "check_output", side_effect=git_identity),
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
            patch.object(evidence.replay, "download_artifact", side_effect=self.download),
        ):
            payloads, record = evidence.receive_run(
                root, self.work, self.source, profile, PUBLISHER, raw
            )
        self.assertEqual(record["profile_sha256"], evidence.digest(raw))
        self.assertEqual(
            record["catalogue_amendment"],
            evidence.read_json(
                root / evidence.CATALOGUE_REVIEWS[CATALOGUE.relative_to(root).as_posix()][0]
            ),
        )
        self.assertEqual(len(payloads), 5)
        self.assertFalse(record["scientific_admission"])
        self.assertEqual(
            evidence.validate_bundle(self.work / "bundle", self.source, profile),
            (self.manifest, self.frozen),
        )

    def test_actual_current_receiver_accepts_all_public_held_exports_and_three_outer_sidecars(self):
        folder = self.copy_bundle()
        manifest, frozen = evidence.validate_bundle(folder, self.source, self.profile)
        self.assertEqual(manifest, self.manifest)
        self.assertEqual(frozen, self.frozen)
        self.assertFalse(manifest["publication"]["uploaded"])
        self.assertFalse(manifest["scientific_admission"])
        self.assertEqual(set(self.profile["artifact_members"]), set(self.files))
        self.assertTrue(evidence.OUTER <= set(self.files))
        for study in manifest["studies"]:
            self.assertEqual(study["status"], "held")
            self.assertEqual(study["estimates"], [])
            self.assertFalse(study["batch_inference_eligible"])

    def test_private_modes_stop_before_the_private_receiver_or_native_data(self):
        for mode in ("private-replay", "private-status", "execute-private"):
            with self.subTest(mode=mode):
                folder = self.copy_bundle(mode)
                path = folder / "rare-disease-plan/output-manifest.json"
                manifest = evidence.read_json(path)
                manifest["mode"] = mode
                write_json(path, manifest)
                with patch("kabuki_replay_outputs.verify") as private:
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.validate_bundle(folder, self.source, self.profile)
                private.assert_not_called()

    def test_current_verifiers_reject_resealed_scientific_execution_claims(self):
        for key in ("scientific_fits_ran", "raw_preprocessing_ran"):
            with self.subTest(key=key):
                folder = self.copy_bundle(key)
                run = folder / "rare-disease-plan"
                result = evidence.read_json(run / "result.json")
                result[key] = True
                write_json(run / "result.json", result)
                manifest = evidence.read_json(run / "output-manifest.json")
                manifest["objects"] = [
                    evidence.batch.file_pin(run, item["path"])
                    if item["path"] == "result.json"
                    else item
                    for item in manifest["objects"]
                ]
                write_json(run / "output-manifest.json", manifest)
                with self.assertRaises(ValueError):
                    evidence.validate_bundle(folder, self.source, self.profile)

    def test_future_approved_run_uses_its_own_identity_without_rewriting_the_seed(self):
        folder = self.copy_bundle("future")
        run = folder / "rare-disease-plan"
        manifest = evidence.read_json(run / "output-manifest.json")
        manifest["run_id"] = "rd-plan-124-2"
        write_json(run / "output-manifest.json", manifest)
        evidence.batch.build_index([run], folder / "rare-disease-summary-index.json")
        source = {
            **self.source,
            "run_id": 124,
            "run_attempt": 2,
            "artifact_name": "rare-disease-plan-124-2",
        }
        original_seed = copy.deepcopy(self.profile["seed"])
        verified, frozen = evidence.validate_bundle(folder, source, self.profile)
        self.assertEqual(verified["run_id"], "rd-plan-124-2")
        self.assertEqual(frozen["source_revision"], PRODUCER)
        self.assertEqual(self.profile["seed"], original_seed)
        self.assertFalse(verified["publication"]["uploaded"])

    def test_source_attempt_and_seed_manifest_bindings_cannot_be_substituted(self):
        folder = self.copy_bundle()
        for change in (
            {"run_id": 124},
            {"run_attempt": 2},
            {"head_revision": PUBLISHER},
        ):
            with self.subTest(change=change), self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_bundle(folder, {**self.source, **change}, self.profile)
        changed = copy.deepcopy(self.profile)
        changed["seed"]["output_manifest_sha256"] = "0" * 64
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.validate_bundle(folder, self.source, changed)

    def test_outer_inventory_whole_receipt_and_derived_index_must_all_remain_bound(self):
        for name in sorted(evidence.OUTER):
            with self.subTest(name=name):
                folder = self.copy_bundle(name.removesuffix(".json"))
                path = folder / name
                document = evidence.read_json(path)
                document["invented_change"] = True
                write_json(path, document)
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_bundle(folder, self.source, self.profile)

    def test_parallel_source_receiving_preserves_exact_union_and_always_removes_worktree(self):
        self.work.mkdir()
        shutil.copytree(self.baseline, self.work / "bundle")
        with (
            patch.object(evidence, "git", side_effect=self.offline_git),
            patch.object(evidence.subprocess, "check_output", side_effect=git_identity),
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
            patch.object(
                evidence, "ThreadPoolExecutor", wraps=evidence.ThreadPoolExecutor
            ) as executor,
        ):
            rows = evidence.receive_source(self.root, self.work, self.source, self.profile)
        executor.assert_called_once_with(max_workers=4)
        self.assertEqual(
            [row["path"] for row in rows],
            sorted(set(self.profile["source_paths"] + self.profile["notice_paths"])),
        )
        with zipfile.ZipFile(self.work / "source-context.zip") as archive:
            self.assertEqual(archive.namelist(), [row["path"] for row in rows])
            for row in rows:
                raw = archive.read(row["path"])
                self.assertEqual(
                    (len(raw), evidence.digest(raw)), (row["size_bytes"], row["sha256"])
                )
        self.assertFalse((self.work / "producer-source").exists())
        self.assertEqual(self.git_calls[-1][1][:3], ("worktree", "remove", "--force"))

    def test_historical_scoped_receipts_use_pure_verification_and_keep_checkout_guard(self):
        folder = self.copy_bundle()
        observed = evidence.validate_inventories(evidence.ROOT, folder, self.frozen)
        self.assertEqual(observed, self.frozen["cohort_arrivals"])
        self.assertTrue(all(row["status"] == "cohort_verified" for row in observed.values()))
        self.work.mkdir()
        checkout = self.work / "producer-source"
        self.offline_git(self.root, "worktree", "add", "--detach", str(checkout), PRODUCER)
        sources = {
            row["accession"]: row["disposition"]["originals"]["release_id"]
            for row in self.frozen["cohorts"]
        }
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.cohort_inputs.selections(checkout, HUB_PARENT, sources, PRODUCER)
        received = evidence.validate_inventories(checkout, folder, self.frozen)
        self.assertEqual(received, observed)
        self.offline_git(self.root, "worktree", "remove", "--force", str(checkout))

    def test_batch_head_retry_remains_bound_through_both_planning_inventories(self):
        folder = self.copy_bundle()
        whole_path = folder / "rare-disease-hub-inventory.json.whole-release.json"
        combined_path = folder / "rare-disease-hub-inventory.json"
        whole = evidence.read_json(whole_path)
        combined = evidence.read_json(combined_path)

        def receive():
            write_json(whole_path, whole)
            combined["whole_release_receipt_sha256"] = evidence.digest(whole_path.read_bytes())
            write_json(combined_path, combined)
            return evidence.validate_inventories(evidence.ROOT, folder, self.frozen)

        original = receive()
        key = "hub_revision_retry"
        retry = {"http_status": 429, "wait_seconds": 1}
        for delay in (301, 90, 1):
            whole[key] = combined[key] = {**retry, "wait_seconds": delay}
            self.assertEqual(receive(), original)
        for bad in (
            {"wait_seconds": 1},
            {**retry, "extra": "unreviewed"},
            {**retry, "http_status": 403},
            {**retry, "http_status": 429.0},
            {**retry, "wait_seconds": True},
            {**retry, "wait_seconds": 1.0},
            {**retry, "wait_seconds": 0},
            {**retry, "wait_seconds": 302},
            None,
            [],
        ):
            with self.subTest(bad=bad), self.assertRaises(evidence.pub.ReleaseError):
                whole[key] = combined[key] = bad
                receive()
        whole[key] = retry
        for wait in (True, 1.0, 2):
            with self.subTest(wait=wait), self.assertRaises(evidence.pub.ReleaseError):
                combined[key] = {**retry, "wait_seconds": wait}
                receive()
        del combined[key]
        with self.assertRaises(evidence.pub.ReleaseError):
            receive()
        del whole[key]
        combined[key] = retry
        with self.assertRaises(evidence.pub.ReleaseError):
            receive()

    def test_closed_inventory_rejects_unreviewed_fields_and_incomplete_scope(self):
        for kind in (
            "whole-extra",
            "combined-extra",
            "missing-release",
            "missing-cohort",
            "private",
        ):
            with self.subTest(kind=kind):
                folder = self.copy_bundle(kind)
                whole_path = folder / "rare-disease-hub-inventory.json.whole-release.json"
                whole = evidence.read_json(whole_path)
                inventory_path = folder / "rare-disease-hub-inventory.json"
                cohorts = evidence.read_json(inventory_path)["cohort_inputs"]
                if kind == "whole-extra":
                    whole["unreviewed"] = True
                elif kind == "missing-release":
                    whole["releases"].pop()
                elif kind == "missing-cohort":
                    cohorts.pop()
                elif kind == "private":
                    cohorts[0]["private_identity"] = "must not be retained"
                write_json(whole_path, whole)
                inventory = {
                    **whole,
                    "cohort_inputs": cohorts,
                    "whole_release_receipt_sha256": evidence.digest(whole_path.read_bytes()),
                }
                if kind == "combined-extra":
                    inventory["unreviewed"] = True
                write_json(inventory_path, inventory)
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_inventories(evidence.ROOT, folder, self.frozen)

    def test_reviewed_rights_pin_cannot_be_rebound_as_mutable_code(self):
        self.work.mkdir()
        shutil.copytree(self.baseline, self.work / "bundle")
        changed = copy.deepcopy(self.review)
        rights = next(
            row
            for row in changed["preservation_contract"]["source_files"]
            if row["path"] == "research/registries/dataset-rights.json"
        )
        rights["sha256"] = "0" * 64
        write_json(self.root / self.profile["review"]["path"], changed)
        self.profile["review"]["sha256"] = evidence.digest(evidence.canonical(changed))
        with (
            patch.object(evidence, "git", side_effect=self.offline_git),
            patch.object(evidence.subprocess, "check_output", side_effect=git_identity),
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
        ):
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.receive_source(self.root, self.work, self.source, self.profile)
        self.assertFalse((self.work / "source-context.zip").exists())
        self.assertFalse((self.work / "producer-source").exists())

    def test_source_byte_drift_and_missing_attribution_leave_no_source_companion(self):
        for kind in ("source", "notice"):
            with self.subTest(kind=kind):
                work = self.base / kind
                work.mkdir()
                shutil.copytree(self.baseline, work / "bundle")

                def change(checkout, kind=kind):
                    if kind == "source":
                        (checkout / self.profile["source_paths"][0]).write_bytes(b"changed")
                    else:
                        (checkout / "LICENSE").unlink()

                self.source_change = change
                with (
                    patch.object(evidence, "git", side_effect=self.offline_git),
                    patch.object(evidence.subprocess, "check_output", side_effect=git_identity),
                    patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
                ):
                    with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                        evidence.receive_source(self.root, work, self.source, self.profile)
                self.assertFalse((work / "source-context.zip").exists())
                self.assertFalse((work / "producer-source").exists())


class PublicationBoundaryTests(PublicBundleFixture):
    def test_archive_uses_producer_files_after_the_publisher_projection_changes(self):
        # Only the publisher sees changed metadata. The producer fixture,
        # bundle, file pins and every verifier are the originals.
        graph = evidence.batch.graph_api
        regular = graph.ep.regular
        plan = graph.sources.PLAN
        changed = self.base / "changed-plan.json"
        changed.write_bytes(regular(evidence.ROOT, plan).read_bytes() + b"\n")

        def publisher_drift(root, name):
            if root == evidence.ROOT and name == plan:
                return changed
            return regular(root, name)

        with patch.object(graph.ep, "regular", side_effect=publisher_drift):
            with self.assertRaisesRegex(ValueError, "typed graph source projection differs"):
                evidence.validate_bundle(self.copy_bundle(), self.source, self.profile)
            dry = self.dry_receipt()
            received, _, _, commits = self.preserve(upload=True, expected=dry)

        self.assertEqual(commits, 1)
        self.assertEqual(received["immutable_planning_readback"]["verified_objects"], 5)
        self.assertFalse(received["scientific_admission"])
        self.assertFalse(self.work.exists())

    def test_archive_rejects_changed_producer_projection_during_immutable_readback(self):
        dry = self.dry_receipt()

        def change_on_readback(checkout):
            if checkout.is_relative_to(self.work / "remote"):
                with (checkout / evidence.batch.graph_api.sources.PLAN).open("ab") as output:
                    output.write(b"\n")

        self.source_change = change_on_readback
        with self.assertRaisesRegex(ValueError, "typed graph source projection differs"):
            self.preserve(upload=True, expected=dry)
        self.assertEqual(len(self.commits), 1)
        self.assertEqual(self.git_calls[-1][1][:3], ("worktree", "remove", "--force"))
        self.assertFalse(self.work.exists())

    def test_dry_run_has_no_writer_and_keeps_complete_original_and_source_inventory(self):
        receipt, guards, strict, commits = self.preserve()
        self.assertEqual(
            (receipt["status"], guards, strict, commits), ("dry_run_verified", 1, 0, 0)
        )
        self.assertEqual(len(receipt["objects"]), 5)
        self.assertEqual(receipt["verified_runs"], 1)
        self.assertNotIn("failure_stage", receipt)
        self.assertFalse(receipt["scientific_admission"])
        self.assertFalse(receipt["original_bytes_modified"])
        self.assertEqual(receipt["selection"][0]["sha256"], evidence.digest(self.zipped))
        self.assertEqual(set(receipt["selection"][0]["zip_members"]), set(self.files))
        self.assertFalse(self.work.exists())
        self.assertEqual(self.hub.files, {})

    def test_upload_reuses_guarded_publisher_and_full_immutable_receiving(self):
        dry = self.dry_receipt()
        receipt, guards, strict, commits = self.preserve(upload=True, expected=dry)
        self.assertEqual(
            (receipt["status"], guards, strict, commits), ("published_verified", 3, 2, 1)
        )
        self.assertNotIn("failure_stage", receipt)
        self.assertEqual(self.commits[0]["parent"], HUB_PARENT)
        self.assertEqual(len(self.commits[0]["additions"]), 5)
        self.assertEqual(
            receipt["immutable_planning_readback"],
            {
                "status": "verified",
                "hub_revision": HUB_COMMIT,
                "verified_runs": 1,
                "verified_objects": 5,
                "scientific_admission": False,
            },
        )
        archive = next(
            raw for name, raw in self.hub.files.items() if name.endswith("/artifact.zip")
        )
        self.assertEqual(archive, self.zipped)
        record = next(
            evidence.document(raw)
            for name, raw in self.hub.files.items()
            if name.endswith("/verification.json")
        )
        self.assertEqual({item["path"] for item in record["members"]}, set(self.files))
        self.assertEqual(
            {item["path"] for item in record["source_files"]},
            set(self.profile["source_paths"] + self.profile["notice_paths"]),
        )
        self.assertEqual(record["producer_revision"], PRODUCER)
        self.assertEqual(record["publisher_revision"], PUBLISHER)
        self.assertFalse(record["native_analysis_executed"])
        self.assertFalse(record["original_bytes_modified"])
        with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
            original = evidence.document(zipped.read("rare-disease-plan/output-manifest.json"))
        self.assertFalse(original["publication"]["uploaded"])
        self.assertEqual(original["code"]["revision"], PRODUCER)
        self.assertFalse(self.work.exists())

    def test_exact_existing_objects_are_verified_without_overwrite(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)
        receipt, _, strict, commits = self.preserve(upload=True, expected=dry)
        self.assertEqual((receipt["status"], strict, commits), ("already_published_verified", 1, 0))
        self.assertEqual(len(self.commits), 1)
        self.assertEqual(len(receipt["remote_objects"]), 5)
        self.assertEqual(receipt["immutable_planning_readback"]["hub_revision"], HUB_COMMIT)

    def test_partial_existing_evidence_can_only_add_missing_objects_after_verification(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)
        removed = next(name for name in self.hub.files if name.endswith("/review.json"))
        del self.hub.files[removed]
        receipt, _, _, commits = self.preserve(upload=True, expected=dry)
        self.assertEqual((receipt["status"], commits), ("published_verified", 1))
        self.assertEqual(
            [item["path_in_repo"] for item in self.commits[-1]["additions"]], [removed]
        )
        self.assertEqual(len(self.commits[-1]["all_payloads"]), 5)

    def test_changed_existing_object_is_not_overwritten(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)
        name = next(name for name in self.hub.files if name.endswith("/source-context.zip"))
        self.hub.files[name] += b"changed"
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True, expected=dry)
        self.assertEqual(len(self.commits), 1)
        self.assertFalse(self.work.exists())

    def test_upload_requires_exact_successful_dry_source_profile_and_payloads(self):
        dry = self.dry_receipt()
        original = evidence.read_json(dry)
        for key, value in (
            ("status", "failed"),
            ("source_revision", PRODUCER),
            ("profile_sha256", "0" * 64),
            ("selection", "unverified"),
            ("objects", []),
        ):
            write_json(dry, {**original, key: value})
            with self.subTest(key=key), self.assertRaises(evidence.pub.ReleaseError):
                self.preserve(upload=True, expected=dry)
            self.assertFalse(self.work.exists())
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True)

    def test_invalid_dry_run_identities_stop_before_provider_lookups(self):
        dry = self.dry_receipt()
        original = evidence.read_json(dry)
        seed = original["selection"][0]

        def unexpected(endpoint):
            self.fail(f"Request before validating the complete dry selection: {endpoint}")

        for row in (
            None,
            {},
            dict(seed, run_id=True),
            dict(seed, run_id=122),
            dict(seed, run_attempt="1"),
            dict(seed, run_attempt=False),
            dict(seed, run_attempt=0),
            dict(seed, run_attempt=101),
            seed,
        ):
            write_json(dry, dict(original, selection=[seed, row]))
            with self.subTest(row=row), self.assertRaises(evidence.pub.ReleaseError):
                self.preserve(upload=True, expected=dry, api=unexpected)
            self.assertFalse(self.work.exists())
            self.assertEqual(self.commits, [])

    def test_dry_selection_and_provider_attempt_must_match_before_artifact_lookup(self):
        dry = self.dry_receipt()

        def changed(endpoint):
            if endpoint == "actions/runs/123/attempts/1":
                return provider_run(id=124)
            self.fail(f"Unexpected artifact lookup: {endpoint}")

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True, expected=dry, api=changed)
        self.assertEqual(self.commits, [])
        self.assertFalse(self.work.exists())

    def test_incomplete_run_cannot_produce_a_verified_selection(self):
        def partial(endpoint):
            if endpoint.startswith("actions/workflows/"):
                return {
                    "total_count": 2,
                    "workflow_runs": [provider_run(), {"id": 124, "run_attempt": 1}],
                }
            return self.api_response(endpoint)

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(api=partial)
        self.assertFalse(self.transfers)
        self.assertFalse(self.commits)
        self.assertFalse(self.work.exists())

    def test_provider_change_since_dry_receiving_stops_before_a_writer(self):
        dry = self.dry_receipt()

        def changed(endpoint):
            response = self.api_response(endpoint)
            if "artifacts?" in endpoint:
                response["artifacts"][0]["digest"] = "sha256:" + "9" * 64
            return response

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True, expected=dry, api=changed)
        self.assertEqual(self.commits, [])
        self.assertFalse(self.work.exists())

    def test_archive_drift_cas_failure_and_postcommit_readback_failure_are_explicit(self):
        def corrupt_download(source, destination):
            self.download(source, destination)
            with destination.open("ab") as stream:
                stream.write(b"changed")

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(download=corrupt_download)
        self.assertFalse(self.work.exists())
        dry = self.dry_receipt()
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(
                upload=True,
                expected=dry,
                commit=evidence.pub.ReleaseError("parent advanced"),
            )
        self.assertEqual(self.commits, [])
        self.assertFalse(self.work.exists())

        def corrupt_readback(repo, path, revision):
            cached = self.public_download(repo, path, revision)
            cached.write_bytes(b"wrong")
            return cached

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True, expected=dry, public_download=corrupt_readback)
        self.assertEqual(len(self.commits), 1)
        self.assertFalse(self.work.exists())

    def test_existing_work_private_target_and_low_disk_space_stop_without_publication(self):
        self.work.mkdir()
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve()
        self.work.rmdir()
        self.hub.private = True
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve()
        self.assertFalse(self.work.exists())
        self.hub.private = False
        with patch.object(
            evidence.shutil, "disk_usage", return_value=types.SimpleNamespace(free=0)
        ):
            with self.assertRaises(evidence.pub.ReleaseError):
                self.preserve()
        self.assertEqual(self.commits, [])

    def test_expired_artifact_recovers_exact_retained_bytes_with_explicit_provider_hold(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)
        previous_downloads = len(self.transfers)

        def expired(endpoint):
            response = self.api_response(endpoint)
            if "artifacts?" in endpoint:
                response["artifacts"][0]["expired"] = True
            return response

        receipt, _, strict, commits = self.preserve(api=expired)
        self.assertEqual((strict, commits, len(self.transfers)), (0, 0, previous_downloads))
        self.assertFalse(receipt["coverage_complete"])
        self.assertEqual(receipt["verified_runs"], 1)
        self.assertEqual(
            receipt["retained_recoveries"],
            {"123-1": {"hub_revision": HUB_COMMIT, "provider_status": "requalification_required"}},
        )
        self.assertEqual(receipt["exclusions"][0]["reason"], "provider_requalification_required")
        self.assertEqual(receipt["exclusions"][0]["retention"], "immutable_copy_available")
        write_json(dry, receipt)
        published, _, _, commits = self.preserve(upload=True, expected=dry, api=expired)
        self.assertEqual((published["status"], commits), ("already_published_verified", 0))
        self.assertFalse(published["coverage_complete"])
        self.assertEqual(len(self.transfers), previous_downloads)
        self.assertFalse(published["scientific_admission"])

    def test_frozen_recovery_requires_the_exact_provider_hold_before_lookup(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)

        def expired(endpoint):
            response = self.api_response(endpoint)
            if "artifacts?" in endpoint:
                response["artifacts"][0]["expired"] = True
            return response

        receipt, *_ = self.preserve(api=expired)
        hold = receipt["exclusions"][0]
        pin = receipt["retained_recoveries"]["123-1"]
        missing = {key: value for key, value in receipt.items() if key != "exclusions"}
        recovery = "retained_recoveries"
        altered = [
            missing,
            dict(receipt, exclusions=[], coverage_complete=True),
            dict(receipt, exclusions=[]),
            dict(receipt, coverage_complete=True),
            dict(receipt, coverage_complete=0),
            dict(receipt, exclusions=[hold, hold]),
            dict(receipt, exclusions=[dict(hold, run_attempt=True)]),
            dict(receipt, exclusions=[dict(hold, run_id=123.0)]),
            dict(receipt, exclusions=[dict(hold, reason="other")]),
            dict(receipt, exclusions=[dict(hold, retention="unavailable")]),
            dict(receipt, exclusions=[dict(hold, failure_type="other")]),
            {k: v for k, v in receipt.items() if k != recovery},
            dict(receipt, retained_recoveries={}),
            dict(receipt, retained_recoveries={"124-1": pin}),
            dict(receipt, retained_recoveries={"123-1": dict(pin, hub_revision=HUB_PARENT)}),
            dict(receipt, retained_recoveries={"123-1": dict(pin, hub_revision="0" * 40)}),
            dict(receipt, retained_recoveries={"123-1": dict(pin, provider_status="success")}),
            dict(receipt, hub_parent_commit="0" * 40),
        ]
        for i, value in enumerate(altered):
            write_json(dry, value)
            with self.subTest(case=i), self.assertRaises(evidence.pub.ReleaseError):
                self.preserve(upload=True, expected=dry, api=lambda _: self.fail("provider lookup"))
            self.assertFalse(self.work.exists())
        self.assertEqual(len(self.commits), 1)

    def test_retained_seed_cannot_swap_its_zip_carrier_with_identical_member_bytes(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)
        original_hash = evidence.digest(self.zipped)
        changed_archive = self.zipped + b"invented alternate carrier"
        changed_hash = evidence.digest(changed_archive)
        self.hub.files = {
            path.replace(original_hash, changed_hash): raw for path, raw in self.hub.files.items()
        }
        archive_path = next(path for path in self.hub.files if path.endswith("/artifact.zip"))
        self.hub.files[archive_path] = changed_archive
        record_path = next(path for path in self.hub.files if path.endswith("/verification.json"))
        record = evidence.document(self.hub.files[record_path])
        record["source_artifact"].update(size_bytes=len(changed_archive), sha256=changed_hash)
        self.hub.files[record_path] = evidence.canonical(record)

        def expired(endpoint):
            response = self.api_response(endpoint)
            if "artifacts?" in endpoint:
                response["artifacts"][0]["expired"] = True
            return response

        with self.assertRaisesRegex(evidence.pub.ReleaseError, "reviewed seed artifact changed"):
            self.preserve(api=expired)
        self.assertEqual(len(self.commits), 1)
        self.assertFalse(self.work.exists())

    def test_expired_future_provider_identity_must_match_its_retained_identity(self):
        future = provider_run(id=124)
        folder = self.copy_bundle("future-identity")
        run_dir = folder / "rare-disease-plan"
        manifest = evidence.read_json(run_dir / "output-manifest.json")
        manifest["run_id"] = "rd-plan-124-1"
        write_json(run_dir / "output-manifest.json", manifest)
        evidence.batch.build_index([run_dir], folder / "rare-disease-summary-index.json")
        future_files = {
            path.relative_to(folder).as_posix(): path.read_bytes()
            for path in folder.rglob("*")
            if path.is_file()
        }
        future_zip = make_zip(future_files)
        expired_identity = False

        def response(endpoint):
            if endpoint.startswith("actions/workflows/"):
                return {"total_count": 2, "workflow_runs": [provider_run(), future]}
            if endpoint == "actions/runs/124/attempts/1":
                return future
            if endpoint == "actions/runs/124/artifacts?per_page=100":
                row = provider_artifact(
                    self.profile,
                    future,
                    id=458 if expired_identity else 457,
                    size_in_bytes=len(future_zip),
                    digest="sha256:" + evidence.digest(future_zip),
                    expired=expired_identity,
                )
                return {"total_count": 1, "artifacts": [row]}
            return self.api_response(endpoint)

        def download(source, destination):
            if source["artifact_id"] == 457:
                destination.write_bytes(future_zip)
            else:
                self.download(source, destination)

        receipt, _, _, _ = self.preserve(api=response, download=download)
        dry = self.base / "two-public-runs.json"
        write_json(dry, receipt)
        published, _, _, _ = self.preserve(
            upload=True, expected=dry, api=response, download=download
        )
        self.assertEqual(published["verified_runs"], 2)
        self.assertTrue(published["coverage_complete"])
        expired_identity = True
        with self.assertRaisesRegex(evidence.pub.ReleaseError, "expired provider identity differs"):
            self.preserve(api=response, download=download)
        self.assertEqual(len(self.commits), 1)
        self.assertFalse(self.work.exists())

    def test_expired_seed_without_retained_bytes_cannot_claim_success(self):
        def expired(endpoint):
            response = self.api_response(endpoint)
            if "artifacts?" in endpoint:
                response["artifacts"][0]["expired"] = True
            return response

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(api=expired)
        self.assertEqual(self.transfers, [])
        self.assertEqual(self.commits, [])
        self.assertFalse(self.work.exists())

    def test_retained_identity_ambiguity_and_corrupted_source_companion_fail_closed(self):
        dry = self.dry_receipt()
        self.preserve(upload=True, expected=dry)

        def expired(endpoint):
            response = self.api_response(endpoint)
            if "artifacts?" in endpoint:
                response["artifacts"][0]["expired"] = True
            return response

        verification = next(name for name in self.hub.files if name.endswith("/verification.json"))
        ambiguous = verification.replace(evidence.digest(self.zipped), "9" * 64)
        self.hub.files[ambiguous] = self.hub.files[verification]
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(api=expired)
        del self.hub.files[ambiguous]
        source = next(name for name in self.hub.files if name.endswith("/source-context.zip"))
        self.hub.files[source] = make_zip({"wrong.txt": b"wrong"})
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(api=expired)
        self.assertEqual(len(self.commits), 1)
        self.assertFalse(self.work.exists())

    def test_postcommit_reads_complete_zip_bytes_even_when_member_contents_are_unchanged(self):
        dry = self.dry_receipt()

        def changed_header(repo, path, revision):
            cached = self.public_download(repo, path, revision)
            if path.endswith("/source-context.zip"):
                raw = bytearray(cached.read_bytes())
                raw[10] ^= 1
                cached.write_bytes(raw)
            return cached

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True, expected=dry, public_download=changed_header)
        self.assertEqual(len(self.commits), 1)
        self.assertFalse(self.work.exists())

    def test_future_private_status_is_excluded_without_blocking_verified_public_seed(self):
        future = provider_run(id=124)
        modified = dict(self.files)
        manifest = evidence.document(modified["rare-disease-plan/output-manifest.json"])
        manifest["mode"] = "private-status"
        modified["rare-disease-plan/output-manifest.json"] = evidence.canonical(manifest)
        private_zip = make_zip(modified)

        def response(endpoint):
            if endpoint.startswith("actions/workflows/"):
                return {"total_count": 2, "workflow_runs": [provider_run(), future]}
            if endpoint == "actions/runs/124/artifacts?per_page=100":
                row = provider_artifact(
                    self.profile,
                    future,
                    id=457,
                    size_in_bytes=len(private_zip),
                    digest="sha256:" + evidence.digest(private_zip),
                )
                return {"total_count": 1, "artifacts": [row]}
            return self.api_response(endpoint)

        def download(source, destination):
            if source["artifact_id"] == 457:
                destination.write_bytes(private_zip)
            else:
                self.download(source, destination)

        receipt, _, _, commits = self.preserve(api=response, download=download)
        self.assertEqual(commits, 0)
        self.assertEqual([row["run_id"] for row in receipt["selection"]], [123])
        self.assertEqual(receipt["verified_runs"], 1)
        self.assertFalse(receipt["coverage_complete"])
        self.assertEqual(
            receipt["exclusions"][0]["reason"], "producer_mode_outside_public_planning_profile"
        )
        self.assertEqual(receipt["exclusions"][0]["retention"], "not_permitted_by_profile")

    def test_absent_reviewed_seed_cannot_claim_a_complete_empty_retention(self):
        def empty(endpoint):
            if endpoint.startswith("actions/workflows/"):
                return {"total_count": 0, "workflow_runs": []}
            raise AssertionError(endpoint)

        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(api=empty)
        self.assertEqual(self.commits, [])
        self.assertFalse(self.work.exists())


class SourceAuthorityAndCliTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "publisher"
        self.root.mkdir()
        self.profile = profile_fixture()
        self.review = review_fixture(self.profile)
        self.review_path = self.root / self.profile["review"]["path"]
        write_json(self.review_path, self.review)
        self.profile["review"]["sha256"] = evidence.digest(self.review_path.read_bytes())
        self.environment = {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
            "GITHUB_REPOSITORY_ID": "1467227964",
        }
        self.enterContext(patch.object(evidence, "ROOT", self.root))
        self.enterContext(
            patch.object(
                evidence, "__file__", str(self.root / "tools/hf-release/rare_disease_evidence.py")
            )
        )
        for module, name in (
            (evidence.pub, "tools/hf-release/publisher.py"),
            (evidence.pipeline, "tools/hf-release/pipeline.py"),
            (evidence.replay, "scripts/publish_limma_replay_evidence.py"),
            (evidence.gate, "scripts/publisher_strict_gate.py"),
            (evidence.batch, "scripts/rare_disease_batch.py"),
            (evidence.orchestration, "scripts/studies_orchestrator.py"),
            (evidence.cohort_inputs, "scripts/cohort_input_inventory.py"),
        ):
            self.enterContext(patch.object(module, "__file__", str(self.root / name)))
        self.enterContext(patch.dict(os.environ, self.environment))
        self.calls = []

        def checkout(command, **kwargs):
            self.calls.append((command, kwargs))
            return PUBLISHER if "rev-parse" in command else ""

        self.enterContext(patch.object(evidence.subprocess, "check_output", side_effect=checkout))
        self.api = self.enterContext(
            patch.object(
                evidence,
                "read_api",
                return_value={
                    "id": 1467227964,
                    "full_name": "edithatogo/rare-venomics",
                    "private": False,
                    "visibility": "public",
                },
            )
        )
        self.context = self.enterContext(patch.object(evidence.gate, "require_context"))
        self.current = self.enterContext(patch.object(evidence.gate, "require_current_source"))

    def test_receiver_binds_current_imports_checkout_review_and_hosted_authority(self):
        evidence.require_source(self.root, PUBLISHER, self.profile, False)
        self.context.assert_not_called()
        self.current.assert_not_called()
        evidence.require_source(self.root, PUBLISHER, self.profile, True)
        self.context.assert_called_once_with(PUBLISHER)
        self.current.assert_called_once()
        self.assertEqual(self.current.call_args.args[0], PUBLISHER)
        for command, options in self.calls:
            self.assertEqual(command[:3], ["git", "-C", str(self.root)])
            self.assertEqual(options["timeout"], 60)
            self.assertEqual(options["stderr"], subprocess.PIPE)
        self.assertTrue(any("ls-files" in command for command, _ in self.calls))
        self.assertTrue(
            any("diff" in command and "--quiet" in command for command, _ in self.calls)
        )

    def test_wrong_root_module_runner_source_or_private_repository_cannot_authorize_upload(self):
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.require_source(self.base / "other", PUBLISHER, self.profile, True)
        with patch.object(evidence.batch, "__file__", str(self.root / "wrong.py")):
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.require_source(self.root, PUBLISHER, self.profile, True)
        for key, value in (
            ("GITHUB_ACTIONS", "false"),
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("RUNNER_OS", "Windows"),
            ("GITHUB_REPOSITORY", "elsewhere/rare-venomics"),
            ("GITHUB_REPOSITORY_ID", "1"),
        ):
            with self.subTest(key=key), patch.dict(os.environ, {key: value}):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.require_source(self.root, PUBLISHER, self.profile, True)
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.require_source(self.root, PRODUCER, self.profile, True)
        self.api.return_value["private"] = True
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.require_source(self.root, PUBLISHER, self.profile, True)
        self.context.assert_not_called()

    def test_review_hash_and_accepted_scope_are_checked_before_writer_authority(self):
        self.review_path.write_bytes(b"changed")
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.require_source(self.root, PUBLISHER, self.profile, True)
        for key, value in (
            ("status", "candidate"),
            ("profile_id", "other"),
            ("scope", "private"),
            ("reviewed_members", 0),
        ):
            write_json(self.review_path, {**self.review, key: value})
            self.profile["review"]["sha256"] = evidence.digest(self.review_path.read_bytes())
            with self.subTest(key=key), self.assertRaises(evidence.pub.ReleaseError):
                evidence.require_source(self.root, PUBLISHER, self.profile, True)
        self.context.assert_not_called()

    def test_retained_hub_download_requires_one_regular_file_with_exact_bounded_size(self):
        hub = OfflineHub()
        path = "evidence/rare-disease/invented.zip"
        hub.files[path] = b"metadata"
        evidence.bound_hub_file(hub, HUB_PARENT, path, 8, expected_size=8)
        observed = hub.get_paths_info(
            "edithatogo/rare-omics-atlas", [path], repo_type="dataset", revision=HUB_PARENT
        )[0]
        for rows, limit, expected in (
            ([], 8, 8),
            ([observed, observed], 8, 8),
            ([types.SimpleNamespace(path=path)], 8, 8),
            ([observed], 7, None),
            ([observed], 8, 7),
        ):
            with (
                self.subTest(rows=len(rows), limit=limit, expected=expected),
                patch.object(hub, "get_paths_info", return_value=rows),
                patch.object(evidence.pub, "public_download") as download,
            ):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.bound_hub_file(hub, HUB_PARENT, path, limit, expected_size=expected)
                download.assert_not_called()

    def test_target_requires_existing_public_immutable_hub(self):
        hub = OfflineHub()
        self.assertEqual(evidence.target(hub), HUB_PARENT)
        hub.private = True
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.target(hub)
        hub.private = False
        hub.revision = "main"
        with self.assertRaises(ValueError):
            evidence.target(hub)

    def arguments(self, receipt):
        return [
            "--source-revision",
            PUBLISHER,
            "--work",
            str(self.base / "ephemeral"),
            "--receipt",
            str(receipt),
        ]

    def test_cli_success_and_failure_receipts_never_expose_arbitrary_exception_details(self):
        for name, error in (
            ("success", None),
            ("failure", RuntimeError("private request details")),
        ):
            path = self.base / f"{name}.json"

            def preserve(*args, error=error, **kwargs):
                if error is not None:
                    raise error
                args[4].update(status="dry_run_verified")
                self.assertFalse(args[3])
                self.assertIsNone(kwargs["expected_dry_run"])

            with patch.object(evidence, "preserve", side_effect=preserve):
                self.assertEqual(evidence.main(self.arguments(path)), int(error is not None))
            raw = path.read_text()
            self.assertNotIn("private request details", raw)
            receipt = json.loads(raw)
            self.assertFalse(receipt["scientific_admission"])
            self.assertEqual(receipt["status"], "failed" if error else "dry_run_verified")
            if error is not None:
                self.assertEqual(receipt["failure_type"], "RuntimeError")

    def test_cli_failure_receipt_reports_finite_processing_stage(self):
        write_json(self.root / evidence.PROFILE, self.profile)
        cases = (
            ("read_profile", "profile_validation"),
            ("require_source", "source_validation"),
            ("target", "destination_preflight"),
            ("discover_runs", "run_selection"),
            ("source_artifact", "artifact_selection"),
            ("receive_run", "bundle_validation"),
        )
        for helper, stage in cases:
            with (
                self.subTest(helper=helper),
                patch("huggingface_hub.HfApi", return_value=OfflineHub()),
                patch.object(evidence, "read_profile", return_value=self.profile),
                patch.object(evidence, "require_source"),
                patch.object(evidence, "target", return_value=HUB_PARENT),
                patch.object(
                    evidence, "discover_runs", return_value=[{"id": 123, "run_attempt": 1}]
                ),
                patch.object(
                    evidence,
                    "source_artifact",
                    return_value={"artifact_id": 456, "run_id": 123, "run_attempt": 1},
                ),
                patch.object(evidence, "receive_run"),
                patch.object(
                    evidence, helper, side_effect=evidence.pub.ReleaseError("private details")
                ),
            ):
                path = self.base / f"{helper}.json"
                self.assertEqual(evidence.main(self.arguments(path)), 1)
                raw = path.read_text()
                result = json.loads(raw)
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["failure_stage"], stage)
                self.assertEqual(result["failure_type"], "ReleaseError")
                self.assertFalse(result["scientific_admission"])
                self.assertNotIn("private details", raw)
                self.assertFalse((self.base / "ephemeral").exists())

    def test_cli_cleanup_failure_retains_failure_stage(self):
        write_json(self.root / evidence.PROFILE, self.profile)
        path = self.base / "cleanup-failure.json"
        with (
            patch("huggingface_hub.HfApi", return_value=OfflineHub()),
            patch.object(evidence, "read_profile", return_value=self.profile),
            patch.object(evidence, "require_source"),
            patch.object(evidence, "target", return_value=HUB_PARENT),
            patch.object(evidence, "discover_runs", return_value=[{"id": 123, "run_attempt": 1}]),
            patch.object(
                evidence,
                "source_artifact",
                return_value={"artifact_id": 456, "run_id": 123, "run_attempt": 1},
            ),
            patch.object(evidence, "receive_run", return_value=([], {})),
            patch.object(
                evidence.shutil, "rmtree", side_effect=OSError("private cleanup details")
            ) as cleanup,
        ):
            self.assertEqual(evidence.main(self.arguments(path)), 1)
        cleanup.assert_called_once_with(self.base / "ephemeral")
        raw = path.read_text()
        receipt = json.loads(raw)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["failure_stage"], "workspace_cleanup")
        self.assertNotIn("prior_failure_stage", receipt)
        self.assertEqual(receipt["failure_type"], "OSError")
        self.assertFalse(receipt["scientific_admission"])
        self.assertNotIn("private cleanup details", raw)
        self.assertTrue((self.base / "ephemeral").is_dir())

    def test_cli_cleanup_failure_retains_earlier_failure_stage(self):
        write_json(self.root / evidence.PROFILE, self.profile)
        path = self.base / "dual-failure.json"
        with (
            patch("huggingface_hub.HfApi", return_value=OfflineHub()),
            patch.object(evidence, "read_profile", return_value=self.profile),
            patch.object(evidence, "require_source"),
            patch.object(evidence, "target", return_value=HUB_PARENT),
            patch.object(evidence, "discover_runs", return_value=[{"id": 123, "run_attempt": 1}]),
            patch.object(
                evidence,
                "source_artifact",
                return_value={"artifact_id": 456, "run_id": 123, "run_attempt": 1},
            ),
            patch.object(
                evidence,
                "receive_run",
                side_effect=evidence.pub.ReleaseError("invented processing detail"),
            ),
            patch.object(
                evidence.shutil, "rmtree", side_effect=OSError("invented cleanup detail")
            ) as cleanup,
        ):
            self.assertEqual(evidence.main(self.arguments(path)), 1)
        cleanup.assert_called_once_with(self.base / "ephemeral")
        raw = path.read_text()
        receipt = json.loads(raw)
        self.assertEqual(receipt["status"], "failed")
        self.assertEqual(receipt["failure_stage"], "workspace_cleanup")
        self.assertEqual(receipt["prior_failure_stage"], "bundle_validation")
        self.assertEqual(receipt["failure_type"], "OSError")
        self.assertFalse(receipt["scientific_admission"])
        self.assertNotIn("invented processing detail", raw)
        self.assertNotIn("invented cleanup detail", raw)
        self.assertTrue((self.base / "ephemeral").is_dir())

    def test_cli_receipt_must_be_new_external_regular_path(self):
        existing = self.base / "existing.json"
        existing.write_text("preserve")
        linked = self.base / "linked.json"
        linked.symlink_to(existing)
        for path in (
            existing,
            linked,
            self.root / "source.json",
            self.base / "ephemeral" / "output.json",
        ):
            with self.subTest(path=path), patch.object(evidence, "preserve") as preserve:
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.main(self.arguments(path))
                preserve.assert_not_called()
        self.assertEqual(existing.read_text(), "preserve")

    def test_cli_upload_passes_exact_prior_receipt_without_choosing_other_inputs(self):
        path = self.base / "publication.json"
        dry = self.base / "dry.json"
        with patch.object(evidence, "preserve") as preserve:
            self.assertEqual(
                evidence.main([*self.arguments(path), "--upload", "--expected-dry-run", str(dry)]),
                0,
            )
        self.assertTrue(preserve.call_args.args[3])
        self.assertEqual(preserve.call_args.kwargs["expected_dry_run"], dry)


class OfflineCoverageTests(unittest.TestCase):
    """Fast deterministic unit tests covering validation, retention, and archive paths."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.profile = profile_fixture()
        self.raw_profile = evidence.canonical(self.profile)
        self.source = {
            "repository": "edithatogo/rare-venomics",
            "repository_id": 1467227964,
            "run_id": 123,
            "run_attempt": 1,
            "head_revision": PRODUCER,
            "checkout_revision": PRODUCER,
            "sha256": self.profile["seed"]["sha256"],
            "artifact_name": "rare-disease-plan-123-1",
            "artifact_id": 456,
            "size_bytes": self.profile["seed"]["size_bytes"],
            "source_path": "artifact.zip",
            "zip_members": {},
        }

    def test_verify_source_archive_accepts_exact_and_rejects_mismatches(self):
        archive = self.base / "source-context.zip"
        payload = b"hello world\n"
        digest = evidence.digest(payload)
        expected = [{"path": "LICENSE", "size_bytes": len(payload), "sha256": digest}]
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as zf:
            info = zipfile.ZipInfo("LICENSE", date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            zf.writestr(info, payload)
        evidence.verify_source_archive(archive, expected)

        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.verify_source_archive(
                archive, [{"path": "LICENSE", "size_bytes": len(payload), "sha256": "0" * 64}]
            )
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.verify_source_archive(
                archive, [{"path": "OTHER", "size_bytes": len(payload), "sha256": digest}]
            )
        link = self.base / "link.zip"
        link.symlink_to(archive)
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.verify_source_archive(link, expected)

    def test_payload_inventory_extracts_exact_descriptors(self):
        payload = evidence.pub.bytes_payload("evidence/a.json", b"{}\n")
        self.assertEqual(
            evidence.payload_inventory([payload]),
            [
                {
                    "path_in_repo": "evidence/a.json",
                    "size_bytes": 3,
                    "sha256": evidence.digest(b"{}\n"),
                }
            ],
        )

    def test_discover_runs_records_non_success_exclusions(self):
        seed_run = provider_run(id=123, run_attempt=2)
        failed_attempt = {
            **provider_run(id=123, run_attempt=1),
            "status": "completed",
            "conclusion": "failure",
        }
        exclusions = []

        def fake_api(endpoint):
            if endpoint.startswith("actions/workflows/"):
                return {"total_count": 1, "workflow_runs": [seed_run]}
            if endpoint == "actions/runs/123/attempts/1":
                return failed_attempt
            raise AssertionError(endpoint)

        profile = copy.deepcopy(self.profile)
        profile["seed"]["run_attempt"] = 2
        with patch.object(evidence, "read_api", side_effect=fake_api):
            runs = evidence.discover_runs(profile, exclusions=exclusions)
        self.assertEqual([(r["id"], r["run_attempt"]) for r in runs], [(123, 2)])
        self.assertEqual(len(exclusions), 1)
        self.assertEqual(exclusions[0]["reason"], "producer_not_completed_successfully")

    def test_retained_source_returns_none_when_absent_and_validates_when_present(self):
        run = provider_run(id=123, run_attempt=1)
        hub = OfflineHub()
        self.assertIsNone(
            evidence.retained_source(hub, HUB_PARENT, run, self.profile, self.raw_profile)
        )

        prefix = f"evidence/rare-disease/123-1/{self.source['sha256']}"
        ver_path = f"{prefix}/preservation/{PUBLISHER}/verification.json"
        record = {
            "profile_id": evidence.PROFILE_ID,
            "profile_sha256": evidence.digest(self.raw_profile),
            "scope": "public_planning_only",
            "scientific_admission": False,
            "publisher_revision": PUBLISHER,
            "source_artifact": self.source,
        }
        ver_bytes = evidence.canonical(record)
        ver_file = self.base / "verification.json"
        ver_file.write_bytes(ver_bytes)
        hub.files[ver_path] = ver_bytes
        hub.files[f"{prefix}/artifact.zip"] = b"x" * self.source["size_bytes"]
        hub.files[f"{prefix}/source-context.zip"] = b"y" * 16

        with (
            patch.object(evidence.pub, "public_download", return_value=ver_file),
            patch.object(evidence, "git", return_value=""),
            patch.object(evidence, "ROOT", self.base),
        ):
            recovered = evidence.retained_source(
                hub, HUB_PARENT, run, self.profile, self.raw_profile
            )
        self.assertEqual(recovered, self.source)

    def test_receive_run_retained_and_private_mode_hold(self):
        work = self.base / "work-private"
        archive = self.base / "cached.zip"
        manifest_bytes = evidence.canonical({"mode": "private-status"})
        archive.write_bytes(b"z" * self.source["size_bytes"])
        src = copy.deepcopy(self.source)
        src["sha256"] = evidence.digest(archive.read_bytes())
        prof = copy.deepcopy(self.profile)
        prof["seed"]["sha256"] = src["sha256"]

        def fake_extract(arch, bundle, source, profile):
            (bundle / "rare-disease-plan").mkdir(parents=True)
            (bundle / "rare-disease-plan/output-manifest.json").write_bytes(manifest_bytes)

        with (
            patch.object(evidence.pub, "public_download", return_value=archive),
            patch.object(evidence, "extract_archive", side_effect=fake_extract),
        ):
            with self.assertRaises(evidence.PlanningHeld):
                evidence.receive_run(
                    self.base,
                    work,
                    src,
                    prof,
                    PUBLISHER,
                    evidence.canonical(prof),
                    retained_revision=HUB_PARENT,
                )

    def test_receive_run_dry_and_retained_companion_success(self):
        work = self.base / "work-ok"
        archive = self.base / "ok.zip"
        archive.write_bytes(b"a" * self.source["size_bytes"])
        src = copy.deepcopy(self.source)
        src["sha256"] = evidence.digest(archive.read_bytes())
        prof = copy.deepcopy(self.profile)
        prof["seed"]["sha256"] = src["sha256"]
        prof["artifact_members"] = ["rare-disease-plan/output-manifest.json"]
        manifest_bytes = evidence.canonical({"mode": "dry-run"})
        companion = work / "source-context.zip"
        review_path = self.base / prof["review"]["path"]
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_bytes = evidence.canonical(
            {
                "preservation_contract": {
                    "original_member_records": [
                        {
                            "path": "rare-disease-plan/output-manifest.json",
                            "bytes": len(manifest_bytes),
                            "sha256": evidence.digest(manifest_bytes),
                        }
                    ]
                }
            }
        )
        review_path.write_bytes(review_bytes)
        prof["review"]["sha256"] = evidence.digest(review_bytes)
        source_file_bytes = b"license text\n"
        source_files = [
            {
                "path": "LICENSE",
                "size_bytes": len(source_file_bytes),
                "sha256": evidence.digest(source_file_bytes),
            }
        ]

        def fake_extract(arch, bundle, source, profile):
            (bundle / "rare-disease-plan").mkdir(parents=True)
            (bundle / "rare-disease-plan/output-manifest.json").write_bytes(manifest_bytes)

        def fake_receive_source(root, work_dir, source, profile):
            with zipfile.ZipFile(work_dir / "source-context.zip", "w", zipfile.ZIP_STORED) as zf:
                info = zipfile.ZipInfo("LICENSE", date_time=(1980, 1, 1, 0, 0, 0))
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                zf.writestr(info, source_file_bytes)
            return source_files

        def fake_download(repo, path, rev):
            if path.endswith("/artifact.zip"):
                return archive
            return companion

        with (
            patch.object(evidence.pub, "public_download", side_effect=fake_download),
            patch.object(evidence, "extract_archive", side_effect=fake_extract),
            patch.object(evidence, "receive_source", side_effect=fake_receive_source),
        ):
            payloads, record = evidence.receive_run(
                self.base,
                work,
                src,
                prof,
                PUBLISHER,
                evidence.canonical(prof),
                retained_revision=HUB_PARENT,
            )
        self.assertEqual(len(payloads), 5)
        self.assertEqual(record["source_files"], source_files)
        self.assertFalse(record["scientific_admission"])

    def test_validate_inventories_requires_canonical_known_output_ids(self):
        bundle = self.base / "bundle"
        bundle.mkdir()
        plan_sha = "a" * 64
        analysis_id = "b" * 64
        whole = {
            "schema_version": 1,
            "record_type": "pipeline_inventory",
            "command": "inventory-inputs",
            "status": "complete",
            "source_revision": PRODUCER,
            "plan_sha256": plan_sha,
            "hub_revision": HUB_PARENT,
            "releases": [
                {
                    "release_id": "rel-1",
                    "status": "failed",
                    "failure_type": "HTTPError",
                    "http_status": 503,
                }
            ],
            "known_outputs": [
                {
                    "analysis_id": analysis_id,
                    "hub_revision": HUB_PARENT,
                    "manifest_sha256": "c" * 64,
                    "source_revision": PRODUCER,
                    "run_id": "sha256:" + "0123456789abcdef" * 4,
                    "status": "published_verified",
                    "prefix": f"gold/experiments/exp-1/{analysis_id}",
                    "plan_sha256": plan_sha,
                    "input_receipts_sha256": "d" * 64,
                    "completion_eligible": True,
                    "outcome": "complete",
                }
            ],
        }
        whole_path = bundle / "rare-disease-hub-inventory.json.whole-release.json"

        fake_plan = types.SimpleNamespace(
            sha256=plan_sha,
            value={"experiment_id": "exp-1"},
            releases=[types.SimpleNamespace(id="rel-1", revision=HUB_PARENT)],
        )
        frozen = {
            "source_revision": PRODUCER,
            "releases": ["rel-1"],
            "cohorts": [],
        }

        def receive():
            write_json(whole_path, whole)
            inv = {
                **whole,
                "cohort_inputs": [],
                "whole_release_receipt_sha256": evidence.digest(whole_path.read_bytes()),
            }
            write_json(bundle / "rare-disease-hub-inventory.json", inv)
            return evidence.validate_inventories(self.base, bundle, frozen)

        with (
            patch.object(evidence.pipeline, "read_plan", return_value=fake_plan),
            patch.object(evidence.cohort_inputs, "plan_selections", return_value={}),
            patch.object(evidence.cohort_inputs, "verify_selected_receipts", return_value={}),
        ):
            self.assertEqual(receive(), {})
            for invalid in (
                "run-1",
                "e" * 64,
                "sha256:" + "e" * 63,
                "sha256:" + "e" * 65,
                "sha256:" + "E" * 64,
                "sha256:" + "g" * 64,
                "sha512:" + "e" * 64,
                "sha256:" + "e" * 64 + "\n",
                None,
            ):
                with self.subTest(run_id=invalid):
                    whole["known_outputs"][0]["run_id"] = invalid
                    with self.assertRaisesRegex(evidence.pub.ReleaseError, "known output"):
                        receive()

    def test_preserve_dry_run_upload_and_already_published_paths(self):
        root = self.base / "repo"
        root.mkdir()
        prof = copy.deepcopy(self.profile)
        prof_path = root / evidence.PROFILE
        write_json(prof_path, prof)
        hub = OfflineHub()
        archive_file = self.base / "art.zip"
        archive_bytes = b"A" * 64
        archive_file.write_bytes(archive_bytes)
        src = {
            **self.source,
            "size_bytes": len(archive_bytes),
            "sha256": evidence.digest(archive_bytes),
        }
        prof["seed"]["size_bytes"] = len(archive_bytes)
        prof["seed"]["sha256"] = src["sha256"]
        write_json(prof_path, prof)
        comp_file = self.base / "comp.zip"
        comp_bytes = b"C" * 32
        comp_file.write_bytes(comp_bytes)
        prefix = f"evidence/rare-disease/123-1/{src['sha256']}"
        payloads = [
            evidence.pub.Payload(
                prefix + "/artifact.zip",
                archive_file,
                len(archive_bytes),
                evidence.digest(archive_bytes),
                None,
            ),
            evidence.pub.Payload(
                prefix + "/source-context.zip",
                comp_file,
                len(comp_bytes),
                evidence.digest(comp_bytes),
                None,
            ),
        ]
        rec = {"source_artifact": src, "source_files": []}
        run = provider_run(id=123, run_attempt=1)
        dry_file = self.base / "dry.json"
        dry_receipt = {}

        def fake_dl(repo, path, rev):
            return archive_file if path.endswith("/artifact.zip") else comp_file

        with (
            patch.object(evidence, "require_source"),
            patch.object(evidence, "discover_runs", return_value=[run]),
            patch.object(evidence, "source_artifact", return_value=src),
            patch.object(evidence, "receive_run", return_value=(payloads, rec)),
            patch.object(
                evidence.shutil, "disk_usage", return_value=types.SimpleNamespace(free=10**12)
            ),
        ):
            evidence.preserve(
                root, self.base / "w1", PUBLISHER, False, dry_receipt, read_client=hub
            )
        self.assertEqual(dry_receipt["status"], "dry_run_verified")
        self.assertEqual(dry_receipt["verified_runs"], 1)
        write_json(dry_file, dry_receipt)

        # Already-published upload path
        for item in payloads:
            hub.files[item.path_in_repo] = (
                archive_bytes if item.path_in_repo.endswith("/artifact.zip") else comp_bytes
            )
        pub_receipt = {}
        with (
            patch.object(evidence, "require_source"),
            patch.object(evidence, "read_api", return_value=run),
            patch.object(evidence, "source_artifact", return_value=src),
            patch.object(evidence, "receive_run", return_value=(payloads, rec)),
            patch.object(evidence.gate, "wait_for_strict", return_value={"status": "passed"}),
            patch.object(evidence.pub, "verify_remote", return_value=[]),
            patch.object(evidence.pub, "public_download", side_effect=fake_dl),
            patch.object(evidence, "extract_archive"),
            patch.object(evidence, "git", return_value=""),
            patch.object(evidence, "validate_bundle"),
            patch.object(evidence, "verify_source_archive"),
            patch.object(
                evidence.shutil, "disk_usage", return_value=types.SimpleNamespace(free=10**12)
            ),
        ):
            evidence.preserve(
                root,
                self.base / "w2",
                PUBLISHER,
                True,
                pub_receipt,
                expected_dry_run=dry_file,
                read_client=hub,
                write_client=hub,
            )
        self.assertEqual(pub_receipt["status"], "already_published_verified")
        self.assertEqual(pub_receipt["immutable_planning_readback"]["status"], "verified")

        # Fresh commit upload path
        hub_fresh = OfflineHub()
        fresh_receipt = {}

        def fake_commit(writer, repo, msg, parent, additions, all_payloads, out_receipt):
            out_receipt.update(status="published_verified", hub_commit=HUB_COMMIT)

        with (
            patch.object(evidence, "require_source"),
            patch.object(evidence, "read_api", return_value=run),
            patch.object(evidence, "source_artifact", return_value=src),
            patch.object(evidence, "receive_run", return_value=(payloads, rec)),
            patch.object(evidence.gate, "wait_for_strict", return_value={"status": "passed"}),
            patch.object(evidence.pub, "commit_verified_payloads", side_effect=fake_commit),
            patch.object(evidence.pub, "public_download", side_effect=fake_dl),
            patch.object(evidence, "extract_archive"),
            patch.object(evidence, "git", return_value=""),
            patch.object(evidence, "validate_bundle"),
            patch.object(evidence, "verify_source_archive"),
            patch.object(
                evidence.shutil, "disk_usage", return_value=types.SimpleNamespace(free=10**12)
            ),
        ):
            evidence.preserve(
                root,
                self.base / "w3",
                PUBLISHER,
                True,
                fresh_receipt,
                expected_dry_run=dry_file,
                read_client=hub_fresh,
                write_client=hub_fresh,
            )
        self.assertEqual(fresh_receipt["status"], "published_verified")
        self.assertEqual(fresh_receipt["immutable_planning_readback"]["verified_runs"], 1)

    def test_verify_canonical_run_matches_expected_bytes(self):
        work = self.base / "canon-work"
        bundle = work / "bundle"
        plan_dir = bundle / "rare-disease-plan"
        plan_dir.mkdir(parents=True)
        inv_path = bundle / "rare-disease-hub-inventory.json"
        write_json(
            inv_path, {"source_revision": PRODUCER, "hub_revision": HUB_PARENT, "cohort_inputs": []}
        )
        frozen_base = {
            "source_revision": PRODUCER,
            "catalogue": {"path": "research/catalogue.json", "sha256": "a" * 64},
            "releases": ["rel-1"],
            "evidence_designs": {"s1": {"reasons": ["r1"]}},
            "freeze_id": "pending",
        }
        expected_frozen = {
            **frozen_base,
            "arrivals": {},
            "cohort_inventory": {
                "source_revision": PRODUCER,
                "hub_revision": HUB_PARENT,
                "cohort_inputs": [],
            },
            "cohort_arrivals": {},
            "inventory_receipt_sha256": evidence.digest(inv_path.read_bytes()),
        }
        expected_frozen["freeze_id"] = evidence.orchestration.pipeline.digest(
            evidence.orchestration.pipeline.canonical(
                {k: v for k, v in expected_frozen.items() if k != "freeze_id"}
            )
        )
        manifest = {"run_id": "rd-plan-123-1"}

        def fake_orch_run(checkout, generated, **kwargs):
            generated.mkdir(parents=True, exist_ok=True)
            write_json(generated / "frozen-inventory.json", frozen_base)
            write_json(generated / "preprocessing.json", {})
            write_json(generated / "benchmark.json", {})
            write_json(generated / "run.json", {})
            write_json(generated / "result.json", {})
            write_json(generated / "output-manifest.json", {})
            write_json(generated / "t1.inputs.json", {})
            write_json(generated / "t1.receipt.json", {})

        def fake_finalize(checkout, generated, run_id):
            return {"studies": [{"study_id": "s1"}], "orchestration": {}}

        def fake_finish(generated, meta, *, projection_root):
            self.assertEqual(projection_root, self.base)
            write_json(generated / "output-manifest.json", meta)
            # Mirror generated into bundle/rare-disease-plan so byte comparison passes
            for p in generated.rglob("*"):
                if p.is_file():
                    (plan_dir / p.relative_to(generated)).write_bytes(p.read_bytes())

        with (
            patch.object(evidence.orchestration, "run", side_effect=fake_orch_run),
            patch.object(evidence.batch, "finalize_orchestration", side_effect=fake_finalize),
            patch.object(evidence, "validate_inventories", return_value={}),
            patch.object(evidence.orchestration, "arrival_states", return_value={}),
            patch.object(evidence.orchestration, "STUDIES", {"t1": ["s1"]}),
            patch.object(evidence.orchestration, "study_inputs", return_value={}),
            patch.object(
                evidence.orchestration, "disposition", return_value={"reason_codes": ["r2"]}
            ),
            patch.object(evidence.batch, "finish_manifest", side_effect=fake_finish),
        ):
            evidence.verify_canonical_run(self.base, work, expected_frozen, manifest)


if __name__ == "__main__":
    unittest.main()
