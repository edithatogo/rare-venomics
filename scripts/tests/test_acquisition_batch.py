from __future__ import annotations

import contextlib
import gzip
import io
import json
import sys
import tempfile
import unittest
import warnings
import zipfile
from dataclasses import replace
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acquisition_batch as batcher

REVISION = "a" * 40
PLATFORM = "research/acquisition-batches/geo-platform.json"
SERIES = "research/acquisition-batches/geo-series.json"
SUPPLEMENTS = "research/acquisition-batches/pmc-supplements.json"


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "artifacts" / "receipts"
        self.work = self.root / "work"
        self.work.mkdir()
        self.platform = batcher.load_batch(batcher.ROOT, PLATFORM)
        self.series = batcher.load_batch(batcher.ROOT, SERIES)

    def fixture(self, source=PLATFORM):
        if source == SERIES:
            path = self.root / batcher.GEO_RECEIPT
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((batcher.ROOT / batcher.GEO_RECEIPT).read_bytes())
        value = json.loads((batcher.ROOT / source).read_text())
        ledger = json.loads((batcher.ROOT / value["ledger"]).read_text())
        value["ledger"] = "ledger.json"
        self.write_manifest(value, ledger)
        return value, ledger

    def write_manifest(self, value, ledger):
        raw = json.dumps(ledger).encode()
        (self.root / "ledger.json").write_bytes(raw)
        value["ledger_sha256"] = batcher.digest(raw)
        (self.root / "batch.json").write_text(json.dumps(value))

    def synthetic(self):
        payloads = {
            s.name: gzip.compress(f"invented {i}".encode(), mtime=0)
            for i, s in enumerate(self.platform.sources)
        }
        sources = tuple(
            replace(
                s,
                expected_bytes=len(payloads[s.name]),
                expected_sha256=batcher.digest(payloads[s.name]),
            )
            for s in self.platform.sources
        )
        return replace(self.platform, sources=sources), payloads

    def execute(self, batch, fetch, **kwargs):
        kwargs.setdefault("available_bytes", lambda _path: 10**12)
        return batcher.run_batch(
            batch,
            self.output,
            REVISION,
            "invented-test",
            root=self.root,
            work_dir=self.work,
            fetch=fetch,
            **kwargs,
        )

    def test_existing_plans_are_deterministic_and_only_select_declared_sources(self):
        self.assertEqual(20, len({s.accession for s in self.series.sources}))
        self.assertEqual(6, len(self.platform.sources))
        self.assertEqual(45, sum(len(s.occurrences) for s in self.platform.sources))
        selected = batcher.load_batch(batcher.ROOT, SERIES, "GSE199836")
        self.assertEqual(5, len(selected.sources))
        names = tuple(s.name for s in self.platform.sources[:2])
        first = batcher.load_batch(batcher.ROOT, PLATFORM, selected=names)
        second = batcher.load_batch(batcher.ROOT, PLATFORM, selected=names[::-1])
        self.assertEqual(first.identity(REVISION), second.identity(REVISION))
        self.assertEqual(sorted(names), [s.name for s in first.sources])
        for accession, invalid_names in [
            ("GSE00000", ()),
            ("", ("unknown.gz",)),
            ("", (names[0], names[0])),
            ("", (names[0], "unknown.gz")),
        ]:
            with (
                self.subTest(accession=accession, names=invalid_names),
                self.assertRaises(ValueError),
            ):
                batcher.load_batch(batcher.ROOT, PLATFORM, accession, invalid_names)
        with self.assertRaises(ValueError):
            first.identity("main")

    def test_supplement_plan_is_exact_and_payload_hashes_remain_unobserved(self):
        batch = batcher.load_batch(batcher.ROOT, SUPPLEMENTS)
        self.assertEqual(3, len(batch.sources))
        self.assertEqual(5_576_168, sum(s.expected_bytes for s in batch.sources))
        self.assertTrue(all(s.expected_sha256 is None for s in batch.sources))
        self.assertEqual(
            1, len(batcher.load_batch(batcher.ROOT, SUPPLEMENTS, "PMC9610966").sources)
        )
        mutations = [
            lambda d: d.update(objects=None),
            lambda d: d["objects"].pop(),
            lambda d: d["objects"].__setitem__(0, None),
            lambda d: d["objects"][0].update(pmcid="PMC0000000"),
            lambda d: d["objects"][0].update(pmcid=d["objects"][1]["pmcid"]),
            lambda d: d["objects"][0].update(name="../unreviewed.zip"),
            lambda d: d["objects"][0].update(source_url="https://example.invalid/file.zip"),
            lambda d: d["objects"][0].update(size_bytes=True),
            lambda d: d["objects"][0].update(size_bytes=0),
            lambda d: d["objects"][0].update(size_bytes=-1),
            lambda d: d["objects"][0].update(size_bytes=2_251_884),
            lambda d: d["objects"][0].update(size_bytes=3_145_729),
            lambda d: d["objects"][0].update(sha256="0" * 64),
            lambda d: d["objects"][0].pop("sha256"),
            lambda d: d["objects"][0].update(payload_received=True),
        ]
        for mutate in mutations:
            value, ledger = self.fixture(SUPPLEMENTS)
            mutate(ledger)
            self.write_manifest(value, ledger)
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                batcher.load_batch(self.root, "batch.json")

    def zip_payload(self, members, compression=zipfile.ZIP_STORED):
        output = io.BytesIO()
        with (
            warnings.catch_warnings(),
            zipfile.ZipFile(output, "w", compression=compression) as archive,
        ):
            warnings.simplefilter("ignore", UserWarning)
            for name, content in members:
                archive.writestr(name, content)
        return output.getvalue()

    def supplement_fixture(self, content):
        batch = batcher.load_batch(batcher.ROOT, SUPPLEMENTS)
        source = replace(batch.sources[0], expected_bytes=len(content))
        path = self.work / source.name
        path.write_bytes(content)
        return source, path, replace(batch, sources=(source,))

    def test_zip_crc_streaming_counts_and_pending_rights_are_separate(self):
        content = self.zip_payload(
            [("folder/", b""), ("folder/table.tsv", b"invented\n")], zipfile.ZIP_DEFLATED
        )
        source, path, batch = self.supplement_fixture(content)
        result = batcher.inspect(source, path, batch)
        self.assertEqual(batcher.digest(content), result["observed_sha256"])
        self.assertEqual("complete_zip_crc", result["format_check"]["kind"])
        self.assertEqual(1, result["format_check"]["files"])
        self.assertEqual(2, result["format_check"]["members"])
        self.assertEqual(9, result["format_check"]["uncompressed_bytes"])
        self.assertFalse(result["format_check"]["member_notices_reviewed"])
        self.assertNotIn("table.tsv", json.dumps(result))
        path.unlink()

        def fetch(_source, target, _batch):
            target.write_bytes(content)
            return source.url

        receipt = batcher.record(self.execute(batch, fetch))
        self.assertEqual("all_verified", receipt["status"])
        self.assertFalse(receipt["payload_hashes_predeclared"])
        self.assertEqual(
            "separate_pending_review", receipt["source_specific_rights_and_notice_review"]
        )
        self.assertIsNone(receipt["objects"][0]["expected_sha256"])
        self.assertEqual(source.url, receipt["objects"][0]["effective_url"])
        self.assertFalse(receipt["publication"])
        self.assertFalse(receipt["raw_retained"])
        self.assertEqual([], list(self.work.iterdir()))

    def test_zip_rejects_unsafe_members_without_extraction(self):
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        cases = [[], [("folder/", b"")], [(link, b"target")], [("folder/", b"data")]]
        cases.extend(
            [
                [(name, b"invented")]
                for name in (
                    ".",
                    "/absolute",
                    "../outside",
                    "folder/../outside",
                    "./alias",
                    "folder//alias",
                    "folder\\outside",
                    "C:/outside",
                    "control\x01name",
                )
            ]
        )
        cases.append([("same", b"a"), ("same", b"b")])
        for members in cases:
            source, path, batch = self.supplement_fixture(self.zip_payload(members))
            with self.subTest(members=members), self.assertRaises(ValueError):
                batcher.inspect(source, path, batch)
        self.assertFalse((self.root / "outside").exists())
        source, path, batch = self.supplement_fixture(
            self.zip_payload([("table", b"a")], zipfile.ZIP_BZIP2)
        )
        with self.assertRaises(ValueError):
            batcher.inspect(source, path, batch)

    def test_zip_size_member_expansion_crc_and_elapsed_bounds(self):
        content = self.zip_payload([("one", b"invented"), ("two", b"more")])
        source, path, batch = self.supplement_fixture(content)
        for field, limit in (
            ("max_members", 1),
            ("max_uncompressed_bytes", 1),
            ("max_object_bytes", 1),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                batcher.inspect(source, path, replace(batch, limits={**batch.limits, field: limit}))
        for expected_bytes in (0, len(content) - 1, len(content) + 1):
            with self.subTest(size=expected_bytes), self.assertRaises(ValueError):
                batcher.inspect(replace(source, expected_bytes=expected_bytes), path, batch)
        with self.assertRaises(ValueError):
            batcher.inspect(replace(source, expected_sha256="0" * 64), path, batch)
        with (
            patch.object(batcher.time, "monotonic", side_effect=[0, 181]),
            self.assertRaises(ValueError),
        ):
            batcher.inspect(source, path, batch)
        corrupt = bytearray(content)
        corrupt[30 + len("one")] ^= 1
        for bad in (bytes(corrupt), content[:-1]):
            source, path, batch = self.supplement_fixture(bad)
            with self.assertRaises(zipfile.BadZipFile):
                batcher.inspect(source, path, batch)
        path.unlink()

        def fetch(_source, target, _batch):
            target.write_bytes(bad)

        receipt = batcher.record(self.execute(batch, fetch))
        self.assertEqual("incomplete", receipt["status"])
        self.assertEqual("BadZipFile", receipt["objects"][0]["failure_type"])
        self.assertEqual(batcher.digest(bad), receipt["objects"][0]["observed_sha256"])
        self.assertFalse(receipt["raw_retained"])
        self.assertEqual([], list(self.work.iterdir()))

    def test_supplement_redirect_is_single_hop_and_exact_provider_study_file(self):
        batch = batcher.load_batch(batcher.ROOT, SUPPLEMENTS, "PMC9610966")
        source = batch.sources[0]
        allowed = "https://ftp.ebi.ac.uk/pub/databases/biostudies/S-EPMC/966/S-EPMC9610966/Files/toxins-14-00657-s001.zip"
        handler = batcher.BioStudiesRedirect(source)
        req = batcher.urllib.request.Request(source.url)
        redirected = handler.redirect_request(req, None, 302, "", {}, allowed)
        self.assertEqual(allowed, redirected.full_url)
        self.assertIsNone(handler.redirect_request(redirected, None, 302, "", {}, allowed))
        for bad in (
            allowed.replace("https:", "http:"),
            allowed.replace("ftp.ebi.ac.uk", "example.invalid"),
            allowed.replace("S-EPMC9610966", "S-EPMC8473211"),
            allowed + "?unreviewed=1",
            allowed + "#fragment",
            allowed.replace("toxins-14-00657", "unreviewed"),
            allowed.replace("ftp.ebi.ac.uk", "user@ftp.ebi.ac.uk"),
            allowed.replace("ftp.ebi.ac.uk", "ftp.ebi.ac.uk:443"),
        ):
            with self.subTest(url=bad):
                self.assertFalse(handler.allows(bad))
                self.assertIsNone(handler.redirect_request(req, None, 302, "", {}, bad))
        with patch.object(batcher.urllib.request, "build_opener") as build:
            build.return_value.open.return_value = self.response(source, b"invented", allowed)
            self.assertEqual(allowed, batcher.download(source, self.work / source.name, batch))
            self.assertIsInstance(build.call_args.args[0], batcher.BioStudiesRedirect)

    def test_batch_validation_keeps_schema_pins_scope_and_budgets(self):
        mutations = [
            lambda v: v.update(schema_version=True),
            lambda v: v.update(schema_version=2),
            lambda v: v.update(publication=True),
            lambda v: v.update(scientific_admission=True),
            lambda v: v.update(batch_id="../outside"),
            lambda v: v.update(ledger_sha256="0" * 64),
            lambda v: v.update(ledger_sha256="bad"),
            lambda v: v.update(adapter="arbitrary-url"),
            lambda v: v.update(limits={}),
            lambda v: v["limits"].update(retries=True),
            lambda v: v["limits"].update(retries=2),
            lambda v: v["limits"].update(max_members=0),
            lambda v: v["limits"].update(min_free_bytes=1),
        ]
        for mutate in mutations:
            value, _ = self.fixture()
            mutate(value)
            (self.root / "batch.json").write_text(json.dumps(value))
            with self.subTest(value=value), self.assertRaises(ValueError):
                batcher.load_batch(self.root, "batch.json")

    def test_records_and_paths_reject_ambiguous_or_escaping_input(self):
        path = self.root / "record.json"
        for content in ("[]", '{"x":1,"x":2}', " " * (2 * batcher.CHUNK + 1)):
            path.write_text(content)
            with self.assertRaises(ValueError):
                batcher.record(path)
        path.unlink()
        with self.assertRaises(ValueError):
            batcher.record(path)
        target = self.root / "real.json"
        target.write_text("{}")
        path.symlink_to(target)
        with self.assertRaises(ValueError):
            batcher.record(path)
        for value in (None, "../outside", "/tmp/outside", "record.json", "https://example.invalid"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                batcher.local_path(self.root, value)

    def test_series_uses_all_and_only_frozen_receiving_pins(self):
        self.assertEqual(33, len(self.series.sources))
        self.assertEqual(27_825_071_893, sum(s.expected_bytes for s in self.series.sources))
        self.assertTrue(all(s.expected_sha256 for s in self.series.sources))
        raw = batcher.load_batch(batcher.ROOT, SERIES, selected=("GSE132181_RAW.tar",))
        self.assertEqual(5_923_256_320, raw.sources[0].expected_bytes)
        self.assertEqual(batcher.GEO_RECEIPT_SHA256, raw.identity(REVISION)["receiving_sha256"])
        self.fixture(SERIES)
        (self.root / batcher.GEO_RECEIPT).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "reviewed receipt changed"):
            batcher.load_batch(self.root, "batch.json")

    def test_series_scope_rejects_changed_counts_duplicate_or_unsafe_names(self):
        mutations = [
            lambda d: d["source_candidates"].pop(),
            lambda d: d["source_candidates"][0].update(
                accession=d["source_candidates"][1]["accession"]
            ),
            lambda d: d["source_candidates"][0].update(accession="BAD"),
            lambda d: d["source_candidates"][0].update(objects=[]),
            lambda d: d["source_candidates"][0].update(objects="not-a-list"),
            lambda d: d["source_candidates"][0].update(publication=True),
            lambda d: d["source_candidates"][0].update(scientific_admission=True),
            lambda d: d["source_candidates"][0].update(objects=["../unreviewed.gz"]),
            lambda d: d["source_candidates"][0].update(objects=[False]),
            lambda d: d["source_candidates"][0]["objects"].pop(),
            lambda d: d["source_candidates"][0].update(objects=["GSE199836_other.gz"]),
            lambda d: d["source_candidates"][1]["objects"].append(
                d["source_candidates"][1]["objects"][0]
            ),
        ]
        for mutate in mutations:
            value, ledger = self.fixture(SERIES)
            mutate(ledger)
            self.write_manifest(value, ledger)
            with self.subTest(ledger=ledger["source_candidates"][0]), self.assertRaises(ValueError):
                batcher.load_batch(self.root, "batch.json")

    def test_platform_scope_rejects_unbound_or_changed_content_and_urls(self):
        mutations = [
            lambda d: d["objects"].pop(),
            lambda d: d["objects"][0]["occurrences"].pop(),
            lambda d: d["objects"][0].update(platform="GPL99999"),
            lambda d: d["objects"][0].update(name="../unreviewed.gz"),
            lambda d: d["objects"][0].update(name_sha256="0" * 64),
            lambda d: d["objects"][0].update(
                download_url=d["objects"][0]["download_url"] + "?unreviewed=true"
            ),
            lambda d: d["objects"][0].update(bytes=0),
            lambda d: d["objects"][0].update(bytes=170000001),
            lambda d: d["objects"][0].update(sha256="not-a-hash"),
        ]
        for mutate in mutations:
            value, ledger = self.fixture()
            mutate(ledger)
            self.write_manifest(value, ledger)
            with self.subTest(ledger=ledger["objects"][0]), self.assertRaises(ValueError):
                batcher.load_batch(self.root, "batch.json")

    def test_failures_remain_independent_and_resume_rechecks_every_byte(self):
        batch, payloads = self.synthetic()
        calls = []

        def failing(source, target, _batch):
            calls.append(source.name)
            if source == batch.sources[0]:
                target.write_bytes(b"partial")
                raise OSError("invented failure, no source content")
            target.write_bytes(payloads[source.name])

        first = self.execute(batch, failing)
        prior_bytes = first.read_bytes()
        prior = batcher.record(first)
        self.assertEqual("incomplete", prior["status"])
        self.assertEqual(5, prior["verified_objects"])
        self.assertEqual(6, len(calls))
        self.assertEqual([], list(self.work.iterdir()))
        calls.clear()

        def succeeding(source, target, _batch):
            calls.append(source.name)
            target.write_bytes(payloads[source.name])

        second = self.execute(batch, succeeding, resume=first)
        current = batcher.record(second)
        self.assertEqual("all_verified", current["status"])
        self.assertEqual(6, len(calls))
        self.assertEqual(batcher.digest(prior_bytes), current["resumed_from_sha256"])
        self.assertEqual(prior_bytes, first.read_bytes())
        self.assertFalse(current["previous_success_reused_without_bytes"])
        self.assertFalse(current["scientific_admission"])
        self.assertFalse(current["publication"])
        self.assertFalse(current["raw_retained"])
        self.assertNotEqual(first, second)
        self.assertEqual([], list(self.work.iterdir()))
        with self.assertRaises(ValueError):
            self.execute(replace(batch, batch_sha256="f" * 64), succeeding, resume=first)

    def test_forged_prior_success_and_low_disk_cannot_supply_new_acceptance(self):
        batch, _ = self.synthetic()
        self.output.mkdir(parents=True)
        forged = self.output / "claimed.json"
        forged.write_text(
            json.dumps(
                {
                    "identity": batch.identity(REVISION),
                    "status": "all_verified",
                    "verified_objects": 6,
                }
            )
        )
        fetch = Mock(side_effect=OSError("invented unavailable"))
        actual = batcher.record(self.execute(batch, fetch, resume=forged))
        self.assertEqual("incomplete", actual["status"])
        self.assertEqual(0, actual["verified_objects"])
        self.assertEqual(6, fetch.call_count)
        fetch.reset_mock()
        low = batcher.record(self.execute(batch, fetch, available_bytes=lambda _path: 0))
        self.assertEqual(0, low["verified_objects"])
        self.assertEqual({"held_disk_budget"}, {x["status"] for x in low["objects"]})
        fetch.assert_not_called()

    def test_malformed_gzip_and_pin_failures_preserve_identity_and_continue(self):
        original, payloads = self.synthetic()
        first, second = original.sources[:2]
        good = payloads[first.name]
        corrupt = good[:10] + b"\x07" + good[11:]
        for content, pinned, failure in [
            (good[:-1], False, "EOFError"),
            (corrupt, False, "error"),
            (good + b"changed", True, "ValueError"),
        ]:
            source = first if pinned else replace(first, expected_bytes=None, expected_sha256=None)
            batch = replace(original, sources=(source, second))

            def fetch(selected, target, _batch, content=content, source=source):
                target.write_bytes(content if selected == source else payloads[selected.name])

            result = batcher.record(self.execute(batch, fetch))
            failed, passed = result["objects"]
            self.assertEqual("incomplete", result["status"])
            self.assertEqual("verification_failed", failed["status"])
            self.assertEqual(failure, failed["failure_type"])
            self.assertEqual(len(content), failed["observed_bytes"])
            self.assertEqual(batcher.digest(content), failed["observed_sha256"])
            self.assertEqual("download_verified", passed["status"])
            self.assertEqual([], list(self.work.iterdir()))

    def test_incomplete_http_body_is_retained_per_source_and_later_sources_continue(self):
        batch, payloads = self.synthetic()

        def fetch(source, target, _batch):
            if source == batch.sources[0]:
                target.write_bytes(b"invented partial")
                raise IncompleteRead(b"invented partial", 100)
            target.write_bytes(payloads[source.name])

        result = batcher.record(self.execute(batch, fetch))
        self.assertEqual("incomplete", result["status"])
        self.assertEqual(5, result["verified_objects"])
        self.assertEqual("IncompleteRead", result["objects"][0]["failure_type"])
        self.assertNotIn("invented partial", json.dumps(result))
        self.assertEqual([], list(self.work.iterdir()))

    def test_interruption_retains_incomplete_receipt_and_cleans_raw(self):
        batch, _ = self.synthetic()

        def interrupted(_source, target, _batch):
            target.write_bytes(b"invented partial")
            raise RuntimeError("invented interruption")

        with self.assertRaises(RuntimeError):
            self.execute(batch, interrupted)
        result = batcher.record(next(self.output.glob("attempt-*.json")))
        self.assertEqual("not_completed", result["status"])
        self.assertEqual([], list(self.work.iterdir()))

    def test_outputs_cannot_overwrite_repository_inputs_or_follow_symlinks(self):
        with self.assertRaises(ValueError):
            batcher.output_directory(self.root, self.root / "research")
        link = self.root / "link"
        link.symlink_to(self.work, target_is_directory=True)
        with self.assertRaises(ValueError):
            batcher.output_directory(self.root, link / "receipt")

    def tar(self, entries):
        path = self.work / "GSE104812_RAW.tar"
        with batcher.tarfile.open(path, "w") as archive:
            for name, kind in entries:
                member = batcher.tarfile.TarInfo(name)
                member.type = kind
                member.size = 4 if kind == batcher.tarfile.REGTYPE else 0
                archive.addfile(member, io.BytesIO(b"fake") if member.size else None)
        return path

    def test_archive_checks_keep_only_counts_and_reject_unsafe_or_truncated_members(self):
        source = batcher.Source("GSE104812", "GSE104812_RAW.tar", "https://example.invalid")
        regular = batcher.tarfile.REGTYPE
        directory = batcher.tarfile.DIRTYPE
        path = self.tar(
            [("folder", directory), ("folder/one.idat.gz", regular), ("two.cov", regular)]
        )
        result = batcher.inspect(source, path, self.series)
        self.assertEqual({"files": 2, "idat": 1, "coverage": 1}, result["format_check"]["counts"])
        self.assertFalse(result["format_check"]["nested_gzip_crc_checked"])
        self.assertNotIn("one.idat", json.dumps(result))
        for entries in [
            [],
            [("folder", directory)],
            [("/absolute", regular)],
            [("../traversal", regular)],
            [("same", regular), ("same", regular)],
            [("link", batcher.tarfile.SYMTYPE)],
        ]:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                batcher.inspect(source, self.tar(entries), self.series)
        path = self.tar([("one", regular), ("two", regular)])
        with self.assertRaises(ValueError):
            batcher.inspect(
                source, path, replace(self.series, limits={**self.series.limits, "max_members": 1})
            )
        path = self.tar([("one", regular)])
        path.write_bytes(path.read_bytes()[:513])
        with self.assertRaises(ValueError):
            batcher.inspect(source, path, self.series)

    def test_gzip_integrity_size_and_expansion_limits(self):
        batch, payloads = self.synthetic()
        source = batch.sources[0]
        path = self.work / source.name
        payload = payloads[source.name]
        path.write_bytes(payload)
        self.assertEqual(
            "complete_gzip_crc", batcher.inspect(source, path, batch)["format_check"]["kind"]
        )
        for content in (b"", payload + b"changed", b"x" * (len(payload) + 1)):
            path.write_bytes(content)
            with self.assertRaises(ValueError):
                batcher.inspect(source, path, batch)
        path.write_bytes(payload)
        with self.assertRaises(ValueError):
            batcher.inspect(
                source, path, replace(batch, limits={**batch.limits, "max_object_bytes": 1})
            )
        with self.assertRaises(ValueError):
            batcher.inspect(
                source, path, replace(batch, limits={**batch.limits, "max_uncompressed_bytes": 1})
            )
        unpinned = replace(source, expected_bytes=None, expected_sha256=None)
        path.write_bytes(payload[:-1])
        with self.assertRaises(EOFError):
            batcher.inspect(unpinned, path, batch)

    def response(self, source, data, url=None, code=200):
        response = io.BytesIO(data)
        response.geturl = lambda: source.url if url is None else url
        response.getcode = lambda: code
        return response

    def test_series_short_read_retries_only_the_missing_range_and_checks_whole_file(self):
        payload = gzip.compress(b"synthetic", mtime=0)
        source = batcher.Source(
            "test", "test.gz", "https://example.invalid", len(payload), batcher.digest(payload)
        )
        batch = replace(self.series, sources=(source,))
        with patch.object(batcher.urllib.request, "build_opener") as build:
            request = build.return_value.open
            request.side_effect = [self.response(source, b""), self.response(source, payload)]
            result = batcher.record(self.execute(batch, batcher.download))
            self.assertEqual("all_verified", result["status"])
            self.assertEqual(source.url, request.call_args.args[0])
        end = len(payload) - 1
        correct = f"bytes 7-{end}/{len(payload)}"
        cases = [
            (206, correct, payload[7:], "all_verified"),
            (200, None, payload, "all_verified"),
            (206, correct, payload[7:-1], "incomplete"),
            (206, correct, b"X" + payload[8:], "incomplete"),
            (206, None, payload[7:], "incomplete"),
            (206, correct.replace("7-", "6-"), payload[7:], "incomplete"),
            (416, None, b"", "incomplete"),
        ]
        for code, header, body, expected in cases:
            with (
                self.subTest(code=code, header=header, size=len(body)),
                patch.object(batcher.urllib.request, "build_opener") as build,
            ):
                response = self.response(source, body, code=code)
                response.getheader = lambda name, value=header: value
                request = build.return_value.open
                request.side_effect = [self.response(source, payload[:7]), response]
                result = batcher.record(self.execute(batch, batcher.download))
                self.assertEqual(expected, result["status"])
                self.assertEqual(2, request.call_count)
                self.assertEqual("bytes=7-", request.call_args.args[0].get_header("Range"))
                self.assertFalse(result["publication"])
                self.assertFalse(result["scientific_admission"])
                self.assertEqual([], list(self.work.iterdir()))

    def test_partial_transfer_never_imports_a_prefix_from_an_earlier_attempt(self):
        source = self.series.sources[0]
        target = self.work / source.name
        target.write_bytes(b"stale")
        with patch.object(batcher.urllib.request, "build_opener") as build:
            request = build.return_value.open
            request.side_effect = [IncompleteRead(b"partial"), OSError("offline")]
            with self.assertRaises(OSError):
                batcher.download(source, target, self.series)
            self.assertEqual(source.url, request.call_args.args[0])
            self.assertFalse(target.exists())
        with patch.object(batcher.urllib.request, "build_opener") as build:
            request = build.return_value.open
            response = self.response(source, b"")
            response.read = Mock(side_effect=[b"one", OSError("broken connection")])
            request.return_value = response
            with self.assertRaises(OSError):
                batcher.download(replace(source, expected_bytes=3), target, self.series)
            self.assertEqual(1, request.call_count)

    def test_download_bounds_status_no_redirect_and_retry(self):
        batch, payloads = self.synthetic()
        source = batch.sources[0]
        target = self.work / source.name
        batch = replace(batch, limits={**batch.limits, "retries": 1})
        with patch.object(batcher.urllib.request, "build_opener") as build:
            first = self.response(source, b"")
            first.read = Mock(side_effect=[b"x", OSError("disconnected")])
            request = build.return_value.open
            request.side_effect = [first, self.response(source, payloads[source.name])]
            batcher.download(source, target, batch)
            self.assertEqual(source.url, request.call_args.args[0])
            self.assertEqual(payloads[source.name], target.read_bytes())
        with self.assertRaises(ValueError):
            batcher.download(source, target, replace(batch, limits={**batch.limits, "retries": -1}))
        with patch.object(batcher.urllib.request, "build_opener") as build:
            opener = build.return_value
            opener.open.side_effect = [
                OSError("invented transient"),
                self.response(source, payloads[source.name]),
            ]
            batcher.download(source, target, batch)
            self.assertEqual(payloads[source.name], target.read_bytes())
            self.assertEqual(2, opener.open.call_count)
            self.assertIsInstance(build.call_args.args[0], batcher.NoRedirect)
        self.assertIsNone(
            batcher.NoRedirect().redirect_request(
                None, None, 302, "", None, "https://example.invalid"
            )
        )
        for url, code, data in [
            ("https://example.invalid", 200, b"x"),
            (None, 206, b"x"),
            (None, 200, b"x" * (source.expected_bytes + 1)),
        ]:
            with (
                self.subTest(url=url, code=code),
                patch.object(batcher.urllib.request, "build_opener") as build,
            ):
                build.return_value.open.return_value = self.response(source, data, url, code)
                with self.assertRaises(ValueError):
                    batcher.download(source, target, batch)
        with patch.object(batcher.urllib.request, "build_opener") as build:
            build.return_value.open.side_effect = OSError("invented offline")
            with self.assertRaises(OSError):
                batcher.download(source, target, batch)
            self.assertEqual(2, build.return_value.open.call_count)
        with (
            patch.object(batcher.urllib.request, "build_opener") as build,
            patch.object(batcher.time, "monotonic", side_effect=[0, 2000]),
        ):
            build.return_value.open.return_value = self.response(source, b"x")
            with self.assertRaises(ValueError):
                batcher.download(source, target, batch)
        with (
            patch.object(batcher.urllib.request, "build_opener") as build,
            patch.object(batcher.time, "monotonic", side_effect=[0, 2000]),
        ):
            build.return_value.open.side_effect = OSError("invented offline")
            with self.assertRaises(OSError):
                batcher.download(source, target, batch)
            self.assertEqual(1, build.return_value.open.call_count)

    def test_cli_plan_and_run_outcomes(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.assertEqual(0, batcher.main(["plan", "--batch", PLATFORM]))
        self.assertEqual(6, len(json.loads(stream.getvalue())["objects"]))
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            batcher.main(["run", "--batch", PLATFORM])
        self.assertEqual(2, exc.exception.code)
        result = self.root / "result.json"
        for status, expected in [("all_verified", 0), ("incomplete", 1)]:
            result.write_text(json.dumps({"status": status}))
            with (
                patch.object(batcher, "run_batch", return_value=result),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(
                    expected,
                    batcher.main(
                        [
                            "run",
                            "--batch",
                            PLATFORM,
                            "--output",
                            str(self.output),
                            "--source-revision",
                            REVISION,
                        ]
                    ),
                )

    def test_only_pinned_study_prefixes_resume_and_never_across_invocations(self):
        data = b"fresh-known-test-content"
        source = batcher.Source(
            "example", "test", "https://example.invalid/test", len(data), batcher.digest(data)
        )
        target = self.work / "temporary"
        study = replace(
            self.series,
            batch_id="public-study-check",
            adapter="fixed-version",
            sources=(source,),
            limits={"timeout_seconds": 60, "retries": 1},
        )
        target.write_bytes(b"stale")
        with patch.object(batcher.urllib.request, "build_opener") as build:
            request = build.return_value.open
            tail = self.response(source, data[5:], code=206)
            tail.getheader = lambda _: f"bytes 5-{len(data) - 1}/{len(data)}"
            request.side_effect = [self.response(source, data[:5]), tail]
            batcher.download(source, target, study)
            self.assertEqual(request.call_args_list[0].args[0], source.url)
            self.assertEqual(request.call_args.args[0].get_header("Range"), "bytes=5-")
            self.assertEqual(target.read_bytes(), data)
        for item, contract in (
            (replace(source, expected_sha256=None), study),
            (
                replace(source, expected_bytes=None),
                replace(study, limits={**study.limits, "max_object_bytes": 200}),
            ),
            (source, replace(study, batch_id="other")),
            (source, replace(study, adapter="different")),
        ):
            with (
                self.subTest(item=item, batch=contract.batch_id),
                patch.object(batcher.urllib.request, "build_opener") as build,
            ):
                request = build.return_value.open
                request.return_value = self.response(item, data[:5])
                batcher.download(item, target, contract)
                self.assertEqual(request.call_count, 1)
                self.assertEqual(target.read_bytes(), data[:5])

    def test_fixed_download_closes_http_errors_before_retry_and_on_exhaustion(self):
        from urllib.error import HTTPError

        data = b"replacement"
        source = batcher.Source("example", "test", "https://example.invalid/test", len(data))
        batch = replace(
            self.series,
            batch_id="fixed-test",
            adapter="fixed-version",
            sources=(source,),
            limits={"timeout_seconds": 60, "retries": 1},
        )
        target = self.work / "temporary"

        def check(recover):
            with patch.object(batcher.urllib.request, "build_opener") as build:
                failures = []

                def respond(url, *, timeout):
                    self.assertEqual(url, source.url)
                    self.assertTrue(all(error.closed for error in failures))
                    if recover and failures:
                        return self.response(source, data)
                    error = HTTPError(url, 503, "busy", {}, io.BytesIO(b"unread"))
                    self.addCleanup(error.close)
                    failures.append(error)
                    raise error

                build.return_value.open.side_effect = respond
                if recover:
                    self.assertEqual(batcher.download(source, target, batch), source.url)
                    self.assertEqual(target.read_bytes(), data)
                else:
                    with self.assertRaises(HTTPError) as raised:
                        batcher.download(source, target, batch)
                    self.assertIs(raised.exception, failures[-1])
                    self.assertFalse(target.exists())
                self.assertEqual(build.return_value.open.call_count, 2)
                self.assertEqual(len(failures), 1 if recover else 2)
                self.assertTrue(all(error.closed for error in failures))

        for recover in (True, False):
            with self.subTest(recover=recover):
                check(recover)

    def test_study_recovery_honors_service_errors_and_rejects_wrong_ranges(self):
        from urllib.error import HTTPError

        data = b"fresh-known-test-content"
        source = batcher.Source(
            "example", "test", "https://example.invalid/test", len(data), batcher.digest(data)
        )
        target = self.work / "temporary"
        study = replace(
            self.series,
            batch_id="public-study-check",
            adapter="fixed-version",
            sources=(source,),
            limits={"timeout_seconds": 60, "retries": 2},
        )

        def response(code, headers):
            from email.message import Message

            h = Message()
            for k, v in headers.items():
                h[k] = v
            return HTTPError(source.url, code, "", h, None)

        with (
            patch.object(batcher.time, "sleep") as wait,
            patch.object(batcher.urllib.request, "build_opener") as build,
        ):
            request = build.return_value.open
            busy = response(503, {"Retry-After": "9"})
            request.side_effect = [busy, self.response(source, data)]
            self.assertEqual(batcher.download(source, target, study), source.url)
            wait.assert_called_once_with(9)
            self.assertTrue(busy.closed)
            self.assertEqual(target.read_bytes(), data)
        for code, headers in [
            (403, {}),
            (429, {"Retry-After": "3600"}),
            (503, {"Retry-After": "unknown"}),
        ]:
            with (
                patch.object(batcher.time, "sleep") as wait,
                patch.object(batcher.urllib.request, "build_opener") as build,
            ):
                request = build.return_value.open
                error = response(code, headers)
                request.side_effect = error
                with self.assertRaises(HTTPError):
                    batcher.download(source, target, study)
                self.assertEqual(request.call_count, 1)
                wait.assert_not_called()
                self.assertTrue(error.closed)
        with patch.object(batcher.urllib.request, "build_opener") as build:
            request = build.return_value.open
            tail = self.response(source, data[3:], code=206)
            tail.getheader = lambda _: f"bytes 3-{len(data) - 1}/{len(data)}"
            request.side_effect = [self.response(source, data[:5]), tail]
            with self.assertRaisesRegex(ValueError, "response differs"):
                batcher.download(source, target, study)
            self.assertEqual(target.read_bytes(), data[:5])


class FixedPrideRestartTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.target = Path(temporary.name) / "original"
        self.payload = b"complete invented original"
        self.source = batcher.Source(
            "PXD016503", "a" * 64, "https://example.invalid/fixed", len(self.payload)
        )
        self.batch = batcher.Batch(
            "pxd016503-object-recovery",
            "fixed-pride-object",
            "fixed.json",
            "b" * 64,
            "c" * 64,
            (self.source,),
            {"max_object_bytes": 1000, "timeout_seconds": 480, "retries": 1},
        )

    def response(self, body, *, status=200, length=None, url=None):
        response = io.BytesIO(body)
        response.geturl = lambda: self.source.url if url is None else url
        response.getcode = lambda: status
        response.getheader = lambda _name: length
        return response

    def transfer(self, responses, *, source=None, batch=None, exact=True):
        self.observations = []
        with patch.object(batcher.urllib.request, "build_opener") as build:
            self.request = build.return_value.open
            self.request.side_effect = responses
            result = batcher.download(
                self.source if source is None else source,
                self.target,
                self.batch if batch is None else batch,
                observations=self.observations,
                exact_size_restart=exact,
            )
            self.assertIsInstance(build.call_args.args[0], batcher.NoRedirect)
            return result

    def test_short_eof_restarts_once_from_zero_and_counts_both_attempts(self):
        first = self.response(self.payload[:5], length=str(len(self.payload)))
        second = self.response(self.payload, length=str(len(self.payload)))
        self.target.write_bytes(b"earlier invocation is not a resumable prefix")
        self.assertEqual(self.transfer([first, second]), self.source.url)
        self.assertEqual(self.target.read_bytes(), self.payload)
        self.assertEqual(
            [call.args[0] for call in self.request.call_args_list], [self.source.url] * 2
        )
        self.assertEqual(
            [row["received_bytes"] for row in self.observations], [5, len(self.payload)]
        )
        self.assertEqual(
            [row["outcome"] for row in self.observations], ["short_response", "complete"]
        )
        self.assertTrue(first.closed and second.closed)
        for row in self.observations:
            self.assertEqual(row["response_status"], 200)
            self.assertEqual(row["response_content_length"], len(self.payload))
            self.assertIs(type(row["elapsed_milliseconds"]), int)
            self.assertGreaterEqual(row["elapsed_milliseconds"], 0)

    def test_short_final_attempt_cannot_return_success(self):
        with self.assertRaises(IncompleteRead):
            self.transfer([self.response(b"one"), self.response(b"two")])
        self.assertEqual(self.request.call_count, 2)
        self.assertEqual(self.target.read_bytes(), b"two")
        self.assertEqual([row["received_bytes"] for row in self.observations], [3, 3])
        self.assertEqual([row["outcome"] for row in self.observations], ["short_response"] * 2)

    def test_declared_short_response_retries_without_reading_its_body(self):
        first = self.response(b"unaccepted content", length="3")
        first.read = Mock(side_effect=AssertionError("mismatched header body must not be read"))
        self.transfer([first, self.response(self.payload)])
        first.read.assert_not_called()
        self.assertEqual(self.observations[0]["outcome"], "declared_length_mismatch")
        self.assertEqual(self.observations[0]["received_bytes"], 0)
        self.assertEqual(self.observations[0]["response_content_length"], 3)
        self.assertIsNone(self.observations[1]["response_content_length"])
        self.assertEqual(self.target.read_bytes(), self.payload)

    def test_invalid_headers_status_and_route_fail_without_retry_or_disclosure(self):
        cases = [
            ({"length": "PRIVATE-FIXTURE"}, "content_length_invalid"),
            ({"length": "1" * 21}, "content_length_invalid"),
            ({"length": "١"}, "content_length_invalid"),
            ({"status": "PRIVATE-FIXTURE"}, "response_status"),
            ({"status": 99}, "response_status"),
            ({"status": 206}, "response_status"),
            ({"url": self.source.url + "/PRIVATE-FIXTURE"}, "response_route"),
        ]
        for arguments, expected in cases:
            response = self.response(self.payload, **arguments)
            response.read = Mock(side_effect=AssertionError("invalid response body"))
            with (
                self.subTest(arguments=arguments),
                self.assertRaises(batcher.ExactTransferError) as error,
            ):
                self.transfer([response])
            self.assertEqual(error.exception.error_code, expected)
            self.assertEqual(self.request.call_count, 1)
            response.read.assert_not_called()
            self.assertNotIn("PRIVATE-FIXTURE", json.dumps(self.observations))
        with self.assertRaisesRegex(ValueError, "invalid exact transfer category"):
            batcher.ExactTransferError("unreviewed provider text")

    def test_received_byte_budget_is_counted_before_write_and_never_retried(self):
        with self.assertRaises(batcher.ExactTransferError) as error:
            self.transfer([self.response(self.payload + b"extra")])
        self.assertEqual(error.exception.error_code, "byte_budget")
        self.assertEqual(self.request.call_count, 1)
        self.assertEqual(self.observations[0]["received_bytes"], len(self.payload) + 1)
        self.assertEqual(self.target.read_bytes(), b"")

    def test_soft_deadline_has_a_distinct_safe_outcome(self):
        with (
            patch.object(batcher.time, "monotonic", side_effect=[0, 0, 481, 481]),
            self.assertRaises(batcher.ExactTransferError) as error,
        ):
            self.transfer([self.response(self.payload)])
        self.assertEqual(error.exception.error_code, "time_budget")
        self.assertEqual(self.observations[0]["outcome"], "time_budget")
        self.assertEqual(self.observations[0]["received_bytes"], len(self.payload))
        self.assertEqual(self.target.read_bytes(), b"")

    def test_partial_then_second_failure_keeps_bytes_after_prefix_deletion(self):
        first = self.response(b"")
        first.read = Mock(side_effect=[b"part", OSError("PRIVATE-FIXTURE")])
        with self.assertRaises(TimeoutError):
            self.transfer([first, TimeoutError("PRIVATE-FIXTURE")])
        self.assertEqual([row["received_bytes"] for row in self.observations], [4, 0])
        self.assertEqual(
            [row["outcome"] for row in self.observations], ["transport_error", "socket_timeout"]
        )
        self.assertFalse(self.target.exists())
        self.assertNotIn("PRIVATE-FIXTURE", json.dumps(self.observations))

    def test_interruption_is_reported_without_swallowing_it(self):
        response = self.response(b"")
        response.read = Mock(side_effect=RuntimeError("PRIVATE-FIXTURE"))
        with self.assertRaises(RuntimeError):
            self.transfer([response])
        self.assertEqual(self.observations[0]["outcome"], "interrupted")
        self.assertNotIn("PRIVATE-FIXTURE", json.dumps(self.observations))
        self.assertTrue(response.closed)

    def test_http_retry_is_transient_only_and_respects_bounded_retry_after(self):
        for status, retry_after, expected_calls in (
            (503, "1", 2),
            (404, None, 1),
            (429, "99999", 1),
            (503, "Wed, 01 Jan 2031 00:00:00 GMT", 1),
        ):
            with self.subTest(status=status, retry_after=retry_after):
                headers = {} if retry_after is None else {"Retry-After": retry_after}
                error = batcher.urllib.error.HTTPError(
                    self.source.url, status, "PRIVATE-FIXTURE", headers, io.BytesIO()
                )
                with patch.object(batcher.time, "sleep") as sleep:
                    if expected_calls == 2:
                        self.transfer([error, self.response(self.payload)])
                        sleep.assert_called_once_with(1)
                    else:
                        with self.assertRaises(batcher.urllib.error.HTTPError):
                            self.transfer([error])
                        sleep.assert_not_called()
                self.assertEqual(self.request.call_count, expected_calls)
                self.assertEqual(self.observations[0]["response_status"], status)
                self.assertEqual(self.observations[0]["outcome"], "http_error")
                self.assertNotIn("PRIVATE-FIXTURE", json.dumps(self.observations))

    def test_only_fixed_positive_bounded_one_retry_mode_can_opt_in(self):
        cases = [
            (self.source, self.batch, "true"),
            (self.source, replace(self.batch, batch_id="other"), True),
            (self.source, replace(self.batch, adapter="geo-series"), True),
            (replace(self.source, expected_bytes=None), self.batch, True),
            (replace(self.source, expected_bytes=0), self.batch, True),
            (replace(self.source, expected_bytes=1001), self.batch, True),
            (self.source, replace(self.batch, limits={**self.batch.limits, "retries": 2}), True),
        ]
        for source, batch, flag in cases:
            with (
                self.subTest(source=source, flag=flag),
                self.assertRaisesRegex(ValueError, "exact restart requires"),
            ):
                self.transfer([], source=source, batch=batch, exact=flag)
            self.request.assert_not_called()

    def test_default_caller_retains_short_response_behavior_and_observation_shape(self):
        self.transfer([self.response(b"short")], exact=False)
        self.assertEqual(self.request.call_count, 1)
        self.assertEqual(self.observations, [{"number": 1, "received_bytes": 5}])
        self.assertEqual(self.target.read_bytes(), b"short")
