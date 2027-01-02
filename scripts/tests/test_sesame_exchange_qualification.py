"""Review the two isolated Rust exchange checks without downloading crates."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FLOW = ROOT / ".github/workflows/sesame-rs-exchange-qualification.yml"
OVERLAY = ROOT / "research/qualification/sesame-rs-exchange-candidate"
TYPES = "tools/sesame-rs/crates/meth-types"


class ExchangeQualification(unittest.TestCase):
    def setUp(self):
        self.flow = yaml.load(FLOW.read_bytes(), Loader=yaml.BaseLoader)
        self.jobs = self.flow["jobs"]

    def script(self, name):
        return "\n".join(step.get("run", "") for step in self.jobs[name]["steps"])

    def assert_blocking_audit(self, script, name):
        lock = "$out" if name == "buffer-only" else "$work"
        expected = f'cargo +1.95.0 audit --file "{lock}/Cargo.lock" --deny warnings > "$out/advisories.log" 2>&1'
        self.assertEqual(
            [line for line in script.splitlines() if "audit --file" in line], [expected]
        )
        self.assertNotIn("set +e", script)
        self.assertIn("set -euo pipefail", script[: script.index(expected)])
        self.assertLess(script.index(expected), script.index("cargo +1.95.0 test"))

    def test_ignored_audit_errors_do_not_count(self):
        for name in self.jobs:
            with self.subTest(job=name):
                script = self.script(name)
                for suffix in (" || true", " || :", " && echo ok"):
                    ignored = script.replace(
                        '> "$out/advisories.log" 2>&1', '> "$out/advisories.log" 2>&1' + suffix
                    )
                    with self.assertRaises(AssertionError):
                        self.assert_blocking_audit(ignored, name)

    def test_require_a_fresh_destination_before_upload(self):
        for name, slug in (("exchange", "exchange"), ("buffer-only", "buffer")):
            with self.subTest(job=name), tempfile.TemporaryDirectory() as root:
                steps = self.jobs[name]["steps"]
                prepare = next(step for step in steps if "run" in step)
                self.assertEqual(prepare.get("id"), "fresh")
                target = f"artifacts/sesame-{slug}"
                expected = f"set -euo pipefail\nmkdir -p artifacts\nmkdir {target}\n"
                self.assertEqual(prepare["shell"], "bash")
                self.assertEqual(prepare["run"], expected)
                self.assertIn(f'out="$GITHUB_WORKSPACE/{target}"', self.script(name))
                (upload,) = (
                    step
                    for step in steps
                    if step.get("uses", "").startswith("actions/upload-artifact@")
                )
                self.assertIs(upload, steps[-1])
                self.assertEqual(upload["with"]["path"], target)
                self.assertEqual(upload["if"], "always() && steps.fresh.outcome == 'success'")

                # Only run the fixed mkdir commands above, in an empty sandbox.
                command = ["bash", "-c", expected]
                subprocess.run(command, cwd=root, check=True)
                receipt = Path(root, target, "receipt.json")
                receipt.write_bytes(b"old receipt")
                second = subprocess.run(command, cwd=root, capture_output=True)
                self.assertNotEqual(second.returncode, 0)
                self.assertEqual(receipt.read_bytes(), b"old receipt")

    def test_pin_the_complete_checkout_in_both_jobs(self):
        # A change to the crate needs an explicit review of the isolated copy.
        # The hook sees the staged tree. In Actions the index matches the checked-out revision.
        subprocess.run(
            ["git", "diff", "--no-ext-diff", "--quiet", "--", TYPES], cwd=ROOT, check=True
        )
        tree = subprocess.check_output(
            ["git", "write-tree", f"--prefix={TYPES}/"], cwd=ROOT, text=True
        ).strip()
        self.assertRegex(tree, r"^[a-f0-9]{40}$")
        self.assertEqual(set(self.jobs), {"buffer-only", "exchange"})
        for name in self.jobs:
            with self.subTest(job=name):
                script = self.script(name)
                check = f'test "$(git rev-parse HEAD:{TYPES})" = {tree}'
                archive = f"git archive --format=tar --prefix=crates/meth-types/ HEAD:{TYPES}"
                self.assertIn(check, script)
                self.assertLess(script.index(check), script.index(archive))
                self.assertIn('mkdir "$work"', script[: script.index(archive)])
                self.assertNotIn("cp -a tools/sesame-rs/crates/meth-types", script)
                self.assert_blocking_audit(script, name)

    def test_only_the_small_diagnostic_uses_the_reviewed_lock(self):
        buffer = self.script("buffer-only")
        self.assertNotIn("generate-lockfile", buffer)
        self.assertIn("generate-lockfile", self.script("exchange"))
        self.assertIn("tools/sesame-rs/Cargo.toml", buffer)
        self.assertIn(
            hashlib.sha256((ROOT / "tools/sesame-rs/Cargo.toml").read_bytes()).hexdigest(), buffer
        )
        raw = (OVERLAY / "buffer.lock").read_bytes()
        self.assertIn(hashlib.sha256(raw).hexdigest(), buffer)
        self.assertLess(buffer.index('cp "$overlay/buffer.lock"'), buffer.index("audit --file"))
        packages = tomllib.loads(raw.decode())["package"]
        local = {p["name"] for p in packages if "source" not in p}
        self.assertEqual(local, {"meth-types", "meth-buffer-qualification"})
        arrow = [p for p in packages if p["name"] == "arrow-buffer"]
        self.assertEqual([p["version"] for p in arrow], ["57.3.3"])
        self.assertEqual(
            arrow[0]["checksum"], "72be03105a6ee460ecaad494c2c843a79bef2178d22c284f32e187b9cd84949d"
        )
        self.assertFalse(
            {"faer", "chrono", "paste", "arrow-array", "parquet"} & {p["name"] for p in packages}
        )
        for action in ("metadata", "tree", "clippy", "test"):
            (line,) = (
                line
                for line in buffer.splitlines()
                if line.strip().startswith(f"cargo +1.95.0 {action} ")
            )
            self.assertIn("--locked", line)
        self.assertIn('cmp "$out/Cargo.lock"', buffer)
        for decision in ("workspace_adopted", "full_exchange_accepted", "scientific_admission"):
            self.assertIn('"' + decision + '":false', buffer)

    def test_workflow_digest_and_updates_are_reviewed_together(self):
        package = ROOT / "conductor/work-packages/WP-T07-PERFORMANCE-RUST-01.json"
        record = json.loads(package.read_bytes())
        path = FLOW.relative_to(ROOT).as_posix()
        pins = [item["sha256"] for item in record["evidence"] if item["path"] == path]
        self.assertEqual(pins, [hashlib.sha256(FLOW.read_bytes()).hexdigest()])
        rules = json.loads((ROOT / "renovate.json").read_bytes())["packageRules"]
        (managed,) = (
            r for r in rules if r.get("groupName") == "frozen work-package bound workflows"
        )
        self.assertIn(path, managed["matchFileNames"])
        self.assertIs(managed["dependencyDashboardApproval"], True)
        self.assertIs(managed["automerge"], False)

    def test_review_boundary(self):
        self.assertEqual(self.flow["permissions"], {"contents": "read"})
        self.assertEqual(set(self.flow["on"]), {"pull_request", "workflow_dispatch"})
        paths = self.flow["on"]["pull_request"]["paths"]
        self.assertIn(f"{OVERLAY.relative_to(ROOT).as_posix()}/**", paths)
        self.assertIn(FLOW.relative_to(ROOT).as_posix(), paths)
        for job in self.jobs.values():
            self.assertNotIn("continue-on-error", job)
            self.assertFalse(any("continue-on-error" in step for step in job["steps"]))
            self.assertIn("github.event.pull_request.head.repo.id == 1467227964", job["if"])
            self.assertIn("github.ref == 'refs/heads/main'", job["if"])
