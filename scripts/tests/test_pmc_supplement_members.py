"""Synthetic controls for fixed supplement member inventories and notice-only evidence."""

from __future__ import annotations

import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pmc_supplement_members as members

REVISION = "a" * 40
PRIVATE_ROW = b"scientific-row-do-not-retain\t12345\n"


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def zip_bytes(entries, comment=b""):
    stream = io.BytesIO()
    with warnings.catch_warnings(), zipfile.ZipFile(stream, "w") as archive:
        warnings.simplefilter("ignore", UserWarning)
        for name, data in entries:
            archive.writestr(name, data)
        archive.comment = comment
    return stream.getvalue()


class SupplementMemberTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.root = self.base / "checkout"
        self.work = self.base / "work"
        self.work.mkdir()
        for path, _digest in members.BINDINGS.values():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((members.ROOT / path).read_bytes())
        self.ledger = json.loads((members.ROOT / members.LEDGER_PATH).read_bytes())
        self.write_ledger()
        self.batch = members.acquisition.load_batch(members.ROOT, members.BATCH_PATH)

    def write_ledger(self):
        target = self.root / members.LEDGER_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(encoded(self.ledger))

    def synthetic(self, entries=None, comment=b""):
        if entries is None:
            entries = [
                ("data.tsv", PRIVATE_ROW),
                ("LICENSE.txt", b"Copyright Example Authors\nCreative Commons CC-BY-4.0\n"),
                (
                    "README.md",
                    b"Authors: Example Authors\nlicense\t12345\nlicense,67890\nunrelated prose\n",
                ),
            ]
        raw = zip_bytes(entries, comment)
        source = replace(
            self.batch.sources[0],
            expected_bytes=len(raw),
            expected_sha256=members.acquisition.digest(raw),
        )
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            info = archive.infolist()
            pin = (
                source.name,
                len(raw),
                members.acquisition.digest(raw),
                sum(not item.is_dir() for item in info),
                len(info),
                sum(item.file_size for item in info),
            )
        batch = replace(self.batch, sources=(source,))
        path = self.work / source.name
        path.write_bytes(raw)
        return source, batch, path, raw, {source.accession: pin}

    def inspect_fixture(self, entries=None, comment=b""):
        source, batch, path, _raw, pins = self.synthetic(entries, comment)
        with patch.object(members, "PINS", pins):
            return members.inspect_members(source, path, batch)

    def test_actual_ledger_binds_three_measured_archives_without_rewriting_initial_ledger(self):
        batch, ledger = members.load_ledger(members.ROOT)
        self.assertEqual(3, len(batch.sources))
        self.assertEqual(5_576_168, sum(source.expected_bytes for source in batch.sources))
        self.assertEqual(
            [members.PINS[source.accession][2] for source in batch.sources],
            [source.expected_sha256 for source in batch.sources],
        )
        self.assertTrue(all(source.expected_sha256 is None for source in self.batch.sources))
        self.assertFalse(ledger["publication"])
        self.assertFalse(ledger["raw_retention"])
        self.assertFalse(ledger["scientific_admission"])
        self.assertEqual(
            "a7d7da5074093aac084296fdd105696944107ee3153ac4989e4561886785eb5b",
            members.acquisition.digest((members.ROOT / members.INITIAL_LEDGER_PATH).read_bytes()),
        )

    def test_ledger_rejects_scope_limit_source_and_identity_changes(self):
        original = copy.deepcopy(self.ledger)
        mutations = [
            lambda value: value.update(schema_version=True),
            lambda value: value.update(schema_version=2),
            lambda value: value.update(inspection_id="unreviewed"),
            lambda value: value.update(publication=True),
            lambda value: value.update(raw_retention=True),
            lambda value: value.update(scientific_admission=True),
            lambda value: value.update(production_accepted=True),
            lambda value: value.update(consumer_stages=["scientific-analysis"]),
            lambda value: value["member_limits"].update(max_notice_bytes=999999),
            lambda value: value["initial_batch"].update(path="other.json"),
            lambda value: value["initial_batch"].update(sha256="0" * 64),
            lambda value: value["original_limits"].update(retries=9),
            lambda value: value.update(objects=[]),
            lambda value: value["objects"].__setitem__(0, None),
            lambda value: value["objects"].__setitem__(0, value["objects"][1]),
            lambda value: value["objects"][0].update(pmcid="PMC0000000"),
            lambda value: value["objects"][0].update(name="different.zip"),
            lambda value: value["objects"][0].update(source_url="https://example.invalid/file.zip"),
            lambda value: value["objects"][0].update(size_bytes=True),
            lambda value: value["objects"][0].update(sha256="0" * 64),
            lambda value: value["objects"][0].update(publication=True),
            lambda value: value["objects"][0].update(member_redistribution_review="approved"),
            lambda value: value["objects"][0].update(expected_members=1),
            lambda value: value["objects"][0].update(expected_files=True),
            lambda value: value["objects"][0].update(expected_uncompressed_bytes=1),
        ]
        for mutation in mutations:
            self.ledger = copy.deepcopy(original)
            mutation(self.ledger)
            self.write_ledger()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                members.load_ledger(self.root)
        self.ledger = original
        self.write_ledger()
        (self.root / members.BATCH_PATH).write_text("{}")
        with self.assertRaisesRegex(ValueError, "evidence bytes"):
            members.load_ledger(self.root)

    def test_duplicate_ledger_keys_and_changed_receiving_status_are_rejected(self):
        target = self.root / members.LEDGER_PATH
        target.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            members.load_ledger(self.root)
        self.write_ledger()
        path = self.root / members.RECEIVING_PATH
        value = json.loads(path.read_bytes())
        value["observed_receipt_summary"]["status"] = "incomplete"
        raw = encoded(value)
        path.write_bytes(raw)
        digest = members.acquisition.digest(raw)
        self.ledger["byte_receiving"]["sha256"] = digest
        self.write_ledger()
        bindings = {**members.BINDINGS, "byte_receiving": (members.RECEIVING_PATH, digest)}
        with (
            patch.object(members, "BINDINGS", bindings),
            self.assertRaisesRegex(ValueError, "receiving is incomplete"),
        ):
            members.load_ledger(self.root)

    def test_missing_fixed_pin_and_changed_batch_adapter_fail_closed(self):
        pins = dict(members.PINS)
        pins["unreviewed"] = pins.pop(self.batch.sources[0].accession)
        with patch.object(members, "PINS", pins), self.assertRaisesRegex(ValueError, "missing"):
            members.load_ledger(self.root)
        with (
            patch.object(
                members.acquisition,
                "load_batch",
                return_value=replace(self.batch, adapter="other"),
            ),
            self.assertRaisesRegex(ValueError, "boundary differs"),
        ):
            members.load_ledger(self.root)

    def test_complete_inventory_hashes_every_member_without_retaining_data_rows(self):
        source, batch, path, _raw, pins = self.synthetic(comment=b"Copyright archive authors")
        with patch.object(members, "PINS", pins):
            result = members.inspect_members(source, path, batch)
        self.assertTrue(result["member_inventory_complete"])
        self.assertEqual(3, len(result["members"]))
        self.assertEqual(
            members.acquisition.digest(PRIVATE_ROW),
            next(row["sha256"] for row in result["members"] if row["name"] == "data.tsv"),
        )
        self.assertEqual(
            sorted(row["name"] for row in result["members"]),
            [row["name"] for row in result["members"]],
        )
        self.assertTrue(all(row["type"] == "file" for row in result["members"]))
        self.assertNotIn("scientific-row-do-not-retain", json.dumps(result))
        self.assertNotIn("12345", json.dumps(result))
        self.assertNotIn("67890", json.dumps(result))
        self.assertTrue(result["format_check"]["member_names_retained"])
        self.assertFalse(result["format_check"]["rows_inspected"])
        self.assertFalse(result["member_notices_reviewed"])
        self.assertFalse(result["article_to_member_licence_inference"])
        self.assertFalse(result["public_redistribution_approved"])
        self.assertEqual("pending_source_specific_review", result["rights_status"])
        self.assertEqual([source.name], [item.name for item in self.work.iterdir()])
        notice = next(row for row in result["notice_candidates"] if row["name"] == "LICENSE.txt")
        self.assertEqual([1, 2], [line["line"] for line in notice["excerpts"]])
        self.assertFalse(notice["complete_notice_text_retained"])

    def test_directories_comments_and_binary_notices_remain_explicit(self):
        info = zipfile.ZipInfo("data.bin")
        info.comment = b"Copyright member attribution"
        result = self.inspect_fixture(
            [
                ("folder/", b""),
                ("folder/LICENSE.pdf", b"binary-body-do-not-retain"),
                ("folder/README.txt", b"no express attribution here"),
                (info, PRIVATE_ROW),
            ],
            comment=b"License: example licence",
        )
        directory = next(row for row in result["members"] if row["type"] == "directory")
        self.assertEqual(0, directory["size_bytes"])
        self.assertEqual(members.acquisition.digest(b""), directory["sha256"])
        self.assertEqual(
            {"archive_comment", "member_comment", "member"},
            {row["location"] for row in result["notice_candidates"]},
        )
        binary = next(row for row in result["notice_candidates"] if row["name"].endswith(".pdf"))
        self.assertEqual("unsupported_notice_file_format", binary["status"])
        self.assertEqual([], binary["excerpts"])
        self.assertNotIn("binary-body-do-not-retain", json.dumps(result))
        self.assertFalse(result["public_redistribution_approved"])

    def test_notice_detection_excerpts_and_encoding_are_bounded(self):
        for name in ("LICENSE", "folder/LICENCE-MIT.txt", "README.md", "COPYING", "TERMS.rst"):
            with self.subTest(name=name):
                self.assertTrue(members.notice_candidate(name))
        for name in ("data.csv", "sample.xlsx", "not-readme.txt"):
            with self.subTest(name=name):
                self.assertFalse(members.notice_candidate(name))
        self.assertEqual("unsupported_text_encoding", members.notice_text(b"\xff")["status"])
        self.assertEqual(
            "nontext_control_characters", members.notice_text(b"License:\x00")["status"]
        )
        self.assertEqual(
            "no_supported_notice_lines", members.notice_text(b"ordinary data labels")["status"]
        )
        raw = (
            b"\xef\xbb\xbfCopyright Authors\r\n"
            + b"license\tdata-row\r\n"
            + ("Copyright " + "x" * 513 + "\n").encode()
            + b"Permission to reuse\n" * 20
        )
        result = members.notice_text(raw)
        self.assertEqual(16, len(result["excerpts"]))
        self.assertEqual(7, result["matching_lines_omitted"])
        self.assertNotIn("data-row", json.dumps(result))
        self.assertFalse(result["complete_notice_text_retained"])

    def test_notice_file_byte_total_and_candidate_budgets_do_not_dump_text(self):
        result = self.inspect_fixture([("LICENSE.txt", b"x" * 16385)])
        self.assertEqual("notice_byte_budget_exceeded", result["notice_candidates"][0]["status"])
        self.assertEqual([], result["notice_candidates"][0]["excerpts"])
        with patch.dict(members.LIMITS, max_total_notice_bytes=40, max_notice_candidates=2):
            result = self.inspect_fixture(
                [
                    ("LICENSE.txt", b"Copyright " + b"x" * 15),
                    ("NOTICE.txt", b"Copyright " + b"y" * 15),
                    ("README.txt", b"Authors: example"),
                ]
            )
        self.assertEqual(
            [
                "bounded_notice_excerpts",
                "notice_byte_budget_exceeded",
                "notice_candidate_budget_exceeded",
            ],
            [row["status"] for row in result["notice_candidates"]],
        )
        self.assertFalse(result["public_redistribution_approved"])

    def test_changed_archive_hash_and_member_structure_fail_before_evidence(self):
        source, batch, path, _raw, pins = self.synthetic()
        with patch.object(members, "PINS", pins):
            with self.assertRaisesRegex(ValueError, "pinned byte identity"):
                members.inspect_members(replace(source, expected_sha256="0" * 64), path, batch)
            pin = pins[source.accession]
            pins[source.accession] = (*pin[:3], pin[3] + 1, *pin[4:])
            with self.assertRaisesRegex(ValueError, "structure differs"):
                members.inspect_members(source, path, batch)

    def test_unsafe_duplicate_link_and_ambiguous_paths_are_rejected(self):
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        cases = [
            [("../outside", b"x")],
            [("/absolute", b"x")],
            [("folder//alias", b"x")],
            [("./alias", b"x")],
            [("bad\\path", b"x")],
            [("C:/file", b"x")],
            [("same", b"x"), ("same", b"y")],
            [("same", b"x"), ("SAME", b"y")],
            [("decomposed-e\u0301", b"x")],
            [("bad\x7fname", b"x")],
            [("x" * 513, b"x")],
            [(link, b"target")],
            [("folder/", b"not empty")],
        ]
        for entries in cases:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.inspect_fixture(entries)
        self.assertFalse((self.base / "outside").exists())

    def test_encrypted_and_crc_corrupted_archives_are_rejected(self):
        for encrypted in (True, False):
            source, batch, path, raw, _pins = self.synthetic([("data", b"content")])
            damaged = bytearray(raw)
            if encrypted:
                damaged[6] |= 1
                index = damaged.index(b"PK\x01\x02")
                damaged[index + 8] |= 1
            else:
                damaged[30 + len("data")] ^= 1
            path.write_bytes(damaged)
            source = replace(source, expected_sha256=members.acquisition.digest(damaged))
            batch = replace(batch, sources=(source,))
            with (
                self.subTest(encrypted=encrypted),
                self.assertRaises((ValueError, zipfile.BadZipFile)),
            ):
                members.inspect_members(source, path, batch)

    def test_member_size_and_time_bounds_are_enforced_after_shared_validation(self):
        source, batch, path, _raw, pins = self.synthetic([("data", b"content")])
        with (
            patch.object(members, "PINS", pins),
            patch.dict(members.LIMITS, max_member_bytes=3),
            self.assertRaisesRegex(ValueError, "member bound"),
        ):
            members.inspect_members(source, path, batch)
        original = members.acquisition.inspect(source, path, batch)
        with (
            patch.object(members, "PINS", pins),
            patch.object(members.acquisition, "inspect", return_value=original),
            patch.object(members.time, "monotonic", side_effect=[0, 181]),
            self.assertRaisesRegex(ValueError, "time budget"),
        ):
            members.inspect_members(source, path, batch)

    def test_ephemeral_inspection_uses_shared_download_and_cleans_success_or_failure(self):
        for failed in (False, True):
            source, batch, path, raw, pins = self.synthetic()
            path.unlink()
            record = {}

            def download(_source, destination, _batch, raw=raw, failed=failed):
                destination.write_bytes(raw)
                if failed:
                    raise OSError("private-error-not-for-receipt")
                return _source.url

            with (
                patch.object(members, "PINS", pins),
                patch.object(members.acquisition, "download", side_effect=download) as fetch,
            ):
                members.inspect_batch(batch, self.work, record)
            self.assertEqual(1, fetch.call_count)
            self.assertEqual("incomplete" if failed else "all_members_verified", record["status"])
            self.assertFalse(record["raw_retained"])
            self.assertEqual([], list(self.work.iterdir()))
            self.assertNotIn("private-error-not-for-receipt", json.dumps(record))

    def test_inspection_disk_and_external_work_requirements_fail_closed(self):
        _source, batch, path, _raw, pins = self.synthetic()
        path.unlink()
        with (
            patch.object(members, "PINS", pins),
            patch.object(members.shutil, "disk_usage", return_value=Mock(free=0)),
            patch.object(members.acquisition, "download") as fetch,
        ):
            record = {}
            members.inspect_batch(batch, self.work, record)
            fetch.assert_not_called()
            self.assertEqual("incomplete", record["status"])
            self.assertFalse(record["raw_retained"])
        for bad in (self.work / "missing", members.ROOT):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                members.inspect_batch(batch, bad, {})
        link = self.base / "linked-work"
        link.symlink_to(self.work, target_is_directory=True)
        with self.assertRaises(ValueError):
            members.inspect_batch(batch, link, {})

    def context(self):
        return {
            "GITHUB_ACTIONS": "true",
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_OS": "Linux",
            "GITHUB_REPOSITORY": members.REPOSITORY,
            "GITHUB_REPOSITORY_ID": members.REPOSITORY_ID,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_SHA": REVISION,
            "GITHUB_WORKFLOW_REF": (
                f"{members.REPOSITORY}/{members.WORKFLOW_PATH}@refs/heads/main"
            ),
            "GITHUB_RUN_ID": "123",
            "GITHUB_RUN_ATTEMPT": "1",
        }

    def test_exact_manual_hosted_source_context_and_current_main_are_required(self):
        context = self.context()
        with (
            patch.dict(os.environ, context, clear=True),
            patch.object(
                members.subprocess,
                "check_output",
                side_effect=[REVISION, REVISION + "\trefs/heads/main"],
            ),
            patch.object(members.subprocess, "run") as run,
        ):
            members.require_source(members.ROOT, REVISION)
            self.assertEqual(2, run.call_count)
            self.assertTrue(all(call.kwargs["check"] for call in run.call_args_list))
        for key, value in (
            ("GITHUB_ACTIONS", "false"),
            ("RUNNER_ENVIRONMENT", "self-hosted"),
            ("RUNNER_OS", "Windows"),
            ("GITHUB_REPOSITORY", "other/repository"),
            ("GITHUB_REPOSITORY_ID", "1"),
            ("GITHUB_EVENT_NAME", "schedule"),
            ("GITHUB_REF", "refs/heads/draft"),
            ("GITHUB_SHA", "b" * 40),
            ("GITHUB_WORKFLOW_REF", "other"),
            ("GITHUB_RUN_ID", "not-a-run"),
            ("GITHUB_RUN_ATTEMPT", "0"),
        ):
            with (
                self.subTest(key=key),
                patch.dict(os.environ, {**context, key: value}, clear=True),
                self.assertRaises(ValueError),
            ):
                members.require_source(members.ROOT, REVISION)
        with self.assertRaises(ValueError):
            members.require_source(members.ROOT, "main")
        with self.assertRaises(ValueError):
            members.require_source(self.root, REVISION)
        with patch.object(members.acquisition, "__file__", str(self.base / "foreign.py")):
            with self.assertRaisesRegex(ValueError, "outside"):
                members.require_source(members.ROOT, REVISION)
        with (
            patch.dict(os.environ, context, clear=True),
            patch.object(
                members.subprocess,
                "check_output",
                side_effect=["b" * 40, REVISION + "\trefs/heads/main"],
            ),
            self.assertRaisesRegex(ValueError, "current main"),
        ):
            members.require_source(members.ROOT, REVISION)
        with (
            patch.dict(os.environ, context, clear=True),
            patch.object(
                members.subprocess,
                "check_output",
                side_effect=[REVISION, "b" * 40 + "\trefs/heads/main"],
            ),
            self.assertRaisesRegex(ValueError, "current main"),
        ):
            members.require_source(members.ROOT, REVISION)
        with (
            patch.dict(os.environ, context, clear=True),
            patch.object(
                members.subprocess,
                "check_output",
                side_effect=[REVISION, REVISION + "\trefs/heads/main"],
            ),
            patch.object(
                members.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(1, ["git"]),
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            members.require_source(members.ROOT, REVISION)

    def arguments(self, destination=None):
        return [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(destination or self.base / "receipt.json"),
        ]

    def test_cli_preserves_pending_rights_and_rechecks_source_after_inspection(self):
        def inspect(_batch, _work, receipt):
            receipt.update(status="all_members_verified", verified_objects=3)

        with (
            patch.object(members, "ROOT", self.root),
            patch.object(members, "require_source") as source,
            patch.object(members, "inspect_batch", side_effect=inspect),
        ):
            self.assertEqual(0, members.main(self.arguments()))
        self.assertEqual(2, source.call_count)
        result = json.loads((self.base / "receipt.json").read_bytes())
        self.assertEqual("pending_source_specific_review", result["rights_status"])
        self.assertFalse(result["publication"])
        self.assertFalse(result["scientific_admission"])
        self.assertFalse(result["rows_inspected"])

    def test_cli_source_failure_and_changed_source_are_sanitized(self):
        for later in (False, True):
            destination = self.base / f"failure-{later}.json"

            def inspect(_batch, _work, receipt):
                receipt.update(status="all_members_verified")

            failures = (
                [None, ValueError("private-source-detail")]
                if later
                else [ValueError("private-source-detail")]
            )
            with (
                patch.object(members, "ROOT", self.root),
                patch.object(members, "require_source", side_effect=failures),
                patch.object(members, "inspect_batch", side_effect=inspect) as run,
            ):
                self.assertEqual(1, members.main(self.arguments(destination)))
            self.assertEqual(int(later), run.call_count)
            result = destination.read_text()
            self.assertIn('"failure_type": "ValueError"', result)
            self.assertNotIn("private-source-detail", result)

    def test_receipt_conflicts_symlinks_and_limits_do_not_overwrite(self):
        destination = self.base / "occupied.json"
        destination.write_text("keep")
        with self.assertRaises(ValueError):
            members.main(self.arguments(destination))
        self.assertEqual("keep", destination.read_text())
        link = self.base / "linked.json"
        link.symlink_to(destination)
        with self.assertRaises(ValueError):
            members.write_receipt(link, {})
        with self.assertRaises(ValueError):
            members.receipt_path(members.ROOT / "untracked-member-receipt.json")
        with patch.dict(members.LIMITS, max_report_bytes=1), self.assertRaises(ValueError):
            members.write_receipt(self.base / "oversized.json", {"status": "invented"})
        with self.assertRaises(ValueError):
            members.write_receipt(self.base / "nonfinite.json", {"value": float("nan")})
        self.assertFalse((self.base / "oversized.json").exists())

    def test_receipt_created_during_work_and_final_open_race_are_preserved(self):
        for final_race in (False, True):
            destination = self.base / f"race-{final_race}.json"
            original = members.receipt_path
            checks = [0]

            def checked(path, original=original, checks=checks, final_race=final_race):
                result = original(path)
                checks[0] += 1
                if final_race and checks[0] == 3:
                    path.write_text("competing")
                return result

            def inspect(_batch, _work, receipt, final_race=final_race, destination=destination):
                if not final_race:
                    destination.write_text("competing")
                receipt["status"] = "all_members_verified"

            with (
                patch.object(members, "ROOT", self.root),
                patch.object(members, "require_source"),
                patch.object(members, "inspect_batch", side_effect=inspect),
                patch.object(members, "receipt_path", side_effect=checked),
            ):
                self.assertEqual(1, members.main(self.arguments(destination)))
            self.assertEqual("competing", destination.read_text())

    def test_parent_symlink_created_during_work_does_not_receive_metadata(self):
        parent = self.base / "new-parent"
        outside = self.base / "outside"
        outside.mkdir()
        destination = parent / "nested" / "receipt.json"

        def inspect(_batch, _work, receipt):
            parent.symlink_to(outside, target_is_directory=True)
            receipt["status"] = "all_members_verified"

        with (
            patch.object(members, "ROOT", self.root),
            patch.object(members, "require_source"),
            patch.object(members, "inspect_batch", side_effect=inspect),
        ):
            self.assertEqual(1, members.main(self.arguments(destination)))
        self.assertEqual([], list(outside.iterdir()))

    def test_existing_workflow_exposes_only_default_off_manual_member_inspection(self):
        workflow = (members.ROOT / members.WORKFLOW_PATH).read_text()
        call, dispatch = workflow.split("  workflow_dispatch:", 1)
        self.assertNotIn("inspect_pmc_supplement_members", call)
        declaration = dispatch.split("\npermissions:", 1)[0]
        self.assertIn("      inspect_pmc_supplement_members:", declaration)
        self.assertIn("        default: false", declaration)
        job = workflow.split("  pmc-supplement-member-inspection:", 1)[1]
        for required in (
            "inputs.inspect_pmc_supplement_members",
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "github.event_name == 'workflow_dispatch'",
            "runs-on: ubuntu-24.04",
            "contents: read",
            "python scripts/pmc_supplement_members.py",
            "if: always()",
            "retention-days: 14",
        ):
            self.assertIn(required, job)
        self.assertNotIn("id-token: write", job)
        self.assertNotIn("HF_TOKEN", job)
        self.assertNotIn("--upload", job)

    def test_original_receipt_and_reviewed_runtime_are_independently_pinned(self):
        ledger = self.ledger["acquisition_helper"]
        self.assertNotEqual(ledger["sha256"], members.CURRENT_ACQUISITION_SHA256)
        helper = self.root / ledger["path"]
        self.assertEqual(
            members.acquisition.digest(helper.read_bytes()), members.CURRENT_ACQUISITION_SHA256
        )
        self.assertEqual(members.load_ledger(self.root)[0].adapter, "pmc-supplements")
        ledger["sha256"] = members.CURRENT_ACQUISITION_SHA256
        self.write_ledger()
        with self.assertRaisesRegex(ValueError, "evidence binding"):
            members.load_ledger(self.root)
        ledger["sha256"] = members.BINDINGS["acquisition_helper"][1]
        self.write_ledger()
        helper.write_bytes(helper.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "evidence bytes"):
            members.load_ledger(self.root)


if __name__ == "__main__":
    unittest.main()
