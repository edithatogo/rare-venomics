from __future__ import annotations

import json
import sys
import unittest
from dataclasses import asdict, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from clinical_extraction_eval import Document, Evidence, benchmark_digest
from clinical_extraction_run import RunSpec, bind_outputs, decode_response, spec_digest


class RunContractTests(unittest.TestCase):
    def setUp(self):
        self.docs = {
            "a": Document("g1", "evaluation", "No fever."),
            "b": Document("g2", "evaluation", "A cough was reported."),
            "c": Document("g3", "evaluation", "No fever."),
        }
        self.fact = Evidence(0, 8, "No fever", "absent", "current", "patient")
        self.gold = {("a", "fever"): self.fact, ("b", "fever"): None, ("c", "fever"): self.fact}
        self.spec = RunSpec(
            model_id="google/medgemma-4b-it",
            model_revision="1" * 40,
            code_revision="2" * 40,
            benchmark_sha256=benchmark_digest(self.docs, self.gold),
            prompt_sha256="3" * 64,
            assets_sha256="4" * 64,
            runtime_sha256="5" * 64,
            generation_sha256="6" * 64,
            device="synthetic-fixture",
            precision="bf16",
        )
        self.raw = json.dumps(asdict(self.fact))

    def test_manifest_and_output_identity(self):
        outputs = {("a", "fever"): self.raw, ("b", "fever"): "null"}
        result = bind_outputs(self.spec, self.docs, self.gold, outputs)
        self.assertEqual(result["spec_sha256"], spec_digest(self.spec))
        self.assertEqual(result["metrics"]["fever"]["tp"], 1)
        self.assertEqual(result["metrics"]["fever"]["missing"], 1)
        self.assertEqual(result["metrics"]["fever"]["abstained"], 1)
        self.assertEqual(
            bind_outputs(self.spec, self.docs, self.gold, dict(reversed(list(outputs.items())))),
            result,
        )
        changed = {**outputs, ("a", "fever"): self.raw + " "}
        successor = bind_outputs(self.spec, self.docs, self.gold, changed)
        self.assertNotEqual(result["outputs_sha256"], successor["outputs_sha256"])
        self.assertEqual(result["metrics"], successor["metrics"])
        for field, value in asdict(self.spec).items():
            replacement = "f" * len(value) if field.endswith(("sha256", "revision")) else "other"
            if field == "model_id":
                replacement = "google/medgemma-1.5-4b-it"
            with self.subTest(field=field):
                self.assertNotEqual(
                    spec_digest(replace(self.spec, **{field: replacement})),
                    spec_digest(self.spec),
                )

    def test_invalid_manifest_fails_closed(self):
        for field in (
            "model_revision",
            "code_revision",
            "benchmark_sha256",
            "prompt_sha256",
            "assets_sha256",
            "runtime_sha256",
            "generation_sha256",
            "model_id",
            "device",
            "precision",
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                spec_digest(replace(self.spec, **{field: ""}))
        with self.assertRaises(ValueError):
            spec_digest(replace(self.spec, model_revision="main"))
        with self.assertRaises(ValueError):
            bind_outputs(replace(self.spec, benchmark_sha256="f" * 64), self.docs, self.gold, {})

    def test_strict_json_and_invalid_evidence(self):
        self.assertIsNone(decode_response("null"))
        self.assertEqual(decode_response(self.raw), self.fact)
        data = asdict(self.fact)
        bad_responses = [
            "```json\nnull\n```",
            "[]",
            '{"start":0,"start":1}',
            json.dumps({**data, "extra": 0}),
            json.dumps({**data, "start": True}),
            json.dumps({**data, "end": 8.0}),
            json.dumps({**data, "literal": 7}),
            json.dumps({**data, "assertion": None}),
            json.dumps({**data, "time": []}),
            json.dumps({**data, "subject": {}}),
        ]
        for raw in bad_responses:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode_response(raw)
        for key, raw in (
            (("unregistered", "fever"), self.raw),
            (("a", "fever"), json.dumps({**data, "literal": "invented"})),
            (("a", "fever"), "invalid"),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                bind_outputs(self.spec, self.docs, self.gold, {key: raw})
