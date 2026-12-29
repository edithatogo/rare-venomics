"""The assurance artifact is complete, replayable and non-admitting."""

import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import assurance_receipts as audit

SHA = "a" * 40
DAY = "2026-12-27"
RUN = (SHA, DAY, 1467227964, 42, 3)


class AssuranceReceiptTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in audit.FILES:
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            if not name.endswith(".json"):
                path.write_text("Review retained.\n")
                continue
            report = {
                "schema_version": 1,
                "audit_date": DAY,
                "review_date": DAY,
                "source_revision": SHA,
                "source_sha": SHA,
                **dict.fromkeys(audit.BOUNDS.get(name, ()), False),
            }
            if name in audit.PASS_FIELDS:
                report[audit.PASS_FIELDS[name]] = True
            if name == "a02.json":
                report["summary"] = {"unpinned_external_action_refs": 0}
            elif name == "a01/receipt.json":
                report.update(
                    summary={"total_findings": 0, "findings_by_code": {}},
                    findings=[],
                    governance_files=[],
                    ruleset_audit={"provided": False},
                    synthetic_controls={
                        "controls_total": 1,
                        "controls_passed": 1,
                        "all_passed": True,
                    },
                    dependency_dag={
                        "path": "conductor/dependencies.json",
                        "sha256": "b" * 64,
                        "milestone_count": 1,
                        "edge_count": 0,
                        "dag_acyclic": True,
                        "guarded_empirical_milestones": [],
                    },
                )
            elif name == "a03/receipt.json":
                report.update(
                    summary={"finding_count": 1, "findings_by_code": {"MD013": 1}},
                    findings=[{"code": "MD013", "path": "README.md"}],
                    gitattributes_non_text_exemptions=[],
                )
            elif name == "a07.json":
                finding = {"severity": "advisory", "workflow": ".github/workflows/ci.yml"}
                limits = {
                    "timestamp_proxy_is_not_mttr": True,
                    "timestamp_proxy_is_not_queue_cpu": True,
                }
                report.update(
                    **limits,
                    honesty_boundary={
                        **limits,
                        "promotes_a07": False,
                        "admits_real_cohorts": False,
                    },
                    workflow_budget_audit={
                        "workflow_count": 1,
                        "job_count": 1,
                        "cron_schedule_audit": {
                            "utc_collision_count": 0,
                            "utc_time_coincidence_count": 0,
                            "utc_collisions": [],
                        },
                        "workflows": [
                            {
                                "path": ".github/workflows/ci.yml",
                                "jobs": [{"job_id": "verify"}],
                                "findings": [finding],
                            }
                        ],
                        "budget_violation_count": 0,
                        "advisory_finding_count": 1,
                        "findings": [finding],
                    },
                )
            elif name == "a08.json":
                report["recorded_date"] = "2026-12-15"
            path.write_text(json.dumps(report))
        for stage, builder in (
            ("a01", audit.build_review_document),
            ("a03", audit.build_review_artifact),
        ):
            raw = (self.root / stage / "receipt.json").read_bytes()
            review = builder(
                json.loads(raw),
                receipt_rel_path="receipt.json",
                receipt_sha256=hashlib.sha256(raw).hexdigest(),
            )
            (self.root / stage / "review.json").write_text(json.dumps(review))
        self.args = [
            str(self.root),
            "--source-revision",
            SHA,
            "--audit-date",
            DAY,
            "--repository-id",
            "1467227964",
            "--run-id",
            "42",
            "--run-attempt",
            "3",
        ]

    def test_exact_repeatable_bundle_and_mismatched_run_or_content(self):
        self.assertEqual(0, audit.main(self.args))
        index = json.loads((self.root / audit.INDEX).read_bytes())
        self.assertEqual(14, len(index["files"]))
        for row in index["files"]:
            raw = (self.root / row["path"]).read_bytes()
            self.assertEqual(len(raw), row["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row["sha256"])
        self.assertFalse(index["promotes_milestones"])
        self.assertEqual(1, index["a03_recorded_findings"])
        self.assertEqual(1, index["a07_advisory_findings"])
        self.assertEqual("2026-12-15", index["a08_validator_baseline"])
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(0, audit.main([*self.args, "--verify"]))
        summary = output.getvalue()
        self.assertIn("42/attempts/3", summary)
        self.assertIn(SHA, summary)
        self.assertIn(DAY, summary)
        self.assertIn("14 files", summary)
        self.assertIn("A03 recorded findings | 1", summary)
        self.assertIn("A07 advisories | 1", summary)
        self.assertIn(hashlib.sha256((self.root / audit.INDEX).read_bytes()).hexdigest(), summary)
        self.assertNotIn("MD013", summary)
        with self.assertRaises(FileExistsError):
            audit.main(self.args)
        with self.assertRaisesRegex(ValueError, "differs"):
            audit.main([*self.args[:-1], "4", "--verify"])
        (self.root / "a03/README.md").write_text("Changed")
        with self.assertRaisesRegex(ValueError, "differs"):
            audit.main([*self.args, "--verify"])

    def test_every_member_required_without_additions_or_links(self):
        path = self.root / "a01/review.json"
        raw = path.read_bytes()
        path.unlink()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            audit.inventory(self.root, *RUN)
        path.symlink_to("receipt.json")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            audit.inventory(self.root, *RUN)
        path.unlink()
        path.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "size"):
            audit.inventory(self.root, *RUN)
        path.write_bytes(raw)
        (self.root / "extra.json").write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "unexpected"):
            audit.inventory(self.root, *RUN)

    def test_readback_requires_exact_regular_index_and_never_prints_a_partial_result(self):
        self.assertEqual(0, audit.main(self.args))
        index = self.root / audit.INDEX
        raw = index.read_bytes()
        with redirect_stdout(io.StringIO()) as output:
            for changed in (raw[:-1], raw + b" ", raw.replace(b'"run_id": 42', b'"run_id": 43')):
                index.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, "differs"):
                    audit.main([*self.args, "--verify"])
            index.unlink()
            with self.assertRaises(ValueError):
                audit.main([*self.args, "--verify"])
            index.mkdir()
            with self.assertRaises(ValueError):
                audit.main([*self.args, "--verify"])
        self.assertEqual("", output.getvalue())

    def test_validator_and_digest_use_the_same_bytes(self):
        path = self.root / "a08.json"
        raw = path.read_bytes()
        for invalid in (b'{"extra":NaN,', b'{"schema_version":1,'):
            path.write_bytes(invalid + raw[1:])
            with self.assertRaises(ValueError):
                audit.inventory(self.root, *RUN)
        path.write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "object"):
            audit.inventory(self.root, *RUN)
        path.write_bytes(raw + b" " * (4 * 1024 * 1024 - len(raw)))
        self.assertEqual(4 * 1024 * 1024, path.stat().st_size)
        large = next(
            row for row in audit.inventory(self.root, *RUN)["files"] if row["path"] == "a08.json"
        )
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), large["sha256"])
        with path.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaises(ValueError):
            audit.inventory(self.root, *RUN)

    def test_budget_gate_is_distinct_from_advisories(self):
        path = self.root / "a07.json"
        report = json.loads(path.read_bytes())
        budget = report.pop("workflow_budget_audit")
        workflow = budget["workflows"][0]
        cases = [
            None,
            {"workflow_count": 0, "workflows": []},
            {"workflows": "x"},
            {"workflows": [dict(workflow, path="")]},
            {"workflow_count": 2, "workflows": [workflow, workflow], "job_count": 2},
            {"job_count": True},
            {"job_count": 0},
            {"workflows": [dict(workflow, jobs=None)]},
            {"workflows": [dict(workflow, jobs=[])], "job_count": 0},
            {"workflows": [dict(workflow, jobs=workflow["jobs"] * 2)], "job_count": 2},
            {"workflows": [dict(workflow, findings=[{"severity": "budget_violation"}])]},
            {"advisory_finding_count": 0, "findings": []},
            {"workflows": [dict(workflow, findings=[])]},
            {"budget_violation_count": False},
            {"budget_violation_count": 1},
            {"findings": [{"severity": "violation"}]},
            {"findings": {}, "advisory_finding_count": 0},
        ]
        for change in cases:
            with self.subTest(change=change):
                altered = {} if change is None else {"workflow_budget_audit": {**budget, **change}}
                path.write_text(json.dumps({**report, **altered}))
                with self.assertRaisesRegex(ValueError, "A07"):
                    audit.inventory(self.root, *RUN)

    def test_same_job_id_in_distinct_workflows_is_valid(self):
        path = self.root / "a07.json"
        report = json.loads(path.read_bytes())
        budget = report["workflow_budget_audit"]
        other = dict(budget["workflows"][0], path=".github/workflows/other.yaml", findings=[])
        budget["workflows"].append(other)
        budget.update(workflow_count=2, job_count=2, advisory_finding_count=2)
        coincidence = {
            "severity": "advisory",
            "code": "cron_utc_time_coincidence",
            "utc_time": "02:18",
            "calendar_overlap": False,
            "workflows": [row["path"] for row in budget["workflows"]],
        }
        schedule = budget["cron_schedule_audit"]
        slot = {key: coincidence[key] for key in ("utc_time", "workflows", "calendar_overlap")}
        schedule.update(utc_time_coincidence_count=1, utc_collisions=[slot])
        budget["findings"].append(coincidence)
        path.write_text(json.dumps(report))
        self.assertEqual(2, audit.inventory(self.root, *RUN)["a07_advisory_findings"])
        for change in ({"calendar_overlap": True}, {"workflows": ["other"]}, {"utc_time": "12:00"}):
            budget["findings"][-1] = {**coincidence, **change}
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "A07"):
                audit.inventory(self.root, *RUN)
        budget["findings"][-1] = coincidence
        for changed in (
            {"utc_collision_count": 1},
            {"utc_collisions": [dict(slot, calendar_overlap=True)]},
            {"utc_time_coincidence_count": 0, "utc_collisions": []},
            {"utc_time_coincidence_count": 2, "utc_collisions": [slot, slot]},
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "A07"):
                budget["cron_schedule_audit"] = {**schedule, **changed}
                audit._budget(report)
        budget["cron_schedule_audit"] = schedule
        for n in (0, 2):
            budget["findings"] = budget["findings"][:1] + [coincidence] * n
            budget["advisory_finding_count"] = 1 + n
            with self.assertRaisesRegex(ValueError, "A07"):
                audit._budget(report)

    def test_run_identity_requires_integers(self):
        for ids in ((1467227964.0, 42, 3), (1467227964, True, 3), (1467227964, 42, 1.5)):
            with self.assertRaises(ValueError):
                audit.inventory(self.root, SHA, DAY, *ids)

    def test_rejects_bad_identity_mixed_days_or_revisions_and_failed_controls(self):
        for i, value in enumerate(("short", "20261227", 42, 0, -1)):
            args = list(RUN)
            args[i] = value
            with self.subTest(i=i), self.assertRaises(ValueError):
                audit.inventory(self.root, *args)
        for filename, key, value in (
            ("a02.json", "schema_version", True),
            ("a02.json", "source_revision", "unspecified"),
            ("a02.json", "summary", {"unpinned_external_action_refs": 1}),
            ("a03/receipt.json", "findings", [{"code": "unpinned", "path": "action.yml"}]),
            (
                "a03/receipt.json",
                "findings",
                [{"code": "other", "path": ".github/workflows/ci.yml"}],
            ),
            ("a03/review.json", "finding_count", 0),
            ("a01/review.json", "finding_count", False),
            ("a01/receipt.json", "summary", {"total_findings": False, "findings_by_code": {}}),
            ("a03/review.json", "receipt_binding", {"path": "receipt.json", "sha256": "f" * 64}),
            ("a01/review.json", "receipt_binding", None),
            ("a03/review.json", "recorded_findings", []),
            ("a07.json", "honesty_boundary", {"promotes_a07": True}),
            ("a01/review.json", "review_date", "2026-12-15"),
            ("a01/receipt.json", "audit_date", "2026-12-15"),
            ("a04_a06.json", "promotes_a06", True),
            ("a04_reuse.json", "admits_real_cohorts", None),
            ("a05_controls.json", "all_controls_passed", 1),
            ("a07.json", "source_revision", None),
            ("a08.json", "source_sha", "c" * 40),
            ("work_package_receiving.json", "promotes_milestones", True),
        ):
            with self.subTest(filename=filename, key=key):
                path = self.root / filename
                raw = path.read_bytes()
                path.write_text(json.dumps({**json.loads(raw), key: value}))
                with self.assertRaises(ValueError):
                    audit.inventory(self.root, *RUN)
                path.write_bytes(raw)
