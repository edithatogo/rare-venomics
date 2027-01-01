"""Check the manual Colab preflight against its received source and six offline suites."""

import json
import os
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RECEIPT = ROOT / "research/qualification/colab-r-qualification-2026-12-11.json"
WORKFLOW = ROOT / ".github/workflows/colab-qualification-preflight.yml"
SUITES = (
    "test_colab_ci.py",
    "test_public_lifecycle.py",
    "test_colab_resources.py",
    "test_colab_r_environment.py",
    "test_colab_r_qualification.py",
    "test_cpu_qualification.py",
)


class ColabPreflight(unittest.TestCase):
    def setUp(self):
        self.producer = json.loads(RECEIPT.read_bytes())["producer"]
        self.workflow = yaml.load(WORKFLOW.read_bytes(), Loader=yaml.BaseLoader)
        self.job = self.workflow["jobs"]["preflight"]

    def test_manual_gate_and_reviewed_source(self):
        self.assertEqual(self.workflow["on"], {"workflow_dispatch": ""})
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertEqual(
            self.workflow["concurrency"],
            {
                "group": "optional-colab-qualification-preflight",
                "cancel-in-progress": "false",
            },
        )
        self.assertEqual(set(self.workflow["jobs"]), {"preflight"})
        self.assertEqual(self.job["timeout-minutes"], "8")
        self.assertEqual(self.job["runs-on"], "ubuntu-24.04")
        self.assertEqual(
            " ".join(self.job["if"].split()),
            "github.repository_id == '1467227964' && "
            "github.repository == 'edithatogo/rare-venomics' && "
            "github.ref == 'refs/heads/main' && "
            "github.event_name == 'workflow_dispatch' && "
            "github.run_attempt == 1 && vars.COLAB_PREFLIGHT_ENABLED == 'true'",
        )
        checkout, setup, replay = self.job["steps"]
        self.assertRegex(checkout["uses"], r"^actions/checkout@[0-9a-f]{40}$")
        self.assertRegex(setup["uses"], r"^actions/setup-python@[0-9a-f]{40}$")
        self.assertEqual(
            checkout["with"],
            {
                "repository": "Liquid4All/liquid-finetune",
                "ref": self.producer["merged_commit"],
                "path": replay["working-directory"],
                "persist-credentials": "false",
                "submodules": "false",
                "fetch-depth": "1",
            },
        )

    def test_failed_checkout_checks_or_suites_stop_the_replay(self):
        # Exercise the actual workflow shell. A failed Git command can still
        # print the expected value. Replace the test runner with a recorder.
        stubs = r"""
        git() {
            case "$*" in
                "rev-parse HEAD"|"rev-parse --verify HEAD") echo "$COMMIT_OUT"; return "$COMMIT_RC" ;;
                "rev-parse --verify HEAD^{tree}") echo "$TREE_OUT"; return "$TREE_RC" ;;
                "status --porcelain=v1 --untracked-files=all") echo "$STATUS_OUT"; return "$STATUS_RC" ;;
                *) return 97 ;;
            esac
        }
        python() { [[ "$*" == --version ]]; }
        env() {
            printf 'suite %s\n' "$*"
            if [[ -n "$FAIL_SUITE" && "$*" == *"fork-qualification/$FAIL_SUITE -v" ]]; then
                return 42
            fi
        }
        """
        good = {
            "PATH": os.environ["PATH"],
            "RUNNER_TEMP": "/tmp/isolated",
            "COMMIT_OUT": self.producer["merged_commit"],
            "TREE_OUT": self.producer["merged_tree"],
            "STATUS_OUT": "",
            "COMMIT_RC": "0",
            "TREE_RC": "0",
            "STATUS_RC": "0",
            "FAIL_SUITE": "",
        }
        expected = [
            "suite -i PATH=" + good["PATH"] + " HOME=/tmp/isolated TMPDIR=/tmp/isolated "
            "PYTHONNOUSERSITE=1 timeout --kill-after=10s 180s python -B fork-qualification/"
            + suite
            + " -v"
            for suite in SUITES
        ]
        for change in (
            {},
            {"COMMIT_OUT": "f" * 40},
            {"TREE_OUT": "e" * 40},
            {"STATUS_OUT": " M fork-qualification/test_colab_ci.py"},
            {"STATUS_OUT": "?? fork-qualification/shadow.py"},
            {"COMMIT_RC": "1"},
            {"TREE_RC": "1"},
            {"STATUS_RC": "1"},
            *({"FAIL_SUITE": suite} for suite in SUITES),
        ):
            with self.subTest(change=change):
                result = subprocess.run(
                    ["bash", "-c", stubs + self.job["steps"][-1]["run"]],
                    env={**good, **change},
                    text=True,
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode == 0, not change)
                seen = [line for line in result.stdout.splitlines() if line.startswith("suite ")]
                if "FAIL_SUITE" in change:
                    self.assertEqual(result.returncode, 42)
                    self.assertEqual(seen, expected[: SUITES.index(change["FAIL_SUITE"]) + 1])
                else:
                    self.assertEqual(seen, [] if change else expected)
