"""Invented assay metadata; no biological observations or outcomes."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import post_qc_design
from post_qc_design import audit, design, main, receive


def fixtures():
    rows, assays, attempts, decisions = [], [], [], []
    for series, n in (("GSE97362", 22), ("GSE116300", 18)):
        for i in range(n):
            key = f"qc-{len(rows) + 1:04d}"
            sample = f"invented-{series}-{i}"
            rows.append(
                {
                    "dataset_accession": series,
                    "assay_accession": sample,
                    "status": "held_candidate",
                    "role": "case" if i % 2 else "control",
                    "sex": "f" if (i // 2) % 2 else "m",
                    "chip": f"chip-{i // 8}",
                    "array_position": f"R{i % 4 + 1:02d}C{i // 4 % 2 + 1:02d}",
                }
            )
            assays.append({"series": series, "assay": sample})
            attempts.append({"qc_key": key, "status": "native_qc_completed", "flagged_metrics": 0})
            decisions.append(
                {
                    "qc_key": key,
                    "decision": "retain",
                    "assay_only": True,
                    "evidence": "invented adjudication",
                }
            )
    return (
        {"analysis_admitted": False, "samples": rows},
        {"status": "raw_integrity_passed", "assays": assays},
        {"status": "qc_execution_completed_pending_adjudication", "assays": attempts},
        decisions,
    )


class PostQCDesign(unittest.TestCase):
    def test_named_design_uses_the_same_retained_rows_and_observed_levels(self):
        rows = fixtures()[0]["samples"][8:22]
        for model in post_qc_design.MODELS:
            matrix, columns, levels = post_qc_design.design_matrix(rows, model)
            result = design(rows, model)
            self.assertEqual(columns[:2], ["intercept", "case"])
            self.assertEqual(len(columns), result["columns"])
            self.assertEqual(post_qc_design.rank(matrix), result["rank"])
            self.assertEqual([r[1] for r in matrix], [int(r["role"] == "case") for r in rows])
            self.assertEqual(levels["chip"], ["chip-1", "chip-2"])
            self.assertEqual(len(set(columns)), len(columns))

    def test_two_studies_remain_separate_and_no_admission(self):
        result = audit(*fixtures())
        self.assertEqual(result["status"], "design_ready_for_review")
        self.assertIs(result["scientific_admission"], False)
        self.assertIs(result["n1_frozen"], False)
        self.assertEqual([s["retained"] for s in result["studies"]], [22, 18])
        self.assertTrue(all(s["designs"][0]["ready"] for s in result["studies"]))
        self.assertEqual(
            [d["model"] for d in result["studies"][0]["designs"]],
            ["primary", "array_row", "array_row_column"],
        )

    def test_case_confounded_by_chip_not_estimable(self):
        m, _, _, _ = fixtures()
        rows = m["samples"][:22]
        for row in rows:
            row["chip"] = row["role"]
        result = design(rows, "primary")
        self.assertFalse(result["case_estimable"])
        self.assertFalse(result["ready"])

    def test_nuisance_alias_is_not_full_rank_even_if_case_estimable(self):
        m, _, _, _ = fixtures()
        rows = m["samples"][:22]
        for row in rows:
            row["chip"] = row["sex"]
        result = design(rows, "primary")
        self.assertTrue(result["case_estimable"])
        self.assertFalse(result["ready"])

    def test_rebuild_levels_and_low_df(self):
        m, _, _, _ = fixtures()
        self.assertEqual(design(m["samples"][:8], "primary")["columns"], 3)
        self.assertFalse(design(m["samples"][:4], "primary")["ready"])
        self.assertFalse(design([], "primary")["ready"])
        self.assertFalse(design(m["samples"][:1], "primary")["ready"])

    def test_held_decision_is_not_silent_exclusion(self):
        m, i, q, d = fixtures()
        d[0]["decision"] = "hold"
        self.assertEqual(audit(m, i, q, d)["status"], "held")
        self.assertEqual(audit(m, i, q, d)["studies"][0]["held"], 1)

    def test_exclusion_and_flags_require_declared_review(self):
        m, i, q, d = fixtures()
        q["assays"][0]["flagged_metrics"] = 3
        d[0]["decision"] = "exclude"
        with self.assertRaises(ValueError):
            audit(m, i, q, d)
        d[0]["independent_review"] = True
        result = audit(m, i, q, d)
        self.assertEqual(result["studies"][0]["excluded"], 1)
        self.assertEqual(result["studies"][0]["flagged"], 1)
        d[0]["assay_only"] = False
        with self.assertRaises(ValueError):
            audit(m, i, q, d)

    def test_study_count_mismatch(self):
        m, i, q, d = fixtures()
        m["samples"][0]["dataset_accession"] = "GSE116300"
        i["assays"][0]["series"] = "GSE116300"
        with self.assertRaises(ValueError):
            audit(m, i, q, d)

    def test_missing_duplicate_unknown_and_unqualified_receipts_fail(self):
        for mutation in (
            lambda m, i, q, d: d.pop(),
            lambda m, i, q, d: d.append(d[0]),
            lambda m, i, q, d: d[0].update(qc_key="unknown"),
            lambda m, i, q, d: q.update(status="failed"),
            lambda m, i, q, d: i.update(status="duplicate_review_required"),
            lambda m, i, q, d: m.update(analysis_admitted=True),
            lambda m, i, q, d: i["assays"].pop(),
            lambda m, i, q, d: i["assays"][0].update(assay="unknown"),
            lambda m, i, q, d: m["samples"].append(m["samples"][0]),
            lambda m, i, q, d: q["assays"][0].update(qc_key=q["assays"][1]["qc_key"]),
            lambda m, i, q, d: q["assays"][0].update(status="failed"),
            lambda m, i, q, d: d[0].update(evidence=""),
            lambda m, i, q, d: m["samples"][0].update(sex="unknown"),
            lambda m, i, q, d: m["samples"][0].update(array_position="unknown"),
            lambda m, i, q, d: q["assays"][0].update(flagged_metrics=-1),
        ):
            with self.subTest(mutation=mutation):
                m, i, q, d = fixtures()
                mutation(m, i, q, d)
                with self.assertRaises(ValueError):
                    audit(m, i, q, d)


class PrivateReceiving(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.manifest = self.root / "manifest.json"
        self.qc_dir = self.root / "qc"
        self.decisions = self.root / "decisions.json"
        self.out = self.root / "data/silver/design.json"
        self.source = self.root / "research/qualification/t01-cohort-resolution-2026-12-08.json"
        self.integrity = self.qc_dir / "integrity/receipt.local.json"
        self.receipt = self.qc_dir / "receipt.local.json"
        self.m, self.i, self.q, self.d = fixtures()
        self.bind()

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(value).encode()
        path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def bind(self):
        mh = self.write(self.manifest, self.m)
        sh = self.write(self.source, {"candidate-cohort.local.json_sha256": mh})
        self.i.update(
            manifest_sha256=mh,
            source_receipt_sha256=sh,
            scientific_admission=False,
            duplicate_channel_groups=0,
            duplicate_pair_groups=0,
            selected_assays=40,
            selected_channels_crc_checked=80,
        )
        ih = self.write(self.integrity, self.i)
        self.q.update(
            scope="private_selected_hm450_qc_execution",
            scientific_admission=False,
            sample_admission=False,
            n1_frozen=False,
            disease_effects_fitted=False,
            source_sha256={"manifest": mh, "source_receipt": sh},
            integrity_receipt_sha256=ih,
        )
        qh = self.write(self.receipt, self.q)
        self.write(
            self.decisions,
            {"manifest_sha256": mh, "qc_receipt_sha256": qh, "decisions": self.d},
        )

    def run_receive(self):
        return receive(self.root, self.manifest, self.qc_dir, self.decisions, self.out)

    def test_actual_private_binding_and_exclusive_write(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            result = self.run_receive()
            self.assertEqual(result, json.loads(self.out.read_text()))
            self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("invented-", self.out.read_text())
            with self.assertRaises(FileExistsError):
                self.run_receive()

    def test_private_receipt_identifies_executed_receiver_and_runtime(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            result = self.run_receive()
        self.assertEqual(
            result["receiver"]["script_sha256"],
            hashlib.sha256(Path(post_qc_design.__file__).read_bytes()).hexdigest(),
        )
        self.assertEqual(result["receiver"]["python_version"], sys.version.split()[0])

    def test_mismatched_receipt_bytes_and_path_rejected(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            self.receipt.write_bytes(self.receipt.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                self.run_receive()
            self.bind()
            self.out = self.root / "outside.json"
            with self.assertRaises(ValueError):
                self.run_receive()
            self.out = self.root / "data/silver/design.json"
            self.decisions.unlink()
            with self.assertRaises(ValueError):
                self.run_receive()

    def test_public_runner_rejected(self):
        with patch.dict(
            os.environ, {"GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted"}
        ):
            with self.assertRaises(ValueError):
                self.run_receive()

    def test_cli_retains_held_outcome(self):
        self.d[0]["decision"] = "hold"
        self.bind()
        args = [
            "post_qc_design",
            "--manifest",
            str(self.manifest),
            "--qc-dir",
            str(self.qc_dir),
            "--decisions",
            str(self.decisions),
            "--out",
            str(self.out),
        ]
        with (
            patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}),
            patch("post_qc_design.ROOT", self.root),
            patch.object(sys, "argv", args),
            self.assertRaises(SystemExit) as stopped,
        ):
            main()
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(json.loads(self.out.read_text())["status"], "held")


if __name__ == "__main__":
    unittest.main()
