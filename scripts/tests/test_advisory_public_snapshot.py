"""Offline tests of the public-panel replay using test doubles for both models."""

from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import runpy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import advisory_public_snapshot as panel
import test_advisory_reference_evaluation as fixtures
import test_advisory_reranker as rerank_tests
import test_dense_encoder as dense_tests


def synthetic_inputs(owner):
    fixture = fixtures.AdvisoryReferenceEvaluationTests()
    fixture.setUp()
    owner.addCleanup(fixture.doCleanups)
    catalogue = fixture.root / "conductor/triage-candidates.json"
    panel.dense.write_json(catalogue, fixture.catalogue)
    panel.dense.write_json(
        fixture.root / "conductor/work-packages.json",
        dict(
            schema_version=1, repository="example/project", packages_dir="conductor/work-packages"
        ),
    )
    ref = fixture.reference
    reviews = []
    register = []
    for record in ref["records"]:
        register.append({k: record[k] for k in ("item_id", "family_id", "split")})
        row = {
            key: entry["relevant_ids"] if entry["status"] != "unresolved" else None
            for key, entry in record["judgments"].items()
        }
        reviews.append({"item_id": record["item_id"], "reviews": [row, copy.deepcopy(row)]})
    return fixture.root, {
        "protocol": {
            "repository": "example/project",
            "shortlist_per_kind": 2,
            "top_k": 2,
            "snapshot_sha256": ref["input_sha256"],
            "inventory_revision": "f" * 40,
            "inventory_sha256": ref["inventory_sha256"],
            "temporal_cutoffs": ref["temporal_cutoffs"],
            "methods": ["lexical", "minilm", "hybrid_lexical", "hybrid_minilm"],
            "case_register": register,
        },
        "snapshot": fixture.snapshot,
        "reference": ref,
        "inventory": fixture.inventory,
        "judgments": {"judged_at": ref["frozen_at"], "items": reviews},
    }


@contextlib.contextmanager
def fake_cpu():
    # Exercise identity checks with simulated declarations only in disposable tests.
    versions = dict(
        row.split(" ", 1)[0].split("==", 1)
        for row in panel.encoder.REQUIREMENTS.read_text().splitlines()
    )
    encode = panel.encoder.encode
    score = panel.reranker.score_request

    def fake_encode(*args, **kwargs):
        assert kwargs["offline"] is True
        receipt = encode(*args, **kwargs, backend_factory=dense_tests.FakeBackend)
        receipt["diagnostics"].update(
            runtime_versions=versions,
            runtime_identity={"python": "3.12.16", "platform": "linux", "architecture": "x86_64"},
        )
        return panel.dense.sealed(receipt, "receipt_sha256")

    def fake_score(*args, **kwargs):
        assert kwargs["offline"] is True
        result = score(*args, **kwargs, backend_factory=lambda *_: rerank_tests.FakeBackend())
        result["metadata"].update(
            python="3.12.16", platform="linux", architecture="x86_64", versions=versions
        )
        return result

    with (
        patch.object(panel.encoder, "cached_asset", return_value=(Path("test-only"), True)),
        patch.object(panel.reranker, "cached_asset", return_value=Path("test-only")),
        patch.object(panel.encoder, "encode", side_effect=fake_encode),
        patch.object(panel.reranker, "score_request", side_effect=fake_score),
    ):
        yield


