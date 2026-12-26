"""Invented values only. Exercise full typed round trips and failure boundaries."""

import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import matrix
import pyarrow.parquet as pq

TEXT = (
    "ID_REF\tTEST_A.beta\tTEST_A.detP\tTEST_B.beta\tTEST_B.detP\n"
    "cg00000001_BC11\t0\t0.002\t1\tNA\n"
    "cg00000001_TC11\tNA\t0.8\t0.1234567891234567\t0.1\n"
    "rs00000001\t0.35\t0.002\t0.75\t0.5\n"
)


class TestProjection(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.source = self.root / "fixture.gz"
        self.out = self.root / "parquet"
        self.profile = {
            "delimiter": "tab",
            "channels": ["beta_value", "detection_p_value"],
            "layout": "interleaved",
            "header_classes": ["beta", "detection"],
            "columns": 5,
            "corner": True,
        }

    def write(self, text=TEXT):
        raw = text.encode()
        compressed = gzip.compress(raw, mtime=0)
        self.source.write_bytes(compressed)
        return {
            "accession": "SYNTHETIC",
            "filename": "fixture.gz",
            "path_in_repo": "test/fixture.gz",
            "size_bytes": len(compressed),
            "sha256": hashlib.sha256(compressed).hexdigest(),
            "profile": self.profile
            | {
                "expanded_bytes": len(raw),
                "expanded_sha256": hashlib.sha256(raw).hexdigest(),
            },
        }

    def run_matrix(self, item, **kwargs):
        return matrix.convert(self.source, self.out, item, ["GPL_TEST"], **kwargs)

    def test_boundaries_precision_missing_and_probe_suffixes(self):
        result = self.run_matrix(self.write(), block_size=24)
        self.assertEqual(result["features"], 6)
        self.assertEqual(result["probe_classes"], {"cg": 2, "rs": 1, "ch": 0, "other": 0})
        self.assertEqual(result["measurement_cells"], 12)
        for key in matrix.TABLES:
            self.assertEqual(
                len(set(pq.read_table(self.out / key)["source_sha256"].to_pylist())), 1
            )
        self.assertEqual(result["samples"], 2)
        self.assertEqual(result["probes"], 3)
        self.assertEqual(result["joined_rows"], 6)
        self.assertEqual(result["nulls"], {"beta_value": 1, "detection_p_value": 1})
        self.assertFalse(result["scientific_admission"])
        features = pq.read_table(self.out / "features.parquet").to_pylist()
        metadata = pq.read_table(self.out / "sample_metadata.parquet").to_pylist()
        mapping = pq.read_table(self.out / "feature_entity_map.parquet").to_pylist()
        for table in (metadata, features, mapping):
            self.assertNotIn("TEST_A", str(table))
            self.assertNotIn("TEST_B", str(table))
        self.assertEqual(
            [m["probe_id"] for m in mapping], ["cg00000001_BC11", "cg00000001_TC11", "rs00000001"]
        )
        self.assertTrue(
            all(
                m["entity_id"] is None
                and m["genome_build"] is None
                and m["mapping_status"] == "unmapped"
                for m in mapping
            )
        )
        self.assertTrue(all(m["tissue"] is m["batch"] is m["condition"] is None for m in metadata))
        self.assertEqual([m["platform"] for m in metadata], ["GPL_TEST"] * 2)
        self.assertEqual([m["source_columns"] for m in metadata], [[2, 3], [4, 5]])
        self.assertTrue(all(f["gene_symbol"] is None for f in features))
        self.assertEqual(
            [f["beta_value"] for f in features], [0.0, 1.0, None, 0.1234567891234567, 0.35, 0.75]
        )
        self.assertEqual(
            [f["detection_p_value"] for f in features], [0.002, None, 0.8, 0.1, 0.002, 0.5]
        )
        self.assertEqual(set(p.name for p in self.out.iterdir()), set(matrix.TABLES))

    def test_m_and_signals_cannot_become_beta(self):
        self.profile.update(
            channels=["m_value"],
            header_classes=["other"],
            layout="single",
            columns=2,
            corner=False,
            delimiter="comma",
        )
        result = self.run_matrix(self.write("TEST1,TEST2\ncg01,-2.1,0.7\ncg02,0,NA\n"))
        self.assertEqual(result["nulls"], {"m_value": 1})
        features = pq.read_table(self.out / "features.parquet")
        self.assertEqual(features["m_value"].to_pylist(), [-2.1, 0.0, 0.7, None])
        self.assertEqual(features["beta_value"].null_count, 4)
        self.assertNotIn("detection_p_value", features.column_names)

    def test_blocked_and_repeated_headers(self):
        self.profile.update(layout="blocked")
        raw = "\tBeta_A\tBeta_B\tDetP_A\tDetP_B\ncg001\t0.1\t0.3\t0.5\t0.7\n"
        self.run_matrix(self.write(raw))
        ordered = pq.read_table(self.out / "features.parquet").to_pylist()
        self.assertEqual(
            [(r["beta_value"], r["detection_p_value"]) for r in ordered], [(0.1, 0.5), (0.3, 0.7)]
        )
        self.out = self.root / "disconnected"
        self.profile.update(allow_unpaired=True, allow_repeated_headers=True)
        raw = raw.replace("DetP_A", "Detection Pval").replace("DetP_B", "Detection Pval")
        stats = self.run_matrix(self.write(raw))
        self.assertEqual(stats["unpaired_columns"], 4)
        self.assertEqual(stats["nulls"], {"beta_value": 0, "detection_p_value": 0})
        links = pq.read_table(self.out / "sample_metadata.parquet").to_pylist()
        self.assertEqual(
            [r["source_columns"] for r in links], [[2, None], [3, None], [None, 4], [None, 5]]
        )
        ordered = pq.read_table(self.out / "features.parquet").to_pylist()
        self.assertEqual(
            [(r["beta_value"], r["detection_p_value"]) for r in ordered],
            [(0.1, None), (0.3, None), (None, 0.5), (None, 0.7)],
        )

    def test_annotations_have_no_assay_or_build_authority(self):
        self.profile.update(
            layout="single",
            channels=["beta_value"],
            header_classes=["other"],
            columns=5,
            auxiliary_columns=3,
        )
        raw = "ID_REF\tAUX1\tAUX2\tAUX3\tS1\ncg001\tchr2\t7\t8\t0.3\n"
        stats = self.run_matrix(self.write(raw))
        self.assertEqual(stats["samples"], 1)
        row = pq.read_table(self.out / "feature_entity_map.parquet").to_pylist()[0]
        self.assertEqual([row["source_axis_" + str(i)] for i in (2, 3, 4)], ["chr2", "7", "8"])
        self.assertIsNone(row["genome_build"])
        self.assertEqual(
            pq.read_table(self.out / "sample_metadata.parquet")["source_columns"].to_pylist(), [[5]]
        )

    def test_all_parquet_blocks_are_joined_under_the_bound(self):
        with patch.object(matrix, "JOIN_ROWS", 1):
            stats = self.run_matrix(self.write(), block_size=24)
        self.assertEqual(stats["joined_rows"], 6)
        self.assertEqual(stats["join_batches"], 6)
        self.assertEqual(stats["largest_join"], 1)
        with pq.ParquetFile(self.out / matrix.TABLES[0]) as file:
            self.assertGreater(file.num_row_groups, 1)

    def test_crossed_map_blocks_and_missing_keys_fail_join(self):
        item = self.write()
        stats = self.run_matrix(item, block_size=24)
        path = self.out / matrix.TABLES[2]
        mapping = pq.read_table(path)
        for bad in (mapping.take([1, 0, 2]), mapping.slice(0, 2)):
            pq.write_table(bad, path)
            with self.assertRaisesRegex(ValueError, "join_cardinality"):
                matrix.verify(self.source, self.out, item, ["GPL_TEST"], 24, stats)

    def test_duplicate_map_key_cannot_compensate_for_lost_key(self):
        item = self.write()
        stats = self.run_matrix(item)
        path = self.out / matrix.TABLES[2]
        mapping = pq.read_table(path)
        pq.write_table(mapping.take([0, 0, 2]), path)
        with self.assertRaisesRegex(ValueError, "map_roundtrip"):
            matrix.verify(self.source, self.out, item, ["GPL_TEST"], matrix.BLOCK, stats)
        self.assertEqual(stats["joined_rows"], 6)

    def test_role_swap_rejected_even_when_keys_match(self):
        with self.assertRaises(ValueError):
            self.run_matrix(
                self.write(
                    TEXT.replace("TEST_A.beta", "TEST_A.detP").replace(
                        "TEST_A.detP\tTEST_A.detP", "TEST_A.detP\tTEST_A.beta"
                    )
                )
            )

    def test_corrupted_payload_fails_recheck(self):
        item = self.write()
        stats = self.run_matrix(item)
        target = self.out / "features.parquet"
        table = pq.read_table(target)
        corrupt = table.set_column(
            table.column_names.index("beta_value"), "beta_value", table["detection_p_value"]
        )
        pq.write_table(corrupt, target)
        with self.assertRaises(ValueError):
            matrix.verify(self.source, self.out, item, ["GPL_TEST"], matrix.BLOCK, stats)

    def test_fallback_cannot_certify_swapped_or_unlabelled_channels(self):
        self.profile.update(allow_unpaired=True, allow_repeated_headers=True)
        for raw in (
            TEXT.replace("TEST_A.beta\tTEST_A.detP", "TEST_A.detP\tTEST_A.beta"),
            TEXT.replace("TEST_A.beta\tTEST_A.detP", "TEST_A\tTEST_A"),
        ):
            with self.assertRaisesRegex(matrix.ProjectionError, "channel_order"):
                self.run_matrix(self.write(raw))

    def test_missing_markers_fail_as_keys(self):
        for missing in ("NA", "NaN", "NuLL", ".", "None", "-"):
            with self.subTest(marker=missing), self.assertRaisesRegex(ValueError, "probe_key"):
                self.run_matrix(self.write(TEXT.replace("rs00000001", missing)))

    def test_unidentified_signal_cannot_gain_a_methylated_label(self):
        self.profile.update(
            allow_unpaired=True,
            columns=4,
            neutral_exception={"channel": 1, "count": 1},
            channels=["signal_unmethylated", "signal_methylated", "detection_p_value"],
            header_classes=["unmeth", "meth", "detection"],
        )
        raw = "ID_REF\tX.Unmethylated\tUNKNOWN\tX.detP\ncg00000001\t2\t3\t0.01\n"
        result = self.run_matrix(self.write(raw))
        self.assertEqual(result["unpaired_columns"], 3)
        t = pq.read_table(self.out / "features.parquet")
        self.assertEqual(t["signal_methylated"].null_count, 3)
        self.assertEqual(t["reported_value"].to_pylist(), [None, 3.0, None])
        self.assertEqual(result["measurement_cells"], 3)

    def test_complete_real_profile_with_invented_swapped_labels(self):
        registry = Path(__file__).resolve().parents[2] / "registries/methylation-silver.json"
        profile = json.loads(registry.read_bytes())["tables"][
            "GSE218186_Kabuki_GEO_beta_detPv2.txt.gz"
        ]
        labels = ["ID_REF"] + [f"TEST{i}.{role}" for i in range(62) for role in ("beta", "detP")]
        self.assertEqual(len(matrix.groups(labels, profile)), 62)
        labels[47], labels[48] = labels[48], labels[47]
        with self.assertRaisesRegex(matrix.ProjectionError, "channel_order"):
            matrix.groups(labels, profile)

    def test_mixed_platform_stays_unknown(self):
        item = self.write()
        matrix.convert(self.source, self.out, item, ["GPL_X", "GPL_Y"])
        samples = pq.read_table(self.out / "sample_metadata.parquet").to_pylist()
        self.assertEqual([x["platform"] for x in samples], [None, None])

    def test_reject_missing_cells_bad_channels_and_ambiguous_axes(self):
        for i, raw in enumerate(
            (
                TEXT.replace("0.35", "-0.01"),
                TEXT.replace("0.35", "1.01"),
                TEXT.replace("0.35", "inf"),
                TEXT.replace("0.002", "1.1"),
                TEXT.replace("0.35", "bad"),
                TEXT.replace("0.35\t", ""),
                TEXT.replace("cg00000001_TC11", "cg00000001_BC11"),
                TEXT.replace("cg00000001_TC11", ""),
                TEXT.replace("TEST_A.detP", "TEST_X.detP"),
                TEXT.replace("TEST_B", "TEST_A"),
                TEXT.splitlines()[0] + "\n",
            )
        ):
            self.out = self.root / str(i)
            with self.subTest(index=i), self.assertRaises(ValueError):
                self.run_matrix(self.write(raw))

    def test_identity_limits_and_no_overwrite(self):
        for i, key in enumerate(("sha256", "size_bytes", "expanded_bytes", "expanded_sha256")):
            self.out = self.root / str(i)
            item = self.write()
            if key in item:
                item[key] = 1
            else:
                item["profile"][key] = 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.run_matrix(item)
        self.out = self.root / "existing"
        self.out.mkdir()
        with self.assertRaises(ValueError):
            self.run_matrix(self.write())
