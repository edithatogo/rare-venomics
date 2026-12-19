"""Exercise the actual discovery shell with local GitHub API responses."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

WORKFLOW = (
    Path(__file__).resolve().parents[2] / ".github/workflows/medallion-graphrag-orchestrator.yml"
)
TARGET = "research/registries/discovery-intake-latest.json"
BRANCH = "chore/discovery-intake-latest"
FRESH_BRANCH = "chore/discovery-intake-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
MAIN_REPORT = '{"sources": 1}\n'
NEW_REPORT = '{"sources": 2}\n'

# No remote requests: model GitHub's reference/content boundaries, execute the
# actual jq filters, and retain every attempted write. Discovery is not rerun.
CLI_FIXTURE = r"""
import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

state_path = Path(os.environ["INTAKE_TEST_STATE"])
state = json.loads(state_path.read_text())
args = sys.argv[1:]
assert args[0] == "api"
assert "--slurp" not in args or "--jq" not in args, "gh rejects --slurp with --jq"
method = args[args.index("-X") + 1] if "-X" in args else "GET"
endpoint = next(arg for arg in args if arg.startswith("repos/"))
fields = dict(args[i + 1].split("=", 1) for i, arg in enumerate(args)
              if arg in ("-f", "-F"))
state["calls"].append({"method": method, "endpoint": endpoint, "fields": fields})

def save():
    state_path.write_text(json.dumps(state))

def blob_sha(content):
    data = content.encode()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data,
                        usedforsecurity=False).hexdigest()

def fail(code):
    save()
    sys.stderr.write(f"gh: fixture request failed (HTTP {code})\n")
    raise SystemExit(1)

def check(kind):
    if state["failure"] == kind:
        fail(state["error_code"])

payload = {}
branches = state["branches"]
prefix = "repos/fixture/discovery/"
assert endpoint.startswith(prefix)
if method == "GET" and endpoint == prefix + "git/ref/heads/main":
    check("main")
    payload = {"object": {"sha": state["main_head"]}}
elif method == "GET" and "/pulls?" in endpoint:
    check("pulls")
    if "&head=fixture:" in endpoint:
        branch = endpoint.split("&head=fixture:", 1)[1]
        pr = branches.get(branch, {}).get("pr")
        payload = [{"number": pr}] if pr else []
    else:
        assert endpoint == prefix + "pulls?state=open&base=main&per_page=100"
        assert "--paginate" in args and "--slurp" not in args
        open_prs = [
            {"number": value["pr"], "head": {
                "ref": name, "repo": {"full_name": value.get("repo", "fixture/discovery")}
            }}
            for name, value in branches.items() if value.get("pr")
        ]
        payload = [open_prs[:1], open_prs[1:]]
elif method == "GET" and "/git/matching-refs/heads/" in endpoint:
    check("branch")
    branch = endpoint.split("/git/matching-refs/heads/", 1)[1]
    payload = [
        {"ref": "refs/heads/" + name, "object": {"sha": value["head"]}}
        for name, value in branches.items() if name.startswith(branch)
    ]
elif method == "GET" and "/compare/" in endpoint:
    check("compare")
    base, head = endpoint.split("/compare/", 1)[1].split("...", 1)
    assert base == "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    candidate = next(value for value in branches.values() if value["head"] == head)
    payload = candidate["comparison"]
elif method == "GET" and "/contents/" in endpoint:
    check("contents")
    assert endpoint.startswith(prefix + "contents/research/registries?ref=")
    branch = endpoint.split("?ref=", 1)[1]
    if branch not in branches:
        fail(404)
    report = branches[branch]["report"]
    payload = [] if report is None else [
        {"name": "discovery-intake-latest.json", "type": "file", "sha": blob_sha(report)}
    ]
elif method == "POST" and endpoint == prefix + "git/refs":
    check("create_branch")
    branch = fields["ref"].removeprefix("refs/heads/")
    assert fields["sha"] == "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    if branch in branches:
        fail(422)
    branches[branch] = {
        "head": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "report": state["main"], "pr": None,
        "comparison": {"status": "identical", "files": []},
    }
elif method == "PUT" and endpoint == prefix + "contents/" + state["target"]:
    check("write")
    candidate = branches[fields["branch"]]
    report = candidate["report"]
    expected_sha = blob_sha(report) if report is not None else None
    if fields.get("sha") != expected_sha:
        fail(409)
    candidate.update(report=base64.b64decode(fields["content"]).decode(), head="updated-head")
    candidate["comparison"] = {
        "status": "ahead", "files": [{"filename": state["target"], "status": "modified"}],
    }
elif method == "POST" and endpoint == prefix + "pulls":
    check("create_pr")
    candidate = branches[fields["head"]]
    assert fields["base"] == "main"
    if candidate["pr"]:
        fail(422)
    candidate["pr"] = 42
else:
    raise AssertionError(f"Unexpected fixture API call (no ref resets allowed): {args}")
