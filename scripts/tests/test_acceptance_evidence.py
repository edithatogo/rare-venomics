"""Keep retained acceptance bytes and their explicit interpretations connected."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
BUNDLES = (
    "v01-paired-retrospective-2026-12-07",
    "t07-synthetic-native-acceptance-2026-12-07",
)


def local_artifact(root: Path, reference: dict) -> Path:
    locator = reference["locator"]
    relative = PurePosixPath(locator)
    if (
        not isinstance(locator, str)
        or relative.is_absolute()
        or relative.as_posix() != locator
        or ".." in relative.parts
        or ":" in locator
    ):
        raise ValueError("artifact must use a canonical repository-relative path")
    path = root / relative
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError("artifact path must not contain symlinks")
    if hashlib.sha256(path.read_bytes()).hexdigest() != reference["sha256"]:
        raise ValueError("retained artifact digest mismatch")
    return path


def retained_references(value: object):
    if isinstance(value, dict):
        if value.get("retention") == "retained" and "locator" in value:
            yield value
        for item in value.values():
            yield from retained_references(item)
    elif isinstance(value, list):
        for item in value:
            yield from retained_references(item)


def pointer_value(value: object, pointer: str) -> object:
    if pointer == "":
        return value
    if not pointer.startswith("/"):
        raise ValueError("JSON Pointer must start with a slash")
    for part in pointer[1:].split("/"):
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if re.fullmatch(r"0|[1-9][0-9]*", key) is None:
                raise ValueError("JSON Pointer array index is not canonical")
            value = value[int(key)]
        else:
            value = value[key]
    return value


class AcceptanceEvidence(unittest.TestCase):
    def test_retained_files_and_interpretations_match_actual_results(self):
        for name in BUNDLES:
            with self.subTest(bundle=name):
                directory = ROOT / "research/qualification" / name
                run = json.loads((directory / "run.json").read_text())
                canonical = json.dumps(
                    run["definition"], sort_keys=True, separators=(",", ":"), allow_nan=False
                ).encode()
                self.assertEqual(run["run_id"], "sha256:" + hashlib.sha256(canonical).hexdigest())
                self.assertEqual(run["record_mode"], "retrospective")
                self.assertEqual(run["attempt"]["execution_status"], "passed")
                self.assertEqual(run["attempt"]["scientific_status"], "not_assessed")
                self.assertEqual(run["attempt"]["publication_status"], "not_published")
                references = list(retained_references(run))
                self.assertTrue(references)
                for reference in references:
                    local_artifact(ROOT, reference)

                interpretation = json.loads((directory / "interpretation.json").read_text())
                self.assertEqual(interpretation["run_id"], run["run_id"])
                self.assertEqual(interpretation["attempt_id"], run["attempt"]["id"])
                self.assertEqual(
                    interpretation["source_revision"], run["definition"]["source_revision"]
                )
                self.assertEqual(interpretation["decision"]["scientific"], "not_assessed")
                self.assertEqual(interpretation["decision"]["publication"], "not_published")
                results = {item["role"]: item for item in interpretation["results"]}
                self.assertEqual(len(results), len(interpretation["results"]))
                self.assertTrue(results)
                outputs = {item["role"]: item for item in run["attempt"]["outputs"]}
                self.assertEqual(len(outputs), len(run["attempt"]["outputs"]))
                for role, reference in results.items():
                    self.assertEqual(reference["locator"], outputs[role]["locator"])
                    self.assertEqual(reference["sha256"], outputs[role]["sha256"])
                interpretation_refs = [
                    ref
                    for ref in run["attempt"]["evidence"]
                    if ref.get("locator")
                    == (directory / "interpretation.json").relative_to(ROOT).as_posix()
                ]
                self.assertEqual(len(interpretation_refs), 1)
                values = {
                    role: json.loads(local_artifact(ROOT, ref).read_text())
                    for role, ref in results.items()
                }
                self.assertTrue(interpretation["claims"])
                for claim in interpretation["claims"]:
                    role = claim["result_role"]
                    self.assertEqual(claim["result_sha256"], results[role]["sha256"])
                    self.assertTrue(claim["evidence_fields"])
                    for evidence in claim["evidence_fields"]:
                        actual = pointer_value(values[role], evidence["pointer"])
                        # Preserve JSON types even inside arrays or nested objects.
                        self.assertEqual(
                            json.dumps(actual, sort_keys=True, allow_nan=False),
                            json.dumps(evidence["value"], sort_keys=True, allow_nan=False),
                        )

    def test_current_receivers_reproduce_retained_synthetic_outputs(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        from named_artifact_receiving import project_common_regions, verify_named_artifacts

        directory = ROOT / "research/qualification/t07-synthetic-native-acceptance-2026-12-07"
        run = json.loads((directory / "run.json").read_text())
        parameters = json.loads((directory / "parameters.json").read_text())
        saved = {
            Path(ref["locator"]).name: json.loads(local_artifact(ROOT, ref).read_text())
            for ref in run["attempt"]["outputs"]
            if Path(ref["locator"]).name in {"result.json", "gold.json"}
        }
        self.assertEqual(set(saved), {"result.json", "gold.json"})
        native = directory / "native-named"
        pin = parameters["summary_sha256"]
        self.assertEqual(verify_named_artifacts(native, pin), saved["result.json"])
        actual = project_common_regions(native, pin)
        self.assertEqual(actual, saved["gold.json"])
        for flag in ("scientific_admission", "clinical_inference", "n1_frozen"):
            self.assertIs(actual[flag], False)


if __name__ == "__main__":
    unittest.main()
