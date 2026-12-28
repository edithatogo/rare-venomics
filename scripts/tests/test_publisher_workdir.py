"""Structural regression for the fixed publisher work-directory binding."""

import unittest
from pathlib import Path


class PublisherWorkdirTests(unittest.TestCase):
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
