"""Offline receipts and integrity tests; these do not qualify model numerics."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dense_encoder as encoder


def sealed(value, field):
    value[field] = encoder.content_digest(value, field)
    return value


def inputs():
    corpus = sealed(
        {
            "schema_version": 1,
            "documents": [
                {"id": "package-a", "kind": "package", "title": "Package A", "text": "Full scope"}
            ],
        },
        "corpus_sha256",
    )
    queries = sealed(
        {
            "schema_version": 1,
            "items": [
                {"id": "issue-1", "title": "Current issue", "current_text": "Present question"}
            ],
        },
        "queries_sha256",
    )
    return corpus, queries


class FakeBackend:
    def __init__(self, model, tokenizer, spec):
        self.dimensions = spec["dimensions"]
        self.versions = {"fake": "stdlib-test-only"}
        self.diagnostics = {
            "truncated_chunks": 0,
            "maximum_original_chunk_tokens": 0,
            "tokens_before_truncation": 0,
            "tokens_after_truncation": 0,
        }
        self.seen = []

    def embed(self, texts):
        self.seen.extend(texts)
        lengths = [len(text.split()) + 2 for text in texts]
        self.diagnostics["maximum_original_chunk_tokens"] = max(
            self.diagnostics["maximum_original_chunk_tokens"], *lengths
        )
        self.diagnostics["tokens_before_truncation"] += sum(lengths)
        self.diagnostics["tokens_after_truncation"] += sum(lengths)
        return [[3.0, 4.0] + [0.0] * (self.dimensions - 2) for _ in texts]


class Array:
    """List-backed tensor oracle for mask/CLS pooling, without NumPy."""

    def __init__(self, data):
        self.data = data
        shape, node = [], data
        while isinstance(node, list):
            shape.append(len(node))
            node = node[0] if node else None
        self.shape = tuple(shape)

    def __getitem__(self, key):
        if key == (Ellipsis, None):
            return Array([[[value] for value in row] for row in self.data])
        if key == (slice(None), 0, slice(None)):
            return Array([row[0] for row in self.data])
        raise AssertionError(key)

    def __mul__(self, other):
        return Array(
            [
                [
                    [value * mask[0] for value in token]
                    for token, mask in zip(row, masks, strict=True)
                ]
                for row, masks in zip(self.data, other.data, strict=True)
            ]
        )

    def __truediv__(self, other):
        return Array(
            [
                [value / denominator[0] for value in row]
                for row, denominator in zip(self.data, other.data, strict=True)
            ]
        )

    def astype(self, dtype):
        return self

    def sum(self, axis):
        if axis != 1:
            raise AssertionError(axis)
        return Array([[sum(column) for column in zip(*row, strict=True)] for row in self.data])

    def tolist(self):
        return self.data


class Tokenizer:
    def compile(self):
        return self

    def encode_batch(self, texts, **options):
        if options:
            return [
                SimpleNamespace(ids=list(range(300 if text == "long" else 2))) for text in texts
            ]
        return [
            SimpleNamespace(ids=[101, 102, 0], attention_mask=[1, 1, 0], type_ids=[0, 0, 0])
            for _ in texts
        ]


class Session:
    bad_inputs = False
    bad_outputs = False
    bad_shape = False

    def get_inputs(self):
        names = ["input_ids", "attention_mask", "token_type_ids"]
        if self.bad_inputs:
            names = ["wrong"]
        return [
            SimpleNamespace(name=name, type="tensor(int64)", shape=[None, None]) for name in names
        ]

    def get_outputs(self):
        name = "wrong" if self.bad_outputs else "last_hidden_state"
        return [SimpleNamespace(name=name, type="tensor(float)", shape=[None, None, 384])]

    def run(self, outputs, feed):
        if self.bad_shape:
            return [Array([[1.0]])]
        return [
            Array(
                [
                    [
                        [1.0, 0.0] + [0.0] * 382,
                        [0.0, 2.0] + [0.0] * 382,
                        [-100.0, 100.0] + [0.0] * 382,
                    ]
                    for _ in feed["input_ids"].data
                ]
            )
        ]


def backend_modules(session):
    return {
        "numpy": SimpleNamespace(
            int64="int64",
            float32="float32",
            asarray=lambda data, dtype: Array(data),
            maximum=lambda array, floor: Array(
                [[max(value, floor) for value in row] for row in array.data]
            ),
        ),
        "onnxruntime": SimpleNamespace(
            SessionOptions=SimpleNamespace,
            ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL="sequential"),
            InferenceSession=lambda *args, **kwargs: session,
        ),
        "tokenizers": SimpleNamespace(
            Tokenizer=SimpleNamespace(from_file=lambda path: Tokenizer()),
            Padding=SimpleNamespace,
            Truncation=SimpleNamespace,
        ),
    }


class DenseEncoderTests(unittest.TestCase):
    def test_cli_writes_a_complete_verified_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus = sealed({"schema_version": 1, "documents": []}, "corpus_sha256")
            queries = sealed({"schema_version": 1, "items": []}, "queries_sha256")
            (root / "corpus.json").write_text(json.dumps(corpus), encoding="utf-8")
            (root / "queries.json").write_text(json.dumps(queries), encoding="utf-8")
            output = root / "output" / "receipt.json"
            status = encoder.main(
                [
                    "--corpus",
                    str(root / "corpus.json"),
                    "--queries",
                    str(root / "queries.json"),
                    "--cache-dir",
                    str(root / "cache"),
                    "--offline",
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(status, 0)
            receipt = json.loads(output.read_text())
            self.assertEqual(
                receipt["receipt_sha256"], encoder.content_digest(receipt, "receipt_sha256")
            )
            self.assertEqual(list(output.parent.iterdir()), [output])

    def test_changed_lock_files_and_oversized_or_nonobject_inputs_fail(self):
        lock = encoder.MODEL_LOCK.read_bytes()
        with patch.object(encoder, "_read_bounded", return_value=b"changed"):
            with self.assertRaisesRegex(ValueError, "model lock"):
                encoder.load_model_lock("minilm")
        with patch.object(encoder, "_read_bounded", side_effect=[lock, b"changed"]):
            with self.assertRaisesRegex(ValueError, "runtime"):
                encoder.load_model_lock("minilm")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input"
            with self.assertRaisesRegex(ValueError, "regular file"):
                encoder._read_bounded(path, 2)
            path.write_bytes(b"abc")
            with self.assertRaisesRegex(ValueError, "byte limit"):
                encoder._read_bounded(path, 2)
        with self.assertRaisesRegex(ValueError, "JSON object"):
            encoder._parse_json(b"[]")
        with patch.object(encoder, "MAX_INPUT_BYTES", 2):
            with self.assertRaisesRegex(ValueError, "byte limit"):
                encoder.content_digest({"value": "long"}, "digest")

    def test_cold_download_is_verified_before_atomic_cache_and_warm_hit(self):
        spec = {
            "model_id": "publisher/example",
            "revision": "fixed",
            "assets": {"asset": {"size_bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}},
        }
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            with patch.object(
                encoder.urllib.request, "urlopen", return_value=io.BytesIO(b"abc")
            ) as request:
                path, hit = encoder.cached_asset(cache, spec, "asset", offline=False)
            self.assertFalse(hit)
            self.assertEqual(path.read_bytes(), b"abc")
            request.assert_called_once_with(
                "https://huggingface.co/publisher/example/resolve/fixed/asset", timeout=30
            )
            with patch.object(encoder.urllib.request, "urlopen", side_effect=AssertionError):
                self.assertEqual(
                    encoder.cached_asset(cache, spec, "asset", offline=True), (path, True)
                )
            path.unlink()
            for payload in (b"abcd", b"xyz", b"ab"):
                with (
                    patch.object(
                        encoder.urllib.request, "urlopen", return_value=io.BytesIO(payload)
                    ),
                    self.assertRaises(ValueError),
                ):
                    encoder.cached_asset(cache, spec, "asset", offline=False)
                self.assertEqual(list(path.parent.iterdir()), [])
            with self.assertRaisesRegex(ValueError, "unsupported"):
                encoder.cached_asset(cache, spec, "other", offline=True)

    def test_runtime_must_match_complete_lock_and_platform(self):
        expected = {
            line.split("==")[0]: line.split("==")[1].split()[0]
            for line in encoder.REQUIREMENTS.read_text().splitlines()
        }
        with (
            patch.object(encoder.sys, "version_info", (3, 12, 0)),
            patch.object(encoder.sys, "platform", "linux"),
            patch.object(encoder.platform, "machine", return_value="x86_64"),
            patch.object(encoder.importlib.metadata, "version", side_effect=expected.__getitem__),
        ):
            self.assertEqual(encoder.runtime_versions(), expected)
            with patch.object(encoder.importlib.metadata, "version", return_value="wrong"):
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    encoder.runtime_versions()
            with patch.object(encoder, "_read_bounded", return_value=b"not a lock"):
                with self.assertRaisesRegex(ValueError, "lock entry"):
                    encoder.runtime_versions()
        with patch.object(encoder.sys, "version_info", (3, 11, 0)):
            with self.assertRaisesRegex(ValueError, "Python 3.12"):
                encoder.runtime_versions()

    def test_backend_pooling_ignores_padding_and_records_real_token_lengths(self):
        for model, expected in (("minilm", [0.5, 1.0]), ("bge", [1.0, 0.0])):
            session = Session()
            with (
                patch.object(encoder, "runtime_versions", return_value={"fake": "1"}),
                patch.object(
                    encoder.importlib, "import_module", side_effect=backend_modules(session).get
                ),
            ):
                backend = encoder.OnnxBackend(
                    Path("model"), Path("tokenizer"), encoder.load_model_lock(model)
                )
                result = backend.embed(["short", "long"])
            self.assertEqual([row[:2] for row in result], [expected, expected])
            self.assertEqual(backend.diagnostics["tokens_before_truncation"], 302)
            self.assertEqual(backend.diagnostics["tokens_after_truncation"], 4)
            self.assertEqual(backend.diagnostics["maximum_original_chunk_tokens"], 300)
            self.assertEqual(backend.diagnostics["truncated_chunks"], int(model == "minilm"))

    def test_backend_rejects_unexpected_graph_contracts_and_result_shape(self):
        for field in ("bad_inputs", "bad_outputs", "bad_shape"):
            session = Session()
            setattr(session, field, True)
            with (
                patch.object(encoder, "runtime_versions", return_value={"fake": "1"}),
                patch.object(
                    encoder.importlib, "import_module", side_effect=backend_modules(session).get
                ),
                self.assertRaises(ValueError),
            ):
                backend = encoder.OnnxBackend(
                    Path("model"), Path("tokenizer"), encoder.load_model_lock("minilm")
                )
                backend.embed(["short"])

    def test_fake_execution_preserves_identity_integrity_and_normalization(self):
        corpus, queries = inputs()
        original = copy.deepcopy((corpus, queries))
        with (
            patch.object(encoder, "cached_asset", return_value=(Path("unused"), True)),
            patch.object(encoder.importlib, "import_module", side_effect=AssertionError),
        ):
            receipt = encoder.encode(
                corpus, queries, Path("unused"), offline=True, backend_factory=FakeBackend
            )
        self.assertEqual((corpus, queries), original)
        self.assertEqual(receipt["corpus_sha256"], corpus["corpus_sha256"])
        self.assertEqual(receipt["queries_sha256"], queries["queries_sha256"])
        self.assertEqual(
            receipt["receipt_sha256"], encoder.content_digest(receipt, "receipt_sha256")
        )
        self.assertEqual(receipt["documents"][0]["id"], "package-a")
        self.assertEqual(receipt["queries"][0]["id"], "issue-1")
        vector = receipt["documents"][0]["vector"]
        self.assertEqual(vector[:2], [0.6, 0.8])
        self.assertAlmostEqual(math.fsum(value * value for value in vector), 1.0)
        self.assertFalse(receipt["quality_qualified"])
        self.assertFalse(receipt["embedding_spec"]["numerical_reference_qualified"])
        self.assertNotIn("Full scope", json.dumps(receipt))
        self.assertNotIn("Present question", json.dumps(receipt))

    def test_all_words_and_paragraph_order_survive_chunking(self):
        words = [f"term{index}" for index in range(210)]
        text = " ".join(words[:110]) + "\n\n" + " ".join(words[110:])
        chunks = encoder.split_chunks("Title", text)
        self.assertEqual(len(chunks), 3)
        self.assertEqual(" ".join(chunks).split(), ["Title", *words])
        self.assertTrue(all(len(chunk.split()) <= 96 for chunk in chunks))

    def test_chunk_vectors_are_averaged_then_normalized(self):
        result = encoder._aggregate([[1.0, 0.0], [0.0, 1.0]], 2)
        self.assertAlmostEqual(result[0], math.sqrt(0.5))
        self.assertAlmostEqual(result[1], math.sqrt(0.5))
        for values in ([], [[1.0, 0.0], [-1.0, 0.0]]):
            with self.assertRaises(ValueError):
                encoder._aggregate(values, 2)

    def test_digest_tampering_is_rejected_before_backend_or_cache(self):
        for group in ("documents", "items"):
            corpus, queries = inputs()
            (corpus if group == "documents" else queries)[group][0]["title"] = "Changed"
            with patch.object(encoder, "cached_asset") as cache:
                with self.assertRaisesRegex(ValueError, "does not match"):
                    encoder.encode(corpus, queries, Path("unused"), backend_factory=FakeBackend)
                cache.assert_not_called()

    def test_invalid_input_records_are_rejected(self):
        for mutation in ("duplicate", "missing_text", "boolean_schema", "blank"):
            corpus, queries = inputs()
            if mutation == "duplicate":
                corpus["documents"].append(copy.deepcopy(corpus["documents"][0]))
            elif mutation == "missing_text":
                corpus["documents"][0].pop("text")
            elif mutation == "boolean_schema":
                corpus["schema_version"] = True
            else:
                corpus["documents"][0].update(title="", text="  ")
            sealed(corpus, "corpus_sha256")
            with self.assertRaises(ValueError):
                encoder.encode(corpus, queries, Path("unused"), backend_factory=FakeBackend)

    def test_bge_prefix_applies_to_queries_only(self):
        instances = []

        def factory(model, tokenizer, spec):
            backend = FakeBackend(model, tokenizer, spec)
            instances.append(backend)
            return backend

        with patch.object(encoder, "cached_asset", return_value=(Path("unused"), True)):
            receipt = encoder.encode(
                *inputs(), Path("unused"), model="bge", backend_factory=factory
            )
        prefix = receipt["embedding_spec"]["query_prefix"]
        self.assertFalse(instances[0].seen[0].startswith(prefix))
        self.assertTrue(instances[0].seen[1].startswith(prefix))
        self.assertEqual(receipt["embedding_spec"]["pooling"], "cls")

    def test_truncation_keeps_quality_hold(self):
        class TruncatedBackend(FakeBackend):
            def embed(self, texts):
                values = super().embed(texts)
                self.diagnostics["truncated_chunks"] += 1
                return values

        with patch.object(encoder, "cached_asset", return_value=(Path("unused"), True)):
            receipt = encoder.encode(*inputs(), Path("unused"), backend_factory=TruncatedBackend)
        self.assertIn("token_truncation_observed", receipt["quality_holds"])
        self.assertFalse(receipt["quality_qualified"])

    def test_bad_vectors_and_partial_batches_fail(self):
        for values in ([], [0.0] * 384, [float("nan")] * 384, [True] * 384):
            with self.assertRaises(ValueError):
                encoder._unit_vector(values, 384)

        class PartialBackend(FakeBackend):
            def embed(self, texts):
                return []

        with patch.object(encoder, "cached_asset", return_value=(Path("unused"), True)):
            with self.assertRaisesRegex(ValueError, "partial"):
                encoder.encode(*inputs(), Path("unused"), backend_factory=PartialBackend)

    def test_empty_inputs_require_no_runtime_or_assets(self):
        corpus = sealed({"schema_version": 1, "documents": []}, "corpus_sha256")
        queries = sealed({"schema_version": 1, "items": []}, "queries_sha256")
        with patch.object(encoder, "cached_asset", side_effect=AssertionError):
            receipt = encoder.encode(corpus, queries, Path("unused"), offline=True)
        self.assertEqual(receipt["documents"], [])
        self.assertEqual(receipt["diagnostics"]["runtime_versions"], {})

    def test_pinned_files_and_offline_cache_integrity(self):
        spec = encoder.load_model_lock("minilm")
        self.assertEqual(spec["max_tokens"], 256)
        with self.assertRaisesRegex(ValueError, "unsupported"):
            encoder.load_model_lock("embeddinggemma-2")
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            with patch.object(encoder.urllib.request, "urlopen", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "offline cache"):
                    encoder.cached_asset(cache, spec, "tokenizer.json", offline=True)
            path = cache / "asset"
            path.write_bytes(b"abc")
            digest = hashlib.sha256(b"abc").hexdigest()
            encoder._checked_asset(path, 3, digest)
            path.write_bytes(b"xyz")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                encoder._checked_asset(path, 3, digest)
            with self.assertRaisesRegex(ValueError, "size"):
                encoder._checked_asset(path, 4, digest)
            link = cache / "link"
            link.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "symlink"):
                encoder._checked_asset(link, 3, digest)

    def test_biomedical_pooled_export_uses_its_declared_sentence_output(self):
        spec = encoder.load_model_lock("medembed-small-int8")
        self.assertFalse(spec["gated"])
        self.assertFalse(spec["numerical_reference_qualified"])
        self.assertEqual(spec["dimensions"], 384)
        self.assertEqual(spec["max_tokens"], 512)
        self.assertEqual(
            spec["assets"]["tokenizer.json"],
            encoder.load_model_lock("bge")["assets"]["tokenizer.json"],
        )
        self.assertEqual(
            set(spec["assets"]),
            {
                "onnx/model_int8.onnx",
                "tokenizer.json",
                "LICENSE",
                "LICENSE-BGE-MIT.txt",
                "NOTICE.md",
                "PROVENANCE.json",
            },
        )

        class PooledSession(Session):
            def get_outputs(self):
                return [
                    SimpleNamespace(
                        name="sentence_embedding", type="tensor(float)", shape=[None, 384]
                    )
                ]

            def run(self, outputs, feed):
                if outputs != ["sentence_embedding"]:
                    raise AssertionError("Token pooling was requested for an already pooled graph")
                return [Array([[0.6, 0.8] + [0.0] * 382 for _ in feed["input_ids"].data])]

        session = PooledSession()
        with (
            patch.object(encoder, "runtime_versions", return_value={"fake": "1"}),
            patch.object(
                encoder.importlib, "import_module", side_effect=backend_modules(session).get
            ),
        ):
            backend = encoder.OnnxBackend(Path("model"), Path("tokenizer"), spec)
            vectors = backend.embed(["short", "long"])
        self.assertEqual(vectors, [[0.6, 0.8] + [0.0] * 382] * 2)
        for changed in (
            {"output_name": "last_hidden_state"},
            {"pooling": "unreviewed"},
            {"dimensions": 768},
        ):
            with (
                self.subTest(changed=changed),
                patch.object(encoder, "runtime_versions", return_value={"fake": "1"}),
                patch.object(
                    encoder.importlib, "import_module", side_effect=backend_modules(session).get
                ),
                self.assertRaises(ValueError),
            ):
                encoder.OnnxBackend(Path("model"), Path("tokenizer"), {**spec, **changed})
        with (
            patch.object(encoder, "runtime_versions", return_value={"fake": "1"}),
            patch.object(
                encoder.importlib, "import_module", side_effect=backend_modules(Session()).get
            ),
            self.assertRaises(ValueError),
        ):
            encoder.OnnxBackend(Path("model"), Path("tokenizer"), spec)

    def test_biomedical_encoder_receives_all_pinned_assets_and_keeps_quality_held(self):
        corpus, queries = inputs()
        spec = encoder.load_model_lock("medembed-small-int8")
        with tempfile.TemporaryDirectory() as temporary:
            cache = Path(temporary)

            def asset(root, received, name, *, offline):
                self.assertEqual(root, cache)
                self.assertEqual(received, spec)
                self.assertTrue(offline)
                return cache / name, True

            def factory(model, tokenizer, received):
                self.assertEqual(model, cache / "onnx/model_int8.onnx")
                self.assertEqual(tokenizer, cache / "tokenizer.json")
                return FakeBackend(model, tokenizer, received)

            with patch.object(encoder, "cached_asset", side_effect=asset) as download:
                receipt = encoder.encode(
                    corpus, queries, cache, "medembed-small-int8", True, backend_factory=factory
                )
            self.assertEqual(download.call_count, len(spec["assets"]))
        self.assertFalse(receipt["quality_qualified"])
        self.assertIn("onnx_reference_numerics_not_qualified", receipt["quality_holds"])
        self.assertEqual(len(receipt["documents"][0]["vector"]), 384)
        self.assertTrue(all(row["hit"] for row in receipt["diagnostics"]["cache"]["assets"]))

    def test_public_bounded_reader_rejects_invalid_limits_before_file_access(self):
        for limit in (-1, 0, True):
            with (
                self.subTest(limit=limit),
                patch.object(encoder, "_read_bounded") as read,
                self.assertRaisesRegex(ValueError, "positive integer"),
            ):
                encoder.read_bounded(Path("must-not-be-read"), limit)
            read.assert_not_called()

    def test_duplicate_keys_and_nonfinite_json_fail(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            encoder._parse_json(b'{"schema_version":1,"schema_version":2}')
        with self.assertRaises(ValueError):
            encoder.content_digest({"value": float("nan")}, "digest")

    def test_cli_failure_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus, queries = inputs()
            corpus["documents"][0]["text"] = "Tampered"
            (root / "corpus.json").write_text(json.dumps(corpus), encoding="utf-8")
            (root / "queries.json").write_text(json.dumps(queries), encoding="utf-8")
            with patch("sys.stderr", new_callable=io.StringIO):
                status = encoder.main(
                    [
                        "--corpus",
                        str(root / "corpus.json"),
                        "--queries",
                        str(root / "queries.json"),
                        "--cache-dir",
                        str(root / "cache"),
                        "--offline",
                        "--output",
                        str(root / "receipt.json"),
                    ]
                )
            self.assertEqual(status, 1)
            self.assertFalse((root / "receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
