"""Exercise the CPIC metadata contracts offline. No workbooks or source values."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pgx_cpic_snapshot as snap  # noqa: E402

ROOT = snap.silver.ROOT
WORKFLOW = ROOT / ".github/workflows/t06-cpic-source.yml"
RECEIPT = "t06-cpic-snapshots.json"


class SnapshotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.context = {
            "GITHUB_REPOSITORY": "edithatogo/rare-venomics",
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_REF": "refs/pull/18/merge",
            "GITHUB_SHA": "e" * 40,
            "GITHUB_RUN_ID": "200",
            "GITHUB_RUN_ATTEMPT": "2",
            "RUNNER_TEMP": self.temp.name,
        }
        self.enterContext(patch.dict(os.environ, self.context))
        self.enterContext(patch("socket.getaddrinfo", side_effect=AssertionError("offline")))
        self.profile = json.loads((ROOT / snap.PROFILE).read_bytes())
        self.result = {
            "stats": self.profile["output_counts"],
            "query": self.profile["query"],
            "files": {name: self.profile["files"][name] for name in snap.silver.TABLES},
            "source_manifest_set_sha256": self.profile["source_manifest_set_sha256"],
            "per_source": ["must stay ephemeral"],
        }
        self.generate = self.enterContext(
            patch.object(snap.silver, "generate", return_value=self.result)
        )

    def test_both_editions_match_and_only_aggregates_leave(self) -> None:
        snap.main()
        self.generate.assert_called_once()
        self.assertFalse(self.generate.call_args.args[0].parent.exists())
        receipt = (self.folder / RECEIPT).read_text()
        data = json.loads(receipt)
        self.assertEqual(data["source_revision"], "e" * 40)
        self.assertEqual((data["run_id"], data["run_attempt"]), ("200", "2"))
        self.assertEqual(data["ref"], "refs/pull/18/merge")
        self.assertEqual(data["event"], "pull_request")
        self.assertEqual([e["edition"] for e in data["editions"]], ["2026-10-26", "2026-12-11"])
        self.assertEqual(sum(e["archived_bytes"] for e in data["editions"]), 4430860)
        for edition in data["editions"]:
            self.assertEqual(
                [edition[k] for k in ("selected", "storage_only", "metadata_only")], [15, 1, 769]
            )
        for value in ("must stay ephemeral", "https://", "per_source", "source_record_id"):
            self.assertNotIn(value, receipt)
        self.assertEqual(data["query"]["joined_rows"], 214764)
        self.assertEqual(data["stats"]["mapped_hgnc_genes"], 0)
        for field in (
            "live_comparison",
            "publication",
            "native_support_admitted",
            "scientific_acceptance",
        ):
            self.assertIs(data[field], False)
        with self.assertRaises(FileExistsError):
            snap.main()
        self.assertEqual(receipt, (self.folder / RECEIPT).read_text())

    def test_main_dispatch(self) -> None:
        with patch.dict(
            os.environ, GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF="refs/heads/main"
        ):
            runpy.run_path(str(Path(snap.__file__)), run_name="__main__")
        self.assertEqual(
            json.loads((self.folder / RECEIPT).read_text())["event"], "workflow_dispatch"
        )

    def test_wrong_context_never_fetches(self) -> None:
        for name, value in (
            ("GITHUB_REPOSITORY", "another/project"),
            ("GITHUB_SHA", "main"),
            ("GITHUB_RUN_ATTEMPT", "0"),
            ("GITHUB_RUN_ID", "2\n"),
            ("GITHUB_REF", "refs/pull/18/head"),
            ("GITHUB_EVENT_NAME", "push"),
            ("GITHUB_EVENT_NAME", "workflow_dispatch"),
        ):
            with (
                self.subTest(name=name),
                patch.dict(os.environ, {name: value}),
                self.assertRaises(ValueError),
            ):
                snap.main()
        self.generate.assert_not_called()

    def test_inputs_fail_before_fetch(self) -> None:
        p = self.folder / "reviewed"
        p.write_bytes(b"changed")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        (self.folder / "alias").symlink_to(p)
        for name, sha in (("reviewed", "0" * 64), ("alias", digest)):
            with self.assertRaises(ValueError):
                snap.checked(self.folder, name, sha)
        with patch.object(snap.silver, "HUB_REVISION", "main"), self.assertRaises(ValueError):
            snap.verify()
        with (
            patch.object(
                snap, "PINS", {**snap.PINS, "2026-12-11": (snap.PINS["2026-12-11"][0], "1" * 64)}
            ),
            self.assertRaises(ValueError),
        ):
            snap.verify()
        with (
            patch.object(snap.silver, "load_inputs", return_value=snap.silver.load_inputs()[:-1]),
            self.assertRaises(ValueError),
        ):
            snap.verify()
        self.generate.assert_not_called()

    def test_reject_mismatched_storage_or_selected_record(self) -> None:
        for edition, (p, _) in snap.PINS.items():
            register = json.loads((ROOT / p).read_bytes())
            specs = [r for r in snap.silver.load_inputs() if r["edition"] == edition]
            for key in (
                "source_record_id",
                "gene_symbol",
                "source_url",
                "size_bytes",
                "sha256",
                "manifest_path",
            ):
                changed = copy.deepcopy(specs)
                changed[0][key] = snap.silver.MANIFEST_PATHS[2]
                with self.subTest(edition=edition, key=key), self.assertRaises(ValueError):
                    snap.reconcile(edition, register, changed)
            altered = copy.deepcopy(specs)
            next(s for s in altered if s["source_record_id"] == 1405723)["gene_symbol"] = "OTHER"
            with self.assertRaises(ValueError):
                snap.reconcile(edition, register, altered)
            for change in (
                {"catalogue_count": 784},
                {"edition": "latest"},
                {"status_counts": {}},
                {"files": register["files"][:-1]},
                {"files": register["files"][:1] * 16},
            ):
                with self.assertRaises(ValueError):
                    snap.reconcile(edition, {**register, **change}, specs)

    def test_projected_counts_hashes_and_hold_flags_are_exact(self) -> None:
        for key in ("query", "stats", "files", "source_manifest_set_sha256"):
            with (
                self.subTest(field=key),
                patch.dict(self.result, {key: {}}),
                self.assertRaises(ValueError),
            ):
                snap.main()
        with (
            patch.dict(self.result["stats"], scientific_admission=0),
            self.assertRaises(ValueError),
        ):
            snap.main()
        self.assertFalse((self.folder / RECEIPT).exists())

    def test_live_api_is_separate_and_manual(self) -> None:
        workflow = WORKFLOW.read_text()
        condition = "github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'"
        for name in ("primary-cpic-source-probe", "primary-cpic-workbook"):
            guard = workflow.split(f"\n  {name}:\n", 1)[1].split("runs-on:", 1)[0]
            self.assertIn(condition, guard)
            self.assertNotIn("pull_request", guard)
        jobs = workflow.split("\n  dated-cpic-snapshots:", 1)[1]
        archive, corpus = jobs.split("\n  primary-cpic-corpus:", 1)
        tests, live = corpus.split("id: live")
        self.assertIn("python scripts/pgx_cpic_snapshot.py", archive)
        self.assertIn("pull_request", archive)
        self.assertNotIn("needs:", jobs)
        self.assertNotIn("bash scripts/pgx_cpic_corpus.sh ", archive + tests)
        self.assertNotIn("api.cpicpgx.org", archive + tests)
        self.assertIn("test_pgx_reference_compare.sh", tests)
        self.assertIn("--test pgx_reference", tests)
        self.assertIn("if: " + condition, live)
        self.assertIn(
            'bash scripts/pgx_cpic_corpus.sh "$RUNNER_TEMP/t06-cpic-corpus.json" 2026-12-11', live
        )
        for name in (
            snap.PROFILE,
            *snap.silver.MANIFEST_PATHS,
            snap.silver.HGNC_REGISTRY,
            *(v[0] for v in snap.PINS.values()),
        ):
            self.assertIn(f"      - '{name}'", workflow)
