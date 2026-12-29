"""Receive the same public fixture on both reference workflows."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
ROUTES = {
    "native-reference.yml": "reference",
    "performance-rust-qualification.yml": "enrichment-and-profiles",
}
READER = "scripts/qualify_reference_inputs.py"
INPUT = "$RUNNER_TEMP/atlas-reference-input"
VERIFY = "Verify unrelated technical fixture against existing input pins"


def workflow(name):
    path = ROOT / ".github/workflows" / name
    return yaml.load(path.read_text(), Loader=yaml.BaseLoader)


class NativeReferenceWorkflow(unittest.TestCase):
    def test_both_reference_jobs_check_the_same_originals_before_use(self):
        sources = {
            READER,
            "scripts/tests/test_qualify_reference_inputs.py",
            "scripts/acquisition_batch.py",
            "scripts/qualify_limma.py",
            "scripts/qualify_preprocessing.py",
            "research/contracts/sesame-hm450-raw-q-v1.json",
            "research/contracts/reactome-v98.json",
        }
        commands = []
        for name, job in ROUTES.items():
            run = workflow(name)
            events = run["on"]
            self.assertEqual(events["push"]["branches"], ["main"])
            for trigger in ("pull_request", "push"):
                self.assertFalse(sources.difference(events[trigger]["paths"]))
            steps = run["jobs"][job]["steps"]
            [position] = [i for i, step in enumerate(steps) if step.get("name") == VERIFY]
            check = steps[position]
            self.assertEqual(set(check), {"name", "run"})
            self.assertIn(f'python3 {READER} "{INPUT}"', check["run"])
            self.assertNotIn("urlopen", check["run"])
            commands.append(check["run"])
            self.assertIn(f'-v "{INPUT}:/input:ro"', steps[position + 1]["run"])
        self.assertEqual(*commands)

    def test_failed_check_stops_before_recording_the_revision(self):
        steps = workflow("native-reference.yml")["jobs"]["reference"]["steps"]
        [script] = [step["run"] for step in steps if step.get("name") == VERIFY]
        self.assertIn(f'python3 {READER} "{INPUT}"', script)
        self.assertNotIn("urlopen", script)
        for status in (17, 0):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                reader = work / READER
                reader.parent.mkdir()
                reader.write_text(
                    "import sys\n"
                    "from pathlib import Path\n"
                    "assert len(sys.argv) == 2\n"
                    "Path(sys.argv[1]).mkdir()\n"
                    f"raise SystemExit({status})\n"
                )
                base = work / "temporary inputs"
                base.mkdir()
                revision = "b" * 40
                result = subprocess.run(
                    ["bash", "-c", script],
                    cwd=work,
                    env={
                        "PATH": os.environ["PATH"],
                        "RUNNER_TEMP": str(base),
                        "GITHUB_SHA": revision,
                    },
                    check=False,
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertTrue((base / "atlas-reference-input").is_dir())
                source = work / "artifacts/reference-qualification/source-revision.txt"
                if status:
                    self.assertFalse(source.exists())
                else:
                    self.assertEqual(source.read_bytes(), (revision + "\n").encode())
