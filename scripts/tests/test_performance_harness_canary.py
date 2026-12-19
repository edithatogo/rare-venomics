"""Consumer pin, inherited-code import and native-oracle boundary falsifiers.

These tests use invented receipts to test rejection mechanics only. Actual
MethylAid numerical/flag qualification and the unprofiled collector run remain
separate hosted workflow steps.
"""

import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import performance_harness_canary as canary


def blob(raw):
    return hashlib.sha1(
        f"blob {len(raw)}\0".encode("ascii") + raw, usedforsecurity=False
    ).hexdigest()


def make_pin(payloads=None):
    payloads = payloads or [b"VALUE = 1\n"] * 3
    return {
        "schema_version": 1,
        "repository": "edithatogo/repository-standards",
        "revision": "a" * 40,
        "admission": "received",
        "receiving_run_url": (
            "https://github.com/edithatogo/repository-standards/actions/runs/1"
        ),
        "files": [
            {"path": f"scripts/{name}.py", "sha256": canary.digest(raw),
             "size_bytes": len(raw), "git_blob": blob(raw)}
            for name, raw in zip(canary.MODULES, payloads, strict=True)
        ],
        "protocol": copy.deepcopy(canary.PROTOCOL),
    }


class PerformanceCanaryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.oracle = self.root / "oracle" / "rust-summary.tsv"
        self.oracle.parent.mkdir()

    def write(self, path, raw):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return target

    def native_bundle(self):
        fixture = b"assay_id\tinput\ninvented\t1\n"
        self.write(canary.FIXTURE, fixture)
        self.write("scripts/native_cohort_qc.R", b"# invented source boundary\n")
        contract = {
            "contract_id": "meth-qc-summary-v1",
            "export": {
                "fixture": canary.FIXTURE, "fixture_cases": 1,
                "fixture_git_blob": blob(fixture),
            },
            "metrics": {"order": list(canary.METRICS)},
        }
        self.write(canary.CONTRACT, canary.canonical(contract))
        summary = "\t".join(canary.SUMMARY_FIELDS) + "\n"
        summary += "".join(
            f"invented\t{metric}\t0\t1\tTRUE\t1\t0\t0\n" for metric in canary.METRICS
        )
        self.oracle.write_text(summary, encoding="utf-8")
        self.write("oracle/native-summary.tsv", summary.encode())
        comparison = "\t".join(canary.COMPARISON_FIELDS) + "\n"
        comparison += "".join(
            f"invented\t{metric}\t0\tTRUE\tTRUE\tTRUE\tTRUE\n" for metric in canary.METRICS
        )
        self.write("oracle/summary-comparison.tsv", comparison.encode())
        self.write("oracle/session-info.txt", b"Invented test receipt; no R execution\n")
        self.write(
            "oracle/summary-receipt.tsv",
            b"key\tvalue\nscope\tinvented_HM450_native_intermediate_summary_only\n"
            b"status\tpassed\nnative_detection_estimator_port\tfalse\n"
            b"idat_adapter_qualified\tfalse\nscientific_admission\tfalse\n"
            b"sample_admission\tfalse\n",
        )
        inputs = "file\tsha256\n"
        for path in (self.root / canary.FIXTURE, self.oracle,
                     self.root / "scripts/native_cohort_qc.R"):
            inputs += f"{path}\t{canary.digest(path.read_bytes())}\n"
        self.write("oracle/input-hashes.tsv", inputs.encode())

    def test_rejects_unreceived_malformed_and_changed_protocol_pins(self):
        good = make_pin()
        self.assertEqual(canary.validate_pin(good), good)
        bad_values = (
            ("revision", "main"), ("revision", "0" * 40),
            ("admission", "pending_receiving"), ("receiving_run_url", None),
            ("repository", "other/project"), ("schema_version", True),
        )
        for field, value in bad_values:
            changed = copy.deepcopy(good)
            changed[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                canary.validate_pin(changed)
        changed = copy.deepcopy(good)
        changed["protocol"]["expected_pairs"] = 6
        with self.assertRaisesRegex(ValueError, "invalid_performance_pin"):
            canary.validate_pin(changed)
        for update in (
            {"sha256": "0" * 64}, {"size_bytes": True}, {"path": "../unexpected.py"},
        ):
            changed = copy.deepcopy(good)
            changed["files"][0].update(update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                canary.validate_pin(changed)
        changed = copy.deepcopy(good)
        changed["files"][1] = copy.deepcopy(changed["files"][0])
        with self.assertRaises(ValueError):
            canary.validate_pin(changed)

    def test_source_size_sha256_and_git_blob_must_all_match(self):
        raw = b"VALUE = 1\n"
        item = make_pin()["files"][0]
        self.assertEqual(canary.verified_bytes(raw, item), raw)
        for altered in (raw + b"\n", b"VALUE = 2\n"):
            with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
                canary.verified_bytes(altered, item)
        item["git_blob"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
            canary.verified_bytes(raw, item)

    def test_all_three_files_verified_before_first_import(self):
        payloads = [b"raise AssertionError('must not execute')\n", b"VALUE = 1\n", b"VALUE = 1\n"]
        pin = make_pin(payloads)
        responses = [io.BytesIO(raw) for raw in (*payloads[:2], b"VALUE = 2\n")]
        with patch.object(canary, "urlopen", side_effect=responses):
            with self.assertRaisesRegex(ValueError, "producer_bytes_differ"):
                with canary.inherited_engine(pin, self.root):
                    self.fail("mismatched producer bytes entered collector")
        self.assertTrue(all(name not in sys.modules for name in canary.MODULES))
        self.assertEqual(list(self.root.iterdir()), [self.oracle.parent])

    def test_verified_engine_is_ephemeral_and_rejects_ambient_modules(self):
        pin = make_pin()
        responses = [io.BytesIO(b"VALUE = 1\n") for _ in canary.MODULES]
        with patch.object(canary, "urlopen", side_effect=responses):
            with canary.inherited_engine(pin, self.root) as engine:
                self.assertEqual(engine.VALUE, 1)
                self.assertTrue(all(name in sys.modules for name in canary.MODULES))
        self.assertTrue(all(name not in sys.modules for name in canary.MODULES))
        with patch.dict(sys.modules, {"bounded_process": object()}):
            with self.assertRaisesRegex(ValueError, "ambient_performance_module_collision"):
                with canary.inherited_engine(pin, self.root):
                    self.fail("ambient module used")

    def test_complete_family_is_required_and_r_byte_identity_is_not_claimed(self):
        self.native_bundle()
        binding = canary.qualified_oracle(self.root, self.oracle)
        self.assertEqual(binding["assays"], 1)
        self.assertEqual(binding["metric_rows"], 5)
        self.assertFalse(binding["native_R_byte_identity_asserted"])
        path = self.oracle.parent / "summary-comparison.tsv"
        path.write_text("\n".join(path.read_text().splitlines()[:-1]) + "\n")
        with self.assertRaisesRegex(ValueError, "incomplete_or_reordered"):
            canary.qualified_oracle(self.root, self.oracle)

    def test_changed_oracle_source_and_fixture_fail_closed(self):
        for changed in ("oracle", "source", "fixture", "receipt", "comparison"):
            with self.subTest(changed=changed):
                self.native_bundle()
                if changed == "oracle":
                    self.oracle.write_text(self.oracle.read_text().replace("\t0\t1\t", "\t2\t1\t"))
                elif changed == "source":
                    self.write("scripts/native_cohort_qc.R", b"# changed\n")
                elif changed == "fixture":
                    self.write(canary.FIXTURE, b"assay_id\tinput\ninvented\t2\n")
                elif changed == "receipt":
                    path = self.oracle.parent / "summary-receipt.tsv"
                    path.write_text(path.read_text().replace("status\tpassed", "status\theld"))
                else:
                    path = self.oracle.parent / "summary-comparison.tsv"
                    path.write_text(path.read_text().replace("\tTRUE", "\tFALSE", 1))
                with self.assertRaises(ValueError):
                    canary.qualified_oracle(self.root, self.oracle)


if __name__ == "__main__":
    unittest.main()
