"""Exercise the reference job on invented bytes. Never contact the provider."""

from __future__ import annotations

import hashlib
import io
import json
import runpy
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import qualify_reference_inputs as inputs
import yaml


class ReferenceInputs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.dest = self.root / "inputs"
        self.receipt = self.root / "receipt.json"
        self.data = [str(i).encode() * 11 for i in range(5)]
        self.pins = {
            key: {
                "url": "https://example.invalid/" + key,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for key, data in zip(inputs.KEYS, self.data, strict=True)
        }
        self.reference = json.dumps({"input": self.pins[inputs.KEYS[-1]]}).encode()
        self.opener = self.enterContext(patch("urllib.request.build_opener")).return_value
        self.sleep = self.enterContext(patch("time.sleep"))
        self.errors = self.enterContext(patch("sys.stderr", io.StringIO()))
        self.enterContext(patch("sys.stdout", io.StringIO()))

    def response(self, i):
        r = MagicMock()
        r.url = self.pins[inputs.KEYS[i]]["url"]
        r.status = 200
        r.headers = {"Content-Length": "11"}
        r.__enter__.return_value = r
        r.read.side_effect = io.BytesIO(self.data[i]).read
        return r

    def refused(self, code=503, waits=()):
        headers = Message()
        for value in waits:
            headers["Retry-After"] = value
        error = HTTPError("https://example.invalid", code, "refused", headers, io.BytesIO())
        self.addCleanup(error.close)
        return error

    def run_reader(self, replies):
        self.opener.open.side_effect = replies
        with patch.object(
            inputs, "contract", side_effect=[json.dumps({"inputs": self.pins}), self.reference]
        ):
            inputs.receive(self.dest, self.receipt)

    def test_shared_503_policy_on_third_file(self):
        responses = [self.response(i) for i in range(5)]
        error = self.refused(waits=["2"])
        responses[-1].headers = {}
        self.run_reader([*responses[:2], error, *responses[2:]])
        self.assertTrue(error.closed)
        self.sleep.assert_called_once_with(2)
        requests = [call.args[0] for call in self.opener.open.call_args_list]
        self.assertEqual(requests, [self.pins[inputs.KEYS[i]]["url"] for i in (0, 1, 2, 2, 3, 4)])
        self.assertEqual(self.receipt.read_bytes(), self.reference)
        self.assertEqual(
            {p.name: p.read_bytes() for p in self.dest.iterdir()},
            {Path(key).name: data for key, data in zip(inputs.KEYS, self.data, strict=True)},
        )
        for r in responses:
            r.__exit__.assert_called_once()
            self.assertEqual(r.read.call_args_list[0].args, (12,))

    def changed_during_transfer(self, change, error):
        def replies():
            for i in range(4):
                yield self.response(i)
            [stage] = self.root.iterdir()
            early = stage / Path(inputs.KEYS[0]).name
            early.write_bytes(change)
            yield self.response(4)

        with self.assertRaisesRegex(ValueError, error):
            self.run_reader(replies())
        self.assertEqual(self.opener.open.call_count, 5)
        self.assertEqual(list(self.root.iterdir()), [])
        self.sleep.assert_not_called()

    def test_stored_input_changed_while_last_file_arrives(self):
        self.changed_during_transfer(b"x" * 11, "input hash differs")

    def test_truncated_input_while_last_file_arrives(self):
        self.changed_during_transfer(b"x", "input length differs")

    def test_failure_empties_staging_and_preserves_original_error(self):
        refusals = [self.refused() for _ in range(3)]
        with self.assertRaises(HTTPError) as caught:
            self.run_reader([self.response(0), *refusals])
        self.assertIs(caught.exception, refusals[-1])
        self.assertTrue(all(e.closed for e in refusals))
        self.assertEqual([call.args[0] for call in self.sleep.call_args_list], [1, 30])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_refuse_redirect_or_unbounded_provider_delay(self):
        for error in [
            self.refused(302),
            self.refused(waits=["31"]),
            self.refused(waits=["1", "2"]),
        ]:
            with self.subTest(error=error), self.assertRaises(HTTPError):
                self.run_reader([error])
            self.assertTrue(error.closed)
            self.sleep.assert_not_called()
            self.assertEqual(list(self.root.iterdir()), [])

    def test_wrong_identity_and_partial_body_stop_without_retry(self):
        for mode in ("length", "short", "too big", "checksum", "route", "status", "late"):
            with self.subTest(mode=mode):
                r = self.response(0)
                if mode == "length":
                    r.headers["Content-Length"] = "12"
                elif mode == "route":
                    r.url += "/different"
                elif mode == "status":
                    r.status = 206
                elif mode == "late":
                    r.read.side_effect = [b"a", self.refused()]
                else:
                    r.read.side_effect = io.BytesIO(
                        b"x" * {"short": 10, "too big": 12, "checksum": 11}[mode]
                    ).read
                with self.assertRaises((HTTPError, ValueError)):
                    self.run_reader([r])
                r.__exit__.assert_called_once()
                self.sleep.assert_not_called()
                self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(self.opener.open.call_count, 7)

    def test_deadline_covers_body_and_retry(self):
        with (
            patch("time.monotonic", side_effect=[0, 0, 5, 120]),
            self.assertRaisesRegex(ValueError, "deadline"),
        ):
            self.run_reader([self.response(0)])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_cli_cannot_reuse_prior_directory(self):
        self.dest.mkdir()
        with (
            patch.object(sys, "argv", ["verify", str(self.dest)]),
            self.assertRaisesRegex(ValueError, "occupied"),
        ):
            runpy.run_path(inputs.__file__, run_name="__main__")
        self.assertTrue(self.dest.is_dir())
        self.opener.open.assert_not_called()

    def test_fixed_inventory_and_occupied_paths(self):
        with self.assertRaisesRegex(ValueError, "contract"):
            inputs.contract(inputs.ARRAY, "0" * 64)
        for path in [self.dest, self.receipt]:
            path.write_bytes(b"keep")
            with self.assertRaisesRegex(ValueError, "occupied"):
                inputs.receive(self.dest, self.receipt)
            self.assertEqual(path.read_bytes(), b"keep")
            path.unlink()
        self.opener.open.assert_not_called()

    def test_workflow_uses_checked_reader_before_reference(self):
        path = ".github/workflows/performance-rust-qualification.yml"
        workflow = yaml.load(
            (inputs.CONTRACTS.parents[1] / path).read_text(), Loader=yaml.BaseLoader
        )
        required = {
            "scripts/qualify_reference_inputs.py",
            "scripts/tests/test_qualify_reference_inputs.py",
            "scripts/acquisition_batch.py",
            "scripts/qualify_limma.py",
            "scripts/qualify_preprocessing.py",
            "research/contracts/sesame-hm450-raw-q-v1.json",
            "research/contracts/reactome-v98.json",
        }
        for trigger in ("pull_request", "push"):
            with self.subTest(trigger=trigger):
                self.assertFalse(required.difference(workflow["on"][trigger]["paths"]))
        steps = workflow["jobs"]["enrichment-and-profiles"]["steps"]
        index = next(i for i, step in enumerate(steps) if step.get("id") == "native-reference")
        step = steps[index - 1]
        self.assertIn(
            'python3 scripts/qualify_reference_inputs.py "$RUNNER_TEMP/atlas-reference-input"',
            step["run"],
        )
        self.assertNotIn("urlopen", step["run"])
        self.assertNotIn("continue-on-error", step)
