"""Structural regression for the fixed publisher work-directory binding."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


class PublisherWorkdirTests(unittest.TestCase):
    def test_pipeline_rechecks_latest_strict_before_preparing_inputs(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        jobs = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["jobs"]
        pipeline = jobs["hosted-pipeline"]
        self.assertEqual(pipeline["needs"], "strict-gate")
        checkout, installer, gate, prepare, *_ = pipeline["steps"]
        self.assertEqual(checkout["with"]["ref"], "${{ github.sha }}")
        self.assertTrue(installer["uses"].startswith("astral-sh/setup-uv@"))
        self.assertEqual(prepare["id"], "environment")
        self.assertEqual(gate["id"], "gate")
        self.assertEqual(gate["timeout-minutes"], "3")
        self.assertNotIn("continue-on-error", gate)
        self.assertNotIn("if", gate)
        self.assertEqual(gate["env"]["GH_TOKEN"], "${{ github.token }}")
        self.assertNotIn("HF_OIDC_RESOURCE", gate["env"])
        self.assertEqual(pipeline["env"]["SOURCE_REVISION"], "${{ github.sha }}")
        script = gate["run"]
        self.assertIn("set -euo pipefail", script)
        self.assertNotIn("gh api", script)
        # Exercise the actual shell boundary without a token or network access.
        stub = 'uv() { printf "%s\\n" "$@" > "$PIPELINE_WORK/args"; return "$RESULT"; }\n'
        for status in (0, 1):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temp:
                revision = "1" * 40
                result = subprocess.run(
                    ["bash", "-eo", "pipefail", "-c", stub + script],
                    cwd=temp,
                    env={"PIPELINE_WORK": temp, "SOURCE_REVISION": revision, "RESULT": str(status)},
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, status)
                self.assertEqual(
                    (Path(temp) / "args").read_text().splitlines(),
                    [
                        "run",
                        "--no-project",
                        "--python",
                        "3.15.2",
                        "python",
                        "scripts/publisher_strict_gate.py",
                        "--source-revision",
                        revision,
                        "--receipt",
                        f"{temp}/receipts/bronze-strict-gate.json",
                    ],
                )

    def test_serial_publication_reserves_time_to_inventory_and_reconcile(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        job = path.read_text().split("\n  hosted-pipeline:\n")[1].split("\n  hosted-v01:\n")[0]
        header, *steps = job.split("\n      - ")
        self.assertIn("\n    timeout-minutes: 120\n", header)
        self.assertNotIn("strategy:", header)
        [upload] = [s for s in steps if "id: inputs\n" in s]
        self.assertIn("timeout-minutes: 90\n", upload)
        self.assertIn("continue-on-error: true", upload)
        self.assertIn("set -euo pipefail", upload)
        self.assertIn("current=$(timeout --kill-after=5s 60s git ls-remote --exit-code", upload)
        self.assertIn('test "$current" = "$SOURCE_REVISION"', upload)
        # Fail the process before the runner can cancel the rest of the job.
        self.assertIn(
            "exec timeout --kill-after=30s 87m uv run --project tools/hf-release "
            "--frozen python tools/hf-release/pipeline.py publish-inputs",
            upload,
        )
        self.assertLess(upload.index('test "$current"'), upload.index("exec timeout"))
        [inventory] = [s for s in steps if "id: inventory\n" in s]
        self.assertIn("timeout-minutes: 15\n", inventory)
        self.assertNotIn("continue-on-error", inventory)
        for step_id in ("bronze", "bronze_artifact"):
            [retained] = [s for s in steps if f"id: {step_id}\n" in s]
            self.assertIn("if: always() && steps.environment.outcome == 'success'", retained)
        self.assertLess(job.index("id: inputs"), job.index("id: inventory"))
        self.assertLess(job.index("id: inventory"), job.index("id: bronze_artifact"))
        self.assertIn("steps.inputs.outcome == 'failure'", job)

    def test_pipeline_steps_use_explicit_runner_local_workdir(self):
        path = Path(__file__).resolve().parents[2] / ".github/workflows/publish-hf.yml"
        workflow = path.read_text(encoding="utf-8")
        job = workflow.split("\n  hosted-pipeline:\n", 1)[1]
        job = job.split("\n  hosted-v01:\n", 1)[0]
        steps = job.split("\n      - ")[1:]
        consumers = [step for step in steps if "PIPELINE_WORK" in step]
        binding = "\n          PIPELINE_WORK: ${{ runner.temp }}/atlas-pipeline\n"
        # Include the fixed synthetic replay preservation step.
        self.assertEqual(len(consumers), 9)
        self.assertNotIn("$GITHUB_ENV", job)
        for step in consumers:
            with self.subTest(step=step.splitlines()[0]):
                self.assertIn(binding, step)


if __name__ == "__main__":
    unittest.main()
