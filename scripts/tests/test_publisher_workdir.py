"""Structural regression for the fixed publisher work-directory binding."""

import unittest
from pathlib import Path


class PublisherWorkdirTests(unittest.TestCase):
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
