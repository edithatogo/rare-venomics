#!/usr/bin/env python3
"""Exercise the standalone qualification entry-point guards without changing its pins."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if not __debug__:
        raise RuntimeError("negative-control verification requires enabled assertions")
    base = ROOT / "controls-run04"
    base.mkdir(exist_ok=False)
    script = ROOT / "qualify_storage.py"
    freeze = ROOT / "run-04/ducklake_local/freeze.json"
    original_env = json.loads((ROOT / "environment.json").read_text())
    results = []

    def run(name, argv, message=None, extra_env=None, forbidden_output=None):
        env = dict(os.environ)
        env.pop("PYTHONOPTIMIZE", None)
        env.update(extra_env or {})
        command = [sys.executable, *argv]
        result = subprocess.run(command, capture_output=True, text=True, env=env, timeout=30)
        passed = (
            result.returncode == 0
            if message is None
            else (result.returncode != 0 and message in result.stderr and not result.stdout)
        )
        if forbidden_output is not None and forbidden_output.exists():
            passed = False
        results.append(
            {
                "name": name,
                "command": command,
                "environment_override": extra_env or {},
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "passed": passed,
            }
        )
        if not passed:
            raise RuntimeError(f"negative control failed: {name}")

    def copied(name):
        p = base / name
        p.mkdir()
        for filename in ("qualify_storage.py", "environment.json", "requirements-observed.txt"):
            shutil.copy2(ROOT / filename, p / filename)
        return p

    try:
        run(
            "optimization_flag",
            ["-O", str(script), "--output", str(base / "optimized")],
            "requires enabled assertions",
            forbidden_output=base / "optimized",
        )
        run(
            "optimization_environment_fresh_read",
            [str(script), "--read", "ducklake", "--freeze", str(freeze)],
            "requires enabled assertions",
            {"PYTHONOPTIMIZE": "1"},
        )
        run("missing_freeze", [str(script), "--read", "jsonl"], "must be supplied together")
        run("missing_read", [str(script), "--freeze", str(freeze)], "must be supplied together")
        run(
            "read_output_conflict",
            [
                str(script),
                "--read",
                "ducklake",
                "--freeze",
                str(freeze),
                "--output",
                str(base / "conflict"),
            ],
            "cannot be combined",
            forbidden_output=base / "conflict",
        )
        relative_binary = Path(original_env["ducklake_extension"]["path"]).relative_to("extensions")
        for name, data_size, message in (
            ("wrong_extension_size", 1, "size mismatch"),
            (
                "wrong_extension_sha256",
                original_env["ducklake_extension"]["size_bytes"],
                "SHA-256 mismatch",
            ),
        ):
            ext_dir = base / name
            binary = ext_dir / relative_binary
            binary.parent.mkdir(parents=True)
            with binary.open("wb") as stream:
                stream.truncate(data_size)
            run(
                name,
                [str(script), "--output", str(base / f"{name}-output")],
                message,
                {"RV_STORAGE_EXTENSION_DIRECTORY": str(ext_dir)},
                forbidden_output=base / f"{name}-output",
            )
        wrong_pins = copied("wrong_package")
        requirement = wrong_pins / "requirements-observed.txt"
        requirement.write_text(requirement.read_text().replace("duckdb==2.0.1", "duckdb==2.0.0"))
        expected = json.loads((wrong_pins / "environment.json").read_text())
        expected["packages"]["duckdb"] = "2.0.0"
        expected["requirements_sha256"] = sha(requirement)
        (wrong_pins / "environment.json").write_text(json.dumps(expected))
        run(
            "package_pin",
            [str(wrong_pins / "qualify_storage.py"), "--output", str(base / "wrong-pin-output")],
            "package pin mismatch",
            forbidden_output=base / "wrong-pin-output",
        )
        wrong_hash = copied("wrong_requirements_hash")
        requirements = wrong_hash / "requirements-observed.txt"
        requirements.write_text(requirements.read_text() + "\n")
        run(
            "requirements_hash",
            [str(wrong_hash / "qualify_storage.py"), "--output", str(base / "wrong-hash-output")],
            "requirements SHA-256 mismatch",
            forbidden_output=base / "wrong-hash-output",
        )
        wrong_python = copied("wrong_python_pin")
        expected = json.loads((wrong_python / "environment.json").read_text())
        expected["python_version"] = "3.15.1"
        (wrong_python / "environment.json").write_text(json.dumps(expected))
        run(
            "python_pin",
            [
                str(wrong_python / "qualify_storage.py"),
                "--output",
                str(base / "wrong-python-output"),
            ],
            "Python pin mismatch",
            forbidden_output=base / "wrong-python-output",
        )
        wrong_version = copied("wrong_loaded_extension_version")
        expected = json.loads((wrong_version / "environment.json").read_text())
        expected["ducklake_extension"]["version"] = "not-the-observed-version"
        (wrong_version / "environment.json").write_text(json.dumps(expected))
        run(
            "loaded_extension_version",
            [
                str(wrong_version / "qualify_storage.py"),
                "--read",
                "ducklake",
                "--freeze",
                str(freeze),
            ],
            "loaded DuckLake extension identity mismatch",
            {"RV_STORAGE_EXTENSION_DIRECTORY": str(ROOT / "extensions")},
        )
        portable = copied("valid_portable_entry")
        run(
            "valid_portable_extension_override",
            [str(portable / "qualify_storage.py"), "--read", "ducklake", "--freeze", str(freeze)],
            extra_env={"RV_STORAGE_EXTENSION_DIRECTORY": str(ROOT / "extensions")},
        )
        frozen_receipt = ROOT / "run-04/receipt.json"
        before = sha(frozen_receipt)
        run("existing_output", [str(script), "--output", str(ROOT / "run-04")], "File exists")
        if sha(frozen_receipt) != before:
            raise RuntimeError("original receipt changed")
    finally:
        receipt = {
            "script_sha256": sha(script),
            "environment_sha256": sha(ROOT / "environment.json"),
            "controls_script_sha256": sha(Path(__file__)),
            "results": results,
            "all_passed": len(results) == 13 and all(r["passed"] for r in results),
        }
        (base / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(
        json.dumps(
            {
                "controls": len(results),
                "all_passed": receipt["all_passed"],
                "receipt": str(base / "receipt.json"),
            }
        )
    )


if __name__ == "__main__":
    main()