save()
if "--jq" in args:
    result = subprocess.run(
        ["jq", "-r", args[args.index("--jq") + 1]],
        input=json.dumps(payload), text=True, capture_output=True, check=True,
    )
    sys.stdout.write(result.stdout)
else:
    for page in payload if "--paginate" in args else [payload]:
        print(json.dumps(page))
"""


@unittest.skipUnless(sys.platform == "linux", "Intake uses the Ubuntu Actions shell")
class DiscoveryAutoPr(unittest.TestCase):
    def exercise(
        self,
        *,
        main=MAIN_REPORT,
        pending=NEW_REPORT,
        generated=NEW_REPORT,
        open_pr=True,
        main_head="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        comparison=None,
        fresh=None,
        failure="",
        error_code=503,
        initial_state=None,
    ):
        for tool in ("git", "bash", "base64", "cmp", "jq"):
            self.assertIsNotNone(shutil.which(tool), f"Workflow test requires {tool}")
        workflow = WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split("      - name: Open PR for the verified report when changed", 1)[1]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1].split("\n  silver:", 1)[0])
        state = initial_state or {
            "main": main,
            "main_head": main_head,
            "target": TARGET,
            "branches": {},
        }
        if initial_state is None:
            if pending is not None:
                state["branches"][BRANCH] = {
                    "head": "pending-head",
                    "report": pending,
                    "pr": 17 if open_pr else None,
                    "comparison": comparison
                    or {"status": "ahead", "files": [{"filename": TARGET, "status": "modified"}]},
                }
            if fresh is not None:
                state["branches"][FRESH_BRANCH] = fresh
        state.update(failure=failure, error_code=error_code, calls=[])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            state_path = root / "state.json"
            state_path.write_text(json.dumps(state), encoding="utf-8")
            if state["main"] is not None:
                target = root / TARGET
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(state["main"], encoding="utf-8")
            report = root / "artifacts/medallion/discovery-intake-report.json"
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(generated, encoding="utf-8")
            executable = bin_dir / "gh"
            executable.write_text(f"#!{sys.executable}\n" + CLI_FIXTURE, encoding="utf-8")
            executable.chmod(0o755)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
            env.update(
                PATH=str(bin_dir) + os.pathsep + env["PATH"],
                INTAKE_TEST_STATE=str(state_path),
                REPO="fixture/discovery",
                BASE_SHA="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                GH_TOKEN="",
                GIT_CONFIG_GLOBAL=os.devnull,
                GIT_CONFIG_SYSTEM=os.devnull,
            )
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
            )
            return result, json.loads(state_path.read_text(encoding="utf-8"))

    def mutations(self, state):
        return [call for call in state["calls"] if call["method"] != "GET"]

    def test_unchanged_pending_report_preserves_candidate(self):
        result, state = self.exercise()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.mutations(state), [])
        self.assertEqual(state["branches"][BRANCH]["head"], "pending-head")
        self.assertEqual(state["branches"][BRANCH]["pr"], 17)

    def test_changed_pending_report_updates_without_reset_or_duplicate_pr(self):
        for generated in (MAIN_REPORT, '{"sources": 3}\n'):
            with self.subTest(generated=generated):
                result, state = self.exercise(generated=generated)
                self.assertEqual(result.returncode, 0, result.stderr)
                writes = self.mutations(state)
                self.assertEqual([call["method"] for call in writes], ["PUT"])
                self.assertIn("sha", writes[0]["fields"])
                self.assertEqual(state["branches"][BRANCH]["report"], generated)
                self.assertEqual(state["branches"][BRANCH]["pr"], 17)

    def test_read_errors_stop_before_mutating(self):
        for failure in ("main", "pulls", "contents", "branch", "compare"):
            for error_code in (403, 404, 503):
                with self.subTest(failure=failure, error_code=error_code):
                    result, state = self.exercise(
                        open_pr=failure not in ("branch", "compare"),
                        failure=failure,
                        error_code=error_code,
                    )
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertEqual(self.mutations(state), [])
                    self.assertEqual(state["branches"][BRANCH]["head"], "pending-head")

    def test_stale_main_stops_before_mutating(self):
        result, state = self.exercise(main_head="new-main-head")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.mutations(state), [])

    def test_no_pending_pr_and_unchanged_main_is_noop(self):
        result, state = self.exercise(pending=None, open_pr=False, generated=MAIN_REPORT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.mutations(state), [])
        self.assertEqual(state["branches"], {})

    def test_first_changed_report_creates_one_branch_file_and_pr(self):
        for main in (None, MAIN_REPORT):
            with self.subTest(main=main):
                result, state = self.exercise(main=main, pending=None, open_pr=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [call["method"] for call in self.mutations(state)], ["POST", "PUT", "POST"]
                )
                self.assertEqual(state["branches"][BRANCH]["report"], NEW_REPORT)
                self.assertEqual(state["branches"][BRANCH]["pr"], 42)

    def test_orphan_report_commit_is_reused_without_rewrite(self):
        result, state = self.exercise(open_pr=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["method"] for call in self.mutations(state)], ["POST"])
        self.assertEqual(state["branches"][BRANCH]["head"], "pending-head")
        self.assertEqual(state["branches"][BRANCH]["pr"], 42)

    def test_old_or_foreign_orphan_uses_fresh_branch_without_reset(self):
        for comparison in (
            {"status": "diverged", "files": [{"filename": TARGET, "status": "modified"}]},
            {"status": "ahead", "files": [{"filename": "other.py", "status": "modified"}]},
            {"status": "ahead", "files": [{"filename": TARGET, "status": "renamed"}]},
        ):
            with self.subTest(comparison=comparison):
                result, state = self.exercise(open_pr=False, comparison=comparison)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [call["method"] for call in self.mutations(state)], ["POST", "PUT", "POST"]
                )
                self.assertEqual(state["branches"][BRANCH]["head"], "pending-head")
                self.assertIsNone(state["branches"][BRANCH]["pr"])
                self.assertEqual(state["branches"][FRESH_BRANCH]["report"], NEW_REPORT)
                self.assertEqual(state["branches"][FRESH_BRANCH]["pr"], 42)

    def test_fresh_orphan_or_open_pr_is_reused(self):
        for pr in (None, 17):
            with self.subTest(pr=pr):
                fresh = {
                    "head": "fresh-head",
                    "report": NEW_REPORT,
                    "pr": pr,
                    "comparison": {
                        "status": "ahead",
                        "files": [{"filename": TARGET, "status": "modified"}],
                    },
                }
                result, state = self.exercise(
                    open_pr=False,
                    comparison={"status": "diverged", "files": []},
                    fresh=fresh,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                expected = ["POST"] if pr is None else []
                self.assertEqual([call["method"] for call in self.mutations(state)], expected)
                self.assertEqual(state["branches"][FRESH_BRANCH]["head"], "fresh-head")
                self.assertEqual(state["branches"][FRESH_BRANCH]["pr"], pr or 42)

    def test_foreign_fresh_branch_is_not_overwritten(self):
        fresh = {
            "head": "foreign-head",
            "report": NEW_REPORT,
            "pr": None,
            "comparison": {
                "status": "ahead",
                "files": [{"filename": "other.py", "status": "added"}],
            },
        }
        result, state = self.exercise(
            open_pr=False,
            comparison={"status": "diverged", "files": []},
            fresh=fresh,
        )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.mutations(state), [])
        self.assertEqual(state["branches"][FRESH_BRANCH]["head"], "foreign-head")

    def test_failed_pr_creation_recovers_the_written_commit(self):
        result, state = self.exercise(pending=None, open_pr=False, failure="create_pr")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(state["branches"][BRANCH]["report"], NEW_REPORT)
        self.assertIsNone(state["branches"][BRANCH]["pr"])
        result, received = self.exercise(initial_state=state)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["method"] for call in self.mutations(received)], ["POST"])
        self.assertEqual(received["branches"][BRANCH]["head"], "updated-head")
        self.assertEqual(received["branches"][BRANCH]["pr"], 42)

    def test_previous_source_qualified_pr_is_reused_across_main_advances(self):
        old_branch = "chore/discovery-intake-" + "b" * 40
        candidate = {"head": "old-head", "report": NEW_REPORT, "pr": 17}
        state = {
            "main": MAIN_REPORT,
            "main_head": "a" * 40,
            "target": TARGET,
            "branches": {
                "chore/discovery-intake-unrelated": dict(candidate, pr=18),
                old_branch: candidate,
                BRANCH: dict(candidate, pr=19, repo="another/repository"),
            },
        }
        result, received = self.exercise(initial_state=state, generated=MAIN_REPORT)
        self.assertEqual(result.returncode, 0, result.stderr)
        writes = self.mutations(received)
        self.assertEqual([call["method"] for call in writes], ["PUT"])
        self.assertEqual(writes[0]["fields"]["branch"], old_branch)
        self.assertEqual(received["branches"][old_branch]["pr"], 17)
        self.assertNotIn(FRESH_BRANCH, received["branches"])

    def test_multiple_pending_intake_prs_require_reconciliation(self):
        fresh = {"head": "fresh-head", "report": NEW_REPORT, "pr": 18}
        result, state = self.exercise(fresh=fresh)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.mutations(state), [])
        self.assertIn("Multiple intake PRs", result.stderr)

    def test_failed_initial_file_write_recovers_existing_empty_branch(self):
        result, state = self.exercise(main=None, pending=None, open_pr=False, failure="write")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIsNone(state["branches"][BRANCH]["report"])
        result, received = self.exercise(initial_state=state)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["method"] for call in self.mutations(received)], ["PUT", "POST"])
        self.assertEqual(received["branches"][BRANCH]["report"], NEW_REPORT)
        self.assertEqual(received["branches"][BRANCH]["pr"], 42)


if __name__ == "__main__":
    unittest.main()
