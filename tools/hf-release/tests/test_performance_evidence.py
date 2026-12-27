"""Failure-oriented tests for immutable synthetic performance preservation."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import performance_evidence as evidence  # noqa: E402

REVISION = "a" * 40
PARENT = "b" * 40


def fixture():
    definition = {"repository": evidence.gate.REPOSITORY, "source_revision": REVISION}
    run_id = "sha256:" + evidence.pipeline.digest(evidence.canonical(definition))
    attempt = "github-123-1"
    record = {
        "definition": definition,
        "run_id": run_id,
        "attempt": {
            "id": attempt,
            "scientific_status": "not_assessed",
            "publication_status": "not_published",
        },
    }
    files = {name: b"{}\n" for name in evidence.RV_FILES}
    files["research-run.json"] = evidence.canonical(record)
    files["plan.json"] = evidence.canonical(
        {
            "run_id": run_id,
            "attempt_id": attempt,
            "arms": {name: {"source_revision": REVISION} for name in ("baseline", "candidate")},
        }
    )
    files["receipt.json"] = evidence.canonical(
        {
            "scientific_admission": False,
            "speedup_claim": False,
            "acceptance_authorized": False,
            "research_envelope_validation": "central_verifier_not_executed",
        }
    )
    files["oracle-binding.json"] = evidence.canonical(
        {
            "scope": "invented_HM450_native_intermediate_summary_only",
        }
    )
    files["artifact-hashes.json"] = evidence.canonical(
        {
            name: {"size_bytes": len(raw), "sha256": evidence.pipeline.digest(raw)}
            for name, raw in files.items()
            if name != "artifact-hashes.json"
        }
    )
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_STORED) as archive:
        for name, raw in files.items():
            archive.writestr(name, raw)
    zipped = stream.getvalue()
    source = {
        "repository": evidence.gate.REPOSITORY,
        "repository_id": evidence.gate.REPOSITORY_ID,
        "workflow_path": ".github/workflows/native-methylaid-qc.yml",
        "workflow_id": 441936482,
        "source_revision": REVISION,
        "run_id": 123,
        "run_attempt": 1,
        "conclusion": "success",
        "artifact_id": 456,
        "artifact_name": "performance-canary-" + REVISION,
        "size_bytes": len(zipped),
        "sha256": evidence.pipeline.digest(zipped),
        "format": "rv_canary_v1",
        "block": None,
        "record_state": "complete",
        "worker_schema_verification": "not_executed",
        "zip_members": {name: len(raw) for name, raw in files.items()},
    }
    plan = {
        "schema_version": 1,
        "repo_id": evidence.pub.HUB_REPOSITORY,
        "purpose": "synthetic_performance_evidence_preservation",
        "scientific_admission": False,
        "performance_acceptance": False,
        "artifacts": [source],
    }
    return plan, source, files, zipped


def provider_run(source):
    result = {
        "id": source["run_id"],
        "run_attempt": source["run_attempt"],
        "workflow_id": source["workflow_id"],
        "path": source["workflow_path"],
        "head_sha": source["source_revision"],
        "head_branch": "main",
        "event": source.get("event", "push"),
        "status": "completed",
        "conclusion": source["conclusion"],
        "repository": {"id": source["repository_id"], "full_name": source["repository"]},
        "head_repository": {"id": source["repository_id"], "full_name": source["repository"]},
    }
    if "created_at" in source:
        result["created_at"] = source["created_at"]
    return result


def scheduled_source(kind="lm_window_v1"):
    plan, source, _files, _zipped = fixture()
    role = "window" if kind == "lm_window_v1" else "cohort"
    created = "2027-01-03T03:17:00Z" if role == "window" else "2026-12-20T03:17:00Z"
    source.update(
        repository="edithatogo/limma-rust",
        repository_id=1467383364,
        workflow_path=".github/workflows/performance-qualification.yml",
        workflow_id=evidence.LM_WORKFLOW_ID,
        format=kind,
        block=None,
        artifact_name=f"limma-performance-{role}-123-1",
        event="schedule",
        created_at=created,
        zip_members={},
    )
    return plan, source


def scheduled_cohort(source):
    return {
        "identity": evidence.lm_identity(source),
        "speedup_claim": False,
        "scientific_admission": False,
        "acceptance_authorized": False,
        "maintenance": {
            "window": copy.deepcopy(evidence.LM_WINDOW),
            "event": "schedule",
            "observed_at": source["created_at"],
            "closure": {
                name: "c" * 64 for name in ("producer_pin", "protocol", "oracle", "source")
            },
        },
    }


def window_run(run_id=1000, created_at="2026-12-20T03:17:00Z", **changes):
    _plan, source = scheduled_source("lm_cohort_v1")
    run = provider_run(source)
    run.update(id=run_id, created_at=created_at, **changes)
    return run


def synthetic_assignments(run):
    keys = (
        "id",
        "runner_id",
        "runner_name",
        "name",
        "run_id",
        "run_attempt",
        "head_sha",
        "started_at",
        "completed_at",
        "html_url",
    )
    jobs = [
        {
            "id": run["id"] * 10 + block,
            "runner_id": block + 1,
            "runner_name": f"runner-{block}",
            "name": f"Named workload block {block}",
            "run_id": run["id"],
            "run_attempt": run["run_attempt"],
            "head_sha": run["head_sha"],
            "started_at": run["created_at"],
            "completed_at": run["created_at"],
            "html_url": f"https://github.com/edithatogo/limma-rust/actions/runs/{run['id']}/job/{run['id'] * 10 + block}",
            "head_branch": "main",
            "status": "completed",
            "conclusion": "success",
        }
        for block in range(6)
    ]
    return {str(i): {k: job[k] for k in keys} for i, job in enumerate(jobs)}, {
        "total_count": 6,
        "jobs": jobs,
    }


def synthetic_comparisons(run, identity, context="a" * 64):
    jobs, _ = synthetic_assignments(run)
    ids = [
        hashlib.sha256(
            evidence.canonical(
                {
                    **identity,
                    "block": int(block),
                    "runner_name": job["runner_name"],
                    "job_name": job["name"],
                }
            )
        ).hexdigest()
        for block, job in jobs.items()
    ]
    result = {}
    for case in ("complete", "missing"):
        for mode in ("normal", "slowdown", "wrong-output", "skipped-work"):
            rejected = mode in ("wrong-output", "skipped-work")
            slow = mode == "slowdown"
            result[f"{case}/{mode}/{context}"] = {
                "schema_version": 1,
                "expected_pairs": 6,
                "observed_pairs": 6,
                "attempted_blocks": 6,
                "usable_pairs": 0 if rejected else 6,
                "above_budget": 6 if slow else 0,
                "below_budget": 6 if mode == "normal" else 0,
                "at_budget": 0,
                "budget_basis_points": 500,
                "acceptance_authorized": False,
                "provenance_verified": False,
                "classification": "inconclusive"
                if rejected
                else ("regression_signal" if slow else "within_budget_signal"),
                "block_summaries": [
                    {
                        "schema_version": 1,
                        "pair": {
                            "baseline_context": context,
                            "candidate_context": context,
                            "pair_id": pair_id,
                            "baseline_ns": 1000,
                            "candidate_ns": 1200 if slow else 1000,
                            "stable": True,
                            "oracle_match": not rejected,
                        },
                        "retained_observations": 8,
                        "independent_blocks_verified": False,
                        "provenance_verified": False,
                        "acceptance_authorized": False,
                        "rejection_reasons": ["stdout_oracle_mismatch"] if rejected else [],
                    }
                    for pair_id in ids
                ],
            }
    return result


def cohort_for_run(run):
    _plan, source = scheduled_source("lm_cohort_v1")
    source.update(
        run_id=run["id"],
        run_attempt=run["run_attempt"],
        source_revision=run["head_sha"],
        created_at=run["created_at"],
    )
    cohort = scheduled_cohort(source)
    cohort.update(
        schema_version=1,
        status="collected",
        expected_blocks=list(range(6)),
        missing_blocks=[],
        distinct_provider_runner_assignments_observed=True,
        statistical_independence_attested=False,
        durable_retention_verified=False,
        producer_authentication_verified=False,
        comparisons_by_runtime_stratum=synthetic_comparisons(run, cohort["identity"]),
    )
    cohort["maintenance"]["closure"]["protocol"] = (
        "d82611a01b1489a230aed1d2e183c3abf02bfc78a4b74e081b0611b4ee7720c5"
    )
    return cohort


def window_fixture(runs=None, cohorts=None):
    plan, source = scheduled_source()
    source["conclusion"] = "failure"
    runs = [window_run()] if runs is None else runs
    cohorts = {} if cohorts is None else cohorts
    runs = sorted(runs, key=lambda run: (run["created_at"], run["id"]))
    history = evidence.WINDOW_HISTORY
    files = {
        f"{history}/provider-runs.json": evidence.canonical(
            {"total_count": len(runs), "workflow_runs": runs}
        ),
        f"{history}/artifact-requests.tsv": "".join(
            f"{run['id']}\t{run['run_attempt']}\n" for run in runs
        ).encode("ascii"),
    }
    rows = []
    days = {}
    qualified = set()
    for run in runs:
        prefix = f"{history}/run-{run['id']}"
        cohort = cohorts.get(run["id"])
        files[f"{prefix}/download.log"] = b"" if cohort is not None else b"download failed\n"
        files[f"{prefix}/download-exit.txt"] = b"0\n" if cohort is not None else b"1\n"
        if cohort is not None:
            files[f"{prefix}/cohort.json"] = evidence.canonical(cohort)
            jobs, raw = synthetic_assignments(run)
            files[f"{prefix}/provider-jobs.json"] = evidence.canonical(jobs)
            files[f"{prefix}/provider-jobs.raw.json"] = evidence.canonical(raw)
        day = run["created_at"][:10]
        days.setdefault(day, []).append(run["id"])
        holds = [] if cohort is not None else ["missing_or_expired_cohort_artifact"]
        if not holds:
            qualified.add(day)
        rows.append(
            {
                "run_id": str(run["id"]),
                "run_attempt": run["run_attempt"],
                "day": day,
                "expected_blocks": [0, 1, 2, 3, 4, 5],
                "holds": holds,
            }
        )
    start = evidence.utc_timestamp(evidence.LM_WINDOW["start_inclusive"])
    expected = [(start + evidence.timedelta(days=index)).date().isoformat() for index in range(14)]
    report = {
        "schema_version": 1,
        "window": copy.deepcopy(evidence.LM_WINDOW),
        "identity": evidence.lm_identity(source),
        "event": "schedule",
        "assessed_at": "2027-01-03T04:00:00Z",
        "status": "held",
        "holds": ["original_observation_holds"],
        "expected_dates": expected,
        "missing_elapsed_dates": [day for day in expected if day not in days],
        "pending_dates": [],
        "same_day_repeats": {day: ids for day, ids in days.items() if len(ids) > 1},
        "provider_runs_retained": len(runs),
        "distinct_observation_days": len(days),
        "qualified_distinct_days": sorted(qualified),
        "observations": rows,
        "source_anchor_run_id": str(runs[0]["id"]) if runs else None,
        "source_anchor_revision": runs[0]["head_sha"] if runs else None,
        "speedup_claim": False,
        "acceptance_authorized": False,
        "scientific_admission": False,
        "durable_retention_verified": False,
        "frontier_maturity_certified": False,
        "rollback": "Stop this observation window; preserve all attempts.",
    }
    files[f"{evidence.WINDOW_ASSESSMENT}/window-assessment.json"] = evidence.canonical(report)
    source["zip_members"] = {name: len(raw) for name, raw in files.items()}
    return plan, source, files, report


def refresh_window(source, files, report):
    files[f"{evidence.WINDOW_ASSESSMENT}/window-assessment.json"] = evidence.canonical(report)
    source["zip_members"] = {name: len(raw) for name, raw in files.items()}


def unpack(root, files):
    for name, raw in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)


def verifier_report(bundle, source):
    rows = []
    for name, _prefix, _plan, _raw in evidence.record_paths(source):
        if name not in source["zip_members"]:
            continue
        record = evidence.document((bundle / name).read_bytes())
        rows.append(
            {
                "record": name,
                "envelope": {
                    "envelope_valid": True,
                    "attempt_id": record["attempt"]["id"],
                    "run_id": record["run_id"],
                    "envelope_sha256": evidence.pipeline.digest(evidence.canonical(record)),
                    "scientific_status_verified": False,
                },
                "measurement": {"acceptance_authorized": False},
            }
        )
    return {"records": rows}


class ContractTests(unittest.TestCase):
    def test_observed_plan_and_synthetic_plan_keep_exact_archive_pins(self):
        actual = evidence.read_plan((evidence.ROOT / evidence.PLAN).read_bytes())
        self.assertEqual(actual["purpose"], evidence.NATIVE_PURPOSE)
        self.assertEqual(len(actual["artifacts"]), 1)
        self.assertEqual(actual["artifacts"][0]["artifact_id"], 17315793746)
        self.assertEqual(actual["artifacts"][0]["format"], evidence.NATIVE_FORMAT)
        self.assertEqual(len(actual["artifacts"][0]["zip_members"]), 137)
        self.assertEqual(actual["artifacts"][0]["worker_schema_verification"], "not_applicable")
        synthetic_path = (
            evidence.ROOT
            / "research/experiments/performance-evidence-history"
            / "2026-12-27-synthetic-canary.json"
        )
        synthetic_raw = synthetic_path.read_bytes()
        self.assertEqual(
            hashlib.sha256(synthetic_raw).hexdigest(),
            "ea8d67892cd404f3781203d5583eab918d5abcc0c070078c8837b120bb696729",
        )
        synthetic = evidence.read_plan(synthetic_raw)
        self.assertEqual(synthetic["purpose"], "synthetic_performance_evidence_preservation")
        self.assertEqual(len(synthetic["artifacts"]), 1)
        self.assertEqual(synthetic["artifacts"][0]["artifact_id"], 17315891712)
        self.assertEqual(synthetic["artifacts"][0]["format"], "rv_canary_v1")
        self.assertEqual(len(synthetic["artifacts"][0]["zip_members"]), 15)
        self.assertEqual(synthetic["artifacts"][0]["worker_schema_verification"], "executed")
        historical_path = (
            evidence.ROOT
            / "research/experiments/performance-evidence-history"
            / "2026-12-19-original-eight.json"
        )
        historical_raw = historical_path.read_bytes()
        self.assertEqual(
            evidence.pipeline.digest(historical_raw),
            "55dbb609354d69a15489d05269b6ebe033b02dcc9d7ccc3994533ab795845076",
        )
        historical = evidence.read_plan(historical_raw)
        self.assertEqual(len(historical["artifacts"]), 8)
        self.assertEqual(historical["artifacts"][0]["artifact_id"], 17293841116)
        self.assertEqual(len(historical["artifacts"][0]["zip_members"]), 14)
        plan, source, _files, _zipped = fixture()
        self.assertEqual(evidence.read_plan(evidence.canonical(plan)), plan)
        self.assertEqual(evidence.archived_source(source)["head_revision"], REVISION)

    def test_changed_authority_identity_inventory_or_budgets_fail(self):
        plan, _source, _files, _zipped = fixture()
        mutations = [
            lambda p: p.update(scientific_admission=True),
            lambda p: p.update(performance_acceptance=True),
            lambda p: p.update(repo_id="different/target"),
            lambda p: p.update(artifacts=[]),
            lambda p: p["artifacts"].append(p["artifacts"][0]),
            lambda p: p["artifacts"][0].update(extra=True),
            lambda p: p["artifacts"][0].update(run_attempt=True),
            lambda p: p["artifacts"][0].update(size_bytes=evidence.MAX_ARCHIVE + 1),
            lambda p: p["artifacts"][0].update(source_revision="0" * 40),
            lambda p: p["artifacts"][0].update(sha256="main"),
            lambda p: p["artifacts"][0].update(repository="unrelated/repo"),
            lambda p: p["artifacts"][0].update(workflow_id=1),
            lambda p: p["artifacts"][0].update(artifact_name="other"),
            lambda p: p["artifacts"][0].update(conclusion="unknown"),
            lambda p: p["artifacts"][0].update(worker_schema_verification="unavailable"),
            lambda p: p["artifacts"][0].update(zip_members={"private-data.tsv": 1}),
            lambda p: p["artifacts"][0]["zip_members"].pop("raw-receipt.json"),
            lambda p: p["artifacts"][0]["zip_members"].update({"plan.json": True}),
            lambda p: p["artifacts"][0]["zip_members"].update(
                {"plan.json": evidence.MAX_MEMBER + 1}
            ),
            lambda p: p["artifacts"][0].update(
                record_state="failed_partial", zip_members={"plan.json": 2}
            ),
        ]
        for mutation in mutations:
            changed = copy.deepcopy(plan)
            mutation(changed)
            with (
                self.subTest(changed=changed),
                self.assertRaises((ValueError, evidence.pub.ReleaseError)),
            ):
                evidence.read_plan(evidence.canonical(changed))
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"[]"):
            with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                evidence.document(raw)
        with patch.object(evidence, "MAX_MEMBER", 1), self.assertRaises(evidence.pub.ReleaseError):
            evidence.document(b"{}")
        with (
            patch.object(evidence, "MAX_UNPACKED", 1),
            self.assertRaises(evidence.pub.ReleaseError),
        ):
            evidence.read_plan(evidence.canonical(plan))

    def test_lm_formats_have_fixed_names_and_partial_failure_is_preserved(self):
        plan, source, _files, _zipped = fixture()
        source.update(
            repository="edithatogo/limma-rust",
            repository_id=1467383364,
            workflow_path=".github/workflows/performance-qualification.yml",
            workflow_id=evidence.LM_WORKFLOW_ID,
            format="lm_block_v1",
            block=0,
            artifact_name="limma-performance-block-0-123-1",
            worker_schema_verification="executed",
        )
        source["zip_members"] = {name: 1 for name in evidence.allowed_members(source)}
        evidence.read_plan(evidence.canonical(plan))
        self.assertEqual(len(evidence.record_paths(source)), 8)
        source["block"] = True
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.read_plan(evidence.canonical(plan))
        source.update(
            format="lm_cohort_v1", block=None, artifact_name="limma-performance-cohort-123-1"
        )
        source["zip_members"] = {name: 1 for name in evidence.allowed_members(source)}
        evidence.read_plan(evidence.canonical(plan))
        self.assertEqual(evidence.record_paths(source), [])
        source.update(
            record_state="failed_partial",
            conclusion="failure",
            worker_schema_verification="unavailable",
            zip_members={"failure.json": 1},
        )
        evidence.read_plan(evidence.canonical(plan))
        source["artifact_name"] = "wrong"
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.read_plan(evidence.canonical(plan))

    def test_provider_requires_exact_main_source_attempt_workflow_and_repository(self):
        _plan, source, _files, _zipped = fixture()
        value = provider_run(source)
        evidence.validate_run(value, source)
        for field, replacement in (
            ("run_attempt", 2),
            ("head_sha", "c" * 40),
            ("head_branch", "draft"),
            ("event", "pull_request"),
            ("workflow_id", 1),
            ("path", "other.yml"),
            ("conclusion", "failure"),
            ("repository", {}),
        ):
            changed = {**value, field: replacement}
            with self.subTest(field=field), self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_run(changed, source)

    def test_received_verifier_closure_is_checked_before_execution(self):
        paths = [
            "scripts/performance_measurement.py",
            "scripts/bounded_process.py",
            "scripts/paired_performance_budget.py",
            "scripts/research_evidence.py",
            "schemas/research-evidence-run.schema.json",
            "tooling/estate-evidence-requirements.txt",
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pin_path = root / evidence.PIN
            pin_path.parent.mkdir(parents=True)
            pin_path.write_text("{}")
            files = []
            for name in paths:
                path = root / "verifier" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixed\n")
                files.append(
                    {
                        "path": name,
                        "size_bytes": 6,
                        "sha256": evidence.pipeline.digest(b"fixed\n"),
                        "git_blob": evidence.canary.git_blob(b"fixed\n"),
                    }
                )
            pin = {
                "repository": "edithatogo/repository-standards",
                "revision": "d" * 40,
                "files": files,
            }
            with patch.object(evidence.canary, "validate_pin", return_value=pin):
                self.assertEqual(evidence.inherited_verifier(root, root / "verifier"), pin)
                (root / "verifier" / paths[0]).write_bytes(b"altered")
                with self.assertRaises(ValueError):
                    evidence.inherited_verifier(root, root / "verifier")
                pin["files"] = files[:-1]
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.inherited_verifier(root, root / "verifier")


class ScheduledEvidenceTests(unittest.TestCase):
    def test_explicit_schedule_pins_preserve_original_events_and_times(self):
        for kind in ("lm_cohort_v1", "lm_block_v1"):
            plan, source = scheduled_source(kind)
            if kind == "lm_block_v1":
                source.update(block=5, artifact_name="limma-performance-block-5-123-1")
            source["zip_members"] = {name: 1 for name in evidence.allowed_members(source)}
            self.assertEqual(evidence.read_plan(evidence.canonical(plan)), plan)
            value = provider_run(source)
            evidence.validate_run(value, source)
            for field, changed in (
                ("event", "push"),
                ("created_at", "2026-12-20T03:17:01Z"),
                ("run_attempt", 2),
                ("head_sha", "c" * 40),
                ("head_branch", "draft"),
                ("workflow_id", 1),
            ):
                with self.subTest(kind=kind, field=field):
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.validate_run({**value, field: changed}, source)
            value.pop("created_at")
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_run(value, source)

    def test_unreviewed_events_windows_and_assessment_identity_fail(self):
        plan, source, _files, _report = window_fixture([])
        mutations = [
            lambda p: p["artifacts"][0].pop("created_at"),
            lambda p: p["artifacts"][0].pop("event"),
            lambda p: p["artifacts"][0].update(event="push"),
            lambda p: p["artifacts"][0].update(event="pull_request"),
            lambda p: p["artifacts"][0].update(event="workflow_dispatch"),
            lambda p: p["artifacts"][0].update(created_at="2027-01-02T23:59:59Z"),
            lambda p: p["artifacts"][0].update(created_at="2027-01-04T00:00:00Z"),
            lambda p: p["artifacts"][0].update(created_at="2028-01-03T03:17:00Z"),
            lambda p: p["artifacts"][0].update(created_at="2027-01-03T03:17:00+00:00"),
            lambda p: p["artifacts"][0].update(workflow_id=1),
            lambda p: p["artifacts"][0].update(worker_schema_verification="executed"),
            lambda p: p["artifacts"][0].update(artifact_name="limma-performance-window-123-2"),
        ]
        for mutation in mutations:
            changed = copy.deepcopy(plan)
            mutation(changed)
            with self.subTest(source=changed["artifacts"][0]):
                with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                    evidence.read_plan(evidence.canonical(changed))
        for created in ("2026-12-19T23:59:59Z", "2027-01-03T00:00:00Z"):
            _plan, cohort = scheduled_source("lm_cohort_v1")
            cohort["created_at"] = created
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.source_event(cohort)
        _plan, legacy, _files, _zip = fixture()
        legacy["event"] = "schedule"
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.source_event(legacy)
        self.assertEqual(evidence.source_event(source), "schedule")

    def test_scheduled_cohort_keeps_its_window_closure_and_nonadmission(self):
        _plan, source = scheduled_source("lm_cohort_v1")
        original = scheduled_cohort(source)
        evidence.validate_lm_cohort(original, source)
        mutations = [
            lambda p: p.update(speedup_claim=True),
            lambda p: p["identity"].update(run_attempt="2"),
            lambda p: p["maintenance"].update(event="push"),
            lambda p: p["maintenance"]["window"].update(automatic_extension=True),
            lambda p: p["maintenance"]["window"].update(automatic_extension=0),
            lambda p: p["maintenance"].update(observed_at="2026-12-19T23:59:59Z"),
            lambda p: p["maintenance"]["closure"].pop("oracle"),
            lambda p: p["maintenance"]["closure"].update(protocol="not-a-digest"),
        ]
        for mutation in mutations:
            changed = copy.deepcopy(original)
            mutation(changed)
            with self.subTest(cohort=changed):
                with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                    evidence.validate_lm_cohort(changed, source)

    def test_closed_window_member_limit_389_and_existing_limits_remain(self):
        plan, source = scheduled_source()
        source.update(record_state="failed_partial", worker_schema_verification="unavailable")
        source["zip_members"] = {
            name: 1 for name in evidence.WINDOW_CORE | evidence.WINDOW_FAILURES
        }
        source["zip_members"].update(
            {
                f"{evidence.WINDOW_HISTORY}/run-{run_id}/{leaf}": 1
                for run_id in range(1, 65)
                for leaf in evidence.WINDOW_RUN_LEAVES
            }
        )
        self.assertEqual(len(source["zip_members"]), 389)
        evidence.read_plan(evidence.canonical(plan))
        source["zip_members"]["unexpected.txt"] = 1
        with self.assertRaisesRegex(evidence.pub.ReleaseError, "invalid member inventory"):
            evidence.read_plan(evidence.canonical(plan))
        source["zip_members"] = {
            f"{evidence.WINDOW_HISTORY}/run-{run_id}/download.log": 0 for run_id in range(1, 66)
        } | {f"{evidence.WINDOW_ASSESSMENT}/failure.json": 1}
        with self.assertRaisesRegex(evidence.pub.ReleaseError, "run count exceeds"):
            evidence.read_plan(evidence.canonical(plan))
        source.update(
            format="lm_cohort_v1",
            created_at="2026-12-20T03:17:00Z",
            artifact_name="limma-performance-cohort-123-1",
            zip_members={f"member-{index}": 1 for index in range(129)},
        )
        with self.assertRaisesRegex(evidence.pub.ReleaseError, "invalid member inventory"):
            evidence.read_plan(evidence.canonical(plan))

    def test_only_named_empty_text_is_allowed_and_byte_caps_do_not_change(self):
        plan, source, _files, _report = window_fixture([])
        self.assertEqual(
            source["zip_members"][f"{evidence.WINDOW_HISTORY}/artifact-requests.tsv"], 0
        )
        evidence.read_plan(evidence.canonical(plan))
        mutations = [
            lambda p: p["artifacts"][0]["zip_members"].update({"unexpected.json": 1}),
            lambda p: p["artifacts"][0]["zip_members"].update(
                {f"{evidence.WINDOW_HISTORY}/run-1/../cohort.json": 1}
            ),
            lambda p: p["artifacts"][0]["zip_members"].update(
                {f"{evidence.WINDOW_HISTORY}/provider-runs.json": 0}
            ),
            lambda p: p["artifacts"][0]["zip_members"].update(
                {f"{evidence.WINDOW_ASSESSMENT}/window-assessment.json": 0}
            ),
            lambda p: p["artifacts"][0]["zip_members"].update(
                {f"{evidence.WINDOW_HISTORY}/provider-runs.json": evidence.MAX_MEMBER + 1}
            ),
            lambda p: p["artifacts"][0].update(size_bytes=evidence.MAX_ARCHIVE + 1),
        ]
        for mutation in mutations:
            changed = copy.deepcopy(plan)
            mutation(changed)
            with self.subTest(source=changed["artifacts"][0]):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.read_plan(evidence.canonical(changed))
        with patch.object(evidence, "MAX_UNPACKED", 1):
            with self.assertRaisesRegex(evidence.pub.ReleaseError, "unpacked evidence"):
                evidence.read_plan(evidence.canonical(plan))

    def test_provider_inventory_is_complete_bounded_and_source_bound(self):
        good = {"total_count": 1, "workflow_runs": [window_run()]}
        self.assertEqual(evidence.window_provider_runs(good), good["workflow_runs"])
        mutations = [
            lambda p: p.update(total_count=2),
            lambda p: p.update(total_count=True),
            lambda p: p.update(total_count=65, workflow_runs=[window_run(i) for i in range(1, 66)]),
            lambda p: p.update(total_count=2, workflow_runs=p["workflow_runs"] * 2),
            lambda p: p["workflow_runs"][0].update(id=0),
            lambda p: p["workflow_runs"][0].update(run_attempt=True),
            lambda p: p["workflow_runs"][0].update(event="push"),
            lambda p: p["workflow_runs"][0].update(head_branch="draft"),
            lambda p: p["workflow_runs"][0].update(path="other.yml"),
            lambda p: p["workflow_runs"][0].update(workflow_id=1),
            lambda p: p["workflow_runs"][0].update(head_sha="0" * 40),
            lambda p: p["workflow_runs"][0].update(created_at="2027-01-03T00:00:00Z"),
            lambda p: p["workflow_runs"][0]["head_repository"].update(id=1),
        ]
        for mutation in mutations:
            changed = copy.deepcopy(good)
            mutation(changed)
            with self.subTest(inventory=changed):
                with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                    evidence.window_provider_runs(changed)

    def test_failures_duplicates_and_empty_histories_remain_diagnostic(self):
        histories = [
            [],
            [window_run(conclusion="failure"), window_run(1001, run_attempt=2)],
            [window_run(status="in_progress", conclusion=None)],
        ]
        for runs in histories:
            plan, source, files, report = window_fixture(runs)
            evidence.read_plan(evidence.canonical(plan))
            with self.subTest(runs=runs), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                self.assertEqual(evidence.validate_contents(root, source), [])
                report_path = root / evidence.WINDOW_ASSESSMENT / "window-assessment.json"
                original = report_path.read_bytes()
                response = subprocess.CompletedProcess([], 0, b'{"records":[]}', b"")
                with patch.object(evidence.subprocess, "run", return_value=response):
                    checked = evidence.verify_bundle(
                        root,
                        source,
                        root / "tools",
                        Path(sys.executable),
                        {"repository": "edithatogo/repository-standards", "revision": PARENT},
                    )
                self.assertFalse(checked["measurement_complete"])
                self.assertFalse(checked["scientific_admission"])
                self.assertFalse(checked["performance_acceptance"])
                self.assertFalse(checked["frontier_maturity_certified"])
                self.assertFalse(checked["window_assessment_recomputed"])
                self.assertEqual(
                    checked["research_envelope_validation"], "not_applicable_diagnostic_window"
                )
                self.assertEqual(checked["checks"], [])
                self.assertEqual(original, evidence.canonical(report))
                self.assertEqual(
                    (root / evidence.WINDOW_ASSESSMENT / "window-assessment.json").read_bytes(),
                    original,
                )

    def test_failed_operations_keep_explicit_outcomes_without_fabricated_reports(self):
        for include_inventory in (False, True):
            plan, source, files, _report = window_fixture([])
            files.pop(f"{evidence.WINDOW_ASSESSMENT}/window-assessment.json")
            if not include_inventory:
                files = {}
            files[f"{evidence.WINDOW_ASSESSMENT}/failure.json"] = evidence.canonical(
                {"status": "failed", "reason": "ValueError", "acceptance_authorized": False}
            )
            source.update(
                record_state="failed_partial",
                worker_schema_verification="unavailable",
                zip_members={name: len(raw) for name, raw in files.items()},
            )
            evidence.read_plan(evidence.canonical(plan))
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                self.assertEqual(evidence.validate_contents(root, source), [])
                failure = root / evidence.WINDOW_ASSESSMENT / "failure.json"
                failure.write_text('{"status":"failed","acceptance_authorized":true}')
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_contents(root, source)

    def test_changed_assessment_identity_or_denominator_is_rejected(self):
        _plan, original_source, original_files, original_report = window_fixture(
            [window_run(), window_run(1001)]
        )
        mutations = [
            lambda p: p["identity"].update(run_attempt="2"),
            lambda p: p.update(event="push"),
            lambda p: p["window"].update(automatic_extension=True),
            lambda p: p["window"].update(automatic_extension=0),
            lambda p: p.update(scientific_admission=True),
            lambda p: p.update(frontier_maturity_certified=True),
            lambda p: p.update(assessed_at="2027-01-03T03:16:59Z"),
            lambda p: p.update(assessed_at="2027-01-04T00:00:00Z"),
            lambda p: p.update(provider_runs_retained=1),
            lambda p: p["observations"].pop(),
            lambda p: p["observations"][0].update(run_id="wrong"),
            lambda p: p["observations"][0].update(run_attempt=True),
            lambda p: p["observations"][0].update(expected_blocks=[False, 1, 2, 3, 4, 5]),
            lambda p: p["observations"][0].update(holds=[False]),
            lambda p: p.update(source_anchor_run_id="1001"),
            lambda p: p.update(source_anchor_revision="c" * 40),
            lambda p: p.update(qualified_distinct_days=["2026-12-20"]),
            lambda p: p.update(distinct_observation_days=2),
            lambda p: p.update(expected_dates=[]),
            lambda p: p.update(missing_elapsed_dates=[]),
            lambda p: p.update(pending_dates=["2027-01-02"]),
            lambda p: p.update(same_day_repeats={}),
            lambda p: p.update(status="observation_window_complete", holds=[]),
            lambda p: p.update(holds=[False]),
        ]
        for mutation in mutations:
            source, files, report = (
                copy.deepcopy(value) for value in (original_source, original_files, original_report)
            )
            mutation(report)
            refresh_window(source, files, report)
            with self.subTest(report=report), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                    evidence.validate_contents(root, source)

    def test_missing_history_and_invalid_download_outcomes_cannot_disappear(self):
        for kind in ("requests", "run", "outcome", "negative", "oversized", "noninteger"):
            _plan, source, files, report = window_fixture()
            prefix = f"{evidence.WINDOW_HISTORY}/run-1000"
            if kind == "requests":
                files[f"{evidence.WINDOW_HISTORY}/artifact-requests.tsv"] = b"1001\t1\n"
            elif kind == "run":
                files = {name: raw for name, raw in files.items() if not name.startswith(prefix)}
            elif kind == "outcome":
                files.pop(f"{prefix}/download-exit.txt")
            else:
                files[f"{prefix}/download-exit.txt"] = {
                    "negative": b"-1\n",
                    "oversized": b"256\n",
                    "noninteger": b"unknown\n",
                }[kind]
            refresh_window(source, files, report)
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_contents(root, source)

    def test_failed_or_partial_download_is_preserved_but_never_qualified(self):
        run = window_run()
        for kind in ("exit", "partial", "malformed", "invalid-jobs", "identity", "future"):
            _plan, source, files, report = window_fixture([run], {run["id"]: cohort_for_run(run)})
            prefix = f"{evidence.WINDOW_HISTORY}/run-1000"
            if kind == "exit":
                files[f"{prefix}/download-exit.txt"] = b"1\n"
            elif kind == "partial":
                files.pop(f"{prefix}/provider-jobs.raw.json")
            elif kind == "malformed":
                files[f"{prefix}/cohort.json"] = b"malformed JSON\n"
            elif kind == "invalid-jobs":
                files[f"{prefix}/provider-jobs.json"] = b"[]\n"
            else:
                cohort = evidence.document(files[f"{prefix}/cohort.json"])
                if kind == "identity":
                    cohort["identity"]["run_attempt"] = "2"
                else:
                    cohort["maintenance"]["observed_at"] = "2027-01-03T05:00:00Z"
                files[f"{prefix}/cohort.json"] = evidence.canonical(cohort)
            refresh_window(source, files, report)
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaises((ValueError, evidence.pub.ReleaseError)):
                    evidence.validate_contents(root, source)
                report["observations"][0]["holds"] = ["original_failed_observation"]
                report["qualified_distinct_days"] = []
                refresh_window(source, files, report)
                unpack(root, files)
                self.assertEqual(evidence.validate_contents(root, source), [])

    def test_source_failure_rerun_or_missing_cohort_cannot_be_qualified(self):
        runs = [window_run(), window_run(1001, "2026-12-21T03:17:00Z")]
        for kind in ("provider", "attempt", "source", "missing"):
            changed = copy.deepcopy(runs)
            if kind == "provider":
                changed[1]["conclusion"] = "failure"
            elif kind == "attempt":
                changed[1]["run_attempt"] = 2
            elif kind == "source":
                changed[1]["head_sha"] = "c" * 40
            cohorts = {} if kind == "missing" else {1001: cohort_for_run(changed[1])}
            _plan, source, files, report = window_fixture(changed, cohorts)
            report["observations"][1]["holds"] = []
            report["qualified_distinct_days"] = ["2026-12-21"]
            refresh_window(source, files, report)
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_contents(root, source)

    def test_full_denominator_cannot_hide_unqualified_or_held_observations(self):
        start = evidence.utc_timestamp(evidence.LM_WINDOW["start_inclusive"])
        runs = [
            window_run(
                1000 + index,
                (start + evidence.timedelta(days=index)).strftime("%Y-%m-%dT03:17:00Z"),
            )
            for index in range(14)
        ]
        for held_count in (1, 14):
            _plan, source, files, report = window_fixture(
                runs, {run["id"]: cohort_for_run(run) for run in runs}
            )
            report.update(status="observation_window_complete", holds=[])
            for row in report["observations"][:held_count]:
                row["holds"] = ["original_observation_hold"]
            report["qualified_distinct_days"] = [
                row["day"] for row in report["observations"] if not row["holds"]
            ]
            refresh_window(source, files, report)
            with self.subTest(held_count=held_count), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaisesRegex(evidence.pub.ReleaseError, "observation denominator"):
                    evidence.validate_contents(root, source)

    def test_qualification_requires_complete_runtime_family_and_actual_controls(self):
        run = window_run()
        original = cohort_for_run(run)
        groups = "comparisons_by_runtime_stratum"
        normal = "complete/normal/" + "a" * 64
        wrong = "missing/skipped-work/" + "a" * 64
        slow = "missing/slowdown/" + "a" * 64

        def split_family(c):
            # Six submitted blocks in two strata cannot supply six comparable pairs.
            values = c[groups]
            for key, record in list(values.items()):
                other = copy.deepcopy(record)
                other["block_summaries"] = other["block_summaries"][3:]
                record["block_summaries"] = record["block_summaries"][:3]
                for item in (record, other):
                    item.update(observed_pairs=3, attempted_blocks=3, classification="inconclusive")
                values[key[:-64] + "b" * 64] = other

        def first(c, key=normal):
            return c[groups][key]["block_summaries"][0]

        for mutation in (
            split_family,
            lambda c: c.update(missing_blocks=[2]),
            lambda c: c.update(expected_blocks=[False, 1, 2, 3, 4, 5]),
            lambda c: c.update(status="held"),
            lambda c: c.update(distinct_provider_runner_assignments_observed=1),
            lambda c: c.update(statistical_independence_attested=True),
            lambda c: c["maintenance"]["closure"].update(protocol="b" * 64),
            lambda c: c[groups].pop(wrong),
            lambda c: c[groups].update(extra=c[groups][normal]),
            lambda c: c[groups][normal].update(expected_pairs=6.0),
            lambda c: c[groups][normal].update(observed_pairs=5),
            lambda c: c[groups][normal].update(usable_pairs=5),
            lambda c: c[groups][normal].update(budget_basis_points=501),
            lambda c: c[groups][normal].update(below_budget=5),
            lambda c: c[groups][normal].update(classification="inconclusive"),
            lambda c: c[groups][wrong].update(classification="within_budget_signal"),
            lambda c: c[groups][slow].update(acceptance_authorized=True),
            lambda c: c[groups][slow].update(speedup_claim=True),
            lambda c: first(c).update(speedup_claim=True),
            lambda c: first(c)["pair"].update(acceptance_authorized=True),
            lambda c: c.update(maturity_certified=True),
            lambda c: c["maintenance"]["closure"].update(oracle="0" * 64),
            lambda c: first(c, wrong).update(rejection_reasons=[]),
            lambda c: first(c, wrong)["pair"].update(oracle_match=True),
            lambda c: first(c, slow)["pair"].update(candidate_ns=1050),
            lambda c: first(c)["pair"].update(candidate_ns=1060),
            lambda c: first(c).update(retained_observations=7),
            lambda c: first(c).update(pair=None),
            lambda c: first(c)["pair"].update(stable=False),
            lambda c: first(c)["pair"].update(baseline_ns=True),
            lambda c: first(c)["pair"].update(candidate_context="b" * 64),
            lambda c: first(c)["pair"].update(pair_id="f" * 64),
            lambda c: c[groups][normal]["block_summaries"].__setitem__(1, first(c)),
        ):
            cohort = copy.deepcopy(original)
            mutation(cohort)
            _plan, source, files, report = window_fixture([run], {run["id"]: cohort})
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_contents(root, source)
                # A failed or split attempt remains a valid diagnostic archive.
                report["observations"][0]["holds"] = ["original_observation_hold"]
                report["qualified_distinct_days"] = []
                refresh_window(source, files, report)
                unpack(root, files)
                self.assertEqual(evidence.validate_contents(root, source), [])

    def test_qualified_provider_blocks_must_match_raw_distinct_assignments(self):
        run = window_run()
        for mutation in (
            lambda jobs, raw: jobs.pop("1"),
            lambda jobs, raw: jobs["0"].update(runner_name="other"),
            lambda jobs, raw: (
                raw["jobs"].append({"name": "Named workload block 6"}) or raw.update(total_count=7)
            ),
            lambda jobs, raw: raw.update(total_count=5),
            lambda jobs, raw: raw["jobs"][1].update(conclusion="failure"),
            lambda jobs, raw: raw["jobs"].__setitem__(1, raw["jobs"][0]),
            lambda jobs, raw: raw["jobs"][0].update(run_attempt=True),
            lambda jobs, raw: raw["jobs"][0].update(head_sha="3" * 40),
            lambda jobs, raw: raw["jobs"][0].update(runner_id=2) or jobs["0"].update(runner_id=2),
            lambda jobs, raw: raw["jobs"][0].update(id=10001) or jobs["0"].update(id=10001),
            lambda jobs, raw: (
                raw["jobs"][0].update(completed_at="2026-12-21T00:00:00Z")
                or jobs["0"].update(completed_at="2026-12-21T00:00:00Z")
            ),
        ):
            _plan, source, files, report = window_fixture([run], {1000: cohort_for_run(run)})
            jobs, raw = synthetic_assignments(run)
            mutation(jobs, raw)
            prefix = f"{evidence.WINDOW_HISTORY}/run-1000"
            files[f"{prefix}/provider-jobs.json"] = evidence.canonical(jobs)
            files[f"{prefix}/provider-jobs.raw.json"] = evidence.canonical(raw)
            refresh_window(source, files, report)
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.validate_contents(root, source)

    def test_same_day_replacement_cannot_succeed_after_a_held_first_attempt(self):
        first, second = window_run(), window_run(1001, "2026-12-20T09:33:00Z")
        _plan, source, files, report = window_fixture(
            [second, first], {run["id"]: cohort_for_run(run) for run in (first, second)}
        )
        report["observations"][0]["holds"] = ["original_failure"]
        refresh_window(source, files, report)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_contents(root, source)
            report["observations"][1]["holds"] = ["repeated_date"]
            report["qualified_distinct_days"] = []
            refresh_window(source, files, report)
            unpack(root, files)
            self.assertEqual(evidence.validate_contents(root, source), [])

    def test_unrelated_workflow_jobs_do_not_add_a_block(self):
        run = window_run()
        _plan, source, files, report = window_fixture([run], {run["id"]: cohort_for_run(run)})
        name = f"{evidence.WINDOW_HISTORY}/run-1000/provider-jobs.raw.json"
        raw = json.loads(files[name])
        raw["jobs"].append({"name": "Receive the named workload"})
        raw["total_count"] += 1
        files[name] = evidence.canonical(raw)
        refresh_window(source, files, report)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            self.assertEqual(evidence.validate_contents(root, source), [])

    def test_qualified_day_needs_original_anchor_even_with_an_overall_hold(self):
        runs = [window_run(), window_run(1001, "2026-12-21T03:17:00Z")]
        for change in ("closure", "context", "missing", "held_anchor"):
            cohorts = {v["id"]: cohort_for_run(v) for v in runs}
            if change == "closure":
                cohorts[1001]["maintenance"]["closure"]["oracle"] = "d" * 64
            elif change == "context":
                cohorts[1001]["comparisons_by_runtime_stratum"] = synthetic_comparisons(
                    runs[1], cohorts[1001]["identity"], "b" * 64
                )
            elif change == "missing":
                del cohorts[1000]
            _plan, source, files, report = window_fixture(runs, cohorts)
            if change == "held_anchor":
                report["observations"][0]["holds"] = ["noisy_first_block"]
                report["qualified_distinct_days"] = ["2026-12-21"]
                refresh_window(source, files, report)
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                unpack(root, files)
                if change == "held_anchor":
                    self.assertEqual(evidence.validate_contents(root, source), [])
                else:
                    with self.assertRaises(evidence.pub.ReleaseError):
                        evidence.validate_contents(root, source)

    def test_structurally_complete_report_does_not_certify_maturity(self):
        start = evidence.utc_timestamp(evidence.LM_WINDOW["start_inclusive"])
        runs = [
            window_run(
                1000 + index,
                (start + evidence.timedelta(days=index)).strftime("%Y-%m-%dT03:17:00Z"),
            )
            for index in range(14)
        ]
        _plan, source, files, report = window_fixture(
            runs, {run["id"]: cohort_for_run(run) for run in runs}
        )
        report.update(status="observation_window_complete", holds=[])
        source["conclusion"] = "success"
        refresh_window(source, files, report)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            response = subprocess.CompletedProcess([], 0, b'{"records":[]}', b"")
            with patch.object(evidence.subprocess, "run", return_value=response):
                checked = evidence.verify_bundle(
                    root,
                    source,
                    root / "tools",
                    Path(sys.executable),
                    {"repository": "edithatogo/repository-standards", "revision": PARENT},
                )
            self.assertFalse(checked["frontier_maturity_certified"])
            self.assertFalse(checked["measurement_complete"])
            self.assertFalse(checked["window_assessment_recomputed"])
            self.assertEqual(checked["checks"], [])


class BundleTests(unittest.TestCase):
    def test_historical_bundle_is_verified_without_changing_its_original_claim(self):
        _plan, source, files, _zipped = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            records = evidence.validate_contents(root, source)
            self.assertEqual(len(records), 1)
            response = subprocess.CompletedProcess(
                [], 0, evidence.canonical(verifier_report(root, source)), b""
            )
            pin = {"repository": "edithatogo/repository-standards", "revision": "d" * 40}
            with patch.object(evidence.subprocess, "run", return_value=response) as execute:
                checked = evidence.verify_bundle(
                    root, source, root / "tools", Path(sys.executable), pin
                )
            self.assertEqual(checked["original_worker_schema_verification"], "not_executed")
            self.assertFalse(checked["original_bytes_modified"])
            self.assertFalse(checked["scientific_admission"])
            self.assertIn("-I", execute.call_args.args[0])
            self.assertEqual(execute.call_args.kwargs["env"]["PYTHONNOUSERSITE"], "1")

    def test_wrong_source_attempt_partial_inventory_and_stale_verifier_fail(self):
        for kind in (
            "source",
            "attempt",
            "plan",
            "scope",
            "claim",
            "inventory",
            "worker",
            "verifier",
        ):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                _plan, source, files, _zipped = fixture()
                root = Path(directory)
                unpack(root, files)
                if kind in ("source", "attempt"):
                    path = root / "research-run.json"
                    value = evidence.document(path.read_bytes())
                    if kind == "source":
                        value["definition"]["source_revision"] = "f" * 40
                    else:
                        value["attempt"]["id"] = "stale"
                    path.write_bytes(evidence.canonical(value))
                elif kind == "plan":
                    path = root / "plan.json"
                    value = evidence.document(path.read_bytes())
                    value["attempt_id"] = "wrong"
                    path.write_bytes(evidence.canonical(value))
                elif kind == "scope":
                    (root / "oracle-binding.json").write_text('{"scope":"real_specimens"}')
                elif kind == "claim":
                    (root / "receipt.json").write_text('{"scientific_admission":true}')
                elif kind == "inventory":
                    (root / "artifact-hashes.json").write_text("{}")
                elif kind == "worker":
                    source["worker_schema_verification"] = "executed"
                    (root / "research-verification.json").write_text(
                        '{"attempt_id":"stale","run_id":"old","envelope_sha256":"old","envelope_valid":true}'
                    )
                if kind != "verifier":
                    with self.assertRaises((ValueError, KeyError)):
                        evidence.validate_contents(root, source)
                else:
                    response = verifier_report(root, source)
                    response["records"][0]["envelope"]["attempt_id"] = "stale"
                    with patch.object(
                        evidence.subprocess,
                        "run",
                        return_value=types.SimpleNamespace(stdout=evidence.canonical(response)),
                    ):
                        with self.assertRaises(evidence.pub.ReleaseError):
                            evidence.verify_bundle(root, source, root, Path(sys.executable), {})

    def test_partial_original_keeps_envelope_without_inventing_measurement(self):
        _plan, source, files, _zipped = fixture()
        files.pop("plan.json")
        files.pop("raw-receipt.json")
        source.update(record_state="failed_partial", conclusion="failure")
        source["zip_members"] = {name: len(raw) for name, raw in files.items()}
        files["artifact-hashes.json"] = evidence.canonical(
            {
                name: {"size_bytes": len(raw), "sha256": evidence.pipeline.digest(raw)}
                for name, raw in files.items()
                if name != "artifact-hashes.json"
            }
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            unpack(root, files)
            records = evidence.validate_contents(root, source)
            self.assertEqual(records, [("research-run.json", "", "", "")])

    def test_lm_block_and_cohort_identity_cannot_be_substituted(self):
        _plan, source, _files, _zipped = fixture()
        source.update(
            repository="edithatogo/limma-rust",
            format="lm_block_v1",
            block=2,
            record_state="failed_partial",
            worker_schema_verification="unavailable",
            zip_members={"block-2/block.json": 1, "block-2/failure.json": 1},
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "block-2").mkdir()
            identity = {
                "repository": "edithatogo/limma-rust",
                "source_revision": REVISION,
                "run_id": "123",
                "run_attempt": "1",
                "block": 2,
            }
            (root / "block-2/block.json").write_bytes(evidence.canonical(identity))
            self.assertEqual(evidence.validate_contents(root, source), [])
            (root / "block-2/oracle.json").write_text(
                '{"fresh_R_execution":false,"files":{"fixed":"hash"}}'
            )
            self.assertEqual(evidence.validate_contents(root, source), [])
            identity["block"] = 3
            (root / "block-2/block.json").write_bytes(evidence.canonical(identity))
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_contents(root, source)
            source.update(format="lm_cohort_v1", block=None, zip_members={"cohort.json": 1})
            identity.pop("block")
            cohort = {
                "identity": identity,
                "speedup_claim": False,
                "scientific_admission": False,
                "acceptance_authorized": False,
            }
            (root / "cohort.json").write_bytes(evidence.canonical(cohort))
            self.assertEqual(evidence.validate_contents(root, source), [])
            cohort["identity"]["run_attempt"] = "2"
            (root / "cohort.json").write_bytes(evidence.canonical(cohort))
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.validate_contents(root, source)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "root"
        self.root.mkdir()
        self.plan, self.source, self.files, self.zipped = fixture()
        path = self.root / evidence.PLAN
        path.parent.mkdir(parents=True)
        path.write_bytes(evidence.canonical(self.plan))
        self.work = Path(self.temporary.name) / "work"
        self.pin = {"repository": "edithatogo/repository-standards", "revision": "d" * 40}
        self.api = types.SimpleNamespace(
            repo_info=lambda *a, **k: types.SimpleNamespace(private=False, sha=PARENT),
            get_paths_info=lambda *a, **k: [],
        )

    def preserve(self, upload=True, source_check=None, data=None):
        receipt = {"scientific_admission": False, "performance_acceptance": False}

        def download(source, destination, **kwargs):
            self.assertEqual(kwargs["repository"], self.source["repository"])
            destination.write_bytes(self.zipped if data is None else data)

        def execute(*args, **kwargs):
            command = args[0]
            if command[0] == "gh":
                raw = evidence.canonical(provider_run(self.source))
            else:
                bundle = Path(command[5])
                raw = evidence.canonical(verifier_report(bundle, self.source))
            return subprocess.CompletedProcess(command, 0, raw, b"")

        def commit(api, repo, release, parent, additions, all_payloads, outcome):
            self.assertEqual(repo, evidence.pub.HUB_REPOSITORY)
            self.assertEqual(parent, PARENT)
            self.assertEqual(len(all_payloads), 4)
            self.assertGreater(len(additions), 0)
            outcome.update(status="published_verified", hub_commit="e" * 40)

        with (
            patch.object(evidence, "require_source", side_effect=source_check) as guard,
            patch.object(evidence, "require_upload_context"),
            patch.object(evidence, "inherited_verifier", return_value=self.pin),
            patch.object(evidence.replay, "download_artifact", side_effect=download) as transfer,
            patch.object(evidence.subprocess, "run", side_effect=execute),
            patch.object(evidence.pub, "commit_verified_payloads", side_effect=commit) as publish,
            patch("huggingface_hub.HfApi", return_value=self.api),
        ):
            evidence.preserve(
                self.root,
                self.work,
                REVISION,
                self.root / "verifier",
                Path(sys.executable),
                upload,
                receipt,
                api=self.api,
            )
            return receipt, guard.call_count, transfer.call_count, publish.call_count

    def test_dry_run_then_existing_publisher_preserves_original_and_stage_receipt(self):
        receipt, guards, downloads, commits = self.preserve(upload=False)
        self.assertEqual(
            (receipt["status"], guards, downloads, commits), ("dry_run_verified", 1, 1, 0)
        )
        self.work = Path(self.temporary.name) / "new-work"
        receipt, guards, downloads, commits = self.preserve()
        self.assertEqual(
            (receipt["status"], guards, downloads, commits), ("published_verified", 2, 1, 1)
        )
        self.assertEqual(receipt["original_artifacts"], 1)
        self.assertFalse(receipt["scientific_admission"])

    def test_changed_archive_stale_source_existing_work_and_private_target_fail(self):
        changed = bytearray(self.zipped)
        changed[-1] ^= 1
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(data=bytes(changed))
        self.work = Path(self.temporary.name) / "stale"
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(source_check=[None, evidence.pub.ReleaseError("advanced")])
        self.work = Path(self.temporary.name) / "occupied"
        self.work.mkdir()
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve()
        self.work = Path(self.temporary.name) / "private"
        self.api.repo_info = lambda *a, **k: types.SimpleNamespace(private=True, sha=PARENT)
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve()

    def test_exact_existing_evidence_reuses_public_readback_and_never_overwrites(self):
        archived = Path(self.temporary.name) / "retained.zip"
        archived.write_bytes(self.zipped)
        calls = []

        def occupied(*args, **kwargs):
            paths = args[1]
            calls.append(paths)
            return [types.SimpleNamespace(path=path) for path in paths]

        self.api.get_paths_info = occupied
        with (
            patch.object(
                evidence.pub, "verify_remote", return_value=[{"status": "verified"}]
            ) as verify,
            patch.object(evidence.pub, "public_download", return_value=archived),
        ):
            receipt, _guards, downloads, commits = self.preserve()
            self.assertEqual(receipt["status"], "already_published_verified")
            self.assertEqual((downloads, commits), (0, 0))
            self.assertEqual(verify.call_count, 3)
            self.assertEqual(len(calls), 2)
        self.work = Path(self.temporary.name) / "partial"
        with patch.object(
            evidence.pub, "verify_remote", side_effect=evidence.pub.ReleaseError("partial")
        ):
            with self.assertRaises(evidence.pub.ReleaseError):
                self.preserve()

    def test_source_checkout_and_import_locations_are_bound_before_upload(self):
        locations = [
            (evidence.pub, "tools/hf-release/publisher.py"),
            (evidence.pipeline, "tools/hf-release/pipeline.py"),
            (evidence.canary, "scripts/tests/performance_harness_canary.py"),
            (evidence.replay, "scripts/publish_limma_replay_evidence.py"),
            (evidence.gate, "scripts/publisher_strict_gate.py"),
        ]
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(evidence, "ROOT", self.root))
            stack.enter_context(
                patch.object(
                    evidence,
                    "__file__",
                    str(self.root / "tools/hf-release/performance_evidence.py"),
                )
            )
            for module, name in locations:
                stack.enter_context(patch.object(module, "__file__", str(self.root / name)))
            output = stack.enter_context(
                patch.object(evidence.subprocess, "check_output", return_value=REVISION)
            )
            commands = stack.enter_context(patch.object(evidence.subprocess, "run"))
            context = stack.enter_context(patch.object(evidence.gate, "require_context"))
            current = stack.enter_context(patch.object(evidence.gate, "require_current_source"))
            evidence.require_source(self.root, REVISION, False)
            context.assert_not_called()
            evidence.require_source(self.root, REVISION, True)
            context.assert_called_once_with(REVISION)
            current.assert_called_once()
            self.assertEqual(commands.call_count, 4)
            output.return_value = "c" * 40
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.require_source(self.root, REVISION, True)
            output.return_value = REVISION
            with patch.object(evidence.canary, "__file__", str(self.root / "wrong.py")):
                with self.assertRaises(evidence.pub.ReleaseError):
                    evidence.require_source(self.root, REVISION, True)
            with self.assertRaises(evidence.pub.ReleaseError):
                evidence.require_source(self.root / "other", REVISION, True)

    def test_cli_preserves_controlled_failure_without_exposing_api_details(self):
        receipt = Path(self.temporary.name) / "receipt.json"
        args = [
            "--source-revision",
            REVISION,
            "--work",
            str(self.work),
            "--receipt",
            str(receipt),
            "--verifier-root",
            str(self.root / "verifier"),
            "--verifier-python",
            sys.executable,
        ]
        for error in (None, RuntimeError("private request details")):
            with patch.object(evidence, "preserve", side_effect=error):
                self.assertEqual(evidence.main(args), int(error is not None))
            content = receipt.read_text()
            self.assertNotIn("private request details", content)
            self.assertFalse(json.loads(content)["scientific_admission"])
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.main(
                [
                    *args[:-4],
                    "--verifier-root",
                    str(self.root),
                    "--verifier-python",
                    sys.executable,
                    "--receipt",
                    str(evidence.ROOT / "must-not-overwrite.json"),
                ]
            )


class NativeReferenceTests(unittest.TestCase):
    """Tracked attribution and invented fixtures; no native publication is performed."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "root"
        self.root.mkdir()
        self.original_raw = (evidence.ROOT / evidence.NATIVE_COMPANION).read_bytes()
        self.original = evidence.document(self.original_raw)
        self.companion = copy.deepcopy(self.original)
        self.files = {
            item["path"]: b"" if item["size_bytes"] == 0 else f"invented member {i}\n".encode()
            for i, item in enumerate(self.companion["member_attribution"])
        }
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_STORED) as archive:
            for name, raw in self.files.items():
                archive.writestr(name, raw)
        self.zipped = stream.getvalue()
        self.expected_source = {
            **evidence.NATIVE_SOURCE,
            "size_bytes": len(self.zipped),
            "sha256": evidence.pipeline.digest(self.zipped),
        }
        sizes = {name: len(raw) for name, raw in self.files.items()}
        original = self.companion["original_artifact"]
        original.update(self.expected_source)
        original.update(zip_members=sizes, expanded_size_bytes=sum(sizes.values()))
        mapping = {}
        identities = {}
        for item in self.companion["member_attribution"]:
            raw = self.files[item["path"]]
            item.update(
                size_bytes=len(raw),
                sha256=evidence.pipeline.digest(raw),
                crc32=f"{zlib.crc32(raw):08x}",
            )
            identities[item["path"]] = {key: item[key] for key in ("size_bytes", "sha256", "crc32")}
            totals = mapping.setdefault(
                item["attribution_group"], {"member_count": 0, "size_bytes": 0}
            )
            totals["member_count"] += 1
            totals["size_bytes"] += len(raw)
        self.companion["mapping_summary"] = mapping
        self.size_pin = evidence.pipeline.digest(evidence.canonical(sizes))
        self.hash_pin = evidence.pipeline.digest(evidence.canonical(identities))
        self.source = {
            **self.expected_source,
            "format": evidence.NATIVE_FORMAT,
            "block": None,
            "record_state": "complete",
            "worker_schema_verification": "not_applicable",
            "zip_members": sizes,
        }
        for name in evidence.NATIVE_TRACKED_FILES:
            if name == evidence.NATIVE_COMPANION:
                continue
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((evidence.ROOT / name).read_bytes())
        self.companion.update(
            status="source_attribution_reviewed_for_preservation",
            reviewed_for_publication=True,
            redistribution_qualified=True,
            publication_eligible=True,
        )
        self.companion["deferred_profile_proposal"]["implemented"] = True
        later = self.companion["later_source_closure"]
        later.update(
            status="received_later_installation_metadata",
            received_source_revision=REVISION,
            received_provider_head_revision=REVISION,
            received_checkout_revision=REVISION,
            received_exporter_sha256=evidence.NATIVE_EXPORTER_SHA256,
            received_run_id=789,
            received_run_attempt=1,
            received_artifact_id=987,
            received_archive_sha256="e" * 64,
            received_event="push",
            received_head_branch="main",
            received_conclusion="success",
        )
        later.update(
            {
                "received_" + key: self.expected_source[key]
                for key in ("repository", "repository_id", "workflow_path", "workflow_id")
            }
        )
        for i, item in enumerate(later["received_metadata"]):
            item.update(self.text_record(item["path"], f"invented metadata {i}\n"))
        generator = (
            "key\tvalue\nschema\tmeth-enrichment-exchange-v1\n"
            f"generator_sha256\t{evidence.NATIVE_EXPORTER_SHA256}\nscientific_admission\tfalse\n"
        )
        later["received_generator_metadata"] = self.text_record(
            evidence.NATIVE_PREFIX + "metadata.tsv", generator
        )
        linkage = self.companion["original_byte_linkage"]
        linkage.update(
            status="verified_tested_exports_only",
            source_package_declarations_match=True,
            all_required_export_bytes_match=True,
            independent_reviewer="invented-independent-reviewer",
            reviewed_source_revision=REVISION,
        )
        for item in linkage["required_original_members"]:
            raw = self.files[item["path"]]
            item.update(
                original_size_bytes=len(raw),
                original_sha256=evidence.pipeline.digest(raw),
                later_size_bytes=len(raw),
                later_sha256=evidence.pipeline.digest(raw),
                byte_identical=True,
            )
        self.refresh_manifest()
        self.companion["preservation_licence_review"].update(
            status="accepted_source_specific_preservation",
            decision="eligible_unchanged_original_archive_with_companion",
            reviewer="invented-independent-reviewer",
            evidence_revision=REVISION,
        )
        self.save()
        self.work = self.directory / "work"
        self.api = types.SimpleNamespace(
            repo_info=lambda *args, **kwargs: types.SimpleNamespace(private=False, sha=PARENT),
            get_paths_info=lambda *args, **kwargs: [],
        )

    @staticmethod
    def text_record(path, text):
        raw = text.encode("utf-8")
        return {
            "path": path,
            "size_bytes": len(raw),
            "sha256": evidence.pipeline.digest(raw),
            "received": True,
            "raw_utf8": text,
        }

    def refresh_manifest(self):
        later = self.companion["later_source_closure"]
        entries = {
            item["path"].removeprefix(evidence.NATIVE_PREFIX): item["sha256"]
            for item in [*later["received_metadata"], later["received_generator_metadata"]]
        }
        entries.update(
            {
                item["path"].removeprefix(evidence.NATIVE_PREFIX): item["later_sha256"]
                for item in self.companion["original_byte_linkage"]["required_original_members"]
            }
        )
        later["received_manifest"] = self.text_record(
            evidence.NATIVE_PREFIX + "sha256sums.txt",
            "".join(f"{digest}  {name}\n" for name, digest in sorted(entries.items())),
        )

    def save(self):
        raw = evidence.canonical(self.companion) + b"\n"
        path = self.root / evidence.NATIVE_COMPANION
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.source["attribution_companion"] = {
            "path": evidence.NATIVE_COMPANION,
            "size_bytes": len(raw),
            "sha256": evidence.pipeline.digest(raw),
        }
        self.plan = {
            "schema_version": 1,
            "repo_id": evidence.pub.HUB_REPOSITORY,
            "purpose": evidence.NATIVE_PURPOSE,
            "scientific_admission": False,
            "performance_acceptance": False,
            "artifacts": [self.source],
        }
        path = self.root / evidence.PLAN
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(evidence.canonical(self.plan))

    @contextlib.contextmanager
    def invented_pins(self):
        with (
            patch.dict(evidence.NATIVE_SOURCE, self.expected_source, clear=True),
            patch.object(evidence, "NATIVE_SIZES_SHA256", self.size_pin),
            patch.object(evidence, "NATIVE_HASHES_SHA256", self.hash_pin),
        ):
            yield

    def receive(self):
        with self.invented_pins(), patch.object(evidence, "require_companion_tracking") as tracking:
            received = evidence.native_companion(self.root, self.source)
            tracking.assert_called_once_with(self.root)
            return received

    def test_tracked_native_companion_satisfies_production_preservation_contract(self):
        plan = evidence.read_plan((evidence.ROOT / evidence.PLAN).read_bytes())
        self.assertEqual(plan["purpose"], evidence.NATIVE_PURPOSE)
        self.assertEqual(len(plan["artifacts"]), 1)
        real_source = plan["artifacts"][0]
        self.assertEqual(
            real_source["zip_members"], self.original["original_artifact"]["zip_members"]
        )
        self.assertEqual(
            real_source["attribution_companion"],
            {
                "path": evidence.NATIVE_COMPANION,
                "size_bytes": len(self.original_raw),
                "sha256": hashlib.sha256(self.original_raw).hexdigest(),
            },
        )
        received, material = evidence.native_companion(evidence.ROOT, real_source)
        self.assertEqual(received, self.original)
        self.assertEqual(material[evidence.NATIVE_COMPANION], self.original_raw)
        self.assertEqual(
            set(material),
            {evidence.NATIVE_COMPANION, evidence.NATIVE_NOTICE, *evidence.NATIVE_LICENCES},
        )
        for name, raw in material.items():
            self.assertEqual(raw, (evidence.ROOT / name).read_bytes(), name)
        for key in (
            "publication_performed",
            "scientific_admission",
            "sample_admission",
            "performance_acceptance",
            "production_default_changed",
        ):
            self.assertIs(received[key], False, key)
        for database in received["historical_database_provenance"]["databases"].values():
            for key in (
                "historical_sqlite_sha256",
                "historical_database_metadata",
                "historical_upstream_source_dates",
            ):
                self.assertIsNone(database[key], key)
        for key in ("historical_upstream_release_date", "historical_upstream_release_identifier"):
            self.assertIsNone(received["components"]["gene-ontology"][key], key)
        self.assertIsNone(
            received["mechanical_changes"]["go_membership_derivation"][
                "historical_upstream_release_date"
            ]
        )

    def test_observed_archive_identity_and_legacy_bounds_remain_separate(self):
        real_source = {
            **evidence.NATIVE_SOURCE,
            "format": evidence.NATIVE_FORMAT,
            "block": None,
            "record_state": "complete",
            "worker_schema_verification": "not_applicable",
            "zip_members": self.original["original_artifact"]["zip_members"],
            "attribution_companion": {
                "path": evidence.NATIVE_COMPANION,
                "size_bytes": len(self.original_raw),
                "sha256": evidence.pipeline.digest(self.original_raw),
            },
        }
        real_plan = {**self.plan, "artifacts": [real_source]}
        self.assertEqual(evidence.read_plan(evidence.canonical(real_plan)), real_plan)
        self.assertEqual(len(real_source["zip_members"]), 137)
        self.assertEqual(sum(size == 0 for size in real_source["zip_members"].values()), 6)
        self.assertGreater(real_source["size_bytes"], evidence.MAX_ARCHIVE)
        self.assertEqual(
            evidence.archive_limits(real_source),
            (16 * 1024**2, 56 * 1024**2, 80 * 1024**2),
        )
        for kind in ("rv_canary_v1", "lm_block_v1", "lm_cohort_v1", "lm_window_v1"):
            self.assertEqual(
                evidence.archive_limits({"format": kind}),
                (8 * 1024**2, 2 * 1024**2, 16 * 1024**2),
            )
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.verify_bundle(self.root, real_source, self.root, Path(sys.executable), {})

    def test_native_purpose_identity_inventory_and_caps_are_not_general_permissions(self):
        mutations = [
            lambda plan: plan.update(purpose="synthetic_performance_evidence_preservation"),
            lambda plan: plan["artifacts"].append(copy.deepcopy(plan["artifacts"][0])),
            lambda plan: plan["artifacts"][0].update(run_id=1),
            lambda plan: plan["artifacts"][0].update(source_revision="f" * 40),
            lambda plan: plan["artifacts"][0].update(event="pull_request"),
            lambda plan: plan["artifacts"][0].update(worker_schema_verification="executed"),
            lambda plan: plan["artifacts"][0].update(record_state="failed_partial"),
            lambda plan: plan["artifacts"][0]["zip_members"].pop(next(iter(self.files))),
            lambda plan: plan["artifacts"][0]["zip_members"].update({"unexpected.log": 0}),
            lambda plan: plan["artifacts"][0]["zip_members"].update({next(iter(self.files)): 0}),
            lambda plan: plan["artifacts"][0]["attribution_companion"].update(
                path="elsewhere.json"
            ),
            lambda plan: plan["artifacts"][0]["attribution_companion"].update(sha256="0" * 64),
            lambda plan: plan["artifacts"][0]["attribution_companion"].update(size_bytes=True),
        ]
        with self.invented_pins():
            self.assertEqual(evidence.read_plan(evidence.canonical(self.plan)), self.plan)
            for mutate in mutations:
                changed = copy.deepcopy(self.plan)
                mutate(changed)
                with self.subTest(mutate=mutate), self.assertRaises(evidence.pub.ReleaseError):
                    evidence.read_plan(evidence.canonical(changed))
            for name, limit in (
                ("NATIVE_MAX_ARCHIVE", self.source["size_bytes"] - 1),
                ("NATIVE_MAX_MEMBER", 1),
                ("NATIVE_MAX_UNPACKED", 1),
            ):
                with (
                    self.subTest(bound=name),
                    patch.object(evidence, name, limit),
                    self.assertRaises(evidence.pub.ReleaseError),
                ):
                    evidence.read_plan(evidence.canonical(self.plan))
        old, _, _, _ = fixture()
        old["purpose"] = evidence.NATIVE_PURPOSE
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.read_plan(evidence.canonical(old))

    def test_held_native_selection_rejects_before_auth_provider_or_hub(self):
        self.companion.update(
            status="held_pending_hosted_source_linkage_and_independent_review",
            reviewed_for_publication=False,
            redistribution_qualified=False,
            publication_eligible=False,
        )
        self.save()
        with (
            self.invented_pins(),
            patch.object(evidence, "require_source") as local,
            patch.object(evidence, "require_upload_context") as authenticated,
            patch.object(evidence.subprocess, "run") as provider,
            patch("huggingface_hub.HfApi") as clients,
            self.assertRaises(evidence.pub.ReleaseError),
        ):
            evidence.preserve(
                self.root, self.work, REVISION, self.root, Path(sys.executable), True, {}
            )
        local.assert_called_once_with(self.root, REVISION, False)
        authenticated.assert_not_called()
        provider.assert_not_called()
        clients.assert_not_called()
        self.assertFalse(self.work.exists())

    def test_complete_companion_retains_nine_exact_files_and_historical_unknowns(self):
        record, material = self.receive()
        self.assertEqual(set(material), set(evidence.NATIVE_COMPANION_FILES))
        for name, raw in material.items():
            self.assertEqual(raw, (self.root / name).read_bytes())
        for database in record["historical_database_provenance"]["databases"].values():
            self.assertIsNone(database["historical_sqlite_sha256"])
            self.assertIsNone(database["historical_database_metadata"])
            self.assertIsNone(database["historical_upstream_source_dates"])
        self.assertFalse(record["publication_performed"])
        self.assertNotIn(evidence.NATIVE_EXPORTER, material)
        bundle = self.directory / "bundle"
        unpack(bundle, self.files)
        with self.invented_pins(), patch.object(evidence.subprocess, "run") as execute:
            report = evidence.verify_native_bundle(bundle, self.source, record)
        execute.assert_not_called()
        self.assertEqual(len(report["checks"]), 1)
        self.assertEqual(report["checks"][0]["member_count"], 137)
        self.assertEqual(
            report["research_envelope_validation"], "not_applicable_native_reference_diagnostic"
        )
        for key in (
            "research_envelope_verifier_executed",
            "measurement_complete",
            "scientific_admission",
            "sample_admission",
            "performance_acceptance",
            "production_default_changed",
            "historical_full_database_identity_recovered",
        ):
            self.assertFalse(report[key])

    def test_missing_duplicate_corrupt_members_cannot_pass_empty_verification(self):
        bundle = self.directory / "bundle"
        unpack(bundle, self.files)
        for mutate in (
            lambda value: value.update(member_attribution=[]),
            lambda value: value["member_attribution"].append(value["member_attribution"][0]),
            lambda value: value["member_attribution"][0].update(crc32="bad"),
            lambda value: value["member_attribution"][0].update(sha256="e" * 64),
            lambda value: value["member_attribution"][0].update(content_source_components=[]),
            lambda value: value["mapping_summary"]["run_observations"].update(member_count=1),
        ):
            changed = copy.deepcopy(self.companion)
            mutate(changed)
            with (
                self.subTest(mutate=mutate),
                self.invented_pins(),
                self.assertRaises(evidence.pub.ReleaseError),
            ):
                evidence.verify_native_bundle(bundle, self.source, changed)
        selected = next(name for name, raw in self.files.items() if raw)
        (bundle / selected).write_bytes(b"x" * len(self.files[selected]))
        with self.invented_pins(), self.assertRaises(evidence.pub.ReleaseError):
            evidence.verify_native_bundle(bundle, self.source, self.companion)
        with self.assertRaises(evidence.pub.ReleaseError):
            evidence.verify_native_bundle(bundle, {"format": "rv_canary_v1"}, self.companion)

    def test_readiness_source_metadata_linkage_and_review_fail_closed(self):
        changes = [
            lambda value: value.update(scientific_admission=True),
            lambda value: value.update(publication_performed=True),
            lambda value: value["original_artifact"].update(artifact_id=1),
            lambda value: value["historical_database_provenance"]["databases"]["GO.db"].update(
                historical_sqlite_sha256="a" * 64
            ),
            lambda value: value["components"]["gene-ontology"].update(
                historical_upstream_release_date="3.22.0"
            ),
            lambda value: value["later_source_closure"].update(received_event="pull_request"),
            lambda value: value["later_source_closure"].update(received_conclusion="failure"),
            lambda value: value["later_source_closure"].update(
                received_provider_head_revision="f" * 40
            ),
            lambda value: value["later_source_closure"].update(
                received_source_revision=self.source["source_revision"]
            ),
            lambda value: value["later_source_closure"].update(received_run_attempt=True),
            lambda value: value["later_source_closure"]["received_metadata"].pop(),
            lambda value: value["later_source_closure"]["received_metadata"][0].update(
                raw_utf8="changed"
            ),
            lambda value: value["later_source_closure"]["received_metadata"][0].update(
                size_bytes=65537
            ),
            lambda value: value["later_source_closure"]["received_metadata"][0].update(
                raw_utf8="\0"
            ),
            lambda value: value["later_source_closure"].update(received_exporter_sha256="c" * 64),
            lambda value: value["original_byte_linkage"].update(
                source_dates_inferred_from_package_versions=True
            ),
            lambda value: value["original_byte_linkage"]["required_original_members"].pop(),
            lambda value: value["original_byte_linkage"]["required_original_members"][0].update(
                later_sha256="c" * 64
            ),
            lambda value: value["original_byte_linkage"]["required_original_members"][0].update(
                later_size_bytes=None
            ),
            lambda value: value["original_byte_linkage"].update(
                independent_reviewer=value["companion_author"]
            ),
            lambda value: value["preservation_licence_review"].update(evidence_revision="main"),
            lambda value: value["preservation_licence_review"].update(reviewer=""),
            lambda value: value["deferred_profile_proposal"].update(implemented=False),
            lambda value: value["deferred_profile_proposal"].update(measurement_complete=True),
            lambda value: value["licence_text_inventory"].pop(),
            lambda value: value["licence_text_inventory"][0].update(sha256="f" * 64),
        ]
        baseline = copy.deepcopy(self.companion)
        for change in changes:
            self.companion = copy.deepcopy(baseline)
            change(self.companion)
            self.save()
            with (
                self.subTest(change=change),
                self.invented_pins(),
                patch.object(evidence, "require_companion_tracking"),
                self.assertRaises(evidence.pub.ReleaseError),
            ):
                evidence.native_companion(self.root, self.source)

    def test_manifest_and_generator_bind_the_received_bytes(self):
        baseline = copy.deepcopy(self.companion)
        for name, text in (
            ("received_manifest", ""),
            ("received_manifest", "wrong\n"),
            ("received_manifest", "a" * 64 + "  ../metadata.tsv\n"),
            ("received_manifest", "a" * 64 + "  metadata.tsv\n" + "b" * 64 + "  metadata.tsv\n"),
            ("received_generator_metadata", "wrong\tvalue\n"),
            ("received_generator_metadata", "key\tvalue\nkey\tone\nkey\ttwo\n"),
            ("received_generator_metadata", "key\tvalue\ngenerator_sha256\t" + "f" * 64 + "\n"),
        ):
            self.companion = copy.deepcopy(baseline)
            later = self.companion["later_source_closure"]
            later[name] = self.text_record(later[name]["path"], text)
            self.save()
            with (
                self.subTest(record=name, text=text),
                self.invented_pins(),
                patch.object(evidence, "require_companion_tracking"),
                self.assertRaises(evidence.pub.ReleaseError),
            ):
                evidence.native_companion(self.root, self.source)
        self.companion = baseline
        later = self.companion["later_source_closure"]
        manifest = later["received_manifest"]
        lines = manifest["raw_utf8"].splitlines()
        later["received_manifest"] = self.text_record(manifest["path"], "\n".join(lines[1:]) + "\n")
        self.save()
        with self.invented_pins(), self.assertRaises(evidence.pub.ReleaseError):
            evidence.native_companion(self.root, self.source)

    def test_metadata_utf8_bytes_are_preserved_without_rewriting(self):
        later = self.companion["later_source_closure"]
        item = later["received_metadata"][0]
        later["received_metadata"][0] = self.text_record(item["path"], "Name: unité\nValue:\tNA\n")
        self.refresh_manifest()
        self.save()
        received, material = self.receive()
        self.assertEqual(
            received["later_source_closure"]["received_metadata"][0]["raw_utf8"].encode("utf-8"),
            "Name: unité\nValue:\tNA\n".encode(),
        )
        self.assertEqual(
            material[evidence.NATIVE_COMPANION],
            (self.root / evidence.NATIVE_COMPANION).read_bytes(),
        )

    def test_untracked_symlink_changed_notice_and_exporter_are_rejected(self):
        with patch.object(evidence.subprocess, "run") as execute:
            evidence.require_companion_tracking(self.root)
        command = execute.call_args.args[0]
        self.assertEqual(
            command[:6], ["git", "-C", str(self.root), "ls-files", "--error-unmatch", "--"]
        )
        self.assertEqual(command[6:], list(evidence.NATIVE_TRACKED_FILES))
        self.assertEqual(execute.call_args.kwargs["timeout"], 30)
        with (
            self.invented_pins(),
            patch.object(
                evidence.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(1, ["git", "ls-files"]),
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            evidence.native_companion(self.root, self.source)
        notice = self.root / evidence.NATIVE_NOTICE
        original = notice.read_bytes()
        notice.write_bytes(b"x" * len(original))
        with self.invented_pins(), self.assertRaises(evidence.pub.ReleaseError):
            evidence.native_companion(self.root, self.source)
        notice.write_bytes(original)
        copied = self.directory / "notice-copy"
        copied.write_bytes(original)
        notice.unlink()
        notice.symlink_to(copied)
        with self.invented_pins(), self.assertRaises(evidence.pub.ReleaseError):
            evidence.native_companion(self.root, self.source)
        notice.unlink()
        notice.write_bytes(original)
        exporter = self.root / evidence.NATIVE_EXPORTER
        exporter.write_bytes(exporter.read_bytes() + b"\n")
        with self.invented_pins(), self.assertRaises(evidence.pub.ReleaseError):
            evidence.native_companion(self.root, self.source)

    def preserve(self, *, upload, existing=False, mutate_before_commit=False):
        receipt = {"scientific_admission": False, "performance_acceptance": False}
        retained = self.directory / "retained.zip"
        retained.write_bytes(self.zipped)
        calls = []
        captured_payloads = []

        def paths(repo, selected, **kwargs):
            calls.append(list(selected))
            if mutate_before_commit and len(calls) == 2:
                notice = self.root / evidence.NATIVE_NOTICE
                notice.write_bytes(notice.read_bytes() + b"changed\n")
            return [types.SimpleNamespace(path=name) for name in selected] if existing else []

        self.api.get_paths_info = paths

        def download(source, destination, **kwargs):
            self.assertEqual(kwargs["repository"], self.source["repository"])
            destination.write_bytes(self.zipped)

        def execute(command, **kwargs):
            self.assertEqual(command[0], "gh")
            return subprocess.CompletedProcess(
                command, 0, evidence.canonical(provider_run(self.source)), b""
            )

        def commit(api, repository, release, parent, additions, payloads, result):
            self.assertEqual(repository, evidence.pub.HUB_REPOSITORY)
            self.assertEqual(parent, PARENT)
            self.assertEqual(release, "native-reference-evidence-" + REVISION)
            self.assertEqual(len(payloads), 13)
            self.assertTrue(additions)
            captured_payloads.extend(payloads)
            original_zip = next(
                item for item in payloads if item.path_in_repo.endswith("/artifact.zip")
            )
            self.assertEqual(original_zip.content.read_bytes(), self.zipped)
            for name in evidence.NATIVE_COMPANION_FILES:
                copied = next(item for item in payloads if item.path_in_repo.endswith("/" + name))
                self.assertEqual(copied.content, (self.root / name).read_bytes())
            result.update(status="published_verified", hub_commit="e" * 40)

        with (
            self.invented_pins(),
            patch.object(evidence, "require_source") as source_check,
            patch.object(evidence, "require_upload_context") as authorization,
            patch.object(evidence, "require_companion_tracking") as tracking,
            patch.object(evidence, "inherited_verifier") as inherited,
            patch.object(evidence, "verify_bundle") as envelopes,
            patch.object(evidence.subprocess, "run", side_effect=execute),
            patch.object(evidence.replay, "download_artifact", side_effect=download) as transfer,
            patch.object(
                evidence.replay, "validate_archive", wraps=evidence.replay.validate_archive
            ) as structural,
            patch.object(evidence.pub, "commit_verified_payloads", side_effect=commit) as publish,
            patch.object(evidence.pub, "verify_remote", return_value=[]) as readback,
            patch.object(evidence.pub, "public_download", return_value=retained),
            patch("huggingface_hub.HfApi", return_value=self.api),
        ):
            evidence.preserve(
                self.root,
                self.work,
                REVISION,
                self.root / "unused-verifier",
                Path(sys.executable),
                upload,
                receipt,
                api=self.api,
            )
            inherited.assert_not_called()
            envelopes.assert_not_called()
            structural.assert_called_once()
            self.assertEqual(tracking.call_count, 2 if upload else 1)
            self.assertEqual(authorization.call_count, int(upload))
            self.assertEqual(source_check.call_count, 2 if upload else 1)
            self.assertEqual(transfer.call_count, int(not existing))
            self.assertEqual(publish.call_count, int(upload and not existing))
            if existing:
                self.assertEqual(readback.call_count, 3)
        return receipt, captured_payloads

    def test_native_publication_reuses_CAS_and_full_readback_without_measurement_authority(self):
        receipt, _payloads = self.preserve(upload=False)
        self.assertEqual(receipt["status"], "dry_run_verified")
        self.assertIsNone(receipt["verifier_revision"])
        self.assertEqual(len(receipt["objects"]), 13)
        self.work = self.directory / "publish-work"
        receipt, payloads = self.preserve(upload=True)
        self.assertEqual(receipt["status"], "published_verified")
        report = next(item for item in payloads if item.path_in_repo.endswith("/verification.json"))
        result = evidence.document(report.content)
        self.assertFalse(result["measurement_complete"])
        self.assertFalse(result["research_envelope_verifier_executed"])
        self.assertTrue(
            all(item.path_in_repo.startswith("evidence/native-reference/") for item in payloads)
        )
        self.work = self.directory / "existing-work"
        receipt, _payloads = self.preserve(upload=True, existing=True)
        self.assertEqual(receipt["status"], "already_published_verified")

    def test_changed_sidecar_before_publication_cannot_reuse_an_earlier_approval(self):
        with self.assertRaises(evidence.pub.ReleaseError):
            self.preserve(upload=True, mutate_before_commit=True)


if __name__ == "__main__":
    unittest.main()
