"""Synthetic objects only. Never contact a study or article provider during tests."""

import copy
import hashlib
import http.client
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bronze_study_check as study
import yaml

ROOT = Path(__file__).resolve().parents[2]


def example(data=b"placeholder", name="example.txt"):
    return study.StudyFile(
        "study", name, "https://example.invalid/" + name, len(data), study.acq.digest(data)
    )


class StudyPlanTests(unittest.TestCase):
    def test_reader_and_workflow_cover_exactly_the_same_edition(self):
        plan = study.plan()
        self.assertEqual(len(plan), 17)
        self.assertEqual([len(plan[0]), sum(f.expected_bytes for f in plan[0])], [4, 9755582])
        self.assertTrue(all(f.url.startswith(study.PMC) and f.publisher_md5 for f in plan[0]))
        files = [f for group in plan[1:] for f in group]
        self.assertEqual(len(set(f.url for f in files)), 248)
        self.assertEqual(len(set(f.expected_sha256 for f in files)), 242)
        for accession, n, size in (("MTBLS9306", 70, 6383401400), ("MTBLS5430", 178, 51492653451)):
            selected = [f for f in files if f.accession == accession]
            self.assertEqual(len(selected), n)
            self.assertEqual(sum(f.expected_bytes for f in selected), size)
            self.assertTrue(all(f.url.startswith(study.BASE + accession + "/") for f in selected))
        for batch in plan:
            self.assertLessEqual(sum(item.expected_bytes for item in batch), 4_000_000_000)
            self.assertEqual(len({item.accession for item in batch}), 1)
        workflow = (ROOT / study.pmc.WORKFLOW_PATH).read_text()
        inputs, job = workflow.split("\n  public-study-check:\n")
        self.assertNotIn("verify_public_study_files", inputs.split("  workflow_dispatch:")[0])
        self.assertNotIn("retry_public_study_files", inputs.split("  workflow_dispatch:")[0])
        self.assertNotIn("recovery_start", inputs.split("  workflow_dispatch:")[0])
        for value in [
            "github.event_name == 'workflow_dispatch'",
            "(inputs.verify_public_study_files || inputs.retry_public_study_files ||\n"
            "      (inputs.review_mtbls9306_zip_members && "
            "inputs.review_mtbls9306_zip_members != 'disabled') ||\n"
            "      (inputs.qualify_remaining_article_files && "
            "inputs.qualify_remaining_article_files != 'disabled') ||\n"
            "      (inputs.inspect_investigation_contacts && "
            "inputs.inspect_investigation_contacts != 'disabled') ||\n"
            "      inputs.qualify_pxd021561_supplements)",
            "github.repository == 'edithatogo/rare-venomics'",
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "contents: read",
            "persist-credentials: false",
            "submodules: false",
            "ref: ${{ github.sha }}",
            "max-parallel: 2",
            "fail-fast: false",
            "needs: discovery-intake",
            "batch: ${{ fromJSON(inputs.qualify_pxd021561_supplements && "
            "'[\"acs021561\"]' || inputs.inspect_investigation_contacts == 'all' && "
            '\'["r36", "r153"]\' || '
            "inputs.inspect_investigation_contacts == 'r36' && '[\"r36\"]' || "
            "inputs.inspect_investigation_contacts == 'r153' && '[\"r153\"]' || "
            "inputs.qualify_remaining_article_files == 'all' && "
            '\'["a0", "a1", "a2", "a3"]\' || '
            "inputs.qualify_remaining_article_files == '0' && '[\"a0\"]' || "
            "inputs.qualify_remaining_article_files == '1' && '[\"a1\"]' || "
            "inputs.qualify_remaining_article_files == '2' && '[\"a2\"]' || "
            "inputs.qualify_remaining_article_files == '3' && '[\"a3\"]' || "
            "inputs.review_mtbls9306_zip_members == 'all' && "
            "'[\"z0\", \"z1\"]' || inputs.review_mtbls9306_zip_members == '0' && "
            "'[\"z0\"]' || inputs.review_mtbls9306_zip_members == '1' && "
            "'[\"z1\"]' || !inputs.retry_public_study_files && "
            "'[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]' "
            "|| needs.discovery-intake.outputs.recovery-batches) }}",
            "path: ${{ runner.temp }}/study-receipt.json",
            "if-no-files-found: error",
            "retention-days: 14",
        ]:
            self.assertIn(value, job)
        for token in ["secrets.", "id-token", "write", "upload-folder", "actions/cache"]:
            self.assertNotIn(token, job)
        self.assertEqual(job.count("path:"), 1)

    def test_recovery_matrix_accepts_only_a_suffix_or_the_fixed_contact_review(self):
        workflow = yaml.safe_load((ROOT / study.pmc.WORKFLOW_PATH).read_text())
        triggers = workflow.get("on") or workflow[True]  # YAML 1.1 parses on as true.
        field = triggers["workflow_dispatch"]["inputs"]["recovery_start"]
        self.assertEqual((field["type"], field["default"]), ("string", "0"))
        intake = workflow["jobs"]["discovery-intake"]
        self.assertEqual(
            intake["outputs"]["recovery-batches"], "${{ steps.recovery.outputs.batches }}"
        )
        (step,) = [s for s in intake["steps"] if s.get("id") == "recovery"]
        self.assertEqual(
            step["if"],
            "github.event_name == 'workflow_dispatch' && inputs.retry_public_study_files",
        )
        self.assertEqual(step["shell"], "python")
        self.assertEqual(step["env"], {"START": "${{ inputs.recovery_start }}"})
        self.assertNotIn("${{", step["run"])
        retry = study.recovery(study.plan())
        keys = [f"r{i}" for i in range(len(retry))]
        self.assertEqual(len(keys), 159)
        contacts = [
            key
            for key, source in zip(keys, retry, strict=True)
            if Path(source.name).suffix.lower() in {".txt", ".csv", ".tsv"}
        ]
        self.assertEqual(len(contacts), 20)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "outputs"
            for value in (
                "0",
                "85",
                "158",
                "contact-review",
                "contact-review\n",
                "contacts",
                "34-43",
                "159",
                "999",
                "-1",
                "01",
                "1.0",
                "",
                "0\nbatches=[]",
                "r1",
            ):
                with self.subTest(start=value):
                    output.unlink(missing_ok=True)
                    result = subprocess.run(
                        [sys.executable, "-I", "-c", step["run"]],
                        env={"START": value, "GITHUB_OUTPUT": str(output)},
                        cwd=folder,
                        capture_output=True,
                        timeout=10,
                    )
                    if value in ("0", "85", "158", "contact-review"):
                        self.assertEqual(result.returncode, 0, result.stderr)
                        expected = contacts if value == "contact-review" else keys[int(value) :]
                        self.assertEqual(
                            output.read_text().splitlines(),
                            ["batches=" + json.dumps(expected)],
                        )
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertFalse(output.exists())

    def test_recovery_checkpoint_leaves_every_missing_receipt_uncredited(self):
        checkpoint = study.acq.record(
            ROOT / study.pmc.DIRECTORY / "study-checkpoint-2026-12-26.json",
            expected_digest="d5398cd2cb9c81e032b9355d744791d7f127300246be2611f9efb078e689b6e0",
        )
        self.assertEqual(checkpoint["prior_sha256"], study.PRIOR_DIGEST)
        self.assertEqual(checkpoint["conclusion"], "cancelled")
        self.assertEqual(checkpoint["transfer_credit"], 0)
        self.assertFalse(checkpoint["whole_archive_complete"])
        self.assertTrue(all(checkpoint[key] is False for key in study.PROHIBITED_FLAGS))
        jobs = study.recovery(study.plan())
        done = checkpoint["batches"]
        missing = checkpoint["missing_receipts"]
        start = checkpoint["start_index"]
        self.assertEqual(start, len(done))
        self.assertEqual(checkpoint["plan_length"], len(jobs))
        self.assertEqual([p["batch"] for p in done + missing], list(range(len(jobs))))
        self.assertEqual(len({p["job_id"] for p in done + missing}), len(jobs))
        for source, packet in zip(jobs[:start], done, strict=True):
            self.assertEqual(packet["conclusion"], "success")
            report = packet["receipt"]
            self.assertEqual(report["batch"], packet["batch"])
            self.assertEqual(report["run_id"], checkpoint["run_id"])
            self.assertEqual(report["batch_count"], len(jobs))
            (row,) = report["attempts"]
            self.assertEqual(row["locator_sha256"], study.acq.digest(source.url.encode()))
            self.assertEqual(row["size_bytes"], source.expected_bytes)
            self.assertEqual(row["sha256"], source.expected_sha256 or source.previous_sha256)
            self.assertIs(row["independent_hash_match"], True)
        for packet in missing:
            self.assertIn(packet["conclusion"], ("failure", "cancelled"))
            self.assertNotIn("artifact_id", packet)
            self.assertNotIn("receipt", packet)
        self.assertEqual(
            [checkpoint["pending_unmatched_count"], checkpoint["pending_recheck_count"]],
            [
                sum(s.previous_sha256 is None for s in jobs[start:]),
                sum(s.previous_sha256 is not None for s in jobs[start:]),
            ],
        )

    def test_source_review_accounts_for_the_fixed_register_without_granting_credit(self):
        path = ROOT / study.pmc.DIRECTORY / "administrative-review-2026-12-26.json"
        audit = study.acq.record(path)
        sources = {}
        for item in audit["bindings"]:
            payload = study.acq.record(
                study.acq.local_path(ROOT, item["path"]), expected_digest=item["sha256"]
            )
            sources[Path(item["path"]).name] = payload
        frozen = [r["source_id"] for r in sources["sources.json"]["records"]]
        self.assertEqual(len(set(frozen)), 18)
        rows = audit["records"]
        self.assertEqual([r["source_id"] for r in rows], frozen)
        self.assertFalse(audit["whole_archive_complete"])
        self.assertEqual(audit["new_transfer_credit"], 0)
        self.assertFalse(audit["scientific_admission"])
        old = {r["source_id"]: r for r in sources["coverage-2026-12-25.json"]["records"]}
        articles = {
            r["source_id"]: r for r in sources["article-listings-2026-12-25.json"]["records"]
        }
        self.assertEqual(sum(r["registered_supplements"] for r in rows), 8)
        self.assertEqual(sum("project_terms" in r for r in rows), 7)
        for r in rows:
            key = r["source_id"]
            expected = (
                "partially_archived"
                if old[key]["files"]
                else ("rights_hold" if old[key]["state"] == "rights_hold" else "inventory_pending")
            )
            self.assertEqual(r["status"], expected)
            self.assertFalse(r["complete_source_inventory"])
            self.assertIsNone(r["whole_source_files"])
            self.assertEqual(r["registered_supplements"], len(old[key]["files"]))
            self.assertEqual(r["published_non_image_count"], articles[key].get("non_image_media"))
            self.assertEqual(
                r["additional_declared_media"], articles[key].get("unqualified_media_count")
            )
            if "project_terms" in r:
                self.assertEqual(r["project_terms"]["matched_accession"], key)
                self.assertEqual(r["project_terms"]["status"], 200)
            if key in study.STUDIES:
                info = r["current_deposit"]
                self.assertEqual((info["count"], info["declared_bytes"]), study.STUDIES[key])

    def test_plan_rejects_rebound_members_even_with_a_new_file_pin(self):
        for key, change in [
            ("article", lambda d: d["supplements"].pop()),
            ("article", lambda d: d["supplements"][0].update(licence="unknown")),
            ("index", lambda d: d["studies"].reverse()),
            ("index", lambda d: d["studies"][0].update(provider_revision=3)),
            ("index", lambda d: d["studies"][0]["files"].pop()),
            ("index", lambda d: d["studies"][0]["files"][0].update(file="%2e%2e/b")),
            ("index", lambda d: d["studies"][0]["files"][0].update(file="//x.invalid/")),
            ("index", lambda d: d["studies"][0]["files"][0].update(size_bytes=500_000_001)),
        ]:
            with self.subTest(change=change):
                docs = json.loads((ROOT / study.ARTICLE).read_bytes())
                index = json.loads((ROOT / study.INDEX).read_bytes())
                change(index if key == "index" else docs)
                with (
                    patch.object(study.acq, "record", side_effect=[docs, index]),
                    self.assertRaises(ValueError),
                ):
                    study.plan()
        with patch.object(study, "INDEX_DIGEST", "b" * 64), self.assertRaises(ValueError):
            study.plan()


class StudyCheckTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.path = self.folder / "document"
        free = patch.object(
            study.shutil, "disk_usage", return_value=SimpleNamespace(free=5 * 10**9)
        )
        self.space = free.start()
        self.addCleanup(free.stop)

    def test_counts_without_content(self):
        payload = b"no redistribution email@invalid.example copyright file:///example"
        item = example(payload)
        md5 = hashlib.md5(payload, usedforsecurity=False).hexdigest()
        receipt = {}
        with patch.object(
            study.acq, "download", side_effect=lambda _source, p, _batch: p.write_bytes(payload)
        ):
            self.assertTrue(
                study.check(
                    [
                        item,
                        replace(item, expected_sha256=None, publisher_md5=md5),
                        example(payload, "sample.raw"),
                    ],
                    self.folder,
                    receipt,
                )
            )
        self.assertEqual(list(self.folder.iterdir()), [])
        row, second, opaque = receipt["attempts"]
        self.assertEqual(row["sha256"], item.expected_sha256)
        self.assertEqual(row, second)
        self.assertEqual(
            row["screen"],
            dict(
                container="text",
                email_markers=1,
                local_paths=1,
                notice_markers=2,
                restricted_markers=1,
            ),
        )
        self.assertFalse(opaque["screen"]["contents_reviewed"])
        for text in ["example", "email@", "copyright", item.url, md5]:
            self.assertNotIn(text, json.dumps(receipt))

    def test_failures_leave_no_file_and_next_receipt_survives(self):
        source = example()

        def retrieve(s, p, _):
            self.assertFalse(p.exists())
            p.write_bytes(b"placeholder")
            if s.name == "short.txt":
                raise http.client.IncompleteRead(b"not retained")

        result = {}
        with patch.object(study.acq, "download", side_effect=retrieve):
            self.assertFalse(
                study.check(
                    [
                        replace(source, name="short.txt"),
                        replace(source, expected_bytes=22),
                        replace(source, expected_sha256="f" * 64),
                        replace(source, expected_sha256=None, publisher_md5="0" * 32),
                        replace(source, name="bad.docx"),
                        source,
                    ],
                    self.folder,
                    result,
                )
            )
        self.assertEqual([r["status"] for r in result["attempts"]], ["failed"] * 5 + ["verified"])
        self.assertNotIn("not retained", json.dumps(result))
        self.assertEqual(list(self.folder.iterdir()), [])
        self.space.return_value = SimpleNamespace(free=study.RESERVE)
        with patch.object(study.acq, "download") as download:
            self.assertFalse(study.check([source], self.folder, {}))
            download.assert_not_called()

    def test_document_codec_failure_does_not_stop_the_batch(self):
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_LZMA) as archive:
            archive.writestr("[Content_Types].xml", b"")
            archive.writestr("word/document.xml", b"text")
        with self.assertRaisesRegex(ValueError, "unsupported"):
            study.inspect_document(self.path, ".docx")
        data = b"placeholder"
        report = {}
        with (
            patch.object(study.acq, "download", side_effect=lambda _s, p, _b: p.write_bytes(data)),
            patch.object(study, "inspect_document", side_effect=zlib.error("private detail")),
        ):
            self.assertFalse(
                study.check(
                    [example(), example(data, "sample.docx"), example(data, "next.txt")],
                    self.folder,
                    report,
                )
            )
        entries = report["attempts"]
        self.assertEqual([e["status"] for e in entries], ["verified", "failed", "verified"])
        self.assertNotIn("private detail", json.dumps(report))
        self.assertNotIn("sha256", entries[1])
        self.assertFalse((self.folder / "temporary-object").exists())

    def test_administrative_document_indicators_across_xml_runs(self):
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", b"")
            archive.writestr("xl/workbook.xml", b"<sheet state='veryHidden'/>")
            archive.writestr("xl/comments1.xml", b"<t>do not dis</t><t>tribute</t>")
            archive.writestr("xl/sharedStrings.xml", b"<t>Restricted to research use only</t>")
            archive.writestr("xl/part.rels", b"<Relationship TargetMode = 'External'/>")
        report = study.inspect_document(self.path, ".xlsx")
        for label in ("hidden_sheets", "comment_parts", "external_relationships"):
            self.assertEqual(report[label], 1)
        self.assertEqual(report["restricted_markers"], 3)
        self.assertNotIn("research use", json.dumps(report))

    def test_document_check(self):
        with zipfile.ZipFile(self.path, "w") as f:
            f.writestr("[Content_Types].xml", b"")
            f.writestr("word/document.xml", b"license")
            f.writestr("word/media/image1.png", b"opaque")
            f.writestr("word/foo.rels", b'TargetMode="External"')
        data = self.path.read_bytes()
        report = {}
        with patch.object(
            study.acq, "download", side_effect=lambda _source, p, _batch: p.write_bytes(data)
        ):
            self.assertTrue(study.check([example(data, "article.docx")], self.folder, report))
        counts = report["attempts"][0]["screen"]
        self.assertEqual(counts["members"], 4)
        for field in ("embedded_media", "notice_markers", "external_relationships"):
            self.assertEqual(counts[field], 1)
        with self.assertRaises(ValueError):
            study.inspect_document(self.path, ".xlsx")
        for extra in ["word/vbaProject.bin", "../part", "xl/embeddings/object", "XL/WORKBOOK.XML"]:
            with zipfile.ZipFile(self.path, "w") as f:
                f.writestr("[Content_Types].xml", b"")
                f.writestr("xl/workbook.xml", b"")
                f.writestr(extra, b"")
            with self.assertRaises(ValueError):
                study.inspect_document(self.path, ".xlsx")

    def test_main_guards_and_new_receipt_only(self):
        receipt = self.folder / "receipt.json"
        argv = ["--source-revision", "1" * 40, "--receipt", str(receipt), "--batch"]
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
            study.main([*argv, "0"])
        with (
            patch.dict(os.environ, {"GITHUB_RUN_ID": "4", "GITHUB_RUN_ATTEMPT": "2"}),
            patch.object(study.pmc, "require_source") as guard,
            patch.object(study.subprocess, "run"),
            patch.object(study, "check", side_effect=[True, False]),
        ):
            with self.assertRaises(ValueError):
                study.main([*argv, "-1"])
            guard.reset_mock()
            for expected in [0, 1]:
                self.assertEqual(study.main([*argv, "0"]), expected)
                report = json.loads(receipt.read_bytes())
                self.assertEqual(report["batch_count"], 17)
                self.assertEqual(report["status"], "incomplete" if expected else "verified")
                self.assertFalse(
                    any(
                        report[k]
                        for k in (
                            "publication",
                            "scientific_admission",
                            "disclosure_approved",
                            "raw_retained",
                        )
                    )
                )
                with self.assertRaises(ValueError):
                    study.main([*argv, "0"])
                receipt.unlink()
            self.assertEqual(guard.call_count, 6)

    def test_retry_covers_only_unresolved_items_and_document_indicators(self):
        plan = study.plan()
        prior = study.acq.record(ROOT / study.PRIOR, expected_digest=study.PRIOR_DIGEST)
        self.assertFalse(
            prior["publication"] or prior["disclosure_approved"] or prior["raw_retained"]
        )
        self.assertFalse(prior["transfer_credit"] or prior["scientific_admission"])
        self.assertEqual(len(prior["batches"]), 17)
        observed = {}
        failed = set()
        for batch, items in zip(prior["batches"], plan, strict=True):
            if batch["status"] == "missing_receipt":
                self.assertNotIn("receipt", batch)
                self.assertEqual(batch["verified_files"], 0)
                continue
            report = batch["receipt"]
            payload = (
                json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
            ).encode()
            self.assertEqual(
                batch["member_sha256"], {"study-receipt.json": study.acq.digest(payload)}
            )
            for row, item in zip(report["attempts"], items, strict=True):
                self.assertEqual(row["locator_sha256"], study.acq.digest(item.url.encode()))
                if row["status"] == "failed":
                    failed.add(item.url)
                    continue
                self.assertTrue(row["independent_hash_match"])
                self.assertEqual(row["size_bytes"], item.expected_bytes)
                if item.expected_sha256:
                    self.assertEqual(row["sha256"], item.expected_sha256)
                observed[item.url] = row
        self.assertEqual(len(observed), prior["verified_count"])
        self.assertEqual(sum(i["size_bytes"] for i in observed.values()), prior["verified_bytes"])
        self.assertEqual(len(failed), prior["failed_count"])
        self.assertEqual(len(observed) + len(failed) + prior["missing_file_count"], 252)
        original = {f.url: f for group in plan for f in group}
        retry = study.recovery(plan)
        self.assertTrue(0 < len(retry) <= 252)
        selected = {s.url: s for s in retry}
        self.assertEqual(len(selected), len(retry))
        self.assertEqual(set(selected) | set(observed), set(original))
        repeated = set(selected) & set(observed)
        self.assertEqual(len(repeated), prior["additional_review_count"])
        for url in repeated:
            self.assertIn(Path(original[url].name).suffix.lower(), study.DOCUMENTS)
            self.assertEqual(selected[url].previous_sha256, observed[url]["sha256"])
        documents = {
            url
            for url, source in original.items()
            if Path(source.name).suffix.lower() in study.DOCUMENTS
        }
        self.assertEqual(len(documents), 28)
        self.assertEqual(repeated, documents & set(observed))
        self.assertTrue(documents <= selected.keys())
        self.assertFalse(any(url.lower().endswith(".raw") for url in repeated))
        self.assertTrue(any(item.publisher_md5 for item in retry))
        self.assertTrue(all((s.previous_sha256 or s.expected_sha256) for s in retry))
        self.assertTrue(all(selected[u] == original[u] for u in set(original) - set(observed)))
        with patch.object(study, "PRIOR_DIGEST", "a" * 64), self.assertRaises(ValueError):
            study.recovery(plan)

    def test_attempt_rejects_crossed_paths_receipts_and_false_credit(self):
        plan = study.plan()
        prior = study.acq.record(ROOT / study.PRIOR)

        def first(j):
            return j["batches"][0]["receipt"]["attempts"][0]

        def change_receipt(d, fn):
            b = d["batches"][0]
            fn(b["receipt"])
            msg = json.dumps(b["receipt"], indent=2, sort_keys=True, allow_nan=False) + "\n"
            b["member_sha256"]["study-receipt.json"] = study.acq.digest(msg.encode())

        for mutate in (
            lambda j: j.update(run_id=1),
            lambda j: j.update(index_sha256="f" * 64),
            lambda j: j.update(publication=True),
            lambda j: j.update(source_revision="1" * 40),
            lambda j: j["batches"].pop(),
            lambda j: j["batches"].reverse(),
            lambda j: j["batches"][0].update(status="missing_receipt"),
            lambda j: j["batches"][0].update(status="unknown"),
            lambda j: j["batches"][0].update(verified_files=0),
            lambda j: first(j).update(sha256="a" * 64),
            lambda j: change_receipt(j, lambda r: r.update(run_attempt=2)),
            lambda j: change_receipt(j, lambda r: r.update(publication=True)),
            lambda j: change_receipt(j, lambda r: r.update(scientific_admission=0)),
            lambda j: change_receipt(j, lambda r: r.update(disclosure_approved=True)),
            lambda j: change_receipt(j, lambda r: r.pop("raw_retained")),
            lambda j: change_receipt(j, lambda r: r["attempts"].pop()),
            lambda j: change_receipt(j, lambda r: r["attempts"][0].update(status="failed")),
            lambda j: change_receipt(j, lambda r: r["attempts"][0].update(locator_sha256="1" * 64)),
            lambda j: change_receipt(j, lambda r: r["attempts"][0].update(size_bytes=1)),
            lambda j: change_receipt(
                j, lambda r: r["attempts"][0].update(independent_hash_match=False)
            ),
            lambda j: change_receipt(j, lambda r: r["attempts"][0].update(status="unexpected")),
            lambda j: j.update(additional_review_count=100),
            lambda j: j.update(verified_count=252),
        ):
            with self.subTest(mutate=mutate):
                d = copy.deepcopy(prior)
                mutate(d)
                with (
                    patch.object(study.acq, "record", return_value=d),
                    self.assertRaises(ValueError),
                ):
                    study.recovery(plan)

    def test_a_failure_cannot_supply_a_hash_or_size(self):
        plan = study.plan()
        d = study.acq.record(ROOT / study.PRIOR)
        packet = d["batches"][1]
        failed = next(row for row in packet["receipt"]["attempts"] if row["status"] == "failed")
        failed["size_bytes"] = 1
        payload = (
            json.dumps(packet["receipt"], indent=2, sort_keys=True, allow_nan=False) + "\n"
        ).encode()
        packet["member_sha256"]["study-receipt.json"] = study.acq.digest(payload)
        with (
            patch.object(study.acq, "record", return_value=d),
            self.assertRaisesRegex(ValueError, "failure record"),
        ):
            study.recovery(plan)

    def test_missing_receipt_has_no_success_credit(self):
        plan = study.plan()
        d = study.acq.record(ROOT / study.PRIOR)
        b = d["batches"][1]
        rows = b.pop("receipt")["attempts"]
        succeeded = [s for s in rows if s["status"] == "verified"]
        d["verified_count"] -= len(succeeded)
        d["verified_bytes"] -= sum(s["size_bytes"] for s in succeeded)
        d["additional_review_count"] -= sum(
            1
            for r, s in zip(rows, plan[1], strict=True)
            if r["status"] == "verified" and Path(s.name).suffix.lower() in study.DOCUMENTS
        )
        d["failed_count"] -= len(rows) - len(succeeded)
        d["missing_file_count"] += len(rows)
        d["batches"][1] = {
            k: b[k] for k in ("batch", "job_id", "files", "run_attempt", "job_status")
        }
        d["batches"][1].update(
            status="missing_receipt", verified_files=0, bytes_verified=0, conclusion="timed_out"
        )
        with patch.object(study.acq, "record", return_value=d):
            retry = study.recovery(plan)
            self.assertTrue(all(src in retry for src in plan[1]))

    def test_path_indicators_have_no_stored_addresses(self):
        with zipfile.ZipFile(self.path, "w") as z:
            z.writestr("[Content_Types].xml", b"")
            z.writestr("word/document.xml", b"file:///C:/Users/hidden/work")
            z.writestr(
                "word/_rels/document.xml.rels",
                b'<Relationship TargetMode="External" Target="file:///C:/Users/test/doc"/>'
                b'<Relationship Target="https://example.invalid" TargetMode="External"/>'
                b'<Relationship TargetMode="External" Target="../other"/>'
                b'<Relationship TargetMode="External"/>'
                b'<Relationship Target="ordinary"/>',
            )
            z.writestr("word/media/child.png", b"EXIF example")
        report = study.document_review(self.path, ".docx")
        self.assertEqual(report["external_file_links"], 1)
        self.assertEqual(report["external_web_links"], 1)
        self.assertEqual(report["other_external_links"], 2)
        self.assertEqual(report["parts_with_home_markers"], 2)
        self.assertEqual(report["parts_with_file_uri"], 2)
        self.assertEqual(report["media_not_reviewed"], 1)
        self.assertNotIn("hidden", json.dumps(report))
        self.assertNotIn("example", json.dumps(report))

    def test_repository_contact_counts_only(self):
        self.path.write_bytes(
            b"Study Person Email\tfirst@example.invalid\nStudy Person Last Name\tAny\n"
        )
        report = study.document_review(self.path, ".txt")
        self.assertEqual(report["contact_fields"], 2)
        self.assertEqual(report["contact_fields_with_values"], 2)
        self.assertNotIn("first", json.dumps(report))
        with self.assertRaises(ValueError):
            study.document_review(self.path, ".raw")

    def test_delimiters_and_bom_do_not_hide_contact_field_labels(self):
        for kind, sep in ((".txt", b"\t"), (".tsv", b"\t"), (".csv", b",")):
            with self.subTest(kind=kind):
                self.path.write_bytes(
                    b'\xef\xbb\xbf"Investigation Person First Name"' + sep + b'"Example"\r\n'
                    b"Study Person Address" + sep + b'""\r\n'
                    b"Additional field" + sep + b'"Example"\r\n'
                )
                self.assertEqual(
                    study.document_review(self.path, kind),
                    {"contact_fields": 2, "contact_fields_with_values": 1},
                )

    def test_contact_columns_are_counted_without_exposing_cell_text(self):
        for kind, sep in ((".csv", ","), (".txt", "\t"), (".tsv", "\t")):
            with self.subTest(kind=kind):
                data = "\n" + sep.join(["Table", "Performer", "Comment[Operator]", "e-mail"]) + "\n"
                data += sep.join(['"A' + sep + 'B"', '"private\nfield"', "", ""]) + "\n"
                data += sep.join(["C", "value", '"secret"', ""]) + "\n"
                self.path.write_text(data, encoding="utf-8-sig")
                report = study.document_review(self.path, kind)
                self.assertEqual(report, {"contact_fields": 3, "contact_fields_with_values": 2})
                self.assertNotIn("secret", json.dumps(report))
        self.path.write_text("Operator,Description\n,Example\n")
        self.assertEqual(
            study.document_review(self.path, ".csv"),
            {"contact_fields": 1, "contact_fields_with_values": 0},
        )

    def test_whitespace_preamble_does_not_hide_contact_columns(self):
        for kind, sep in ((".csv", ","), (".txt", "\t"), (".tsv", "\t")):
            with self.subTest(kind=kind):
                body = f"ID{sep}Operator\n1{sep}private\n"
                self.path.write_text(f"  \n {sep} \n" + body, encoding="utf-8-sig")
                self.assertEqual(
                    study.document_review(self.path, kind),
                    {"contact_fields": 1, "contact_fields_with_values": 1},
                )
                for data in ("Preamble\n" + body, f"Heading{sep}label\n" + body, " \n"):
                    self.path.write_text(data)
                    self.assertEqual(
                        study.document_review(self.path, kind), {"contact_review_incomplete": 1}
                    )

    def test_populated_contact_headers_do_not_require_an_email_address(self):
        for kind, sep in ((".csv", ","), (".txt", "\t"), (".tsv", "\t")):
            for header in (
                "Study coordinator",
                "Comment[Investigation Coordinator]",
                "Coordinator name",
                "Contact e-mail",
                "Study Person Last Name",
                "Study Person Last  Name",
                "Contact  Name",
                "Comment[Investigation person mid  initials]",
                "Comment[Investigation Person ORCID]",
            ):
                self.path.write_text(f"ID{sep}{header}\n1{sep}invented\n")
                self.assertEqual(
                    study.document_review(self.path, kind),
                    {"contact_fields": 1, "contact_fields_with_values": 1},
                )

    def test_contact_header_without_data_is_not_an_empty_field_observation(self):
        # A single line can be a record with a value, or a header without further rows.
        for line in ("Study coordinator,invented", "ID,Coordinator name", "Operator"):
            self.path.write_text(line + "\n")
            self.assertEqual(
                study.document_review(self.path, ".csv"), {"contact_review_incomplete": 1}
            )

    def test_leading_person_label_requires_confirmation_of_row_orientation(self):
        for kind, sep in ((".csv", ","), (".txt", "\t"), (".tsv", "\t")):
            for text in (
                "Study Person Email,ID\n",
                "Preamble\nStudy Person Email,\ninvented,1\n",
                "Preamble\nStudy Person Email,ID\n,1\n",
                "Study Person Email,ID\n,1\nSTUDY  PERSON EMAIL,ID\n,2\n",
                "ID,Study coordinator\n1\n",
                "ID,Coordinator\n1,,invented\n",
                "ID,Operator\n1,\n2\n",
                "Study Person Email\nStudy Person Phone\n",
                "Study Person Email,ID\n,1\n",
                "Study Person Email,Contact e-mail\n,invented\n",
                "ID,Contact e-mail\nStudy Person Email,invented\n",
                "ID,Study Person Email\nStudy Person Last Name,invented\nStudy Person First Name,invented\n",
            ):
                self.path.write_text(text.replace(",", sep))
                self.assertEqual(
                    study.document_review(self.path, kind), {"contact_review_incomplete": 1}
                )
            self.path.write_text(f"Study Person Email{sep}\nStudy Person Phone{sep}invented\n")
            self.assertEqual(
                study.document_review(self.path, kind),
                {"contact_fields": 2, "contact_fields_with_values": 1},
            )
            self.path.write_text(f"ID{sep}Coordinator\n1{sep}\n")
            self.assertEqual(
                study.document_review(self.path, kind),
                {"contact_fields": 1, "contact_fields_with_values": 0},
            )

    def test_unreadable_contacts_are_explicitly_unassessed(self):
        for payload in [b"example,\xff\n", b'Name,Operator\n"unclosed', b"values\x00hidden"]:
            with self.subTest(payload=payload):
                self.path.write_bytes(payload)
                self.assertEqual(
                    study.document_review(self.path, ".csv"), {"contact_review_incomplete": 1}
                )

    def test_inventory_directory_remains_opaque_no_archive_extraction(self):
        with zipfile.ZipFile(self.path, "w") as z:
            z.writestr("test/private.bin", b"sample")
            z.writestr("README.txt", b"fiction")
            z.writestr("../private", b"data")
        with patch.object(zipfile.ZipFile, "open", side_effect=AssertionError):
            report = study.document_review(self.path, ".zip")
        self.assertEqual(report["members"], 3)
        self.assertEqual(report["notice_names"], 1)
        self.assertEqual(report["unsafe_paths"], 1)
        self.assertFalse(report["contents_reviewed"])
        self.assertNotIn("private", json.dumps(report))
        self.path.write_bytes(b"bad")
        self.assertEqual(
            study.document_review(self.path, ".zip"),
            dict(contents_reviewed=False, directory_supported=False),
        )

    def test_retry_cli_is_bounded_to_one_unresolved_locator_per_job(self):
        receipt = self.folder / "new.json"
        argv = ["--source-revision", "b" * 40, "--receipt", str(receipt), "--batch"]
        retry = study.recovery(study.plan())
        with (
            patch.dict(os.environ, {"GITHUB_RUN_ID": "4", "GITHUB_RUN_ATTEMPT": "1"}, clear=True),
            patch.object(study.pmc, "require_source") as guard,
            patch.object(study.subprocess, "run") as run,
            patch.object(study, "check", return_value=True) as receive,
        ):
            for i in (0, len(retry) - 1):
                self.assertEqual(study.main([*argv, f"r{i}"]), 0)
                self.assertEqual(receive.call_args.args[0], [retry[i]])
                self.assertIn(study.PRIOR, run.call_args.args[0])
                doc = json.loads(receipt.read_bytes())
                self.assertEqual(doc["source_id"], retry[i].accession)
                self.assertEqual(doc["prior_sha256"], study.PRIOR_DIGEST)
                self.assertEqual(doc["batch_count"], len(retry))
                self.assertEqual(doc["batch"], i)
                self.assertEqual(
                    doc["document_review"], Path(retry[i].name).suffix.lower() in study.DOCUMENTS
                )
                self.assertFalse(
                    doc["publication"] or doc["raw_retained"] or doc["disclosure_approved"]
                )
                receipt.unlink()
            self.assertEqual(guard.call_count, 4)
            for bad in [
                "r00",
                "r",
                "r-1",
                "-0",
                "+1",
                "r 1",
                "０",
                "documents",
                "r1a",
                f"r{len(retry)}",
                "17",
            ]:
                with self.assertRaises(ValueError):
                    study.main([*argv, bad])
            self.assertEqual(receive.call_count, 2)

    def test_existing_publisher_check_and_prior_identity_both_must_match(self):
        data = b"arbitrary"
        sha = study.acq.digest(data)
        md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()
        item = replace(example(data), publisher_md5=md5, expected_sha256=None, previous_sha256=sha)
        report = {"document_review": True, "prior_sha256": study.PRIOR_DIGEST}
        with patch.object(
            study.acq, "download", side_effect=lambda _s, p, _b: p.write_bytes(data)
        ) as receive:
            self.assertFalse(
                study.check(
                    [
                        replace(item, publisher_md5="f" * 32),
                        replace(item, previous_sha256="f" * 64),
                        replace(item, expected_bytes=len(data) + 1),
                        replace(item, expected_sha256="f" * 64),
                        item,
                    ],
                    self.folder,
                    report,
                )
            )
            self.assertEqual(receive.call_args.args[2].limits, study.RETRY_LIMITS)
        self.assertEqual(
            [r.get("failure_type") for r in report["attempts"]],
            [
                "StudyDigestMismatch",
                "StudyDigestMismatch",
                "StudySizeMismatch",
                "StudyDigestMismatch",
                None,
            ],
        )
        self.assertFalse(list(self.folder.iterdir()))

    def test_document_review_is_identity_gated_and_does_not_emit_file_text(self):
        payload = b"ordinary header\tno personal data\nStudy Person Phone\t\nStudy Person Email\t\n"
        report = {"document_review": True}
        good = example(payload)
        bad = replace(good, expected_sha256="f" * 64)
        with (
            patch.object(
                study.acq, "download", side_effect=lambda _s, p, _b: p.write_bytes(payload)
            ),
            patch.object(study, "document_review", wraps=study.document_review) as classify,
        ):
            self.assertFalse(study.check([bad, good], self.folder, report))
        self.assertEqual(classify.call_count, 1)
        failed, approved = report["attempts"]
        self.assertNotIn("administrative", failed)
        self.assertNotIn("ordinary", json.dumps(report))
        self.assertEqual(
            approved["administrative"], dict(contact_fields=2, contact_fields_with_values=0)
        )
        self.assertFalse(list(self.folder.iterdir()))

    def test_unusual_and_corrupt_directories_stay_unassessed(self):
        with zipfile.ZipFile(self.path, "w") as z:
            z.writestr("alpha", b"one")
            z.writestr("bravo", b"two")
        raw = self.path.read_bytes()
        for payload in (
            raw + b"unreviewed",
            raw.replace(b"bravo", b"alpha"),
            raw.replace(b"PK\x01\x02", b"oops"),
        ):
            self.path.write_bytes(payload)
            result = study.document_review(self.path, ".zip")
            self.assertEqual(result, dict(directory_supported=False, contents_reviewed=False))


class StudyZipMemberTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / "synthetic.zip"
        self.output = self.folder / "receipt.json"
        self.marker = "SYNTHETIC-RAW-MEMBER"
        self.make_archive()

    def make_archive(self, *, directory=False):
        pairs = []
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for index in range(6):
                if directory and index == 0:
                    archive.writestr("synthetic-directory/", b"")
                    continue
                payload = f"ordinary synthetic RAW identity {index}".encode()
                archive.writestr(f"{self.marker}-{index}.raw", payload)
                pairs.append(
                    {
                        "size_bytes": len(payload),
                        "sha256": hashlib.sha256(payload).hexdigest(),
                        "locator_sha256s": [f"{index + 1:064x}"],
                    }
                )
        self.payload = self.path.read_bytes()
        self.contract = {
            "raw_pairs": pairs,
            "raw_locator_count": len(pairs),
            "raw_distinct_size_hash_pairs": len(pairs),
            "upstream_bindings": [],
            "archives": [],
        }
        self.sources = []
        for index in range(2):
            source = example(self.payload, name=f"synthetic-{index}.zip")
            source = replace(source, previous_sha256=source.expected_sha256)
            self.sources.append(source)
            self.contract["archives"].append(
                {
                    "index": index,
                    "locator_sha256": study.acq.digest(source.url.encode()),
                    "size_bytes": len(self.payload),
                    "sha256": hashlib.sha256(self.payload).hexdigest(),
                    "expected_directory_entries": 6,
                    "actual_prior_receipt": {
                        "run_id": 10 + index,
                        "run_attempt": 1,
                        "job_id": 20 + index,
                        "artifact_id": 30 + index,
                        "batch": index,
                    },
                    "previous_receipt": None,
                    "prior_screen": {"container": "opaque", "contents_reviewed": False},
                    "prior_directory_review": study.directory_indicators(self.path),
                }
            )

    def inspect(self):
        result = {}
        with (
            patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError("extraction")),
            patch.object(zipfile.ZipFile, "extractall", side_effect=AssertionError("extraction")),
        ):
            matched = study.inspect_zip_member_identity(
                self.path, self.contract, self.contract["archives"][0], result
            )
        self.assertNotIn(self.marker, json.dumps(result))
        return matched, result

    def run_zip(
        self, *, batch_name="z0", payload=None, source=None, guard=None, transfer=None, timeout=1500
    ):
        payload = self.payload if payload is None else payload
        sources = self.sources if source is None else [source, self.sources[1]]

        def download(selected, path, batch, *, observations, trace_transfer):
            self.assertEqual(batch.batch_id, "public-study-check")
            self.assertEqual(batch.adapter, "fixed-version")
            self.assertTrue(trace_transfer)
            self.assertEqual(batch.limits, {"timeout_seconds": timeout, "retries": 2})
            observations.append({"number": 1, "received_bytes": len(payload)})
            path.write_bytes(payload)
            return selected.url

        with (
            patch.object(study, "zip_member_contract", return_value=(self.contract, sources)),
            patch.object(study.pmc, "require_source", side_effect=guard) as checked,
            patch.object(study.subprocess, "run"),
            patch.object(study.subprocess, "check_output", return_value="b" * 40),
            patch.object(study.acq, "download", side_effect=transfer or download) as get,
        ):
            code = study.main(
                [
                    "--source-revision",
                    "a" * 40,
                    "--batch",
                    batch_name,
                    "--receipt",
                    str(self.output),
                ]
            )
        return code, json.loads(self.output.read_bytes()), checked, get

    def test_fixed_contract_joins_two_archives_and_all_sixty_reviewed_aliases(self):
        with patch.object(study.acq, "download") as download:
            contract, sources = study.zip_member_contract()
        download.assert_not_called()
        self.assertEqual(len(sources), 2)
        self.assertEqual([row["index"] for row in contract["archives"]], [0, 1])
        self.assertEqual(len(contract["raw_pairs"]), 54)
        self.assertEqual(sum(len(row["locator_sha256s"]) for row in contract["raw_pairs"]), 60)
        self.assertEqual(sum(row["size_bytes"] for row in contract["archives"]), 794_561_024)
        self.assertEqual(
            [source.expected_sha256 for source in sources],
            [row["sha256"] for row in contract["archives"]],
        )
        self.assertTrue(all(source.expected_sha256 == source.previous_sha256 for source in sources))
        self.assertFalse(contract["interpretation"]["publication"])
        self.assertFalse(contract["interpretation"]["original_contents_reviewed"])

    def test_recovery_only_changes_zip_clocks_and_pins_receipts(self):
        self.assertEqual(study.ZIP_LIMITS["timeout_seconds"], 480)
        self.assertEqual(study.ZIP_LIMITS["total_wall_seconds"], 900)
        self.assertEqual(study.LIMITS, {"timeout_seconds": 480, "retries": 2})
        self.assertEqual(
            study.ZIP_RECOVERY_LIMITS,
            {**study.ZIP_LIMITS, "timeout_seconds": 1500, "total_wall_seconds": 1800},
        )
        for name in (
            "ZIP_RECOVERY_SHA256",
            "ZIP_EVIDENCE_SHA256",
            "ZIP_WINDOW_SHA256",
            "ZIP_RECEIPTS_SHA256",
        ):
            with (
                self.subTest(name=name),
                patch.object(study, name, "0" * 64),
                patch.object(study.acq, "download") as get,
            ):
                with self.assertRaises(ValueError):
                    study.zip_member_contract()
                get.assert_not_called()
        with patch.dict(study.ZIP_RECOVERY_LIMITS, {"retries": 3}), self.assertRaises(ValueError):
            study.zip_member_contract()

    def test_zip_transfer_identifies_budget_without_retry_or_retaining_bytes(self):
        for reason, chunk in (("time_budget", b"y"), ("byte_budget", self.payload)):
            with (
                self.subTest(reason=reason),
                patch.object(study.acq, "time") as clock,
                patch.object(study.acq.urllib.request, "build_opener") as opener,
            ):
                clock.monotonic.side_effect = [0, 0, 1499, 1501]
                request = opener.return_value.open
                response = request.return_value.__enter__.return_value
                response.geturl.return_value = self.sources[0].url
                response.getcode.return_value = 200
                response.read.side_effect = [b"x", chunk, b""]
                code, report, _, _ = self.run_zip(transfer=study.acq.download)
                self.assertEqual(code, 1)
                self.assertEqual(report["failure_type"], "ExactTransferError")
                self.assertEqual(report["recovery_policy_sha256"], study.ZIP_RECOVERY_SHA256)
                self.assertEqual(report["effective_limits"], study.ZIP_RECOVERY_LIMITS)
                self.assertEqual(
                    report["source_bindings"][study.ZIP_EVIDENCE], study.ZIP_EVIDENCE_SHA256
                )
                self.assertEqual(
                    report["source_bindings"][study.ZIP_RECOVERY], study.ZIP_RECOVERY_SHA256
                )
                self.assertEqual(report["budget_reason"], reason)
                self.assertEqual(report["transfer_attempts"][0]["outcome"], reason)
                self.assertEqual(report["file_bytes_at_cleanup"], 1)
                self.assertEqual(report["transferred_bytes"], 1 + len(chunk))
                self.assertFalse(report["archive_bytes_verified"])
                self.assertIsNone(report["member_observation"])
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.assertFalse(report["raw_retained"])
                request.assert_called_once_with(self.sources[0].url, timeout=120)
                self.output.unlink()

    def test_solo_window_pins_only_the_archives_that_timed_out(self):
        self.assertEqual(study.ZIP_WINDOW_INDICES, (0,))
        self.assertEqual(
            study.ZIP_WINDOW_LIMITS,
            {**study.ZIP_RECOVERY_LIMITS, "timeout_seconds": 2400, "total_wall_seconds": 2700},
        )
        with patch.dict(study.ZIP_WINDOW_LIMITS, {"retries": 3}), self.assertRaises(ValueError):
            study.zip_member_contract()
        with patch.object(study, "ZIP_WINDOW_INDICES", ()), self.assertRaises(ValueError):
            study.zip_member_contract()

    def test_solo_window_requires_the_matching_individual_selector(self):
        for index in (0, 1):
            for value in ("disabled", "all", "0", "1"):
                with (
                    self.subTest(index=index, selector=value),
                    patch.dict(os.environ, {"ZIP_MEMBERS": value}),
                    patch.object(study.signal, "setitimer", wraps=study.signal.setitimer) as timer,
                ):
                    selected = index == 0 and value == "0"
                    code, report, _, get = self.run_zip(
                        batch_name=f"z{index}", timeout=2400 if selected else 1500
                    )
                    self.assertEqual(code, 0)
                    get.assert_called_once()
                    self.assertIs(report["single_archive_window"], selected)
                    self.assertEqual(report["transfer_window_sha256"], study.ZIP_WINDOW_SHA256)
                    for path, digest in (
                        (study.ZIP_WINDOW, study.ZIP_WINDOW_SHA256),
                        (study.ZIP_RECEIPTS, study.ZIP_RECEIPTS_SHA256),
                    ):
                        self.assertEqual(report["source_bindings"][path], digest)
                    expected = study.ZIP_WINDOW_LIMITS if selected else study.ZIP_RECOVERY_LIMITS
                    self.assertEqual(report["effective_limits"], expected)
                    timer.assert_any_call(study.signal.ITIMER_REAL, 2700 if selected else 1800)
                    self.assertEqual(study.signal.getitimer(study.signal.ITIMER_REAL), (0.0, 0.0))
                    self.output.unlink()

    def test_solo_budget_observes_eof_after_the_old_deadline_and_rejects_late_data(self):
        for arrival in (1700, 2401):
            with (
                self.subTest(arrival=arrival),
                patch.dict(os.environ, {"ZIP_MEMBERS": "0"}),
                patch.object(study.acq, "time") as clock,
                patch.object(study.acq.urllib.request, "build_opener") as opener,
            ):
                clock.monotonic.side_effect = [0, 0, arrival, arrival]
                response = opener.return_value.open.return_value.__enter__.return_value
                response.geturl.return_value = self.sources[0].url
                response.getcode.return_value = 200
                response.read.side_effect = [self.payload, b""]
                code, report, _, _ = self.run_zip(transfer=study.acq.download)
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.assertFalse(report["raw_retained"])
                self.assertEqual(report["transferred_bytes"], len(self.payload))
                if arrival == 1700:
                    self.assertEqual(code, 0)
                    self.assertTrue(report["archive_bytes_verified"])
                    self.assertEqual(report["file_bytes_at_cleanup"], len(self.payload))
                else:
                    self.assertEqual(code, 1)
                    self.assertEqual(report["budget_reason"], "time_budget")
                    self.assertEqual(report["file_bytes_at_cleanup"], 0)
                    self.assertFalse(report["archive_bytes_verified"])
                    self.assertIsNone(report["member_observation"])
                self.output.unlink()

    def test_zip_receipt_distinguishes_a_resumed_prefix_from_a_full_restart(self):
        size = len(self.payload)
        for status, start in ((206, 7), (200, 0)):
            with (
                self.subTest(status=status),
                patch.object(study.acq.urllib.request, "build_opener") as opener,
            ):
                request = opener.return_value.open
                response = request.return_value.__enter__.return_value
                response.geturl.return_value = self.sources[0].url
                response.getcode.side_effect = [200, status, status]
                response.getheader.return_value = f"bytes 7-{size - 1}/{size}"
                response.read.side_effect = [self.payload[:7], b"", self.payload[start:], b""]
                code, report, _, _ = self.run_zip(transfer=study.acq.download)
                self.assertEqual(code, 0)
                self.assertEqual(request.call_count, 2)
                self.assertEqual(request.call_args.args[0].get_header("Range"), "bytes=7-")
                self.assertEqual(
                    [
                        (a["requested_offset"], a["write_offset"], a["received_bytes"])
                        for a in report["transfer_attempts"]
                    ],
                    [(0, 0, 7), (7, start, size - start)],
                )
                self.assertEqual(report["transferred_bytes"], 7 + size - start)
                self.assertEqual(report["file_bytes_at_cleanup"], size)
                self.assertTrue(report["archive_bytes_verified"])
                self.assertEqual(report["status"], "members_matched")
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.output.unlink()

    def test_zip_retry_shares_clock_and_rejects_a_wrong_range_before_writing(self):
        for valid_range in (True, False):
            with (
                self.subTest(valid_range=valid_range),
                patch.object(study.acq, "time") as clock,
                patch.object(study.acq.urllib.request, "build_opener") as opener,
            ):
                size = len(self.payload)
                clock.monotonic.side_effect = [0, 0, 1498, 1499, 1499, 1501]
                request = opener.return_value.open
                response = request.return_value.__enter__.return_value
                response.geturl.return_value = self.sources[0].url
                response.getcode.side_effect = [200, 206, 206]
                start = 7 if valid_range else 8
                response.getheader.return_value = f"bytes {start}-{size - 1}/{size}"
                response.read.side_effect = [self.payload[:7], b"", self.payload[7:], b""]
                code, report, _, _ = self.run_zip(transfer=study.acq.download)
                self.assertEqual((code, request.call_count), (1, 2))
                last = report["transfer_attempts"][-1]
                self.assertEqual(last["requested_offset"], 7)
                self.assertEqual(last["write_offset"], 7 if valid_range else None)
                self.assertEqual(
                    report.get("budget_reason"), "time_budget" if valid_range else None
                )
                self.assertEqual(report["file_bytes_at_cleanup"], 7)
                self.assertEqual(report["transferred_bytes"], size if valid_range else 7)
                self.assertFalse(report["archive_bytes_verified"])
                self.assertIsNone(report["member_observation"])
                self.assertTrue(report["temporary_originals_cleanup_complete"])
                self.output.unlink()

    def test_zip_late_eof_or_transport_error_prevents_verification(self):
        for end in ("in_time", "eof", "error"):
            with (
                self.subTest(end=end),
                patch.object(study.acq, "time") as clock,
                patch.object(study.acq.urllib.request, "build_opener") as opener,
            ):
                clock.monotonic.return_value = 0
                request = opener.return_value.open
                response = request.return_value.__enter__.return_value
                response.geturl.return_value = self.sources[0].url
                response.getcode.return_value = 200

                def read(_limit, finish=end):
                    if clock.monotonic.return_value == 0:
                        clock.monotonic.return_value = 1499
                        return self.payload
                    if finish != "in_time":
                        clock.monotonic.return_value = 1510
                    if finish == "error":
                        raise TimeoutError("synthetic stall")
                    return b""

                response.read.side_effect = read
                code, report, _, _ = self.run_zip(transfer=study.acq.download)
                self.output.unlink()
                self.assertEqual((code, request.call_count), (int(end != "in_time"), 1))
                self.assertEqual(
                    report.get("budget_reason"), None if end == "in_time" else "time_budget"
                )
                self.assertEqual(report["transferred_bytes"], len(self.payload))
                self.assertEqual(report["file_bytes_at_cleanup"], len(self.payload))
                self.assertEqual(report["archive_bytes_verified"], end == "in_time")
                self.assertEqual(report["member_observation"] is None, end != "in_time")
                self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_zip_expired_backoff_does_not_start_or_count_another_request(self):
        with (
            patch.object(study.acq, "time") as clock,
            patch.object(study.acq.urllib.request, "build_opener") as opener,
        ):
            clock.monotonic.return_value = 0

            def delayed(_seconds):
                clock.monotonic.return_value = 1510

            clock.sleep.side_effect = delayed
            request = opener.return_value.open
            request.side_effect = study.acq.urllib.error.HTTPError(
                self.sources[0].url, 503, "synthetic", {}, None
            )
            code, report, _, _ = self.run_zip(transfer=study.acq.download)
            self.assertEqual(code, 1)
            self.assertEqual(request.call_count, 1)
            self.assertEqual(len(report["transfer_attempts"]), 1)
            self.assertEqual(report["budget_reason"], "time_budget")
            self.assertEqual(report["transferred_bytes"], 0)
            self.assertEqual(report["file_bytes_at_cleanup"], 0)
            self.assertTrue(report["temporary_originals_cleanup_complete"])
            self.assertFalse(report["archive_bytes_verified"])

    def test_all_regular_members_match_without_extraction_or_decoding(self):
        matched, result = self.inspect()
        self.assertTrue(matched)
        self.assertEqual(result["regular_file_count"], 6)
        self.assertEqual(result["directory_count"], 0)
        self.assertEqual(result["matched_file_count"], 6)
        self.assertTrue(result["member_inventory_complete"])
        self.assertEqual(
            [row["observed_sha256"] for row in result["members"]],
            [row["sha256"] for row in self.contract["raw_pairs"]],
        )
        self.assertFalse(result["contents_reviewed"])
        self.assertFalse(result["disclosure_approved"])
        self.assertFalse(result["publication"])
        self.assertFalse(result["scientific_admission"])

    def test_identical_raw_payload_retains_every_reviewed_alias(self):
        aliases = ["1" * 64, "2" * 64]
        self.contract["raw_pairs"][0]["locator_sha256s"] = aliases
        matched, result = self.inspect()
        self.assertTrue(matched)
        self.assertEqual(result["members"][0]["matched_raw_locator_sha256s"], aliases)
        self.assertEqual(result["matched_file_count"], 6)

    def test_unmatched_member_is_measured_but_remains_unreviewed(self):
        expected = self.contract["raw_pairs"][-1]["sha256"]
        self.contract["raw_pairs"][-1]["sha256"] = "f" * 64
        matched, result = self.inspect()
        self.assertFalse(matched)
        self.assertTrue(result["member_inventory_complete"])
        self.assertEqual((result["matched_file_count"], result["unmatched_file_count"]), (5, 1))
        self.assertEqual(result["members"][-1]["observed_sha256"], expected)
        self.assertEqual(result["members"][-1]["matched_raw_locator_sha256s"], [])
        self.assertEqual(result["members"][-1]["status"], "unmatched")
        self.assertFalse(result["contents_reviewed"])

    def test_directory_entries_do_not_receive_raw_identity_credit(self):
        self.make_archive(directory=True)
        matched, result = self.inspect()
        self.assertTrue(matched)
        self.assertEqual((result["directory_count"], result["regular_file_count"]), (1, 5))
        self.assertEqual(result["matched_file_count"], 5)
        directory = result["members"][0]
        self.assertEqual(directory["status"], "directory")
        self.assertEqual(directory["observed_size_bytes"], 0)
        self.assertIsNone(directory["observed_sha256"])
        self.assertEqual(directory["matched_raw_locator_sha256s"], [])

    def test_member_comments_are_counted_without_claiming_they_were_reviewed(self):
        with zipfile.ZipFile(self.path, "w") as archive:
            for index, _pair in enumerate(self.contract["raw_pairs"]):
                info = zipfile.ZipInfo(f"{self.marker}-{index}.raw")
                if index == 0:
                    info.comment = b"synthetic retained container comment"
                archive.writestr(info, f"ordinary synthetic RAW identity {index}".encode())
        matched, result = self.inspect()
        self.assertTrue(matched)
        self.assertGreater(result["member_comment_bytes"], 0)
        self.assertFalse(result["container_comments_reviewed"])
        self.assertNotIn("synthetic retained container comment", json.dumps(result))

    def test_second_archive_uses_the_same_slot_for_the_pin_and_the_download(self):
        code, report, _, get = self.run_zip(batch_name="z1")
        self.assertEqual(code, 0)
        self.assertEqual(report["archive_index"], 1)
        self.assertEqual(report["archive"], self.contract["archives"][1])
        get.assert_called_once()
        self.assertIs(get.call_args.args[0], self.sources[1])
        self.assertFalse(report["publication"])
        self.assertFalse(report["raw_retained"])

    def test_successful_mode_records_current_source_and_cleans_the_original(self):
        code, report, checked, get = self.run_zip()
        self.assertEqual(code, 0)
        self.assertEqual(checked.call_count, 2)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(report["status"], "members_matched")
        self.assertTrue(report["source_before_validated"])
        self.assertTrue(report["source_after_validated"])
        self.assertTrue(report["archive_bytes_verified"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assertEqual(report["transferred_bytes"], len(self.payload))
        self.assertEqual(report["file_bytes_at_cleanup"], len(self.payload))
        self.assertFalse(report["raw_retained"])
        self.assertFalse(list(self.folder.glob("mtbls9306-zip-*")))
        self.assertNotIn(self.marker, json.dumps(report))
        for field in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "scientific_admission",
        ):
            self.assertFalse(report[field])

    def test_failed_archive_hash_stops_before_any_member_comparison(self):
        source = replace(self.sources[0], expected_sha256="f" * 64)
        with patch.object(study, "inspect_zip_member_identity") as inspect:
            code, report, _, _ = self.run_zip(source=source)
        inspect.assert_not_called()
        self.assertEqual(code, 1)
        self.assertEqual(report["failure_type"], "StudyDigestMismatch")
        self.assertFalse(report["archive_bytes_verified"])
        self.assertIsNone(report["member_observation"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assertFalse(report["raw_retained"])

    def test_incomplete_archive_preserves_transfer_count_without_member_credit(self):
        with patch.object(study, "inspect_zip_member_identity") as inspect:
            code, report, _, _ = self.run_zip(payload=self.payload[:-1])
        inspect.assert_not_called()
        self.assertEqual(code, 1)
        self.assertEqual(report["failure_type"], "StudySizeMismatch")
        self.assertEqual(report["transferred_bytes"], len(self.payload) - 1)
        self.assertEqual(report["file_bytes_at_cleanup"], len(self.payload) - 1)
        self.assertFalse(report["archive_bytes_verified"])
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_current_main_change_keeps_the_observation_without_aggregate_acceptance(self):
        code, report, checked, _ = self.run_zip(guard=[None, ValueError("current main advanced")])
        self.assertEqual(code, 1)
        self.assertEqual(checked.call_count, 2)
        self.assertTrue(report["archive_bytes_verified"])
        self.assertTrue(report["member_observation"]["all_regular_members_match"])
        self.assertTrue(report["source_before_validated"])
        self.assertFalse(report["source_after_validated"])
        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(report["temporary_originals_cleanup_complete"])

    def test_actual_member_deadline_restores_handler_and_cleans_the_original(self):
        previous = study.signal.getsignal(study.signal.SIGALRM)
        original_open = zipfile.ZipFile.open

        class SlowMember:
            def __init__(self, member):
                self.member = member

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                self.member.close()

            def read(self, size):
                study.time.sleep(0.1)
                return self.member.read(size)

        def slow_open(archive, *args, **kwargs):
            return SlowMember(original_open(archive, *args, **kwargs))

        with (
            patch.dict(study.ZIP_RECOVERY_LIMITS, {"total_wall_seconds": 0.05}),
            patch.object(zipfile.ZipFile, "open", slow_open),
        ):
            code, report, _, _ = self.run_zip()
        self.assertEqual(code, 1)
        self.assertEqual(report["failure_type"], "ZipMemberDeadline")
        self.assertTrue(report["temporary_originals_cleanup_complete"])
        self.assertFalse(report["raw_retained"])
        self.assertEqual(study.signal.getitimer(study.signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(study.signal.getsignal(study.signal.SIGALRM), previous)

    def test_cleanup_error_prevents_acceptance_even_after_matching_members(self):
        original_unlink = Path.unlink

        def unlink(path, *args, **kwargs):
            if path.name == "temporary-object":
                raise OSError("synthetic cleanup failure")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", unlink):
            code, report, _, _ = self.run_zip()
        self.assertEqual(code, 1)
        self.assertTrue(report["member_observation"]["all_regular_members_match"])
        self.assertFalse(report["temporary_originals_cleanup_complete"])
        self.assertTrue(report["cleanup_failed"])
        self.assertFalse(report["raw_retained"])
        self.assertEqual(report["status"], "incomplete")

    def test_manual_zip_selector_preserves_existing_study_modes(self):
        text = (ROOT / study.pmc.WORKFLOW_PATH).read_text()
        workflow = yaml.safe_load(text)
        triggers = workflow.get("on") or workflow[True]
        field = triggers["workflow_dispatch"]["inputs"]["review_mtbls9306_zip_members"]
        self.assertEqual(field["type"], "choice")
        self.assertEqual(field["default"], "disabled")
        self.assertEqual(field["options"], ["disabled", "all", "0", "1"])
        self.assertNotIn("review_mtbls9306_zip_members", triggers["workflow_call"]["inputs"])
        job = text.split("\n  public-study-check:\n", 1)[1]
        for selection, value in (("all", '["z0", "z1"]'), ("0", '["z0"]'), ("1", '["z1"]')):
            self.assertIn(f"inputs.review_mtbls9306_zip_members == '{selection}' && '{value}'", job)
        for value in (
            "needs.discovery-intake.outputs.recovery-batches",
            "max-parallel: 2",
            "fail-fast: false",
            "timeout-minutes: 55",
            "github.ref == 'refs/heads/main'",
            "ZIP_MEMBERS: ${{ inputs.review_mtbls9306_zip_members || 'disabled' }}",
            'case "$ZIP_MEMBERS" in disabled|all|0|1)',
            '"$VERIFY_STUDY" == "true" || "$RETRY_STUDY" == "true"',
            'python scripts/bronze_study_check.py --batch "$BATCH"',
            "if: always()",
            "path: ${{ runner.temp }}/study-receipt.json",
        ):
            self.assertIn(value, job)
        self.assertEqual(job.count("path:"), 1)
