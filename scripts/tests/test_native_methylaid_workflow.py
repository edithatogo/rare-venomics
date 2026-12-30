"""Check the public array comparator's package installation in a fresh R process."""

import unittest

from test_native_reference_workflow import check_installer, workflow


class NativeMethylAidWorkflow(unittest.TestCase):
    def test_array_install_precedes_all_consumers(self):
        name = "native-methylaid-qc.yml"
        run = workflow(name)
        for event in ("pull_request", "push"):
            self.assertIn(
                "scripts/tests/test_native_methylaid_workflow.py",
                run["on"][event]["paths"],
            )
        job = run["jobs"]["native-methylaid-qc"]
        self.assertNotIn("continue-on-error", job)
        steps = job["steps"]
        target = '> "$output/input-sha256.txt"'
        [build] = [step["run"] for step in steps if target in step.get("run", "")]
        inputs = build.split(target)[0].rsplit("sha256sum ", 1)[1].split()
        self.assertEqual(inputs.count("scripts/tests/qualify_reference.R"), 1)
        self.assertEqual(inputs.count("scripts/tests/test_native_methylaid_qc.R"), 1)

        script, _ = check_installer(
            self,
            name,
            "native-methylaid-qc",
            "scripts/tests/qualify_reference.R",
            "qc_array_install",
        )
        [step] = [step for step in steps if step.get("run") == script]
        self.assertEqual(set(step), {"name", "shell", "run"})
        self.assertEqual(step["shell"], "bash")
        self.assertTrue(script.startswith("set -euo pipefail\n"))

        # Match complete commands, including arguments and the exit path. A
        # commented call or reset of the captured status must fail this test.
        lines = [
            " ".join(line.split())
            for line in script.replace("\\\n", " ").splitlines()
            if line.strip()
        ]
        qualification = "scripts/tests/test_native_methylaid_qc.R"
        tests = "tools/sesame-rs/crates/meth-qc/tests"
        out = "artifacts/meth-qc"
        self.assertEqual(
            lines[lines.index("status=0") :],
            [
                "status=0",
                'docker run --name "$name" --cpus=2 --memory="$memory_mib"m --pids-limit=256 '
                "-e MAKEFLAGS=-j2 -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 "
                '-v "$RUNNER_TEMP/atlas-methylaid:/input:ro" '
                f'-v "$GITHUB_WORKSPACE/{qualification}:/qualification.R:ro" '
                '-v "$GITHUB_WORKSPACE:/workspace:ro" '
                f'-v "$GITHUB_WORKSPACE/{out}:/workspace/{out}" '
                '-w /workspace -v "$output:/output" "$REFERENCE_IMAGE" bash -euc \'',
                "Rscript --vanilla scripts/tests/qualify_reference.R "
                "/input /output qc_array_install /tmp",
                f"Rscript --vanilla {tests}/native_summary_oracle.R "
                f"{tests}/fixtures/hm450-summary-v1.tsv {out}/rust-summary.tsv {out}",
                "Rscript --vanilla /qualification.R /input /output",
                f"mkdir -p /workspace/{out}/array",
                f"Rscript --vanilla {tests}/native_array_oracle.R /input/3999492009_R01C01 "
                "/workspace/tools/sesame-rs/target/release/examples/array_fixture "
                f"/workspace/{out}/array",
                "' || status=$?",
                """docker inspect "$name" --format '{{json .State}}' """
                '> "$output/container-state.json"',
                f'cp "$output/container-state.json" {out}/container-state.json',
                'exit "$status"',
            ],
        )
