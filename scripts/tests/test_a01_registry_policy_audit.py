"""Unit tests for scripts/a01_registry_policy_audit.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shlex
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, cast

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import a01_registry_policy_audit as audit  # noqa: E402


def _make_clean_repo(base: Path) -> Path:
    repo = base / "repo"
    audit._build_synthetic_repo(repo)
    return repo


def _make_valid_ruleset() -> dict[str, Any]:
    return audit._valid_synthetic_ruleset()


class TestStrictJsonLoader(unittest.TestCase):
    def test_valid_object(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ok.json"
            path.write_text('{"a": 1, "b": {"c": 2}}\n', encoding="utf-8")
            self.assertEqual(audit.load_json_object_strict(path), {"a": 1, "b": {"c": 2}})

    def test_rejects_duplicate_top_and_nested_keys(self) -> None:
        with self.assertRaises(audit.DuplicateJsonKeyError):
            audit.parse_json_strict('{"x": 1, "x": 2}')
        with self.assertRaises(audit.DuplicateJsonKeyError):
            audit.parse_json_strict('{"outer": {"k": 1, "k": 2}}')

    def test_rejects_non_object_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "list.json"
            path.write_text("[1, 2, 3]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit.load_json_object_strict(path)


class TestGovernanceAudit(unittest.TestCase):
    def test_clean_synthetic_repo_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_clean_repo(Path(tmp))
            records, findings = audit.audit_governance_files(repo)
            self.assertEqual(len(records), len(audit.GOVERNANCE_SPECS))
            self.assertEqual(findings, [])
            self.assertTrue(all(rec["passed"] for rec in records))

    def test_missing_governance_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_clean_repo(Path(tmp))
            (repo / "SECURITY.md").unlink()
            _, findings = audit.audit_governance_files(repo)
            self.assertIn("missing_governance_file", {f.code for f in findings})

    def test_unsafe_symlink_outside_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            outside = tmp_path / "outside.md"
            outside.write_text("# Outside\n", encoding="utf-8")
            repo = _make_clean_repo(tmp_path)
            (repo / "AGENTS.md").unlink()
            (repo / "AGENTS.md").symlink_to(outside)
            _, findings = audit.audit_governance_files(repo)
            self.assertIn("unsafe_governance_path", {f.code for f in findings})

    def test_invalid_utf8_and_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_clean_repo(Path(tmp))
            (repo / "SECURITY.md").write_bytes(b"\xff\xfe\xfd")
            (repo / "CONTRIBUTING.md").write_text("   \n\t ", encoding="utf-8")
            _, findings = audit.audit_governance_files(repo)
            codes = {f.code for f in findings}
            self.assertIn("invalid_governance_encoding", codes)
            self.assertIn("empty_governance_file", codes)

    def test_json_governance_errors_and_missing_markers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_clean_repo(Path(tmp))
            (repo / ".bestpractices.json").write_text(
                '{"name": "A", "name": "B", "repo_url": "u", "license": "Apache-2.0"}\n',
                encoding="utf-8",
            )
            (repo / "codemeta.json").write_text("{broken json", encoding="utf-8")
            (repo / "conductor" / "dependencies.json").write_text("[1, 2]\n", encoding="utf-8")
            (repo / "CITATION.cff").write_text("cff-version: 1.2.0\ntitle: X\n", encoding="utf-8")
            _, findings = audit.audit_governance_files(repo)
            codes = {f.code for f in findings}
            self.assertIn("duplicate_json_key", codes)
            self.assertIn("invalid_governance_json", codes)
            self.assertIn("missing_structural_marker", codes)

    def test_json_missing_required_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_clean_repo(Path(tmp))
            (repo / ".bestpractices.json").write_text(
                '{"name": "Synthetic", "repo_url": "", "license": null}\n',
                encoding="utf-8",
            )
            _, findings = audit.audit_governance_files(repo)
            subjects = {f.subject for f in findings if f.code == "missing_structural_marker"}
            self.assertEqual(subjects, {"repo_url", "license"})


class TestDependencyDagAudit(unittest.TestCase):
    def test_real_repository_dependencies_pass(self) -> None:
        summary, findings = audit.audit_dependency_dag(
            REPO_ROOT / "conductor" / "dependencies.json"
        )
        self.assertEqual(findings, [])
        self.assertTrue(summary["passed"])
        self.assertTrue(summary["dag_acyclic"])
        self.assertEqual(summary["milestone_count"], summary["topological_order_count"])
        self.assertEqual(
            len(summary["guarded_empirical_milestones"]),
            len(audit.GUARDED_EMPIRICAL_MILESTONES),
        )

    def test_missing_duplicate_malformed_and_non_list_milestones(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _, f_missing = audit.audit_dependency_dag(tmp_path / "absent.json")
            self.assertEqual({f.code for f in f_missing}, {"missing_dependencies_file"})

            dup_path = tmp_path / "dup.json"
            dup_path.write_text('{"milestones": [], "milestones": []}', encoding="utf-8")
            _, f_dup = audit.audit_dependency_dag(dup_path)
            self.assertEqual({f.code for f in f_dup}, {"duplicate_json_key"})

            bad_json = tmp_path / "bad.json"
            bad_json.write_text("{not-json", encoding="utf-8")
            _, f_bad = audit.audit_dependency_dag(bad_json)
            self.assertEqual({f.code for f in f_bad}, {"invalid_dependencies_schema"})

            non_list = tmp_path / "nonlist.json"
            non_list.write_text('{"schema_version": 1, "milestones": {}}', encoding="utf-8")
            _, f_nonlist = audit.audit_dependency_dag(non_list)
            self.assertEqual({f.code for f in f_nonlist}, {"invalid_dependencies_schema"})

    def test_depends_on_key_and_diamond_dag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deps = Path(tmp) / "deps.json"
            milestones: list[dict[str, Any]] = [
                {"id": "M.root", "status": "complete", "depends_on": []},
                {"id": "M.left", "status": "in_progress", "depends_on": ["M.root"]},
                {"id": "M.right", "status": "planned", "depends_on": ["M.root"]},
                {"id": "M.join", "status": "pending", "depends_on": ["M.left", "M.right"]},
            ] + [
                {"id": gid, "status": "conditional", "depends_on": ["M.root"]}
                for gid in audit.GUARDED_EMPIRICAL_MILESTONES
            ]
            deps.write_text(json.dumps({"schema_version": 1, "milestones": milestones}))
            summary, findings = audit.audit_dependency_dag(deps)
            self.assertEqual(findings, [])
            self.assertTrue(summary["dag_acyclic"])
            self.assertEqual(summary["edge_count"], 4 + len(audit.GUARDED_EMPIRICAL_MILESTONES))

    def test_milestone_entry_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deps = Path(tmp) / "entries.json"
            milestones: list[Any] = [
                "not-a-dict",
                {"id": "bad id!", "status": "complete", "requires": []},
                {"id": "M.ok", "status": "complete", "requires": []},
                {"id": "M.ok", "status": "complete", "requires": []},
                {"id": "M.badstatus", "status": "shipped", "requires": []},
                {"id": "M.badreq", "status": "planned", "requires": "M.ok"},
            ]
            deps.write_text(json.dumps({"schema_version": 1, "milestones": milestones}))
            _, findings = audit.audit_dependency_dag(deps, guarded_milestones=("M.missing",))
            codes = {f.code for f in findings}
            self.assertEqual(
                codes,
                {
                    "invalid_milestone_entry",
                    "invalid_milestone_id",
                    "duplicate_milestone_id",
                    "invalid_milestone_status",
                    "invalid_milestone_prerequisites",
                    "missing_guarded_milestone",
                },
            )

    def test_cycle_dangling_and_unauthorized_promotion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            deps = Path(tmp) / "cycle.json"
            milestones: list[dict[str, Any]] = [
                {"id": "M.a", "status": "in_progress", "requires": ["M.b"]},
                {"id": "M.b", "status": "in_progress", "requires": ["M.a"]},
                {"id": "M.dangling", "status": "planned", "requires": ["M.ghost"]},
                {"id": "T02.results", "status": "complete", "requires": []},
            ]
            deps.write_text(json.dumps({"schema_version": 1, "milestones": milestones}))
            summary, findings = audit.audit_dependency_dag(
                deps, guarded_milestones=("T02.results",)
            )
            self.assertFalse(summary["dag_acyclic"])
            self.assertEqual(summary["cyclic_or_blocked_milestones"], ["M.a", "M.b"])
            codes = {f.code for f in findings}
            self.assertEqual(
                codes,
                {
                    "dependency_cycle_detected",
                    "dangling_dependency_reference",
                    "unauthorized_empirical_promotion",
                },
            )


class TestRulesetValidator(unittest.TestCase):
    def test_real_main_policy_snapshot_passes(self) -> None:
        snapshot = (
            REPO_ROOT
            / "research"
            / "qualification"
            / "assurance-continuity-2026-12-11"
            / "main-policy-2026-12-13.json"
        )
        summary, findings = audit.audit_ruleset_file(snapshot)
        self.assertEqual(findings, [])
        self.assertTrue(summary["passed"])
        self.assertTrue(summary["solo_maintainer_lockout_safe"])
        self.assertEqual(summary["bypass_count"], 0)
        self.assertEqual(
            set(summary["observed_status_check_contexts"]),
            set(audit.REQUIRED_STATUS_CHECK_CONTEXTS),
        )

    def test_wrapped_ruleset_schema_variants_and_nonzero_bypass(self) -> None:
        base_rules = _make_valid_ruleset()["rules"]
        wrapped = {
            "ruleset": {
                "enforcement": "active",
                "bypass_actors": [{"actor_id": 1, "actor_type": "RepositoryRole"}],
                "rules": base_rules,
            }
        }
        cast(dict[str, Any], wrapped["ruleset"]["rules"][0]["parameters"])[
            "required_approving_review_count"
        ] = 1
        summary, findings = audit.audit_ruleset_payload(wrapped, source_label="wrapped")
        self.assertEqual(findings, [])
        self.assertTrue(summary["passed"])
        self.assertEqual(summary["bypass_count"], 1)

    def test_all_three_solo_maintainer_lockout_flags(self) -> None:
        flags: tuple[tuple[str, Any], ...] = (
            ("required_approving_review_count", 1),
            ("require_code_owner_review", True),
            ("require_last_push_approval", True),
        )
        for key, value in flags:
            payload = _make_valid_ruleset()
            cast(dict[str, Any], payload["rules"][0]["parameters"])[key] = value
            summary, findings = audit.audit_ruleset_payload(payload, source_label=key)
            self.assertFalse(summary["solo_maintainer_lockout_safe"])
            self.assertEqual([f.code for f in findings], ["solo_maintainer_lockout"])
            self.assertEqual(findings[0].subject, key)

    def test_missing_context_strict_disabled_thread_disabled_and_inactive(self) -> None:
        payload = _make_valid_ruleset()
        payload["enforcement"] = "disabled"
        payload["rules"][0]["parameters"]["required_review_thread_resolution"] = False
        payload["rules"][1]["parameters"]["strict_required_status_checks_policy"] = False
        payload["rules"][1]["parameters"]["required_status_checks"] = [
            {"context": "strict-verification", "integration_id": 15368},
            {"context": "privacy-and-secrets", "integration_id": 15368},
        ]
        summary, findings = audit.audit_ruleset_payload(payload, source_label="multi")
        self.assertFalse(summary["passed"])
        codes = {f.code for f in findings}
        self.assertEqual(
            codes,
            {
                "ruleset_not_active",
                "review_thread_resolution_disabled",
                "strict_status_checks_disabled",
                "missing_required_status_check",
            },
        )
        self.assertEqual(
            summary["missing_status_check_contexts"],
            ["dependency-review", "codecov/patch"],
        )

    def test_malformed_ruleset_structures_fail_closed(self) -> None:
        _, f_root = audit.audit_ruleset_payload(["not-a-dict"])
        self.assertEqual([f.code for f in f_root], ["malformed_ruleset_field"])

        _, f_enf = audit.audit_ruleset_payload(
            {"enforcement": 42, "bypass_actors": "bad", "rules": "bad"}
        )
        self.assertEqual(len(f_enf), 3)
        self.assertTrue(all(f.code == "malformed_ruleset_field" for f in f_enf))

        _, f_wrap_bad_actors = audit.audit_ruleset_payload(
            {"ruleset": {"bypass_actors": "bad"}, "effective_rules": [123]}
        )
        self.assertEqual(
            {f.subject for f in f_wrap_bad_actors},
            {"ruleset.bypass_actors", "effective_rules[0]"},
        )

        _, f_wrap_bad_count = audit.audit_ruleset_payload({"ruleset": {"bypass_count": True}})
        self.assertEqual(
            {f.subject for f in f_wrap_bad_count},
            {"ruleset.bypass_count", "rules"},
        )

        _, f_missing_bypass = audit.audit_ruleset_payload({"ruleset": {}, "rules": []})
        self.assertEqual(
            {f.code for f in f_missing_bypass},
            {
                "malformed_ruleset_field",
                "missing_pull_request_rule",
                "missing_required_status_checks_rule",
            },
        )

    def test_malformed_rule_parameter_fields(self) -> None:
        bad_params = {
            "bypass_actors": [],
            "rules": [
                {
                    "type": "pull_request",
                    "parameters": {
                        "required_approving_review_count": True,
                        "require_code_owner_review": "no",
                        "require_last_push_approval": 0,
                        "required_review_thread_resolution": "yes",
                    },
                },
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": "yes",
                        "required_status_checks": "not-a-list",
                    },
                },
            ],
        }
        _, findings = audit.audit_ruleset_payload(bad_params)
        self.assertEqual(len(findings), 6)
        self.assertTrue(all(f.code == "malformed_ruleset_field" for f in findings))

        bad_check_entries = _make_valid_ruleset()
        bad_check_entries["rules"][1]["parameters"]["required_status_checks"] = [
            "not-a-dict",
            {"context": ""},
            {"context": "strict-verification", "integration_id": True},
            {"context": "privacy-and-secrets", "integration_id": 0},
            {"context": "dependency-review", "integration_id": 15368},
        ]
        _, f_entries = audit.audit_ruleset_payload(bad_check_entries)
        self.assertEqual(
            {f.subject for f in f_entries},
            {
                "required_status_checks[0]",
                "required_status_checks[1].context",
                "required_status_checks[2].integration_id",
                "required_status_checks[3].integration_id",
            },
        )

    def test_multiple_pull_request_rules_aggregate_most_restrictive_lockout(self) -> None:
        flags: tuple[tuple[str, Any], ...] = (
            ("required_approving_review_count", 1),
            ("require_code_owner_review", True),
            ("require_last_push_approval", True),
        )
        for key, value in flags:
            base = _make_valid_ruleset()
            restrictive_pr = {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 0,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": True,
                    key: value,
                },
            }
            payload: dict[str, Any] = {
                "ruleset": {"enforcement": "active", "bypass_count": 0},
                "effective_rules": [
                    restrictive_pr,
                    *cast(list[dict[str, Any]], base["rules"]),
                ],
            }
            summary, findings = audit.audit_ruleset_payload(payload, source_label=f"multi-{key}")
            self.assertFalse(summary["solo_maintainer_lockout_safe"])
            self.assertFalse(summary["passed"])
            self.assertEqual(summary[key], value)
            self.assertEqual([f.code for f in findings], ["solo_maintainer_lockout"])
            self.assertEqual(findings[0].subject, key)

    def test_multiple_pull_request_rules_aggregate_thread_resolution_and_max_count(self) -> None:
        base = _make_valid_ruleset()
        rules = cast(list[dict[str, Any]], base["rules"])
        rules[0]["parameters"]["required_review_thread_resolution"] = True
        permissive_pr = {
            "type": "pull_request",
            "parameters": {
                "required_approving_review_count": 0,
                "require_code_owner_review": False,
                "require_last_push_approval": False,
                "required_review_thread_resolution": False,
            },
        }
        payload: dict[str, Any] = {
            "enforcement": "active",
            "bypass_actors": [],
            "effective_rules": [rules[0], permissive_pr, rules[1]],
        }
        summary, findings = audit.audit_ruleset_payload(payload, source_label="multi-thread")
        self.assertEqual(findings, [])
        self.assertTrue(summary["passed"])
        self.assertTrue(summary["solo_maintainer_lockout_safe"])
        self.assertTrue(summary["required_review_thread_resolution"])
        self.assertEqual(summary["required_approving_review_count"], 0)

        # Verify max() across multiple non-zero counts when bypass is non-empty.
        payload_with_bypass: dict[str, Any] = {
            "enforcement": "active",
            "bypass_actors": [{"actor_id": 1, "actor_type": "RepositoryRole"}],
            "effective_rules": [
                {
                    "type": "pull_request",
                    "parameters": {
                        "required_approving_review_count": 2,
                        "require_code_owner_review": False,
                        "require_last_push_approval": False,
                        "required_review_thread_resolution": False,
                    },
                },
                {
                    "type": "pull_request",
                    "parameters": {
                        "required_approving_review_count": 1,
                        "require_code_owner_review": True,
                        "require_last_push_approval": True,
                        "required_review_thread_resolution": True,
                    },
                },
                rules[1],
            ],
        }
        s2, f2 = audit.audit_ruleset_payload(payload_with_bypass, source_label="multi-max")
        self.assertEqual(f2, [])
        self.assertTrue(s2["passed"])
        self.assertTrue(s2["solo_maintainer_lockout_safe"])
        self.assertEqual(s2["required_approving_review_count"], 2)
        self.assertTrue(s2["require_code_owner_review"])
        self.assertTrue(s2["require_last_push_approval"])
        self.assertTrue(s2["required_review_thread_resolution"])

    def test_multiple_required_status_checks_rules_aggregate_union_and_strict(self) -> None:
        base = _make_valid_ruleset()
        pr_rule = cast(list[dict[str, Any]], base["rules"])[0]
        payload: dict[str, Any] = {
            "enforcement": "active",
            "bypass_actors": [],
            "effective_rules": [
                pr_rule,
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": True,
                        "required_status_checks": [
                            {"context": "strict-verification", "integration_id": 15368},
                            {"context": "privacy-and-secrets", "integration_id": 15368},
                        ],
                    },
                },
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": False,
                        "required_status_checks": [
                            {"context": "dependency-review", "integration_id": 15368},
                            {"context": "codecov/patch", "integration_id": 254},
                        ],
                    },
                },
            ],
        }
        summary, findings = audit.audit_ruleset_payload(payload, source_label="multi-rsc")
        self.assertEqual(findings, [])
        self.assertTrue(summary["passed"])
        self.assertTrue(summary["strict_required_status_checks_policy"])
        self.assertEqual(
            set(summary["observed_status_check_contexts"]),
            set(audit.REQUIRED_STATUS_CHECK_CONTEXTS),
        )
        self.assertEqual(summary["missing_status_check_contexts"], [])

    def test_status_check_provider_binding_drift_and_missing_id(self) -> None:
        wrong_ids = _make_valid_ruleset()
        wrong_ids["rules"][1]["parameters"]["required_status_checks"] = [
            {"context": ctx, "integration_id": 999999}
            for ctx in audit.REQUIRED_STATUS_CHECK_CONTEXTS
        ]
        s_wrong, f_wrong = audit.audit_ruleset_payload(wrong_ids, source_label="wrong-ids")
        self.assertFalse(s_wrong["passed"])
        self.assertEqual(
            set(s_wrong["mismatched_status_check_providers"]),
            set(audit.REQUIRED_STATUS_CHECK_CONTEXTS),
        )
        self.assertEqual(len(f_wrong), 4)
        self.assertTrue(all(f.code == "status_check_provider_mismatch" for f in f_wrong))

        missing_id = _make_valid_ruleset()
        missing_id["rules"][1]["parameters"]["required_status_checks"] = [
            {"context": "strict-verification", "integration_id": 15368},
            {"context": "privacy-and-secrets", "integration_id": 15368},
            {"context": "dependency-review", "integration_id": None},
            {"context": "codecov/patch"},
        ]
        s_miss, f_miss = audit.audit_ruleset_payload(missing_id, source_label="missing-id")
        self.assertFalse(s_miss["passed"])
        self.assertEqual(
            s_miss["mismatched_status_check_providers"],
            ["dependency-review", "codecov/patch"],
        )
        self.assertEqual(
            {f.subject for f in f_miss},
            {"dependency-review", "codecov/patch"},
        )
        self.assertTrue(all(f.code == "status_check_provider_mismatch" for f in f_miss))

        # Conflicting provider binding across multiple required_status_checks rules must fail.
        conflicting = _make_valid_ruleset()
        cast(list[dict[str, Any]], conflicting["rules"]).append(
            {
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": True,
                    "required_status_checks": [
                        {"context": "codecov/patch", "integration_id": 15368},
                    ],
                },
            }
        )
        s_conf, f_conf = audit.audit_ruleset_payload(conflicting, source_label="conflict-id")
        self.assertFalse(s_conf["passed"])
        self.assertEqual(s_conf["mismatched_status_check_providers"], ["codecov/patch"])
        self.assertEqual(s_conf["observed_status_check_providers"]["codecov/patch"], [254, 15368])
        self.assertEqual([f.code for f in f_conf], ["status_check_provider_mismatch"])

    def test_non_object_rule_parameters_fail_closed(self) -> None:
        base = _make_valid_ruleset()
        rules = cast(list[dict[str, Any]], base["rules"])
        payload: dict[str, Any] = {
            "enforcement": "active",
            "bypass_actors": [],
            "effective_rules": [
                rules[0],
                {"type": "pull_request", "parameters": None},
                rules[1],
                {"type": "required_status_checks", "parameters": "bad"},
            ],
        }
        summary, findings = audit.audit_ruleset_payload(payload, source_label="non-dict-params")
        self.assertFalse(summary["passed"])
        self.assertFalse(summary["solo_maintainer_lockout_safe"])
        self.assertEqual(
            {f.subject for f in findings},
            {"pull_request.parameters", "required_status_checks.parameters"},
        )
        self.assertTrue(all(f.code == "malformed_ruleset_field" for f in findings))

    def test_audit_ruleset_file_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _, f_missing = audit.audit_ruleset_file(tmp_path / "missing.json")
            self.assertEqual([f.code for f in f_missing], ["missing_ruleset_file"])

            dup = tmp_path / "dup.json"
            dup.write_text('{"a": 1, "a": 2}\n', encoding="utf-8")
            _, f_dup = audit.audit_ruleset_file(dup)
            self.assertEqual([f.code for f in f_dup], ["duplicate_json_key"])

            malformed = tmp_path / "malformed.json"
            malformed.write_text("{bad", encoding="utf-8")
            _, f_bad = audit.audit_ruleset_file(malformed)
            self.assertEqual([f.code for f in f_bad], ["malformed_ruleset_json"])


class TestCliAndControls(unittest.TestCase):
    def test_generated_command_replays_original_day_without_touching_history(self) -> None:
        for snapshot in (False, True):
            with self.subTest(snapshot=snapshot), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                repo = _make_clean_repo(base)
                first, replay = base / "first", base / "fresh results"
                rules = base / "current rules.json"
                rules.write_text(json.dumps(_make_valid_ruleset()), encoding="utf-8")
                receipt, code = audit.run_audit_repo(
                    repo, first, audit_date="2028-02-29", ruleset_json=rules if snapshot else None
                )
                self.assertEqual(code, 0)
                readme = (first / "README.md").read_text(encoding="utf-8")
                self.assertTrue(all(len(line) <= 80 for line in readme.splitlines()))
                command = readme.split("```sh\n")[1].split("```")[0]
                self.assertNotIn("--overwrite", command)
                self.assertNotIn("2026-12-15", command)
                self.assertNotIn(rules.name, command)
                args = shlex.split(command.replace("\\\n", " "))[2:]
                self.assertEqual(args[args.index("--audit-date") + 1], receipt["audit_date"])
                target = args.index("--out-dir") + 1
                self.assertTrue(args[target].startswith("${AUDIT_OUT:?"))
                args[target] = str(replay)
                self.assertEqual("--ruleset-json" in args, snapshot)
                if snapshot:
                    option = args.index("--ruleset-json") + 1
                    self.assertTrue(args[option].startswith("${RULESET_JSON:?"))
                    args[option] = str(rules)
                with contextlib.chdir(repo), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main(args), 0)
                for name in ("receipt.json", "review.json", "README.md"):
                    self.assertEqual((first / name).read_bytes(), (replay / name).read_bytes())

    def test_invalid_replay_day_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = _make_clean_repo(Path(tmp))
            for i, bad in enumerate(("2027-02-29", "20270101", "2027-01-01\n--overwrite")):
                out = Path(tmp, f"unused-{i}")
                with self.subTest(bad=bad), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(
                        audit.main(
                            [
                                "audit-repo",
                                "--repo-root",
                                str(repo),
                                "--audit-date",
                                bad,
                                "--out-dir",
                                str(out),
                            ]
                        ),
                        2,
                    )
                    self.assertFalse(out.exists())

    def test_audit_repo_cli_with_and_without_ruleset_and_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _make_clean_repo(tmp_path)
            ruleset_file = repo / "ruleset.json"
            ruleset_file.write_text(json.dumps(_make_valid_ruleset()), encoding="utf-8")
            out_dir = repo / "qual_out"

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(repo),
                        "--out-dir",
                        str(out_dir),
                        "--ruleset-json",
                        str(ruleset_file),
                    ]
                )
            self.assertEqual(code, 0)
            receipt_bytes = (out_dir / "receipt.json").read_bytes()
            receipt = json.loads(receipt_bytes.decode("utf-8"))
            review = json.loads((out_dir / "review.json").read_text(encoding="utf-8"))
            readme = (out_dir / "README.md").read_text(encoding="utf-8")

            self.assertEqual(receipt["source_revision"], "unknown")
            self.assertFalse(receipt["promotes_a01"])
            self.assertFalse(receipt["promotes_milestones"])
            self.assertEqual(
                review["receipt_binding"]["sha256"],
                hashlib.sha256(receipt_bytes).hexdigest(),
            )
            self.assertEqual(review["receipt_binding"]["path"], "qual_out/receipt.json")
            self.assertTrue(all(len(line) <= 80 for line in readme.splitlines()))

            # Refusal without --overwrite
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                refuse_code = audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(repo),
                        "--out-dir",
                        str(out_dir),
                    ]
                )
            self.assertEqual(refuse_code, 2)
            self.assertIn("--overwrite", stderr.getvalue())

            # Allowed with --overwrite and without ruleset
            stdout2 = io.StringIO()
            with contextlib.redirect_stdout(stdout2):
                overwrite_code = audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(repo),
                        "--out-dir",
                        str(out_dir),
                        "--source-revision",
                        "0" * 40,
                        "--overwrite",
                    ]
                )
            self.assertEqual(overwrite_code, 0)
            readme2 = (out_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("not supplied", readme2)

    def test_audit_repo_nonzero_exit_on_findings_and_external_outdir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _make_clean_repo(tmp_path)
            (repo / "SECURITY.md").unlink()
            bad_ruleset = tmp_path / "bad_ruleset.json"
            payload = _make_valid_ruleset()
            payload["rules"][0]["parameters"]["required_approving_review_count"] = 2
            bad_ruleset.write_text(json.dumps(payload), encoding="utf-8")
            ext_out = tmp_path / "external_out"

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = audit.main(
                    [
                        "audit-repo",
                        "--repo-root",
                        str(repo),
                        "--out-dir",
                        str(ext_out),
                        "--ruleset-json",
                        str(bad_ruleset),
                    ]
                )
            self.assertEqual(code, 1)
            review = json.loads((ext_out / "review.json").read_text(encoding="utf-8"))
            readme = (ext_out / "README.md").read_text(encoding="utf-8")
            self.assertEqual(review["receipt_binding"]["path"], "receipt.json")
            self.assertEqual(review["disposition"], "findings_recorded_without_relabeling")
            self.assertIn("## Recorded Findings", readme)

    def test_detect_source_revision_on_real_git_repo(self) -> None:
        rev = audit._detect_source_revision(REPO_ROOT, None)
        self.assertRegex(rev, r"^[0-9a-f]{40}$")

    def test_verify_controls_cli_and_overwrite_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "controls"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = audit.main(["verify-controls", "--out-dir", str(out_dir)])
            self.assertEqual(code, 0)
            report = json.loads((out_dir / "controls-receipt.json").read_text(encoding="utf-8"))
            self.assertTrue(report["all_passed"])
            self.assertEqual(report["controls_total"], 15)
            self.assertEqual(report["controls_passed"], 15)
            self.assertFalse(report["promotes_a01"])
            self.assertFalse(report["promotes_milestones"])

            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                refuse = audit.main(["verify-controls", "--out-dir", str(out_dir)])
            self.assertEqual(refuse, 2)

            stdout2 = io.StringIO()
            with contextlib.redirect_stdout(stdout2):
                overwrite = audit.main(
                    ["verify-controls", "--out-dir", str(out_dir), "--overwrite"]
                )
            self.assertEqual(overwrite, 0)


if __name__ == "__main__":
    unittest.main()