class PanelTests(unittest.TestCase):
    def test_frozen_public_panel_integrity(self):
        inputs = panel.read_protocol(panel.STUDY)
        reviewed = inputs["reference"]
        self.assertEqual(
            hashlib.sha256((panel.STUDY / "protocol.json").read_bytes()).hexdigest(),
            reviewed["protocol_sha256"],
        )
        self.assertEqual(
            panel.triage.json_sha256(inputs["inventory"]), reviewed["inventory_sha256"]
        )
        self.assertEqual(panel.triage.json_sha256(inputs["snapshot"]), reviewed["input_sha256"])
        self.assertIs(reviewed["provenance"]["human_review_claimed"], False)
        self.assertEqual(len(reviewed["records"]), 13)
        self.assertEqual(len(inputs["inventory"]["package_sources"]), 107)
        unknown = 0
        for row, ratings in zip(reviewed["records"], inputs["judgments"]["items"], strict=True):
            self.assertEqual(row["item_id"], ratings["item_id"])
            self.assertEqual(row["judgments"], panel.consensus(*ratings["reviews"]))
            unknown += sum(d["status"] == "unresolved" for d in row["judgments"].values())
        self.assertEqual(unknown, 6)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            for name in panel.INPUTS:
                shutil.copy(panel.STUDY / name, path / name)
            (path / "judgments.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Frozen"):
                panel.read_protocol(path)

    def test_disagreement_is_not_an_explicit_negative(self):
        a = {"label": [], "package": None, "precedent": ["a", "b"]}
        b = {"label": ["t"], "package": [], "precedent": ["b", "a"]}
        result = panel.consensus(a, b)
        self.assertEqual(
            [result[k]["status"] for k in ("label", "package", "precedent")],
            ["unresolved", "unresolved", "positive"],
        )

    def test_cli_rejects_wrong_inventory_before_inference(self):
        root, inputs = synthetic_inputs(self)
        manifest = root / "conductor/work-packages.json"
        obj = panel.dense.read_json(manifest)
        obj["repository"] = "unrelated/project"
        manifest.write_text(json.dumps(obj))
        with self.assertRaisesRegex(ValueError, "package catalogue"):
            panel.original_request(inputs, root)
        script = Path(panel.__file__)
        with (
            patch.object(
                sys,
                "argv",
                [
                    str(script),
                    "--inventory-root",
                    str(root),
                    "--output-dir",
                    str(root / "out"),
                    "--verify",
                ],
            ),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as stop,
        ):
            runpy.run_path(str(script), run_name="__main__")
        self.assertEqual(stop.exception.code, 1)
        self.assertFalse((root / "out").exists())

    def test_inventory_and_judgment_drift(self):
        root, inputs = synthetic_inputs(self)
        panel.original_request(inputs, root)
        wrong = copy.deepcopy(inputs)
        wrong["reference"]["records"][0]["family_id"] = "moved"
        with self.assertRaisesRegex(ValueError, "Reference differs"):
            panel.original_request(wrong, root)
        package = next((root / "conductor/work-packages").glob("*.json"))
        package.write_text(package.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "Inventory"):
            panel.original_request(inputs, root)

    def test_backend_outage_retains_available_evidence_and_fails_job(self):
        root, inputs = synthetic_inputs(self)
        methods = inputs["protocol"]["methods"]
        with patch.object(panel, "read_protocol", return_value=inputs), fake_cpu():
            for target, missing in ((0, methods[2:]), (1, [methods[1]]), (2, [methods[3]])):
                directory = root / f"partial-{target}"
                args = ["--inventory-root", str(root), "--output-dir", str(directory)]
                err = io.StringIO()
                calls = 0
                original = panel.reranker.score_request

                def intermittent(*args, target=target, original=original, **kwargs):
                    nonlocal calls
                    calls += 1
                    if calls == target:
                        raise OSError("avoid printing backend details")
                    return original(*args, **kwargs)

                with contextlib.ExitStack() as stack:
                    stack.enter_context(contextlib.redirect_stderr(err))
                    if target == 0:
                        stack.enter_context(
                            patch.object(panel.encoder, "encode", side_effect=RuntimeError)
                        )
                    stack.enter_context(
                        patch.object(panel.reranker, "score_request", side_effect=intermittent)
                    )
                    self.assertEqual(panel.main([*args, "--offline-cache", str(root / "cache")]), 1)
                    self.assertEqual(panel.main([*args, "--verify"]), 1)
                self.assertNotIn("avoid printing backend details", err.getvalue())
                data = panel.dense.read_json(directory / "comparison.json")
                self.assertIs(data["complete"], False)
                self.assertEqual(data["unavailable_methods"], missing)
                self.assertEqual(calls, 1 if target == 0 else 2)
                for comparison, name in zip(data["comparisons"], methods[1:], strict=True):
                    baseline, other = comparison["methods"]
                    self.assertIsNone(baseline["unavailable_reason"])
                    self.assertIsNotNone(baseline["request_sha256"])
                    self.assertEqual(other["id"], name)
                    self.assertEqual(other["unavailable_reason"] is not None, name in missing)
                    self.assertEqual(
                        comparison["overall"]["case_count"], len(inputs["reference"]["records"])
                    )
                    if name in missing:
                        self.assertIsNone(other["receipt_sha256"])
                        self.assertEqual(other["request_sha256"] is None, target == 0)
                        missing_rows = 0
                        for case in comparison["cases"]:
                            for group in case["methods"][name].values():
                                if target and not group["shortlist"]:
                                    self.assertEqual(group["status"], "empty_shortlist")
                                    self.assertEqual(group["ranking"], [])
                                    continue
                                missing_rows += 1
                                self.assertEqual(
                                    group["status"],
                                    "missing_request" if target == 0 else "missing_scores",
                                )
                                self.assertIsNone(group["ranking"])
                        self.assertGreater(missing_rows, 0)

    def test_replay_and_mutations(self):
        root, inputs = synthetic_inputs(self)
        directory = root / "evidence"
        args = ["--inventory-root", str(root), "--output-dir", str(directory)]
        with patch.object(panel, "read_protocol", return_value=inputs):
            with fake_cpu():
                self.assertEqual(panel.main([*args, "--offline-cache", str(root / "cache")]), 0)
            with (
                patch.object(panel.encoder, "encode", side_effect=AssertionError),
                patch.object(panel.reranker, "score_request", side_effect=AssertionError),
            ):
                self.assertEqual(panel.main([*args, "--verify"]), 0)
            with self.assertRaises(FileExistsError):
                panel.execute(root, directory, root / "cache")
            data = panel.dense.read_json(directory / "comparison.json")
            self.assertIs(data["label_writing_qualified"], False)
            self.assertEqual(len(data["comparisons"]), 3)
            for name, path, value in [
                ("comparison.json", ["writes_performed"], True),
                ("lexical-scores.json", ["model_id"], "wrong"),
                ("hybrid-scores.json", ["metadata", "offline"], False),
                ("hybrid-scores.json", ["metadata", "elapsed_seconds"], -1),
                ("hybrid-scores.json", ["metadata", "tokenization", "truncated_pairs"], True),
                ("embeddings.json", ["diagnostics", "cache", "offline"], False),
                ("embeddings.json", ["diagnostics", "runtime_versions"], {}),
                ("lexical-scores.json", ["scores"], []),
            ]:
                with self.subTest(name=name, path=path):
                    target = directory / name
                    previous = target.read_bytes()
                    body = json.loads(previous)
                    current = body
                    for field in path[:-1]:
                        current = current[field]
                    current[path[-1]] = value
                    target.write_text(json.dumps(body))
                    with self.assertRaises(ValueError):
                        panel.execute(root, directory, None)
                    target.write_bytes(previous)
            (directory / "extra").touch()
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(panel.main([*args, "--verify"]), 1)
            with (
                patch.object(panel.triage, "prepare_dense_inputs", return_value=None),
                self.assertRaisesRegex(ValueError, "nonempty"),
            ):
                panel.execute(root, root / "empty", root / "cache")
