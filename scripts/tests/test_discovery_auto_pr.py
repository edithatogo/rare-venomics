"""Exercise discovery intake reruns through the actual workflow shell."""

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
MAIN_REPORT = '{"sources": 1}\n'
NEW_REPORT = '{"sources": 2}\n'

# These executables never contact GitHub or run discovery. They model only the
# existing CLI boundary and record every attempted mutation made by the shell.
CLI_FIXTURE = """\
import base64
import hashlib
import json
import os
import sys
import textwrap
from pathlib import Path

state_path = Path(os.environ["INTAKE_TEST_STATE"])
state = json.loads(state_path.read_text())
args = sys.argv[1:]

def save():
    state_path.write_text(json.dumps(state))

def blob_sha(content):
    data = content.encode()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\\0" + data,
                        usedforsecurity=False).hexdigest()

def fail(code):
    save()
    sys.stderr.write(f"gh: fixture request failed (HTTP {code})\\n")
    raise SystemExit(1)

if Path(sys.argv[0]).name == "uv":
    assert "discovery-report" in args
    output = Path(args[args.index("--out") + 1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(state["generated"])
    raise SystemExit(0)

assert args[0] == "api"
method = args[args.index("-X") + 1] if "-X" in args else "GET"
endpoint = next(arg for arg in args if arg.startswith("repos/"))
fields = dict(args[i + 1].split("=", 1) for i, arg in enumerate(args)
              if arg in ("-f", "-F"))
state["calls"].append({"method": method, "endpoint": endpoint, "fields": fields})
save()
if method == "GET" and "/pulls?" in endpoint:
    assert endpoint == (
        "repos/fixture/discovery/pulls?state=open&head=fixture:chore/discovery-intake-latest"
    ), "Expected the open intake PR query"
    if state["failure"] == "pulls":
        fail(state["error_code"])
    print(state["pr"] or "")
elif method == "GET" and "/contents/" in endpoint:
    assert endpoint == (
        "repos/fixture/discovery/contents/research/registries/discovery-intake-latest.json"
        "?ref=chore/discovery-intake-latest"
    ), "Expected the pending intake branch report"
    if state["failure"] == "contents":
        fail(state["error_code"])
    if state["report"] is None:
        fail(404)
    projection = args[args.index("--jq") + 1]
    if projection == ".sha":
        print(blob_sha(state["report"]))
    elif projection == ".content":
        encoded = base64.b64encode(state["report"].encode()).decode()
        print("\\n".join(textwrap.wrap(encoded, 60)) + "\\n")
    else:
        raise AssertionError(f"Unexpected contents projection: {projection}")
elif method == "POST" and endpoint.endswith("/git/refs"):
    if state["branch"]:
        fail(422)
    state.update(branch=True, head="base-head", report=state["main"])
elif method == "PATCH" and "/git/refs/heads/" in endpoint:
    state.update(head="base-head", report=state["main"])
elif method == "PUT" and "/contents/" in endpoint:
    expected_sha = blob_sha(state["report"]) if state["report"] is not None else None
    if fields.get("sha") != expected_sha:
        fail(409)
    state.update(report=base64.b64decode(fields["content"]).decode(), head="updated-head")
elif method == "POST" and endpoint.endswith("/pulls"):
    assert not state["pr"], "Duplicate intake PR"
    state["pr"] = 42
else:
    raise AssertionError(f"Unexpected fixture API call: {args}")
save()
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
        failure="",
        error_code=503,
    ):
        for tool in ("git", "bash", "base64", "cmp"):
            self.assertIsNotNone(shutil.which(tool), f"Workflow test requires {tool}")
        workflow = WORKFLOW.read_text(encoding="utf-8")
        step = workflow.split(
            "      - name: Generate discovery report and open PR when changed", 1
        )[1]
        script = textwrap.dedent(step.split("        run: |\n", 1)[1].split("\n  silver:", 1)[0])
        state = {
            "main": main,
            "report": pending,
            "generated": generated,
            "branch": pending is not None,
            "head": "pending-head" if pending is not None else None,
            "pr": 17 if open_pr else None,
            "failure": failure,
            "error_code": error_code,
            "calls": [],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            state_path = root / "state.json"
            state_path.write_text(json.dumps(state), encoding="utf-8")
            if main is not None:
                target = root / TARGET
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(main, encoding="utf-8")
            for tool in ("gh", "uv"):
                executable = bin_dir / tool
                executable.write_text(f"#!{sys.executable}\n" + CLI_FIXTURE, encoding="utf-8")
                executable.chmod(0o755)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
            env.update(
                PATH=str(bin_dir) + os.pathsep + env["PATH"],
                INTAKE_TEST_STATE=str(state_path),
                REPO="fixture/discovery",
                BASE_SHA="base-head",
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
        self.assertEqual(state["head"], "pending-head")
        self.assertEqual(state["report"], NEW_REPORT)
        self.assertEqual(state["pr"], 17)

    def test_changed_pending_report_updates_without_reset_or_duplicate_pr(self):
        for generated in (MAIN_REPORT, '{"sources": 3}\n'):
            with self.subTest(generated=generated):
                result, state = self.exercise(generated=generated)
                self.assertEqual(result.returncode, 0, result.stderr)
                writes = self.mutations(state)
                self.assertEqual([call["method"] for call in writes], ["PUT"])
                self.assertIn("sha", writes[0]["fields"])
                self.assertEqual(state["report"], generated)
                self.assertEqual(state["pr"], 17)

    def test_pending_read_errors_stop_before_mutating(self):
        for failure in ("pulls", "contents"):
            for error_code in (403, 404, 503):
                with self.subTest(failure=failure, error_code=error_code):
                    result, state = self.exercise(failure=failure, error_code=error_code)
                    self.assertNotEqual(result.returncode, 0, result.stdout)
                    self.assertEqual(self.mutations(state), [])
                    self.assertEqual(state["head"], "pending-head")

    def test_no_pending_pr_and_unchanged_main_is_noop(self):
        result, state = self.exercise(pending=None, open_pr=False, generated=MAIN_REPORT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.mutations(state), [])
        self.assertIsNone(state["pr"])

    def test_first_changed_report_creates_one_branch_file_and_pr(self):
        for main in (None, MAIN_REPORT):
            with self.subTest(main=main):
                result, state = self.exercise(main=main, pending=None, open_pr=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [call["method"] for call in self.mutations(state)], ["POST", "PUT", "POST"]
                )
                self.assertEqual(state["report"], NEW_REPORT)
                self.assertEqual(state["pr"], 42)

    def test_orphan_branch_still_gets_intake_pr(self):
        result, state = self.exercise(open_pr=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(state["report"], NEW_REPORT)
        self.assertEqual(state["pr"], 42)
        self.assertEqual(
            sum(call["endpoint"].endswith("/pulls") for call in self.mutations(state)), 1
        )


if __name__ == "__main__":
    unittest.main()
