"""Synthetic controls for one fixed public iProX metadata response; no original fixtures."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import proteomexchange_source_inventory as px

REVISION = "a" * 40
MARKER = "SYNTHETIC-IGNORED-METADATA"
CONTACT = "synthetic-contact@example.invalid"


def fixture():
    contract = json.loads((px.ROOT / px.IPROX_PMC_CONTRACT_PATH).read_bytes())
    value = copy.deepcopy(contract["spec"]["project_projection"])
    value.update(
        contacts=[{"contactProperties": [{"name": "contact email", "value": CONTACT}]}],
        summary=MARKER,
        modifications=[],
        keywords=[MARKER],
        dataFiles=copy.deepcopy(contract["spec"]["declarations"]),
    )
    return contract, value


def context():
    return {
        "GITHUB_ACTIONS": "true",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "RUNNER_OS": "Linux",
        "GITHUB_REPOSITORY": px.REPOSITORY,
        "GITHUB_REPOSITORY_ID": "1467227964",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": REVISION,
        "GITHUB_WORKFLOW_REF": f"{px.REPOSITORY}/{px.WORKFLOW_PATH}@refs/heads/main",
        "GITHUB_RUN_ID": "1234",
        "GITHUB_RUN_ATTEMPT": "2",
    }


class IproxPmcMetadataParserTests(unittest.TestCase):
    def setUp(self):
        self.contract, self.value = fixture()

    def parse(self, value=None):
        return px.parse_iprox_pmc_metadata(
            px.canonical(self.value if value is None else value), self.contract
        )

    def test_contract_is_fixed_and_bindings_include_the_dated_observation(self):
        contract = px.load_iprox_pmc_contract(px.ROOT)
        self.assertEqual(contract["inventory_id"], px.IPROX_PMC_INVENTORY_ID)
        self.assertEqual(contract["spec"]["metadata_url"], px.IPROX_PMC_API_URL)
        self.assertEqual(contract["spec"]["declared_file_count"], 2)
        self.assertEqual(contract["spec"]["displayed_ui_file_count"], 3)
        self.assertFalse(contract["spec"]["original_requests"])
        self.assertFalse(contract["spec"]["original_headers"])
        self.assertFalse(contract["spec"]["redirects"])
        self.assertEqual(
            set(row["path"] for row in contract["upstream_bindings"]),
            {px.INPUT_PATH, px.IPROX_PMC_OBSERVATION_PATH, px.IPROX_PMC_TERMS_PATH},
        )
        identity = px.iprox_pmc_source_identity(px.ROOT)
        self.assertEqual(identity["contract_sha256"], px.IPROX_PMC_CONTRACT_SHA256)
        self.assertEqual(
            identity["dated_source_observation_sha256"], px.IPROX_PMC_OBSERVATION_SHA256
        )
        self.assertEqual(
            {row["path"] for row in identity["files"]},
            {*px.CODE, *px.IPROX_PMC_EXTRA_CODE},
        )
        self.assertNotIn(px.IPROX_PMC_CONTRACT_PATH, px.CODE)

    def test_two_declarations_do_not_supply_the_third_ui_row_or_original_bytes(self):
        result = self.parse()
        self.assertEqual(result["project"], "PXD080530")
        self.assertEqual(result["provider_project"], "IPX0018067000")
        self.assertEqual(result["provider_subproject"], "IPX0018067004")
        self.assertEqual(result["declaration_count"], 2)
        self.assertEqual(result["category_counts"], {"RAW": 1, "SEARCH": 1})
        self.assertEqual(result["displayed_ui_file_count"], 3)
        self.assertEqual(result["unbound_ui_xml_count"], 1)
        self.assertIsNone(result["ui_xml_original_locator"])
        self.assertIsNone(result["exact_declared_original_bytes"])
        self.assertFalse(result["provider_original_checksums_received"])
        self.assertFalse(result["metadata_response_provides_original_sizes"])
        self.assertFalse(result["current_repository_inventory_complete"])
        self.assertTrue(result["instrument_discrepancy_preserved"])
        self.assertEqual(result["article_supplements_selected"], 0)
        self.assertEqual(len({row["file_id"] for row in result["files"]}), 2)
        for row in result["files"]:
            self.assertIsNone(row["provider_declared_size_bytes"])
            self.assertIsNone(row["provider_checksum"])
            self.assertIsNone(row["provider_checksum_algorithm"])
            self.assertIsNone(row["observed_original_sha256"])
            self.assertFalse(row["original_bytes_verified"])
            self.assertEqual(row["original_requests"], 0)
            self.assertEqual(row["head_requests"], 0)
        self.assertEqual(result["files"][0]["disposition"], "held_displayed_over_release_bound")
        encoded = px.canonical(result).decode()
        for text in (MARKER, CONTACT, "raw.zip", "result.zip", "https://download.iprox.org"):
            self.assertNotIn(text, encoded)

    def test_order_is_stable_but_changed_project_identity_is_rejected(self):
        reversed_files = copy.deepcopy(self.value)
        reversed_files["dataFiles"].reverse()
        self.assertEqual(self.parse(reversed_files), self.parse())
        cases = []
        for key in px.IPROX_PMC_PROJECT_FIELDS:
            value = copy.deepcopy(self.value)
            value[key] = {"changed": key}
            cases.append((key, value))
        for key, value in cases:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.parse(value)

    def test_exact_declarations_reject_adjacent_projects_routes_and_added_metadata(self):
        cases = []
        for label, locator in (
            ("scheme", "http://download.iprox.org/IPX0018067000/IPX0018067004/raw.zip"),
            ("project", "https://download.iprox.org/IPX0018067001/IPX0018067004/raw.zip"),
            ("subproject", "https://download.iprox.org/IPX0018067000/IPX0018067005/raw.zip"),
            ("query", self.value["dataFiles"][0]["value"] + "?extra=1"),
            ("fragment", self.value["dataFiles"][0]["value"] + "#extra"),
            ("filename", self.value["dataFiles"][0]["value"].replace("raw.zip", "RAW.zip")),
        ):
            value = copy.deepcopy(self.value)
            value["dataFiles"][0]["value"] = locator
            cases.append((label, value))
        duplicate = copy.deepcopy(self.value)
        duplicate["dataFiles"][1] = copy.deepcopy(duplicate["dataFiles"][0])
        cases.append(("duplicate", duplicate))
        added = copy.deepcopy(self.value)
        added["dataFiles"].append({"accession": "XML", "name": "file", "value": MARKER})
        cases.append(("third-row", added))
        checksum = copy.deepcopy(self.value)
        checksum["dataFiles"][0]["checksum"] = "a" * 32
        cases.append(("unchecked-checksum", checksum))
        for label, value in cases:
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.parse(value)

    def test_invalid_json_duplicates_nonfinite_values_and_byte_bound_fail(self):
        raw = px.canonical(self.value)
        duplicate = b'{"title":"duplicate",' + raw[1:]
        nonfinite = copy.deepcopy(self.value)
        nonfinite["keywords"] = [float("nan")]
        unknown = copy.deepcopy(self.value)
        unknown["unreviewed"] = MARKER
        for candidate in (
            b"",
            b"[1]",
            b"{",
            duplicate,
            json.dumps(nonfinite).encode(),
            px.canonical(unknown),
            b"\xff",
        ):
            with self.subTest(size=len(candidate)), self.assertRaises(ValueError):
                px.parse_iprox_pmc_metadata(candidate, self.contract)
        with (
            patch.dict(px.IPROX_PMC_LIMITS, {"max_object_bytes": len(raw) - 1}),
            self.assertRaises(ValueError),
        ):
            px.parse_iprox_pmc_metadata(raw, self.contract)

    def test_contract_and_source_observation_changes_are_not_rebound(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in (*px.CODE, *px.IPROX_PMC_EXTRA_CODE):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(px.ROOT / relative, target)
            contract_path = root / px.IPROX_PMC_CONTRACT_PATH
            original_contract = contract_path.read_bytes()
            contract_path.write_bytes(original_contract + b" ")
            with self.assertRaises(ValueError):
                px.load_iprox_pmc_contract(root)
            contract_path.write_bytes(original_contract)
            observation = root / px.IPROX_PMC_OBSERVATION_PATH
            observation.write_bytes(observation.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                px.iprox_pmc_source_identity(root)

    def test_extra_source_tracking_extends_the_unchanged_main_guard(self):
        with (
            patch.object(px, "require_source") as baseline,
            patch.object(px.subprocess, "run") as tracked,
        ):
            px.require_iprox_pmc_source(px.ROOT, REVISION)
        baseline.assert_called_once_with(px.ROOT, REVISION)
        self.assertEqual(
            tracked.call_args.args[0],
            [
                "git",
                "-C",
                str(px.ROOT),
                "ls-files",
                "--error-unmatch",
                "--",
                *px.IPROX_PMC_EXTRA_CODE,
            ],
        )
        self.assertTrue(tracked.call_args.kwargs["check"])
        with (
            patch.object(px, "require_source"),
            patch.object(
                px.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(1, ["git"]),
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            px.require_iprox_pmc_source(px.ROOT, REVISION)


class MetadataResponse:
    def __init__(self, url, raw, *, status=200, slow=False):
        self.url, self.status, self.slow = url, status, slow
        self.body = io.BytesIO(raw)
        self.length = len(raw)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.body.close()

    def geturl(self):
        return self.url

    def getcode(self):
        return self.status

    def getheader(self, name):
        return str(self.length) if name == "Content-Length" else None

    def read(self, size):
        if self.slow:
            px.time.sleep(0.2)
        return self.body.read(size)


class IproxPmcMetadataMainTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.work = self.parent / "work"
        self.destination = self.parent / "receipt.json"
        self.contract, self.value = fixture()
        self.args = [
            "--source-revision",
            REVISION,
            "--work-dir",
            str(self.work),
            "--receipt",
            str(self.destination),
            "--inspect-iprox-pmc13480627-metadata",
        ]

    def run_main(self, *, source_checks=None, response=None):
        requests = []

        def receive(url, **_kwargs):
            self.assertIsInstance(url, str)
            requests.append(url)
            if response is not None:
                return response(url)
            return MetadataResponse(url, px.canonical(self.value))

        opener = Mock()
        opener.open.side_effect = receive
        with (
            patch.dict(os.environ, context(), clear=True),
            patch.object(px, "require_iprox_pmc_source", side_effect=source_checks) as guard,
            patch.object(px, "load_iprox_pmc_contract", return_value=self.contract),
            patch.object(
                px,
                "iprox_pmc_source_identity",
                return_value={"contract_sha256": px.IPROX_PMC_CONTRACT_SHA256, "files": []},
            ),
            patch.object(
                px.acquisition.urllib.request, "build_opener", return_value=opener
            ) as build,
            patch.object(px, "head_iprox_object") as head,
        ):
            result = px.main(self.args)
        head.assert_not_called()
        return result, guard, requests, build

    def receipt(self):
        return json.loads(self.destination.read_bytes())

    def test_real_helper_receives_one_fixed_metadata_body_without_original_requests(self):
        result, guard, requests, build = self.run_main()
        self.assertEqual(result, 0)
        self.assertEqual(guard.call_count, 2)
        self.assertEqual(requests, [px.IPROX_PMC_API_URL])
        self.assertEqual(build.call_count, 1)
        self.assertIsInstance(build.call_args.args[0], px.acquisition.NoRedirect)
        receipt = self.receipt()
        self.assertEqual(receipt["status"], "project_metadata_received")
        self.assertTrue(receipt["source_before_validated"])
        self.assertTrue(receipt["source_after_validated"])
        self.assertEqual(receipt["metadata_get_requests"], 1)
        metadata = receipt["metadata"]
        self.assertEqual(metadata["status"], "metadata_received")
        self.assertEqual(len(metadata["metadata_transport"]), 1)
        self.assertEqual(metadata["metadata_transport"][0]["number"], 1)
        raw = px.canonical(self.value)
        self.assertEqual(metadata["metadata_response"]["size_bytes"], len(raw))
        self.assertEqual(metadata["metadata_response"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(metadata["metadata_transport"][0]["received_bytes"], len(raw))
        self.assertEqual(metadata["project_metadata"]["declaration_count"], 2)
        self.assertFalse(metadata["raw_metadata_retained_after_page_cleanup"])
        self.assertFalse(self.work.exists())
        self.assertFalse(receipt["raw_metadata_retained"])
        self.assertFalse(receipt["provider_licence_field_received"])
        self.assertIsNone(receipt["exact_declared_original_bytes"])
        for key in ("original_requests", "head_requests", "original_payload_bytes_read"):
            self.assertEqual(receipt[key], 0)
        for key in (
            "contents_reviewed",
            "disclosure_approved",
            "publication",
            "scientific_admission",
            "production_accepted",
            "complete_dataset_backup",
        ):
            self.assertFalse(receipt[key])
        encoded = self.destination.read_text()
        for marker in (MARKER, CONTACT, "raw.zip", "result.zip", "https://download.iprox.org"):
            self.assertNotIn(marker, encoded)
        checksum = receipt.pop("payload_sha256")
        self.assertEqual(checksum, hashlib.sha256(px.canonical(receipt)).hexdigest())

    def test_http_failures_have_one_attempt_and_no_alternate_or_header_request(self):
        for status in (302, 503):

            def fail(url, status=status):
                raise px.urllib.error.HTTPError(url, status, MARKER, {}, None)

            with self.subTest(status=status):
                result, _, requests, _ = self.run_main(response=fail)
                receipt = self.receipt()
                self.assertEqual(result, 1)
                self.assertEqual(requests, [px.IPROX_PMC_API_URL])
                self.assertEqual(receipt["metadata_get_requests"], 1)
                self.assertEqual(receipt["metadata"]["status"], "held")
                self.assertEqual(receipt["metadata"]["http_status"], status)
                self.assertIsNone(receipt["metadata"]["project_metadata"])
                self.assertEqual(receipt["original_requests"], 0)
                self.assertEqual(receipt["head_requests"], 0)
                self.assertFalse(self.work.exists())
                self.assertNotIn(MARKER, self.destination.read_text())
            self.destination.unlink()

    def test_changed_response_route_is_rejected_before_reading_original_bytes(self):
        def moved(_url):
            return MetadataResponse(
                self.contract["spec"]["declarations"][0]["value"], px.canonical(self.value)
            )

        result, _, requests, _ = self.run_main(response=moved)
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [px.IPROX_PMC_API_URL])
        self.assertEqual(receipt["metadata"]["failure_type"], "ValueError")
        self.assertEqual(receipt["metadata"]["metadata_transport"][0]["received_bytes"], 0)
        self.assertIsNone(receipt["metadata"]["project_metadata"])
        self.assertFalse(self.work.exists())

    def test_before_and_after_main_failures_preserve_only_observed_metadata(self):
        cases = (([ValueError(MARKER)], False), ([None, ValueError(MARKER)], True))
        for checks, attempted in cases:
            with self.subTest(attempted=attempted):
                result, guard, requests, _ = self.run_main(source_checks=checks)
                receipt = self.receipt()
                self.assertEqual(result, 1)
                self.assertEqual(receipt["status"], "failed")
                self.assertEqual(receipt["failure_type"], "ValueError")
                self.assertEqual(receipt["source_before_validated"], attempted)
                self.assertFalse(receipt["source_after_validated"])
                self.assertEqual(guard.call_count, 2 if attempted else 1)
                self.assertEqual(requests, [px.IPROX_PMC_API_URL] if attempted else [])
                if attempted:
                    self.assertEqual(receipt["metadata"]["status"], "metadata_received")
                else:
                    self.assertIsNone(receipt["metadata"])
                self.assertEqual(receipt["original_requests"], 0)
                self.assertFalse(receipt["publication"])
                self.assertFalse(self.work.exists())
                self.assertNotIn(MARKER, self.destination.read_text())
            self.destination.unlink()

    def test_changed_declaration_retains_response_hash_without_inventory_credit(self):
        changed = copy.deepcopy(self.value)
        changed["dataFiles"].append({"accession": "XML", "name": MARKER, "value": MARKER})
        raw = px.canonical(changed)
        result, _, requests, _ = self.run_main(response=lambda url: MetadataResponse(url, raw))
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [px.IPROX_PMC_API_URL])
        self.assertEqual(receipt["metadata"]["status"], "held")
        self.assertEqual(
            receipt["metadata"]["metadata_response"]["sha256"], hashlib.sha256(raw).hexdigest()
        )
        self.assertIsNone(receipt["metadata"]["project_metadata"])
        self.assertFalse(receipt["current_repository_inventory_complete"])
        self.assertFalse(self.work.exists())
        self.assertNotIn(MARKER, self.destination.read_text())

    def test_disk_and_elapsed_metadata_budgets_fail_before_request(self):
        with patch.object(px.shutil, "disk_usage", return_value=Mock(free=0)):
            result, _, requests, _ = self.run_main()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [])
        self.assertEqual(self.receipt()["metadata_get_requests"], 0)
        self.assertFalse(self.work.exists())
        self.destination.unlink()
        ticks = 0

        def clock():
            nonlocal ticks
            ticks += 1
            return 0.0 if ticks == 1 else 100.0

        with patch.object(px.time, "monotonic", side_effect=clock):
            result, _, requests, _ = self.run_main()
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [])
        self.assertEqual(receipt["metadata"]["failure_type"], "TimeoutError")
        self.assertEqual(receipt["metadata_get_requests"], 0)
        self.assertFalse(self.work.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "the receiving runtime is Linux")
    def test_real_alarm_bounds_the_existing_helper_read_and_restores_signal_state(self):
        previous = signal.getsignal(signal.SIGALRM)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        with patch.dict(px.IPROX_PMC_LIMITS, {"timeout_seconds": 0.02, "total_timeout_seconds": 1}):
            result, _, requests, _ = self.run_main(
                response=lambda url: MetadataResponse(url, px.canonical(self.value), slow=True)
            )
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [px.IPROX_PMC_API_URL])
        self.assertEqual(receipt["metadata"]["failure_type"], "TimeoutError")
        self.assertEqual(receipt["metadata_get_requests"], 1)
        self.assertFalse(self.work.exists())
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL), (0.0, 0.0))
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)

    def test_page_cleanup_failure_prevents_metadata_acceptance_after_outer_cleanup(self):
        unlink = Path.unlink

        def fail_page(path, *args, **kwargs):
            if path.name == "iprox-project-metadata.json" and path.exists():
                raise OSError(MARKER)
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail_page):
            result, _, requests, _ = self.run_main()
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(requests, [px.IPROX_PMC_API_URL])
        self.assertEqual(receipt["status"], "project_metadata_held")
        self.assertTrue(receipt["metadata"]["cleanup_failed"])
        self.assertTrue(receipt["metadata"]["raw_metadata_retained_after_page_cleanup"])
        self.assertFalse(receipt["raw_metadata_retained"])
        self.assertFalse(self.work.exists())
        self.assertFalse(receipt["publication"])
        self.assertNotIn(MARKER, self.destination.read_text())

    def test_outer_cleanup_failure_is_failed_even_after_metadata_was_received(self):
        with patch.object(px.shutil, "rmtree", side_effect=OSError(MARKER)):
            result, _, _, _ = self.run_main()
        receipt = self.receipt()
        self.assertEqual(result, 1)
        self.assertEqual(receipt["status"], "failed")
        self.assertTrue(receipt["cleanup_failed"])
        self.assertTrue(receipt["raw_metadata_retained"])
        self.assertEqual(receipt["metadata"]["status"], "metadata_received")
        self.assertEqual(receipt["original_requests"], 0)
        self.assertFalse(receipt["publication"])
        self.assertNotIn(MARKER, self.destination.read_text())

    def test_an_existing_work_directory_is_not_owned_or_removed(self):
        self.work.mkdir()
        sentinel = self.work / "keep.txt"
        sentinel.write_text(MARKER)
        result, guard, requests, _ = self.run_main()
        self.assertEqual(result, 1)
        guard.assert_not_called()
        self.assertEqual(requests, [])
        self.assertEqual(sentinel.read_text(), MARKER)
        self.assertFalse(self.destination.exists())

    def test_mode_is_default_off_and_mutually_exclusive_with_existing_modes(self):
        for other in ("--inspect-iprox-file-headers", "--inspect-massive-file-metadata"):
            with (
                self.subTest(other=other),
                patch.object(px, "iprox_pmc_main") as selected,
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                px.main([*self.args, other])
            self.assertEqual(error.exception.code, 2)
            selected.assert_not_called()
        with patch.object(px, "iprox_pmc_main", return_value=7) as selected:
            self.assertEqual(px.main(self.args), 7)
        selected.assert_called_once()
        with (
            patch.object(px, "iprox_pmc_main") as selected,
            patch.object(px, "new_external", side_effect=ValueError(MARKER)),
        ):
            self.assertEqual(px.main(self.args[:-1]), 1)
        selected.assert_not_called()

    def test_manual_input_reuses_the_exclusive_metadata_job_without_reusable_activation(self):
        workflow = (px.ROOT / px.WORKFLOW_PATH).read_text()
        call = workflow.split("  workflow_call:\n", 1)[1].split("  workflow_dispatch:\n", 1)[0]
        dispatch = workflow.split("  workflow_dispatch:\n", 1)[1].split("\npermissions:", 1)[0]
        block = px.re.split(
            r"\n      [a-z0-9_]+:\n",
            dispatch.split("      inspect_iprox_pmc13480627_metadata:\n", 1)[1],
            maxsplit=1,
        )[0]
        self.assertIn("type: boolean", block)
        self.assertIn("default: false", block)
        self.assertNotIn("inspect_iprox_pmc13480627_metadata", call)
        self.assertLessEqual(len(px.re.findall(r"(?m)^      [a-z0-9_]+:$", dispatch)), 25)
        self.assertEqual(workflow.count("\n  proteomexchange-source-metadata:\n"), 1)
        job = workflow.split("  proteomexchange-source-metadata:\n", 1)[1].split(
            "\n  public-study-check:\n", 1
        )[0]
        for required in (
            "inputs.inspect_iprox_pmc13480627_metadata",
            "github.repository_id == '1467227964'",
            "github.ref == 'refs/heads/main'",
            "github.event_name == 'workflow_dispatch'",
            "timeout-minutes: 15",
            "contents: read",
            "persist-credentials: false",
            "submodules: false",
            '"$INSPECT_IPROX_PMC_METADATA"',
            'if [[ "$source_metadata_modes" != "1" ]]',
            "source_metadata_args+=(--inspect-iprox-pmc13480627-metadata)",
            "if: always()",
            "retention-days: 14",
        ):
            self.assertIn(required, job)
        for forbidden in ("contents: write", "HF_TOKEN", "--url", "--upload", "curl ", "wget "):
            self.assertNotIn(forbidden, job)


if __name__ == "__main__":
    unittest.main()
