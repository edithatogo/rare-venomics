"""Synthetic export identity checks; no matrix or statistical calculation."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from named_artifact_receiving import verify_named_artifacts

STUDIES = ("accepted", "discovery", "replication")
INPUTS = ("features.tsv", "samples.tsv", "design.tsv", "M.tsv")
OUTPUTS = (
    "frozen-membership.tsv",
    "accepted-probe-audit.tsv",
    "accepted-primary.tsv",
    "accepted-sensitivity.tsv",
    "common-region-audit.tsv",
    "common-region-members.tsv",
    "common-discovery-scores.tsv",
    "common-discovery-fit.tsv",
    "common-replication-scores.tsv",
    "common-replication-fit.tsv",
    "source-hashes.tsv",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_keys(path, fields):
    path.write_text("key\tvalue\n" + "".join(f"{k}\t{v}\n" for k, v in fields.items()))


class NamedArtifactReceiving(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.summary = {
            "scope": "synthetic_only",
            "status": "passed",
            "clinical_inference": "false",
            "scientific_admission": "false",
            "n1_frozen": "false",
        }
        for study in STUDIES:
            root = self.root / study
            root.mkdir()
            for name in INPUTS:
                (root / name).write_text("synthetic-only\n")
            write_keys(
                root / "manifest.tsv",
                {
                    "scope": "synthetic_only",
                    "scale": "M_log2_ratio",
                    **{name: digest(root / name) for name in INPUTS},
                },
            )
        for name in OUTPUTS:
            (self.root / name).write_text("synthetic-only\n")
        self.refresh()

    def refresh(self):
        files = sorted(
            [f"{study}/{name}" for study in STUDIES for name in (*INPUTS, "manifest.tsv")]
            + list(OUTPUTS)
        )
        (self.root / "output-hashes.tsv").write_text(
            "path\tbytes\tsha256\n"
            + "".join(
                f"{name}\t{(self.root / name).stat().st_size}\t{digest(self.root / name)}\n"
                for name in files
            )
        )
        self.summary.update(
            **{
                f"{study}_manifest_sha256": digest(self.root / study / "manifest.tsv")
                for study in STUDIES
            },
            frozen_membership_sha256=digest(self.root / "frozen-membership.tsv"),
            output_inventory_sha256=digest(self.root / "output-hashes.tsv"),
        )
        return self.repin_summary()

    def repin_summary(self):
        write_keys(self.root / "summary.tsv", self.summary)
        return digest(self.root / "summary.tsv")

    def receive(self):
        return verify_named_artifacts(self.root, digest(self.root / "summary.tsv"))

    def test_complete_existing_export(self):
        result = self.receive()
        self.assertEqual(result["scope"], "synthetic_only")
        self.assertEqual(result["verified_files"], 26)
        self.assertEqual(result["summary_sha256"], digest(self.root / "summary.tsv"))
        self.assertEqual(result["output_inventory_sha256"], self.summary["output_inventory_sha256"])

    def test_stale_trusted_summary_and_mutated_inventory(self):
        with self.assertRaises(ValueError):
            verify_named_artifacts(self.root, "0" * 64)
        (self.root / "output-hashes.tsv").write_text("path\tbytes\tsha256\n")
        with self.assertRaises(ValueError):
            self.receive()

    def test_inventory_rejects_duplicate_extra_and_invalid_size(self):
        path = self.root / "output-hashes.tsv"
        original = path.read_text()
        row = original.splitlines()[1]
        for changed in (
            original + row + "\n",
            original.replace(row, "../extra\t1\t" + "0" * 64),
            original.replace(row, row.split("\t")[0] + "\t-1\t" + row.split("\t")[2]),
            original.replace("path\tbytes\tsha256", "wrong\tbytes\tsha256"),
            original.replace(row, row + "\textra"),
        ):
            with self.subTest(changed=changed[:80]):
                path.write_text(changed)
                self.summary["output_inventory_sha256"] = digest(path)
                self.repin_summary()
                with self.assertRaises(ValueError):
                    self.receive()
        path.write_text(original)

    def test_missing_extra_and_linked_payloads(self):
        payload = self.root / "accepted-primary.tsv"
        raw = payload.read_bytes()
        payload.unlink()
        with self.assertRaises(ValueError):
            self.receive()
        payload.write_bytes(raw)
        extra = self.root / "extra.tsv"
        extra.write_text("not in the receipt")
        with self.assertRaises(ValueError):
            self.receive()
        extra.unlink()
        payload.unlink()
        payload.symlink_to(self.root / "accepted-sensitivity.tsv")
        with self.assertRaises(ValueError):
            self.receive()
        payload.unlink()
        payload.write_bytes(b"synthetic-evil\n")
        with self.assertRaises(ValueError):
            self.receive()

    def test_scientific_claim_and_cross_link_rejected_even_when_rehashed(self):
        for field, value in (
            ("scientific_admission", "true"),
            ("scope", "clinical"),
            ("discovery_manifest_sha256", "0" * 64),
            ("frozen_membership_sha256", "0" * 64),
        ):
            original = self.summary[field]
            self.summary[field] = value
            self.repin_summary()
            with self.assertRaises(ValueError):
                self.receive()
            self.summary[field] = original
        (self.root / "discovery" / "M.tsv").write_text("synthetic-changed\n")
        self.refresh()
        with self.assertRaises(ValueError):
            self.receive()

    def test_bad_key_table(self):
        path = self.root / "summary.tsv"
        original = path.read_text()
        for changed in (original + "scope\tsynthetic_only\n", original + "broken\n"):
            path.write_text(changed)
            with self.assertRaises(ValueError):
                self.receive()

    def test_linked_receipt_and_missing_study_file(self):
        target = self.root / "summary.tsv"
        raw = target.read_bytes()
        target.unlink()
        target.symlink_to(self.root / "output-hashes.tsv")
        with self.assertRaises(ValueError):
            self.receive()
        target.unlink()
        target.write_bytes(raw)
        (self.root / "discovery" / "M.tsv").unlink()
        with self.assertRaises(ValueError):
            self.receive()

    def test_linked_directory_and_bad_root(self):
        with self.assertRaises(ValueError):
            verify_named_artifacts(self.root / "missing", "0" * 64)
        directory = self.root / "discovery"
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "discovery"
            directory.rename(target)
            directory.symlink_to(target, target_is_directory=True)
            with self.assertRaises(ValueError):
                self.receive()
