"""Seeded assurance properties on invented data; no scientific or provider acceptance."""

import copy
import gzip
import hashlib
import io
import itertools
import json
import random
import struct
import sys
import tarfile
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/hf-release"))
import cohort_archive_preflight as ARCHIVE
import cohort_transfer as TRANSFER
import publisher as PUBLISHER

ROOT = Path(__file__).resolve().parents[2]
SEED = 20261211
EXAMPLES = {
    "paths": 128,
    "manifests": 64,
    "transport": 64,
    "duplicates": 128,
    "bh": 128,
    "transfer": 64,
    "archive_permutations": 24,
}


def metadata_manifest(number=3):
    return {
        "schema_version": 1,
        "repo_id": PUBLISHER.HUB_REPOSITORY,
        "release_id": "invented-assurance",
        "objects": [
            {
                "kind": "metadata",
                "path_in_repo": f"silver/item-{i}.json",
                "source_path": f"item-{i}.json",
                "size_bytes": i,
                "sha256": hashlib.sha256(str(i).encode()).hexdigest(),
                "redistribution_basis": "Invented offline assurance fixture",
            }
            for i in range(number)
        ],
    }


def effect_row(index, effect, probability=0.01):
    return {
        "id": f"cg{index:08d}",
        "effect": str(effect),
        "ci_lower": str(effect - 1),
        "ci_upper": str(effect + 1),
        "p": str(probability),
        "bh": "0.01",
    }


def archive_file(path, members):
    with tarfile.open(path, "w") as archive:
        for name, payload in members:
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


