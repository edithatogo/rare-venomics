"""Test Gold projection of the existing synthetic native region bundle."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from named_artifact_receiving import INPUTS, OUTPUTS, STUDIES, project_common_regions

FIT = "\t".join(
    [
        "id",
        "effect",
        "ordinary_se",
        "moderated_se",
        "residual_df",
        "moderated_df",
        "p",
        "bh",
        "ci_lower",
        "ci_upper",
    ]
) + "\n"
AUDIT = "region\tdiscovery_count\tcommon_count\tabsent_count\tconflicting_count\tstatus\n"
MEMBERS = "region\tprobe\n"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keys(path, fields):
    path.write_text("key\tvalue\n" + "".join(f"{k}\t{v}\n" for k, v in fields.items()))


class CommonRegionGold(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for study in STUDIES:
            subdir = self.root / study
            subdir.mkdir()
            for name in INPUTS:
                (subdir / name).write_text("invented-only\n")
            keys(
                subdir / "manifest.tsv",
                {
                    "scope": "synthetic_only",
                    "scale": "M_log2_ratio",
                    **{name: digest(subdir / name) for name in INPUTS},
                },
            )
        for name in OUTPUTS:
            (self.root / name).write_text("invented-only\n")
        audit_rows = "r1\t3\t3\t0\t0\ttested\nr2\t3\t0\t3\t0\tinsufficient_common\n"
        self.tables = {
            "frozen-membership.tsv": MEMBERS + "r1\tp1\nr1\tp2\nr1\tp3\nr2\tp4\nr2\tp5\nr2\tp6\n",
            "common-region-members.tsv": MEMBERS + "r1\tp1\nr1\tp2\nr1\tp3\n",
            "common-region-audit.tsv": AUDIT + audit_rows,
            "common-discovery-fit.tsv": FIT + "r1\t1\t0.2\t0.3\t6\t7\t0.1\t0.1\t0.1\t1.9\n",
            "common-replication-fit.tsv": FIT + "r1\t-1\t0.4\t0.5\t6\t8\t0.2\t0.2\t-2\t0\n",
        }

    def pin(self):
        for name, payload in self.tables.items():
            (self.root / name).write_text(payload)
        files = sorted(
            [f"{s}/{n}" for s in STUDIES for n in (*INPUTS, "manifest.tsv")] + list(OUTPUTS)
        )
        (self.root / "output-hashes.tsv").write_text(
            "path\tbytes\tsha256\n"
            + "".join(
                f"{n}\t{(self.root / n).stat().st_size}\t{digest(self.root / n)}\n" for n in files
            )
        )
        keys(
            self.root / "summary.tsv",
            {
                "scope": "synthetic_only",
                "status": "passed",
                "clinical_inference": "false",
                "scientific_admission": "false",
                "n1_frozen": "false",
                **{f"{s}_manifest_sha256": digest(self.root / s / "manifest.tsv") for s in STUDIES},
                "frozen_membership_sha256": digest(self.root / "frozen-membership.tsv"),
                "output_inventory_sha256": digest(self.root / "output-hashes.tsv"),
            },
        )
        return digest(self.root / "summary.tsv")

    def receive(self):
        return project_common_regions(self.root, self.pin())

    def reject_change(self, name, changed):
        previous = self.tables[name]
        self.tables[name] = changed
        try:
            with self.assertRaises(ValueError):
                self.receive()
        finally:
            self.tables[name] = previous

    def test_retains_complete_audit_and_separate_effect_uncertainties(self):
        result = self.receive()
        self.assertEqual(result["scope"], "synthetic_only")
        self.assertEqual(result["scale"], "M_log2_ratio")
        self.assertEqual(result["contrast"], "case_minus_control")
        self.assertFalse(result["scientific_admission"])
        self.assertEqual(result["independence"], "not_assessed")
        self.assertEqual(len(result["regions"]), 2)
        tested, held = result["regions"]
        self.assertEqual(tested["region"], "r1")
        self.assertEqual(tested["common_probes"], ["p1", "p2", "p3"])
        self.assertEqual(tested["discovery"]["ordinary_se"], 0.2)
        self.assertEqual(tested["discovery"]["moderated_se"], 0.3)
        self.assertEqual(tested["replication"]["effect"], -1)
        self.assertEqual(tested["replication"]["bh"], 0.2)
        self.assertEqual(held["frozen_probes"], ["p4", "p5", "p6"])
        self.assertIsNone(held["common_probes"])
        self.assertIsNone(held["discovery"])
        self.assertIsNone(held["replication"])
        self.assertEqual(held["status"], "insufficient_common")

    def test_stale_pin_rejected(self):
        self.pin()
        with self.assertRaises(ValueError):
            project_common_regions(self.root, "0" * 64)

    def test_membership_integrity(self):
        for name, changed in (
            ("frozen-membership.tsv", MEMBERS),
            ("frozen-membership.tsv", MEMBERS + "r1\tp1\nr2\tp1\n"),
            ("frozen-membership.tsv", MEMBERS + "r1\t\n"),
            ("common-region-members.tsv", MEMBERS + "r1\tp1\nr1\tp2\nr1\tp99\n"),
            ("common-region-members.tsv", MEMBERS + "r3\tp1\n"),
            ("common-region-members.tsv", MEMBERS + "r2\tp4\n"),
            ("common-region-members.tsv", MEMBERS + "r1\tp1\nr1\tp2\n"),
        ):
            with self.subTest(name=name, changed=changed):
                self.reject_change(name, changed)

    def test_audit_full_denominator_and_status(self):
        name = "common-region-audit.tsv"
        current = self.tables[name]
        for changed in (
            AUDIT,
            current + current.splitlines()[1] + "\n",
            current.replace("r2\t", "r3\t"),
            current.replace("r1\t3\t3", "r1\t4\t3"),
            current.replace("r1\t3\t3", "r1\t3\t-1"),
            current.replace("r1\t3\t3", "r1\t3\t4"),
            current.replace("\ttested", "\tcoordinate_conflict"),
            current.replace("r2\t3\t0\t3\t0", "r2\t3\t0\t3\t1"),
            current.replace("r2\t3\t0", "r2\t3\t0.5"),
        ):
            with self.subTest(changed=changed):
                self.reject_change(name, changed)

    def test_effect_family_and_numeric_semantics(self):
        name = "common-discovery-fit.tsv"
        current = self.tables[name]
        for changed in (
            FIT,
            current + current.splitlines()[1] + "\n",
            current.replace("r1\t", "r2\t"),
            current.replace("\t1\t", "\tNaN\t"),
            current.replace("\t0.2\t", "\t-0.2\t"),
            current.replace("\t0.3\t", "\t0\t"),
            current.replace("\t6\t", "\t4\t"),
            current.replace("\t7\t", "\t5\t"),
            current.replace("\t0.1\t0.1\t", "\t-0.1\t0.1\t"),
            current.replace("\t0.1\t0.1\t", "\t0.1\t1.1\t"),
            current.replace("\t0.1\t0.1\t", "\t0.1\t0.01\t"),
            current.replace("\t0.1\t1.9", "\t1.1\t1.9"),
            current.replace("\t1.9\n", "\t0.9\n"),
            current.replace("\t1.9\n", "\tbad\n"),
        ):
            with self.subTest(changed=changed):
                self.reject_change(name, changed)

    def test_all_held_and_coordinate_conflict(self):
        self.tables["common-region-members.tsv"] = MEMBERS
        audit_rows = "r1\t3\t2\t0\t1\tcoordinate_conflict\nr2\t3\t0\t3\t0\tinsufficient_common\n"
        self.tables["common-region-audit.tsv"] = AUDIT + audit_rows
        self.tables["common-discovery-fit.tsv"] = FIT
        self.tables["common-replication-fit.tsv"] = FIT
        result = self.receive()
        statuses = [r["status"] for r in result["regions"]]
        self.assertEqual(statuses, ["coordinate_conflict", "insufficient_common"])
        regions = result["regions"]
        all_held = all(r["discovery"] is None and r["replication"] is None for r in regions)
        self.assertTrue(all_held)
