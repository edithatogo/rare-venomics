"""Invented documentation fixtures preserve exclusions and empty-baseline meaning."""

import copy
import json
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import v01_documentation_comparison as METHOD
from clinical_extraction_eval import Document, Evidence, benchmark_digest


def fixture():
    texts = {
        "invented-a": "sweating",
        "invented-b": "No symptom recorded",
        "invented-c": "If sweating develops",
    }
    packet = {
        "documents": [
            {
                "document_id": name,
                "source_key": f"record-{i}",
                "source_field": "EVENT_COMMENTS" if i != 1 else "PATIENT_COMMENTS",
                "text": text,
            }
            for i, (name, text) in enumerate(texts.items())
        ],
        "source_coverage": {"source_records": 3},
    }
    docs = {
        name: Document("possible-overlap", "evaluation", text)
        for name, text in texts.items()
        if name != "invented-c"
    }
    fact = Evidence(0, 8, "sweating", "present", "current", "patient")
    facts = {("invented-a", "sweating"): fact, ("invented-b", "sweating"): None}
    reference = {
        "schema": "v01-agent-adjudicated-reference-v1",
        "reference_kind": "agent_adjudicated_source_documentation",
        "documents": {name: asdict(value) for name, value in docs.items()},
        "reference": [
            {"document_id": name, "field": field, "evidence": asdict(value) if value else None}
            for (name, field), value in facts.items()
        ],
        "structured_observations": [],
        "excluded_document_ids": ["invented-c"],
        "benchmark_sha256": benchmark_digest(docs, facts),
    }
    specification = {
        "deterministic_rules": {
            "literals": ["sweating"],
            "assertion": "present",
            "time": "current",
            "subject": "patient",
        }
    }
    return packet, reference, specification


class Comparison(unittest.TestCase):
    def test_exclusion_stays_in_semantic_audit_and_missing_is_not_empty(self):
        public, private = METHOD.compare(*fixture())
        self.assertEqual(
            (
                public["nominated_documents"],
                public["scored_documents"],
                public["excluded_documents"],
            ),
            (3, 2, 1),
        )
        self.assertEqual(public["semantic_audit"]["non_null_predictions_in_excluded_documents"], 1)
        self.assertEqual(public["semantic_audit"]["non_null_predictions"], 2)
        self.assertEqual(len(private["predictions"]), 3)
        self.assertTrue(public["literal_equals_supplemented"])
        structured = public["metrics"]["structured_only"]["sweating"]
        literal = public["metrics"]["literal_baseline"]["sweating"]
        self.assertEqual(
            (structured["missing"], structured["correct_empty"], structured["fn"]), (2, 0, 1)
        )
        self.assertEqual((literal["tp"], literal["correct_empty"], literal["abstained"]), (1, 1, 1))
        self.assertEqual(public["distinct_source_records_with_exact_additions"], 1)
        self.assertIsNone(public["paired"]["sweating"]["leave_one_group_out_delta_range"])
        self.assertNotIn("invented-a", json.dumps(public))

    def test_reject_changed_reference_inventory_and_cross_source_text(self):
        for mutate in (
            lambda r: r.update(schema="human-reference"),
            lambda r: r.update(reference_kind="clinical-gold"),
            lambda r: r["reference"].append(r["reference"][0]),
            lambda r: r.update(benchmark_sha256="0" * 64),
            lambda r: r.update(excluded_document_ids=[]),
        ):
            packet, reference, specification = copy.deepcopy(fixture())
            mutate(reference)
            with self.assertRaises(ValueError):
                METHOD.compare(packet, reference, specification)
        packet, reference, specification = fixture()
        packet["documents"][0]["text"] = "changed"
        with self.assertRaisesRegex(ValueError, "inventory"):
            METHOD.compare(packet, reference, specification)
        with patch.object(METHOD, "supplemented_baseline", return_value={}):
            with self.assertRaisesRegex(ValueError, "equality"):
                METHOD.compare(*fixture())

    def test_frozen_inputs_and_private_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            method = root / "method.py"
            method.write_text("fixed")
            packet, reference, specification = fixture()
            paths = {
                name: root / f"{name}.json" for name in ("packet", "reference", "specification")
            }
            for name, value in zip(paths, (packet, reference, specification), strict=True):
                paths[name].write_bytes(METHOD.encode(value))
            n1 = {
                "status": "N1_frozen",
                "implementation_sha256": {"method.py": METHOD.sha(method)},
                "inputs_sha256": {name: METHOD.sha(path) for name, path in paths.items()},
            }
            freeze = root / "n1.json"
            freeze.write_bytes(METHOD.encode(n1))
            arguments = (freeze, METHOD.sha(freeze), *paths.values(), root / "private")
            with (
                patch.object(METHOD, "ROOT", root),
                patch.object(METHOD, "IMPLEMENTATION", ("method.py",)),
            ):
                result = METHOD.run(*arguments)
                self.assertEqual(
                    result["predictions_sha256"], METHOD.sha(root / "private/predictions.json")
                )
                self.assertGreaterEqual(result["extraction_elapsed_seconds"], 0)
                with self.assertRaisesRegex(ValueError, "checksum"):
                    METHOD.run(freeze, "0" * 64, *paths.values(), root / "second")
                verified_reader = METHOD.read_pinned_bytes

                def mutate_after_read(path, expected):
                    raw = verified_reader(path, expected)
                    if path == paths["packet"]:
                        altered = json.loads(raw)
                        altered["documents"][2]["text"] = "changed excluded text"
                        path.write_bytes(METHOD.encode(altered))
                    return raw

                with patch.object(METHOD, "read_pinned_bytes", side_effect=mutate_after_read):
                    retained = METHOD.run(
                        freeze, METHOD.sha(freeze), *paths.values(), root / "second"
                    )
                self.assertEqual(retained["semantic_audit"]["non_null_predictions"], 2)
                self.assertNotEqual(METHOD.sha(paths["packet"]), n1["inputs_sha256"]["packet"])
                paths["packet"].write_text("mutation")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    METHOD.run(*arguments)
                method.write_text("changed")
                with self.assertRaisesRegex(ValueError, "implementation changed"):
                    METHOD.run(*arguments)
                n1["status"] = "draft"
                freeze.write_bytes(METHOD.encode(n1))
                with self.assertRaisesRegex(ValueError, "unfrozen"):
                    METHOD.run(freeze, METHOD.sha(freeze), *paths.values(), root / "second")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out.json"
            args = ["comparison", "--n1-sha256", "0" * 64]
            for name in ("n1", "packet", "reference", "specification", "private-out"):
                args += ["--" + name, str(Path(tmp) / name)]
            args += ["--out", str(output)]
            with (
                patch.object(sys, "argv", args),
                patch.object(METHOD, "run", return_value={"finished": True}),
            ):
                METHOD.main()
            self.assertEqual(json.loads(output.read_bytes()), {"finished": True})
            with patch.object(sys, "argv", args), patch.object(METHOD, "run") as run:
                with self.assertRaisesRegex(ValueError, "new and separate"):
                    METHOD.main()
                run.assert_not_called()
            output.unlink()
            for protected in ("reference", "private-out/predictions.json"):
                args[-1] = str(Path(tmp) / protected)
                with patch.object(sys, "argv", args), patch.object(METHOD, "run") as run:
                    with self.assertRaisesRegex(ValueError, "new and separate"):
                        METHOD.main()
                    run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
