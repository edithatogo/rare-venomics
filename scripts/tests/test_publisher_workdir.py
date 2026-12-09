"""Structural regression for the fixed publisher work-directory binding."""

import unittest
from pathlib import Path


class PublisherWorkdirTests(unittest.TestCase):
    def test_pipeline_steps_use_explicit_runner_local_workdir(self):
        workflow = (
            Path(__file__).resolve().parents[2]
            / ".github/workflows/publish-hf.yml"
        ).read_text(encoding="utf-8")
        job = workflow.split("\n  hosted-pipeline:\n", 1)[1].split(
            "\n  hosted-v01:\n", 1
        )[0]
        consumers = [
            step
            for step in job.split("\n      - ")[1:]
            if "PIPELINE_WORK" in step
        ]
        self.assertEqual(len(consumers), 8)
        self.assertNotIn("$GITHUB_ENV", job)
        for step in consumers:
            with self.subTest(step=step.splitlines()[0]):
                self.assertIn(
                    "\n          PIPELINE_WORK: ${{ runner.temp }}/atlas-pipeline\n",
                    step,
                )


if __name__ == "__main__":
    unittest.main()