class AssuranceProperties(unittest.TestCase):
    def test_paths_preserve_canonical_names_and_reject_unsafe_components(self):
        generator = random.Random(SEED)
        for _ in range(EXAMPLES["paths"]):
            components = [
                "x" + str(generator.randrange(100000)) for _ in range(generator.randrange(1, 6))
            ]
            value = "/".join(components)
            self.assertEqual(str(PUBLISHER.relative_path(value)), value)
            for invalid in (
                f"../{value}",
                f"{value}/../x",
                f".git/{value}",
                f"/{value}",
                f"{value}//x",
                f"{value}/./x",
                f"{value}\\x",
                f"{value}/",
                "",
            ):
                with self.subTest(path=invalid), self.assertRaises(PUBLISHER.ReleaseError):
                    PUBLISHER.relative_path(invalid)

    def test_manifest_order_duplicates_and_json_key_identity(self):
        generator = random.Random(SEED + 1)
        for _ in range(EXAMPLES["manifests"]):
            manifest = metadata_manifest(generator.randrange(1, 13))
            generator.shuffle(manifest["objects"])
            raw = json.dumps(manifest).encode()
            self.assertEqual(PUBLISHER.read_manifest(raw), manifest)
            repeated = copy.deepcopy(manifest)
            repeated["objects"].append(dict(repeated["objects"][0]))
            with self.assertRaises(PUBLISHER.ReleaseError):
                PUBLISHER.validate_manifest(repeated)
            for before, after in (
                (b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'),
                (b'"kind": "metadata"', b'"kind": "metadata", "kind": "metadata"'),
            ):
                with self.assertRaises(PUBLISHER.ReleaseError):
                    PUBLISHER.read_manifest(raw.replace(before, after, 1))

    def test_transport_hash_and_size_are_independent_of_chunk_size(self):
        generator = random.Random(SEED + 2)
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "invented.bin"
            for _ in range(EXAMPLES["transport"]):
                data = generator.randbytes(generator.randrange(1, 257))
                source.write_bytes(data)
                row = {
                    "path_in_repo": "silver/invented.bin",
                    "size_bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
                with patch.object(PUBLISHER, "CHUNK", generator.randrange(1, 17)):
                    received = PUBLISHER.verify_file(source, row)
                self.assertEqual(received.sha256, row["sha256"])
                self.assertEqual(received.size_bytes, len(data))
                source.write_bytes(bytes([data[0] ^ 1]) + data[1:])
                with self.assertRaises(PUBLISHER.ReleaseError):
                    PUBLISHER.verify_file(source, row)

    def test_archive_permutations_preserve_selected_hashes(self):
        raw = b"IDAT" + struct.pack("<qI", 3, 19)
        members = [
            (f"channel-{index}.idat.gz", gzip.compress(raw + bytes([index]), mtime=0))
            for index in range(4)
        ]
        expected = {
            name: hashlib.sha256(raw + bytes([index])).hexdigest()
            for index, (name, _) in enumerate(members)
        }
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "invented.tar"
            count = 0
            for permutation in itertools.permutations(members):
                pin = archive_file(source, [*permutation, ("unselected.txt", b"safe fixture")])
                self.assertEqual(ARCHIVE.inspect_archive(source, pin, set(expected)), expected)
                count += 1
            self.assertEqual(count, EXAMPLES["archive_permutations"])

    def test_archive_bounds_and_duplicate_selected_members(self):
        raw = b"IDAT" + struct.pack("<qI", 3, 19) + b"x" * 32
        selected = ("channel.idat.gz", gzip.compress(raw, mtime=0))
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "invented.tar"
            pin = archive_file(source, [selected, selected])
            with self.assertRaises(ValueError):
                ARCHIVE.inspect_archive(source, pin, {selected[0]})
            pin = archive_file(source, [selected])
            with patch.object(ARCHIVE, "MAX_IDAT", 20), self.assertRaises(ValueError):
                ARCHIVE.inspect_archive(source, pin, {selected[0]})

    def test_duplicate_flags_are_permutation_and_channel_exchange_invariant(self):
        generator = random.Random(SEED + 3)
        for _ in range(EXAMPLES["duplicates"]):
            pairs = [
                (str(generator.randrange(7)), str(generator.randrange(7)))
                for _ in range(generator.randrange(2, 33))
            ]
            pairs += [pairs[0]]
            channels = [item for pair in pairs for item in pair]
            expected = {
                "duplicate_channel_groups": sum(channels.count(x) > 1 for x in set(channels)),
                "duplicate_pair_groups": sum(pairs.count(x) > 1 for x in set(pairs)),
            }
            self.assertEqual(ARCHIVE.duplicate_counts(pairs), expected)
            generator.shuffle(pairs)
            self.assertEqual(ARCHIVE.duplicate_counts(pairs), expected)
            self.assertEqual(ARCHIVE.duplicate_counts([(b, a) for a, b in pairs]), expected)
            self.assertEqual(ARCHIVE.duplicate_counts([*pairs, ("unique-a", "unique-b")]), expected)

    def test_bh_exact_rational_oracle_permutations_and_family_duplication(self):
        generator = random.Random(SEED + 4)
        for _ in range(EXAMPLES["bh"]):
            numbers = [generator.randrange(101) for _ in range(generator.randrange(1, 33))]
            fractions = [Fraction(value, 100) for value in numbers]
            ordered = sorted(fractions)
            expected = [
                min(
                    Fraction(1),
                    min(
                        Fraction(len(numbers), rank) * value
                        for rank, value in enumerate(ordered, 1)
                        if value >= probability
                    ),
                )
                for probability in fractions
            ]
            actual = TRANSFER.adjust_bh([float(p) for p in fractions])
            for received, reference, probability in zip(actual, expected, fractions, strict=True):
                self.assertAlmostEqual(received, float(reference), places=14)
                self.assertGreaterEqual(received + 1e-15, float(probability))
                self.assertLessEqual(received, 1)
            order = list(range(len(numbers)))
            generator.shuffle(order)
            shuffled = TRANSFER.adjust_bh([float(fractions[i]) for i in order])
            self.assertEqual(shuffled, [actual[i] for i in order])
            doubled = TRANSFER.adjust_bh([float(p) for p in fractions] * 2)
            for observed, reference in zip(doubled, actual * 2, strict=True):
                self.assertAlmostEqual(observed, reference, places=14)

    def test_transfer_replication_order_and_joint_effect_scaling(self):
        generator = random.Random(SEED + 5)
        for _ in range(EXAMPLES["transfer"]):
            number = generator.randrange(3, 17)
            discovery = [effect_row(i, generator.randrange(-8, 9)) for i in range(number)]
            replication = [
                effect_row(i, generator.randrange(-8, 9), generator.random())
                for i in range(number)
                if generator.random() > 0.2
            ]
            selected = [row["id"] for row in discovery]
            rows, summary = TRANSFER.transfer_family(discovery, replication, selected)
            generator.shuffle(replication)
            self.assertEqual(
                TRANSFER.transfer_family(discovery, replication, selected), (rows, summary)
            )
            for factor in (-1, 3):
                changed = []
                for family in (discovery, replication):
                    changed.append(
                        [{**row, "effect": str(float(row["effect"]) * factor)} for row in family]
                    )
                _, scaled = TRANSFER.transfer_family(*changed, selected)
                for key in (
                    "same_direction",
                    "opposite_direction",
                    "zero_effect_pairs",
                    "direction_denominator",
                    "direction_agreement",
                    "replication_missing",
                    "selected_family_bh_le_0_05",
                ):
                    self.assertEqual(scaled[key], summary[key])
                for key in ("pearson", "spearman"):
                    if key in summary["correlation"]:
                        self.assertAlmostEqual(
                            scaled["correlation"][key], summary["correlation"][key], places=13
                        )

    def test_transfer_zero_denominator_and_inclusive_family_threshold(self):
        discovery = [effect_row(i, 1) for i in range(4)]
        replication = [effect_row(0, 1, 0.01), effect_row(1, -1, 0.01), effect_row(2, 0, 0.01)]
        rows, summary = TRANSFER.transfer_family(
            discovery, replication, [row["id"] for row in discovery]
        )
        self.assertEqual(summary["direction_denominator"], 2)
        self.assertEqual(summary["direction_agreement"], 0.5)
        self.assertEqual(summary["replication_missing"], 1)
        self.assertEqual(summary["selected_family_bh_le_0_05"], 3)
        self.assertEqual([row[-1] for row in rows], ["TRUE", "TRUE", "TRUE", "NA"])
        boundary, boundary_summary = TRANSFER.transfer_family(
            [effect_row(0, 1)], [effect_row(0, 1, 0.05)], ["cg00000000"]
        )
        self.assertEqual(float(boundary[0][11]), 0.05)
        self.assertEqual(boundary_summary["selected_family_bh_le_0_05"], 1)
        self.assertEqual(boundary[0][-1], "TRUE")

    def test_recovery_reuses_committed_bytes_after_readback_failure(self):
        from huggingface_hub.hf_api import RepoFile

        manifest = metadata_manifest(1)
        payloads = [PUBLISHER.bytes_payload("silver/invented.json", b'{"invented":true}\n')]
        manifest["objects"][0].update(
            path_in_repo=payloads[0].path_in_repo,
            size_bytes=payloads[0].size_bytes,
            sha256=payloads[0].sha256,
        )
        state = {"head": "1" * 40, "files": {}, "commits": 0, "fail_read": True}

        def repo_info(*_args, **_kwargs):
            return SimpleNamespace(private=False, sha=state["head"])

        def get_paths_info(**kwargs):
            self.assertEqual(kwargs["revision"], state["head"])
            return [
                RepoFile(
                    path=path, size=len(data), oid=PUBLISHER.bytes_payload(path, data).git_blob_sha1
                )
                for path, data in state["files"].items()
                if path in kwargs["paths"]
            ]

        def create_commit(**kwargs):
            self.assertEqual(kwargs["parent_commit"], state["head"])
            state["commits"] += 1
            state["head"] = "2" * 40
            state["files"] = {p.path_in_repo: p.content for p in payloads}
            return SimpleNamespace(oid=state["head"], commit_url="https://example.invalid/commit")

        with tempfile.TemporaryDirectory() as folder:

            def download(_repo, path, revision):
                self.assertEqual(revision, state["head"])
                if state["fail_read"]:
                    raise OSError("invented post-commit transport failure")
                output = Path(folder) / "readback.json"
                output.write_bytes(state["files"][path])
                return output

            api = SimpleNamespace(
                repo_info=repo_info, get_paths_info=get_paths_info, create_commit=create_commit
            )
            first = {}
            with patch.object(PUBLISHER, "public_download", side_effect=download):
                with self.assertRaises(OSError):
                    PUBLISHER.publish(api, manifest, payloads, first, no_overwrite=True)
                self.assertEqual(first["hub_commit"], "2" * 40)
                self.assertNotIn("status", first)
                state["fail_read"] = False
                recovery = {}
                PUBLISHER.publish(api, manifest, payloads, recovery, no_overwrite=True)
                self.assertEqual(recovery["status"], "already_published_verified")
                self.assertEqual(recovery["hub_verified_revision"], first["hub_commit"])
                self.assertEqual(state["commits"], 1)
                changed = [PUBLISHER.bytes_payload(payloads[0].path_in_repo, b"different bytes")]
                with self.assertRaises(PUBLISHER.ReleaseError):
                    PUBLISHER.publish(api, manifest, changed, {}, no_overwrite=True)
                self.assertEqual(state["commits"], 1)


if __name__ == "__main__":
    unittest.main()
