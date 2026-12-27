import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import publisher  # noqa: E402

publisher_source = getattr(publisher, "__file__", None)
if publisher_source is None or Path(publisher_source).resolve() != BASE / "publisher.py":
    raise ImportError("publisher tests imported a different source path")


class Contracts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "note.txt").write_bytes(b"metadata\n")
        self.row = {
            "path_in_repo": "silver/metadata/note.txt",
            "kind": "metadata",
            "source_path": "note.txt",
            "size_bytes": 9,
            "sha256": hashlib.sha256(b"metadata\n").hexdigest(),
            "redistribution_basis": "Original project metadata",
        }
        self.manifest = {
            "schema_version": 1,
            "repo_id": "edithatogo/rare-omics-atlas",
            "release_id": "2026-11-22",
            "objects": [self.row],
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_cpic_snapshot_urls_are_exact_and_versioned(self):
        old = "https://files.cpicpgx.org/data/report/2026-10-26/diplotype_phenotype/"
        new = old.replace("2026-10-26", "2026-12-11")
        names = (
            "CACNA1S",
            "CYP2B6",
            "CYP2C19",
            "CYP2C9",
            "CYP2D6",
            "CYP3A5",
            "DPYD",
            "NUDT15",
            "RYR1",
            "SLCO1B1",
            "TPMT",
            "UGT1A1",
            "ABCG2",
            "G6PD",
            "NAT2",
            "MT-RNR1",
        )
        for gene in names:
            suffix = f"{gene}_Diplotype_Phenotype_Table.xlsx"
            for prefix in (old, new):
                publisher.validate_external_source(prefix + suffix)
        for url in (
            old + "MTRNR1_Diplotype_Phenotype_Table.xlsx",
            new + "MT-RNR1_Diplotype_Phenotype_Table.xlsx?other=1",
            new + "unreviewed_Diplotype_Phenotype_Table.xlsx",
            new + "CYP3A5_Diplotype_Phenotype_Table.xlsx?other=1",
            new.replace("2026-12-11", "2026-12-12") + "CYP3A5_Diplotype_Phenotype_Table.xlsx",
        ):
            with self.subTest(url=url), self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(url)

    def test_rejects_duplicate_destinations(self):
        self.manifest["objects"].append(dict(self.row))
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_manifest(self.manifest)

    def test_rejects_untyped_manifest_and_invalid_object_contracts(self):
        invalid_manifests = [None, []]
        invalid_manifests.extend(
            {**self.manifest, "schema_version": version} for version in (2, True, 1.0)
        )
        for fields in ({"objects": []}, {"repo_id": "other/repository"}):
            invalid_manifests.append({**self.manifest, **fields})
        for fields in (
            {"size_bytes": True},
            {"size_bytes": -1},
            {"sha256": "unverified"},
            {"redistribution_basis": " "},
            {"kind": "unknown"},
        ):
            candidate = copy.deepcopy(self.manifest)
            candidate["objects"][0].update(fields)
            invalid_manifests.append(candidate)
        invalid_manifests.append({**self.manifest, "objects": [None]})
        for manifest in invalid_manifests:
            with self.subTest(manifest=manifest), self.assertRaises(publisher.ReleaseError):
                publisher.validate_manifest(manifest)

    def test_rejects_duplicate_json_keys_at_every_object_depth(self):
        body = json.dumps(self.manifest)
        self.assertEqual(publisher.read_manifest(body.encode()), self.manifest)
        for original, duplicate in (
            ('"schema_version": 1', '"schema_version": 1, "schema_version": 1'),
            ('"schema_version": 1', '"schema_version": 2, "schema_version": 1'),
            ('"size_bytes": 9', '"size_bytes": 9, "size_bytes": 9'),
            ('"size_bytes": 9', '"size_bytes": 1, "size_bytes": 9'),
        ):
            with self.subTest(duplicate=duplicate), self.assertRaises(publisher.ReleaseError):
                publisher.read_manifest(body.replace(original, duplicate).encode())

    def test_rejects_auto_generated_path_collision(self):
        self.row["path_in_repo"] = "releases/2026-11-22/provenance.json"
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_manifest(self.manifest)

    def test_rejects_path_escape_and_aliases(self):
        for path in ["../secrets", "/tmp/file", "a/../file", "a//file", "C:/file", r"a\file", "."]:
            with self.subTest(path=path), self.assertRaises(publisher.ReleaseError):
                publisher.relative_path(path)

    def test_rejects_symlink_source(self):
        (self.root / "alias.txt").symlink_to(self.root / "note.txt")
        with self.assertRaises(publisher.ReleaseError):
            publisher.local_path(self.root, "alias.txt")

    def test_rejects_wrong_hash_and_size(self):
        for changes in [{"sha256": "0" * 64}, {"size_bytes": 8}]:
            with self.subTest(changes=changes), self.assertRaises(publisher.ReleaseError):
                publisher.verify_file(self.root / "note.txt", {**self.row, **changes})

    def test_rejects_unsupported_source_or_query(self):
        for url in [
            "http://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
            "https://example.org/GSE97362_RAW.tar",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar?token=x",
            "https://ftp.ncbi.nlm.nih.gov@evil.example/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
        ]:
            with self.subTest(url=url), self.assertRaises(publisher.ReleaseError):
                publisher.validate_source_url(url, "GSE97362")

    def test_accepts_only_expected_geo_archive(self):
        publisher.validate_source_url(
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
            "GSE97362",
        )
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_source_url(
                "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
                "GSE116300",
            )

    def test_exact_reviewed_geo_matrix_urls(self):
        for url in (
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2B.tsv.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2D+KMT2B_withoutKMT2D5.tsv.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2D.tsv.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE199nnn/GSE199836/suppl/GSE199836_significant_diffmethsite_betavalue_KMT2D_withoutKMT2D5.tsv.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_AllSampleDetection.txt.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_AllSampleSignal.txt.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_Non-Normalized_AllSampleBeta.txt.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27097/suppl/GSE27097_Matrix_Normalized_AllSampleBetaPrime.txt.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE62nnn/GSE62219/suppl/GSE62219_processed_DIPP.txt.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE62nnn/GSE62219/suppl/GSE62219_signal_intenstities_DIPP.txt.gz",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE83nnn/GSE83334/suppl/GSE83334_non_normalized.txt.gz",
        ):
            publisher.validate_external_source(url)
            with self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(url + "?unexpected=1")
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_external_source(
                "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE132nnn/GSE132181/suppl/GSE132181_metadata.txt.gz"
            )

    def test_blister_supplements_allow_only_reviewed_original_urls(self):
        sources = (
            ("PMC6563188.1", "toxins-11-00246-s001.zip"),
            ("PMC8618272.1", "toxins-13-00800-s001.zip"),
        )
        for accession, filename in sources:
            prefix = "https://pmc-oa-opendata.s3.amazonaws.com/"
            url = f"{prefix}{accession}/{filename}"
            publisher.validate_external_source(url)
            for unreviewed in (
                url + "?download=1",
                url + "#other",
                url.replace("https://", "http://", 1),
                url.replace("s001.zip", "s002.zip"),
                url.replace(accession, accession + "0"),
            ):
                with self.subTest(source=unreviewed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(unreviewed)

    def test_exact_reviewed_remaining_small_original_urls(self):
        selections = (
            ("GSE191nnn", "GSE191274", "GSE191274_Raw_counts.txt.gz"),
            ("GSE152nnn", "GSE152421", "GSE152421_raw_counts.txt.gz"),
            ("GSE152nnn", "GSE152421", "GSE152421_processed_data.txt.gz"),
            ("GSE261nnn", "GSE261305", "GSE261305_RCC_files_Final.xlsx"),
            ("GSE261nnn", "GSE261305", "GSE261305_normalized.xls.gz"),
            ("GSE289nnn", "GSE289159", "GSE289159_GeneCounts_allSamples.txt.gz"),
            ("GSE309nnn", "GSE309381", "GSE309381_normalized_count.txt.gz"),
            ("GSE152nnn", "GSE152427", "GSE152427_Matrix_Signal_Intensities.txt.gz"),
            ("GSE299nnn", "GSE299394", "GSE299394_Sample_bVals_detP.txt.gz"),
        )
        for group, accession, filename in selections:
            prefix = f"https://ftp.ncbi.nlm.nih.gov/geo/series/{group}/{accession}/suppl/"
            url = prefix + filename
            self.assertIn(url, publisher.REVIEWED_DATA_SOURCES)
            publisher.validate_external_source(url)
            for changed in (
                url + "?download=1",
                url + "#other",
                prefix + accession + "_metadata.txt.gz",
                url.replace(accession, accession + "0"),
            ):
                with self.subTest(url=changed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(changed)

    def test_exact_reviewed_wave7_matrix_urls(self):
        prefix = "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE132nnn/GSE132181/suppl/"
        for filename in ("GSE132181_BetaValues.csv.gz", "GSE132181_MethUnmeth.csv.gz"):
            url = prefix + filename
            with self.subTest(filename=filename):
                publisher.validate_external_source(url)
            with self.subTest(query=filename), self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(url + "?unexpected=1")
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_external_source(prefix + "GSE132181_metadata.txt.gz")

    def test_exact_reviewed_processed_methylation_original_urls(self):
        selections = (
            ("GSE116nnn", "GSE116300", "GSE116300_18.05.30.for.GEO.processed.M.values.txt.gz"),
            ("GSE116nnn", "GSE116300", "GSE116300_18.05.30.for.GEO.processed.beta.values.txt.gz"),
            ("GSE125nnn", "GSE125367", "GSE125367_Matrix_signal_intensities.txt.gz"),
            ("GSE167nnn", "GSE167230", "GSE167230_Matrix_Beta_normalized.txt.gz"),
            ("GSE128nnn", "GSE128801", "GSE128801_average_beta_matrix.txt.gz"),
            ("GSE128nnn", "GSE128801", "GSE128801_signal_intensities_matrix.txt.gz"),
            ("GSE221nnn", "GSE221644", "GSE221644_matrix_processed.txt.gz"),
            ("GSE191nnn", "GSE191276", "GSE191276_Matrix_signal_intensities.txt.gz"),
            ("GSE218nnn", "GSE218186", "GSE218186_Kabuki_GEO_beta_detPv2.txt.gz"),
            ("GSE86nnn", "GSE86829", "GSE86829_hm450_processed.txt.gz"),
            ("GSE221nnn", "GSE221644", "GSE221644_matrix_signal_intensities.txt.gz"),
            ("GSE269nnn", "GSE269416", "GSE269416_290n.DEE.metharray.normalized.beta.geo.txt.gz"),
            ("GSE86nnn", "GSE86831", "GSE86831_epic_processed.txt.gz"),
            ("GSE86nnn", "GSE86832", "GSE86832_bigTable.tsv.gz"),
        )
        for group, accession, filename in selections:
            prefix = f"https://ftp.ncbi.nlm.nih.gov/geo/series/{group}/{accession}/suppl/"
            url = prefix + filename
            with self.subTest(source=url):
                publisher.validate_external_source(url)
            for changed in (
                url + "?download=1",
                url + "#other",
                url.replace("https://", "http://", 1),
                prefix + accession + "_metadata.txt.gz",
                prefix + filename + ".unreviewed",
            ):
                with self.subTest(unselected=changed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(changed)
        for unselected in (
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE86nnn/GSE86833/suppl/GSE86833_RAW.tar",
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE154nnn/GSE154566/suppl/GSE154566_RAW.tar",
        ):
            with self.subTest(unselected=unselected), self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(unselected)

    def test_bronze_public_files_are_exactly_scoped(self):
        root = BASE.parents[1]
        release = root / "research/releases/2026-12-26-bronze-inventory/manifest.json"
        self.assertEqual(
            hashlib.sha256(release.read_bytes()).hexdigest(),
            "3f8910aebae0af8d614fac89d877970881152b2206c1964f30794307b3373597",
        )
        selected = {
            obj["source_url"]
            for obj in json.loads(release.read_bytes())["objects"]
            if obj["kind"] == "external_source"
        }
        self.assertEqual(len(selected), 23)
        actual = {
            url
            for url in publisher.REVIEWED_DATA_SOURCES
            if "/PMC10851270.1/" in url or "/metabolights/studies/public/" in url
        }
        raw_review = json.loads(
            (
                root
                / "research/qualification/mtbls9306-raw-preservation-2026-12-27/"
                / "file-release-review.json"
            ).read_bytes()
        )
        added = {row["source_url"] for row in raw_review["files"]}
        self.assertEqual(len(added), 35)
        self.assertTrue(selected.isdisjoint(added))
        remaining_review = json.loads(
            (
                root
                / "research/qualification/mtbls9306-raw-remaining-2026-12-27/"
                / "file-release-review.json"
            ).read_bytes()
        )
        remaining = {row["source_url"] for row in remaining_review["files"]}
        self.assertEqual(len(remaining), 25)
        self.assertTrue(selected.isdisjoint(remaining))
        self.assertTrue(added.isdisjoint(remaining))
        grouped_review = json.loads(
            (
                root
                / "research/qualification/mtbls5430-raw-preservation-2026-12-27/"
                / "file-release-review.json"
            ).read_bytes()
        )
        grouped = {row["source_url"] for row in grouped_review["files"]}
        self.assertEqual(len(grouped), 164)
        self.assertTrue(grouped.isdisjoint(selected | added | remaining))
        self.assertEqual(actual, selected | added | remaining | grouped)
        for url in selected:
            publisher.validate_external_source(url)
            for other in (
                url + "?other=1",
                url + "#v2",
                url + ".bak",
                url.replace("https:", "http:"),
            ):
                with self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(other)

    def test_pxd016503_sources_match_exact_reviewed_data_and_companion(self):
        root = BASE.parents[1]
        directory = "research/qualification/pxd016503-publication-2026-12-27/"
        mapping_bytes = (root / directory / "source-map.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(mapping_bytes).hexdigest(),
            "632b2030e1c19e78bb3d202f968bc8e20c49d61164d6e88fa8364ffc7a237486",
        )
        mapping = json.loads(mapping_bytes)
        objects = mapping["objects"]
        selected = {obj["source_url"] for obj in objects}
        self.assertEqual(len(objects), 13)
        self.assertEqual(len(selected), 13)
        self.assertEqual(
            {url for url in publisher.REVIEWED_DATA_SOURCES if "/PXD016503/" in url},
            selected,
        )
        for url in selected:
            publisher.validate_external_source(url)
            for changed in (
                url + "?unreviewed=1",
                url + "#other",
                url + ".unreviewed",
                url.replace("https://", "http://", 1),
                url.replace("/PXD016503/", "/PXD016504/"),
            ):
                with self.subTest(url=changed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(changed)

        qualifier = root / "research/qualification/pxd016503-byte-qualification-2026-12-27"
        data = json.loads((qualifier / "contract.json").read_bytes())
        companion = json.loads((qualifier / "companion-contract.json").read_bytes())
        originals = [obj for obj in objects if "opaque_object_id" in obj["review_binding"]]
        notices = [obj for obj in objects if obj["review_binding"].get("role")]
        self.assertEqual(len(originals), 12)
        self.assertEqual(len(notices), 1)
        self.assertEqual(
            {obj["review_binding"]["opaque_object_id"] for obj in originals},
            {row["opaque_object_id"] for row in data["selection"]},
        )
        (notice,) = notices
        self.assertEqual(notice["review_binding"]["role"], "provider_file_manifest")
        self.assertIs(notice["review_binding"]["scientific_data_file"], False)
        self.assertEqual(notice["source_url"], companion["source_url"])
        self.assertEqual(notice["size_bytes"], 1330)
        self.assertEqual(notice["md5"], companion["declared_checksum"])
        self.assertEqual(companion["source_file_credit"], 0)
        self.assertTrue(all("md5" not in obj for obj in originals))

        manifest = json.loads(
            (root / "research/releases/2026-12-27-pxd016503-originals/manifest.json").read_bytes()
        )
        released = [obj for obj in manifest["objects"] if obj["kind"] == "external_source"]
        self.assertEqual(len(released), 13)
        routes = ("source_url", "cache_path", "local_path", "path_in_repo")
        self.assertEqual(
            {tuple(obj[field] for field in routes) for obj in released},
            {tuple(obj[field] for field in routes) for obj in objects},
        )
        (released_notice,) = [
            obj for obj in released if obj["source_url"] == companion["source_url"]
        ]
        self.assertEqual(released_notice["md5"], companion["declared_checksum"])
        registered = json.loads((root / "research/experiments/pipeline.json").read_bytes())
        self.assertNotIn(
            manifest["release_id"], {row["id"] for row in registered["input_releases"]}
        )
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_manifest(manifest)

    def test_mtbls5430_raw_sources_preserve_original_groups_and_receipts(self):
        root = BASE.parents[1]
        directory = root / "research/qualification/mtbls5430-raw-preservation-2026-12-27"
        review_bytes = (directory / "file-release-review.json").read_bytes()
        review_sha256 = "b9785ea9eae89e9355e6f0ca29d2649a1a33c5f029829471b979dec57b02de51"
        self.assertEqual(hashlib.sha256(review_bytes).hexdigest(), review_sha256)
        review = json.loads(review_bytes)
        publication_map = json.loads((directory / "publication-map.json").read_bytes())
        original_map_bytes = (directory / "release-map.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(original_map_bytes).hexdigest(),
            "6e8ba86d8376ae869e5807b6e7c26fdc547b20a7a5ea0f3696339f25ffd6e19a",
        )
        original_groups = json.loads(original_map_bytes)["groups"]
        groups = publication_map["groups"]
        self.assertEqual(
            [{key: value for key, value in group.items() if key != "manifest"} for group in groups],
            [
                {key: value for key, value in group.items() if key != "manifest"}
                for group in original_groups
            ],
        )
        self.assertEqual(
            [group["original_inventory_batch"] for group in groups], list(range(3, 17))
        )
        all_objects = []
        all_urls: set[str] = set()
        for group in groups:
            batch = group["original_inventory_batch"]
            release_id = f"2026-12-27-mtbls5430-raw-batch-{batch:02d}"
            with self.subTest(batch=batch):
                manifest_bytes = (root / group["manifest"]["path"]).read_bytes()
                self.assertEqual(
                    hashlib.sha256(manifest_bytes).hexdigest(), group["manifest"]["sha256"]
                )
                manifest = json.loads(manifest_bytes)
                publisher.validate_manifest(manifest)
                self.assertEqual(manifest["release_id"], release_id)
                self.assertEqual(manifest["source_review"]["sha256"], review_sha256)
                self.assertEqual(
                    manifest["preparation_status"], "source_qualified_awaiting_publication"
                )
                self.assertTrue(manifest["release_registered"])
                reviewed = [
                    row for row in review["files"] if row["original_inventory_batch"] == batch
                ]
                originals = [obj for obj in manifest["objects"] if obj["kind"] == "external_source"]
                urls = {obj["source_url"] for obj in originals}
                self.assertEqual(
                    [obj["source_url"] for obj in originals],
                    [row["source_url"] for row in reviewed],
                )
                self.assertEqual(len(originals), group["original_paths"])
                self.assertEqual(
                    sum(obj["size_bytes"] for obj in originals), group["original_bytes"]
                )
                self.assertLessEqual(group["declared_object_bytes"], 4_000_000_000)
                self.assertTrue(all_urls.isdisjoint(urls))
                all_urls.update(urls)
                all_objects.extend(originals)
                for obj, expected in zip(originals, reviewed, strict=True):
                    self.assertEqual(
                        (obj["path_in_repo"], obj["size_bytes"], obj["sha256"]),
                        (
                            expected["path_in_repo"],
                            expected["size_bytes"],
                            expected["observed_sha256"],
                        ),
                    )
                    self.assertEqual(
                        obj["cache_path"], expected["path_in_repo"].removeprefix("bronze/")
                    )
                    self.assertEqual(obj["local_path"], obj["cache_path"])
                    self.assertEqual(
                        obj["review_binding"]["actual_receipt"], expected["actual_receipt"]
                    )
                    self.assertEqual(obj["review_binding"]["original_inventory_batch"], batch)
                    self.assertEqual(obj["review_binding"]["native_algorithm"], "SHA-256")
                    self.assertEqual(
                        obj["review_binding"]["native_checksum"], expected["native_checksum"]
                    )
                    self.assertEqual(
                        obj["review_binding"]["observed_screen"],
                        {"container": "opaque", "contents_reviewed": False},
                    )
                    self.assertNotIn("md5", obj)
                    publisher.validate_external_source(obj["source_url"])
                url = originals[0]["source_url"]
                for changed in (
                    url + "?unreviewed=1",
                    url + "#other",
                    url + ".unreviewed",
                    url.replace("https://", "http://", 1),
                    url.replace("/MTBLS5430/", "/MTBLS5431/"),
                ):
                    with self.subTest(url=changed), self.assertRaises(publisher.ReleaseError):
                        publisher.validate_external_source(changed)
                (notice,) = [obj for obj in manifest["objects"] if obj["kind"] == "metadata"]
                self.assertEqual(len(manifest["objects"]), len(originals) + 1)
                self.assertEqual(notice["source_path"], f"research/releases/{release_id}/NOTICE.md")
                self.assertEqual(
                    (notice["size_bytes"], notice["sha256"]),
                    (group["notice"]["size_bytes"], group["notice"]["sha256"]),
                )
                self.assertFalse(manifest["publication"])
                self.assertFalse(manifest["scientific_admission"])
                self.assertFalse(manifest["complete_dataset_backup"])
        self.assertEqual(len(all_objects), 164)
        self.assertEqual(len(all_urls), 164)
        self.assertEqual(len({obj["path_in_repo"] for obj in all_objects}), 164)
        self.assertEqual(len({obj["sha256"] for obj in all_objects}), 164)
        self.assertEqual(sum(obj["size_bytes"] for obj in all_objects), 51_490_431_664)
        self.assertEqual(
            {
                url
                for url in publisher.REVIEWED_DATA_SOURCES
                if "/MTBLS5430/FILES/RAW_FILES/" in url
            },
            all_urls,
        )
        contact = review["disclosure"]["separate_investigation_record"]["source_url"]
        self.assertNotIn(contact, publisher.REVIEWED_DATA_SOURCES)
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_external_source(contact)

    def test_mtbls9306_raw_sources_preserve_exact_paths_and_duplicate_payloads(self):
        root = BASE.parents[1]
        groups = (
            (
                "mtbls9306-raw-preservation-2026-12-27",
                "2026-12-27-mtbls9306-raw-originals",
                "01f4c08f3e2256ca5e190b24a33f6b4ac8d70b77a389f6fdbf46193b5b112ca0",
                35,
                32,
                3_171_514_960,
            ),
            (
                "mtbls9306-raw-remaining-2026-12-27",
                "2026-12-27-mtbls9306-raw-remaining",
                "6de18c202eb88ca157d3db02673c46a9b288362413b51529c0b8eb41a18f604c",
                25,
                22,
                2_417_216_811,
            ),
        )
        all_urls: set[str] = set()
        all_paths: set[str] = set()
        all_hashes: set[str] = set()
        for directory, release_id, review_sha256, count, unique_hashes, byte_count in groups:
            with self.subTest(release=release_id):
                review_bytes = (
                    root / "research/qualification" / directory / "file-release-review.json"
                ).read_bytes()
                self.assertEqual(hashlib.sha256(review_bytes).hexdigest(), review_sha256)
                reviewed = json.loads(review_bytes)["files"]
                approved = {row["source_url"]: row for row in reviewed}
                manifest_path = root / "research/releases" / release_id / "manifest.json"
                manifest = json.loads(manifest_path.read_bytes())
                publisher.validate_manifest(manifest)
                originals = [obj for obj in manifest["objects"] if obj["kind"] == "external_source"]
                selected = {obj["source_url"]: obj for obj in originals}
                paths = {obj["path_in_repo"] for obj in originals}
                hashes = {obj["sha256"] for obj in originals}
                self.assertEqual(len(reviewed), count)
                self.assertEqual(len(originals), count)
                self.assertEqual(len(selected), count)
                self.assertEqual(selected.keys(), approved.keys())
                self.assertEqual(len(paths), count)
                self.assertEqual(len(hashes), unique_hashes)
                self.assertEqual(sum(obj["size_bytes"] for obj in originals), byte_count)
                self.assertEqual(manifest["source_review"]["sha256"], review_sha256)
                self.assertTrue(all_urls.isdisjoint(selected))
                self.assertTrue(all_paths.isdisjoint(paths))
                self.assertTrue(all_hashes.isdisjoint(hashes))
                all_urls.update(selected)
                all_paths.update(paths)
                all_hashes.update(hashes)
                for url, obj in selected.items():
                    expected = approved[url]
                    self.assertEqual(obj["path_in_repo"], expected["path_in_repo"])
                    self.assertEqual(
                        (obj["size_bytes"], obj["sha256"]),
                        (expected["size_bytes"], expected["observed_sha256"]),
                    )
                    self.assertEqual(
                        obj["cache_path"], expected["path_in_repo"].removeprefix("bronze/")
                    )
                    self.assertEqual(obj["local_path"], obj["cache_path"])
                    self.assertEqual(
                        obj["review_binding"]["actual_receipt"], expected["actual_receipt"]
                    )
                    self.assertEqual(obj["review_binding"]["native_algorithm"], "SHA-256")
                    self.assertEqual(
                        obj["review_binding"]["native_checksum"], expected["native_checksum"]
                    )
                    self.assertEqual(
                        obj["review_binding"]["observed_screen"],
                        {"container": "opaque", "contents_reviewed": False},
                    )
                    self.assertNotIn("md5", obj)
                    publisher.validate_external_source(url)
                    for changed in (
                        url + "?unreviewed=1",
                        url + "#other",
                        url + ".unreviewed",
                        url.replace("https://", "http://", 1),
                        url.replace("/MTBLS9306/", "/MTBLS9307/"),
                    ):
                        with self.subTest(url=changed), self.assertRaises(publisher.ReleaseError):
                            publisher.validate_external_source(changed)
                notices = [obj for obj in manifest["objects"] if obj["kind"] == "metadata"]
                self.assertEqual(len(notices), 1)
                self.assertEqual(len(manifest["objects"]), count + 1)
                self.assertEqual(
                    notices[0]["source_path"], f"research/releases/{release_id}/NOTICE.md"
                )
                self.assertFalse(manifest["publication"])
                self.assertFalse(manifest["scientific_admission"])
                self.assertFalse(manifest["complete_dataset_backup"])
        self.assertEqual(len(all_urls), 60)
        self.assertEqual(len(all_paths), 60)
        self.assertEqual(len(all_hashes), 54)
        self.assertEqual(
            {
                url
                for url in publisher.REVIEWED_DATA_SOURCES
                if "/MTBLS9306/FILES/RAW_FILES/" in url
            },
            all_urls,
        )

    def test_venomics_curation_sources_reject_adjacent_unreviewed_urls(self):
        urls = [
            url
            for url in publisher.REVIEWED_DATA_SOURCES
            if "/PXD043541/" in url
            or ("/geo/samples/" in url and url.endswith(".CEL.gz"))
            or "biomolecules-14-00278-s001.zip" in url
        ]
        self.assertEqual(len(urls), 91)
        for url in urls:
            publisher.validate_external_source(url)
            for changed in (
                url + ".unreviewed",
                url + "?unreviewed=1",
                url.replace("https://", "http://", 1),
            ):
                with self.subTest(source=changed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(changed)
        for unselected in (
            "https://ftp.pride.ebi.ac.uk/pride/data/archive/2023/07/PXD043541/ATX_F24_5xdil_Rep03_Run_01.raw",
            "https://ftp.ncbi.nlm.nih.gov/geo/samples/GSM2438nnn/GSM2438963/suppl/unreviewed.CEL.gz",
        ):
            with self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(unselected)

    def test_early_vit_sources_remain_exact_url_and_checksum_bounded(self):
        urls = (
            "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE240nnn/GSE240503/suppl/"
            "GSE240503_SYSTACT_Th2_RNAseq_processed_data_20230801_for_geo_sorted.xlsx",
            "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC11599746/fullTextXML",
            "https://zenodo.org/api/records/13926742/files/systact-code.zip/content",
        )
        for url in urls:
            publisher.validate_external_source(url)
            for changed in (url + "?unreviewed=1", url.replace("https://", "http://", 1)):
                with self.subTest(source=changed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(changed)
        for unselected in (
            urls[0].replace("GSE240503_", "unreviewed_"),
            urls[1].replace("fullTextXML", "supplementaryFiles"),
            urls[2].replace("13926742", "14001917"),
        ):
            with self.subTest(source=unselected), self.assertRaises(publisher.ReleaseError):
                publisher.validate_external_source(unselected)
        manifest = dict(self.manifest)
        manifest["objects"] = [
            {
                "kind": "external_source",
                "cache_path": "source/code.zip",
                "path_in_repo": "bronze/code.zip",
                "source_url": urls[2],
                "size_bytes": 55165,
                "sha256": "90145dbc5cff1cc273e7bd6fcb21e305176d39ed464d2ec64a85f61d10cdfb66",
                "redistribution_basis": "Source-specific licence notice retained",
            }
        ]
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_manifest(manifest)
        manifest["objects"][0]["md5"] = "35d731cd8baada4bea38ea2498eeeb96"
        publisher.validate_manifest(manifest)

    def test_early_vit_supplements_reject_unreviewed_neighbors(self):
        prefix = "https://pmc-oa-opendata.s3.amazonaws.com/PMC11599746.1/"
        names = (
            "41467_2024_54684_MOESM1_ESM.pdf",
            "41467_2024_54684_MOESM2_ESM.pdf",
            "41467_2024_54684_MOESM4_ESM.xlsx",
        )
        for name in names:
            url = prefix + name
            publisher.validate_external_source(url)
            for changed in (
                url + "?unreviewed=1",
                url.replace("https://", "http://", 1),
                url.replace("PMC11599746.1", "PMC11599746.2"),
                url + ".unreviewed",
            ):
                with self.subTest(source=changed), self.assertRaises(publisher.ReleaseError):
                    publisher.validate_external_source(changed)
        with self.assertRaises(publisher.ReleaseError):
            publisher.validate_external_source(prefix + "41467_2024_54684_MOESM3_ESM.pdf")

    def test_dry_run_generates_exact_manifest_and_deterministic_provenance(self):
        body = json.dumps(self.manifest).encode()
        payloads = publisher.prepare(self.manifest, body, self.root, self.root, False, None)
        self.assertEqual(len(payloads), 3)
        self.assertEqual(payloads[-2].content, body)
        self.assertEqual(
            payloads[-1].content,
            publisher.prepare(self.manifest, body, self.root, self.root, False, None)[-1].content,
        )
        self.assertEqual(
            payloads[0].git_blob_sha1,
            hashlib.sha1(b"blob 9\0metadata\n", usedforsecurity=False).hexdigest(),
        )


class RemoteReadbackContracts(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock, patch

        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.data = b"metadata\n"
        self.payload = publisher.bytes_payload("silver/metadata/note.txt", self.data)
        self.cached = self.root / "download.bin"
        self.cached.write_bytes(self.data)
        self.revision = "2" * 40
        self.api = Mock()
        self.api.get_paths_info.return_value = [self.info()]
        self.download = self.enterContext(
            patch.object(publisher, "public_download", return_value=self.cached)
        )

    def info(self, *, size=None, oid=None, lfs=None):
        from huggingface_hub.hf_api import RepoFile

        return RepoFile(
            path=self.payload.path_in_repo,
            size=self.payload.size_bytes if size is None else size,
            oid=self.payload.git_blob_sha1 if oid is None else oid,
            lfs=lfs,
        )

    def verify(self):
        return publisher.verify_remote(
            self.api, publisher.HUB_REPOSITORY, self.revision, [self.payload]
        )

    def test_regular_git_objects_require_pinned_download_and_sha256(self):
        for content in (self.data, b""):
            with self.subTest(size=len(content)):
                self.payload = publisher.bytes_payload(self.payload.path_in_repo, content)
                self.cached.write_bytes(content)
                self.api.get_paths_info.return_value = [self.info()]
                self.download.reset_mock()
                result = self.verify()
                self.download.assert_called_once_with(
                    publisher.HUB_REPOSITORY, self.payload.path_in_repo, self.revision
                )
                self.api.get_paths_info.assert_called_with(
                    repo_id=publisher.HUB_REPOSITORY,
                    paths=[self.payload.path_in_repo],
                    revision=self.revision,
                    repo_type="dataset",
                )
                self.assertEqual(result[0]["verification_method"], "download_sha256")
                self.assertEqual(result[0]["observed_hash"], self.payload.sha256)

    def test_matching_metadata_does_not_replace_download_hash_or_size_checks(self):
        for content in (b"x" * len(self.data), b"short", self.data + b"extra"):
            with self.subTest(size=len(content)):
                self.cached.write_bytes(content)
                with self.assertRaises(publisher.ReleaseError):
                    self.verify()

    def test_wrong_metadata_is_rejected_before_download(self):
        for info in (self.info(size=len(self.data) + 1), self.info(oid="0" * 40)):
            with self.subTest(info=info):
                self.api.get_paths_info.return_value = [info]
                with self.assertRaises(publisher.ReleaseError):
                    self.verify()
                self.download.assert_not_called()

    def test_large_non_lfs_object_is_rejected_even_with_a_known_git_oid(self):
        from dataclasses import replace

        for oid in (self.payload.git_blob_sha1, None):
            with self.subTest(oid=oid):
                self.payload = replace(
                    self.payload, size_bytes=publisher.SMALL_FILE + 1, git_blob_sha1=oid
                )
                self.api.get_paths_info.return_value = [self.info()]
                with self.assertRaises(publisher.ReleaseError):
                    self.verify()
                self.download.assert_not_called()

    def test_lfs_still_requires_sha256_without_an_ordinary_blob_download(self):
        correct = {"size": len(self.data), "oid": self.payload.sha256, "pointerSize": 132}
        self.api.get_paths_info.return_value = [self.info(lfs=correct)]
        self.assertEqual(self.verify()[0]["verification_method"], "lfs_sha256")
        for changes in ({"oid": "0" * 64}, {"size": len(self.data) + 1}):
            with self.subTest(changes=changes):
                self.api.get_paths_info.return_value = [self.info(lfs={**correct, **changes})]
                with self.assertRaises(publisher.ReleaseError):
                    self.verify()
        self.download.assert_not_called()

    def test_mutable_or_malformed_revision_is_rejected_before_remote_access(self):
        for revision in ("main", "", "a" * 39, "a" * 41, "A" * 40):
            with self.subTest(revision=revision):
                self.revision = revision
                self.api.get_paths_info.reset_mock()
                with self.assertRaises(publisher.ReleaseError):
                    self.verify()
                self.api.get_paths_info.assert_not_called()
                self.download.assert_not_called()

    def test_download_read_has_a_hard_bound_even_if_cached_size_changes(self):
        from io import BytesIO
        from unittest.mock import MagicMock, Mock

        cached = MagicMock(spec=Path)
        cached.stat.return_value.st_size = len(self.data)
        stream = Mock(wraps=BytesIO(self.data + b"extra"))
        cached.open.return_value.__enter__.return_value = stream
        self.download.return_value = cached
        with self.assertRaises(publisher.ReleaseError):
            self.verify()
        cached.open.assert_called_once_with("rb")
        stream.read.assert_called_once_with(len(self.data) + 1)

    def test_download_or_local_io_failure_cannot_produce_a_verified_result(self):
        self.download.side_effect = OSError("synthetic download failure")
        with self.assertRaises(OSError):
            self.verify()
        self.download.side_effect = None
        self.cached.unlink()
        with self.assertRaises(OSError):
            self.verify()


class HubContracts(unittest.TestCase):
    setUp = Contracts.setUp
    tearDown = Contracts.tearDown

    def payloads(self):
        return publisher.prepare(
            self.manifest, json.dumps(self.manifest).encode(), self.root, self.root, False, "a" * 40
        )

    def fake_api(self, payloads, private=False, corrupt=False):
        from types import SimpleNamespace
        from unittest.mock import patch

        from huggingface_hub.hf_api import RepoFile

        remote_bytes = {
            p.path_in_repo: p.content if isinstance(p.content, bytes) else p.content.read_bytes()
            for p in payloads
        }

        def download(repo_id, path, revision):
            self.assertEqual(repo_id, publisher.HUB_REPOSITORY)
            self.assertIn(revision, ("1" * 40, "2" * 40))
            cached = self.root / hashlib.sha256((revision + path).encode()).hexdigest()
            cached.write_bytes(remote_bytes[path])
            return cached

        self.enterContext(patch.object(publisher, "public_download", side_effect=download))

        class Api:
            calls = []

            def repo_info(inner, *args, **kwargs):
                return SimpleNamespace(private=private, sha="1" * 40)

            def create_commit(inner, **kwargs):
                inner.calls.append(kwargs)
                return SimpleNamespace(
                    oid="2" * 40,
                    commit_url="https://huggingface.co/datasets/edithatogo/rare-omics-atlas/commit/"
                    + "2" * 40,
                )

            def get_paths_info(inner, **kwargs):
                self.assertEqual(kwargs["revision"], "2" * 40)
                return [
                    RepoFile(
                        path=p.path_in_repo,
                        size=p.size_bytes,
                        oid="0" * 40 if corrupt else p.git_blob_sha1,
                    )
                    for p in payloads
                ]

        return Api()

    def test_private_target_is_never_changed(self):
        payloads = self.payloads()
        api = self.fake_api(payloads, private=True)
        with self.assertRaises(publisher.ReleaseError):
            publisher.publish(api, self.manifest, payloads, {})
        self.assertEqual(api.calls, [])

    def test_commit_is_parent_guarded_and_pinned_readback_is_verified(self):
        payloads = self.payloads()
        api = self.fake_api(payloads)
        receipt = {}
        publisher.publish(api, self.manifest, payloads, receipt)
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(api.calls[0]["parent_commit"], "1" * 40)
        self.assertEqual(api.calls[0]["revision"], "main")
        self.assertEqual(
            [o.path_in_repo for o in api.calls[0]["operations"]], [p.path_in_repo for p in payloads]
        )
        self.assertEqual(len(receipt["remote_objects"]), 3)

    def test_new_release_uses_observed_parent_when_paths_absent(self):
        from unittest.mock import patch

        payloads = self.payloads()
        api = self.fake_api(payloads)
        readback = api.get_paths_info
        with patch.object(
            api,
            "get_paths_info",
            side_effect=lambda **kw: [] if kw["revision"] == "1" * 40 else readback(**kw),
        ):
            receipt = {}
            publisher.publish(api, self.manifest, payloads, receipt, no_overwrite=True)
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(api.calls[0]["parent_commit"], "1" * 40)

    def test_no_overwrite_exact_existing_release_is_read_only(self):
        from huggingface_hub.hf_api import RepoFile

        payloads = self.payloads()
        api = self.fake_api(payloads)
        rows = []
        for payload in payloads:
            rows.append(
                RepoFile(
                    path=payload.path_in_repo,
                    size=payload.size_bytes,
                    oid=payload.git_blob_sha1,
                )
            )
        receipt = {}
        api.get_paths_info = lambda **kw: rows
        publisher.publish(api, self.manifest, payloads, receipt, no_overwrite=True)
        self.assertEqual(receipt["status"], "already_published_verified")
        self.assertEqual(receipt["hub_verified_revision"], "1" * 40)
        self.assertEqual(len(receipt["remote_objects"]), len(payloads))
        self.assertEqual(api.calls, [])

    def test_no_overwrite_rejects_partial_or_mismatching_release(self):
        from unittest.mock import patch

        from huggingface_hub.hf_api import RepoFile

        payloads = self.payloads()
        for partial in (True, False):
            with self.subTest(partial=partial):
                api = self.fake_api(payloads)
                rows = [
                    RepoFile(path=p.path_in_repo, size=p.size_bytes, oid="0" * 40)
                    for p in (payloads[:1] if partial else payloads)
                ]
                with (
                    patch.object(api, "get_paths_info", return_value=rows),
                    self.assertRaises(publisher.ReleaseError),
                ):
                    publisher.publish(api, self.manifest, payloads, {}, no_overwrite=True)
                self.assertEqual(api.calls, [])

    def test_no_overwrite_never_creates_missing_target(self):
        from unittest.mock import Mock

        from huggingface_hub.errors import RepositoryNotFoundError

        api = Mock()
        response = Mock()
        response.status_code = 404
        response.headers = {}
        api.repo_info.side_effect = RepositoryNotFoundError("missing", response=response)
        with self.assertRaises(RepositoryNotFoundError):
            publisher.publish(api, self.manifest, self.payloads(), {}, no_overwrite=True)
        api.create_repo.assert_not_called()
        api.create_commit.assert_not_called()

    def test_manual_publish_can_create_missing_public_repository(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from huggingface_hub.errors import RepositoryNotFoundError

        payloads = self.payloads()
        api = self.fake_api(payloads)
        response = Mock()
        response.status_code = 404
        response.headers = {}
        api.repo_info = Mock(
            side_effect=[
                RepositoryNotFoundError("missing", response=response),
                SimpleNamespace(private=False, sha="1" * 40),
            ]
        )
        api.create_repo = Mock()
        receipt = {}
        publisher.publish(api, self.manifest, payloads, receipt)
        api.create_repo.assert_called_once_with(
            self.manifest["repo_id"], repo_type="dataset", private=False, exist_ok=False
        )
        self.assertEqual(receipt["status"], "published_verified")
        self.assertEqual(api.calls[0]["parent_commit"], "1" * 40)

    def test_cli_passes_no_overwrite_to_publisher(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(self.manifest))
        receipt = self.root / "receipt.json"
        argv = [
            "publisher.py",
            "--manifest",
            str(manifest),
            "--root",
            str(self.root),
            "--data-root",
            str(self.root),
            "--source-revision",
            "a" * 40,
            "--receipt",
            str(receipt),
            "--upload",
            "--no-overwrite",
        ]
        with (
            patch.object(sys, "argv", argv),
            patch.object(publisher, "assert_source_checkout"),
            patch("huggingface_hub.HfApi"),
            patch.object(publisher, "publish") as upload,
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(publisher.main(), 0)
        self.assertTrue(upload.call_args.kwargs["no_overwrite"])
        self.assertTrue(receipt.is_file())

    def test_failed_postcheck_retains_observed_commit(self):
        payloads = self.payloads()
        api = self.fake_api(payloads, corrupt=True)
        receipt = {}
        with self.assertRaises(publisher.ReleaseError):
            publisher.publish(api, self.manifest, payloads, receipt)
        self.assertEqual(receipt["hub_commit"], "2" * 40)
        self.assertNotEqual(receipt.get("status"), "published_verified")

    def test_bad_lfs_hash_cannot_fall_back_to_git_blob(self):
        from types import SimpleNamespace

        from huggingface_hub.hf_api import RepoFile

        payload = self.payloads()[0]
        info = RepoFile(
            path=payload.path_in_repo,
            size=payload.size_bytes,
            oid=payload.git_blob_sha1,
            lfs={"size": payload.size_bytes, "oid": "0" * 64, "pointerSize": 100},
        )
        api = SimpleNamespace(get_paths_info=lambda **kwargs: [info])
        with self.assertRaises(publisher.ReleaseError):
            publisher.verify_remote(api, publisher.HUB_REPOSITORY, "2" * 40, [payload])

    def test_downloader_reports_only_exclusively_created_source_files(self):
        from io import BytesIO
        from unittest.mock import patch

        destination = self.root / "GSE97362_RAW.tar"
        obj = {
            **self.row,
            "kind": "source_archive",
            "accession": "GSE97362",
            "source_url": "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
        }
        response = BytesIO(b"metadata\n")
        response.status = 200
        with patch.object(publisher, "build_opener") as opener:
            opener.return_value.open.return_value = response
            self.assertIs(publisher.fetch_archive(destination, obj), True)
            self.assertIs(publisher.fetch_archive(destination, obj), False)
        self.assertEqual(destination.read_bytes(), b"metadata\n")
        opener.return_value.open.assert_called_once()

    def test_failed_download_removes_only_its_partial(self):
        from io import BytesIO
        from types import SimpleNamespace
        from unittest.mock import patch

        obj = {
            **self.row,
            "kind": "source_archive",
            "accession": "GSE97362",
            "source_url": "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
        }
        response = BytesIO(b"badbytes\n")
        response.status = 200
        destination = self.root / "GSE97362_RAW.tar"
        with (
            patch.object(
                publisher,
                "build_opener",
                return_value=SimpleNamespace(open=lambda *a, **k: response),
            ),
            self.assertRaises(publisher.ReleaseError),
        ):
            publisher.fetch_archive(destination, obj)
        self.assertFalse(destination.exists())
        self.assertFalse(destination.with_name(destination.name + ".part").exists())

    def test_existing_bad_file_is_not_overwritten(self):
        from unittest.mock import patch

        destination = self.root / "GSE97362_RAW.tar"
        destination.write_bytes(b"badbytes\n")
        obj = {
            **self.row,
            "kind": "source_archive",
            "accession": "GSE97362",
            "source_url": "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
        }
        with (
            patch.object(publisher, "build_opener") as opener,
            self.assertRaises(publisher.ReleaseError),
        ):
            publisher.fetch_archive(destination, obj)
        opener.assert_not_called()
        self.assertEqual(destination.read_bytes(), b"badbytes\n")

    def test_destination_created_after_final_check_is_not_overwritten(self):
        from io import BytesIO
        from types import SimpleNamespace
        from unittest.mock import patch

        obj = {
            **self.row,
            "kind": "source_archive",
            "accession": "GSE97362",
            "source_url": "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
        }
        existing = self.root / "competing-writer.txt"
        existing.write_bytes(b"competing writer bytes\n")
        original_is_symlink = Path.is_symlink
        for collision in ("file", "symlink"):
            with self.subTest(collision=collision):
                destination = self.root / (collision + "-GSE97362_RAW.tar")
                destination_checks = 0

                def appear_after_check(path, destination=destination, collision=collision):
                    nonlocal destination_checks
                    result = original_is_symlink(path)
                    if path == destination:
                        destination_checks += 1
                        if destination_checks == 2:
                            # The final observation is already stale when publication starts.
                            if collision == "file":
                                destination.write_bytes(existing.read_bytes())
                            else:
                                destination.symlink_to(existing)
                    return result

                response = BytesIO(b"metadata\n")
                response.status = 200
                with (
                    patch.object(
                        publisher,
                        "build_opener",
                        return_value=SimpleNamespace(
                            open=lambda *a, response=response, **k: response
                        ),
                    ),
                    patch.object(Path, "is_symlink", appear_after_check),
                    self.assertRaisesRegex(publisher.ReleaseError, "destination appeared"),
                ):
                    publisher.fetch_archive(destination, obj)
                self.assertEqual(destination_checks, 2)
                self.assertEqual(destination.read_bytes(), b"competing writer bytes\n")
                self.assertEqual(destination.is_symlink(), collision == "symlink")
                self.assertEqual(existing.read_bytes(), b"competing writer bytes\n")
                self.assertFalse(destination.with_name(destination.name + ".part").exists())

    def test_source_archive_preparation_preserves_bytes_and_uses_explicit_cache(self):
        from io import BytesIO
        from types import SimpleNamespace
        from unittest.mock import patch

        cache = self.root / "bronze"
        original = b"synthetic archive bytes\n"
        archive = {
            "kind": "source_archive",
            "path_in_repo": "bronze/GSE97362_RAW.tar",
            "cache_path": "GSE97362_RAW.tar",
            "accession": "GSE97362",
            "source_url": "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE97nnn/GSE97362/suppl/GSE97362_RAW.tar",
            "size_bytes": len(original),
            "sha256": hashlib.sha256(original).hexdigest(),
            "redistribution_basis": "Synthetic fixture bytes only",
        }
        manifest = {**self.manifest, "objects": [archive]}
        response = BytesIO(original)
        response.status = 200
        with patch.object(
            publisher,
            "build_opener",
            return_value=SimpleNamespace(open=lambda *args, **kwargs: response),
        ) as opener:
            first = publisher.prepare(
                manifest, json.dumps(manifest).encode(), self.root, cache, True, None
            )
            self.assertEqual((cache / archive["cache_path"]).read_bytes(), original)
            self.assertFalse((self.root / archive["cache_path"]).exists())
            self.assertFalse((cache / (archive["cache_path"] + ".part")).exists())
            opener.assert_called_once()
            opener.reset_mock()
            replay = publisher.prepare(
                manifest, json.dumps(manifest).encode(), self.root, cache, False, None
            )
            self.assertEqual(first, replay)
            opener.assert_not_called()

    def test_changed_input_between_validation_and_commit_is_rejected(self):
        payloads = self.payloads()
        api = self.fake_api(payloads)
        (self.root / "note.txt").write_bytes(b"changed!\n")
        with self.assertRaisesRegex(publisher.ReleaseError, "changed after validation"):
            publisher.publish(api, self.manifest, payloads, {})
        self.assertEqual(api.calls, [])


class GitSourceContracts(unittest.TestCase):
    def test_upload_requires_matching_clean_tracked_source(self):
        import subprocess
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root / "tools/hf-release"
            folder.mkdir(parents=True)
            for name in ("publisher.py", "pyproject.toml", "uv.lock"):
                (folder / name).write_text("fixture\n")
            (root / "metadata.txt").write_text("metadata\n")
            manifest_path = root / "manifest.json"
            manifest = {"objects": [{"kind": "metadata", "source_path": "metadata.txt"}]}
            manifest_path.write_text(json.dumps(manifest))

            def git(*args):
                return subprocess.check_output(
                    ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL, text=True
                ).strip()

            git("init")
            git("add", ".")
            git(
                "-c",
                "user.name=Publisher fixture",
                "-c",
                "user.email=fixture@example.org",
                "-c",
                "commit.gpgsign=false",
                "commit",
                "-m",
                "fixture",
            )
            revision = git("rev-parse", "HEAD")
            with patch.object(publisher, "__file__", str(folder / "publisher.py")):
                publisher.assert_source_checkout(root, manifest_path, manifest, revision)
                with self.assertRaises(publisher.ReleaseError):
                    publisher.assert_source_checkout(root, manifest_path, manifest, "0" * 40)
                (root / "metadata.txt").write_text("changed\n")
                with self.assertRaises(publisher.ReleaseError):
                    publisher.assert_source_checkout(root, manifest_path, manifest, revision)


class MetadataVerifierReceiptContract(unittest.TestCase):
    def test_invalid_revision_cannot_overwrite_inputs_or_follow_symlinks(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        real_root = Path(__file__).resolve().parents[3]
        helper_relative = Path("research/releases/2026-11-22/hub-staging/verify-metadata.py")
        helper_bytes = (real_root / helper_relative).read_bytes()
        publisher_bytes = (real_root / "tools/hf-release/publisher.py").read_bytes()
        cases = (
            "source",
            "staging_manifest",
            "full_manifest",
            "helper",
            "publisher",
            "pyproject",
            "lockfile",
            "receipt_symlink",
            "receipt_parent_symlink",
            "source_symlink",
            "publisher_symlink",
            "publisher_modified",
            "malformed_manifest",
            "safe_output",
        )
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary) / "checkout"
                helper = root / helper_relative
                helper.parent.mkdir(parents=True)
                helper.write_bytes(helper_bytes)
                tool = root / "tools/hf-release"
                tool.mkdir(parents=True)
                (tool / "publisher.py").write_bytes(publisher_bytes)
                (tool / "pyproject.toml").write_text("tooling sentinel\n")
                (tool / "uv.lock").write_text("lock sentinel\n")
                source = root / "source.txt"
                source.write_text("selected input sentinel\n")
                staging = helper.parent / "staging-publication-manifest.json"
                staging.write_text(json.dumps({"objects": [{"source_path": "source.txt"}]}))
                full = helper.parent.parent / "manifest.json"
                full.write_text("full manifest sentinel\n")
                protected = {
                    "source": source,
                    "staging_manifest": staging,
                    "full_manifest": full,
                    "helper": helper,
                    "publisher": tool / "publisher.py",
                    "pyproject": tool / "pyproject.toml",
                    "lockfile": tool / "uv.lock",
                }
                output = Path(temporary) / "reports/failure.json"
                marker = Path(temporary) / "unreviewed-module-executed"
                if case == "receipt_symlink":
                    output = root / "receipt-alias.json"
                    output.symlink_to(source)
                elif case == "receipt_parent_symlink":
                    alias = root / "receipt-parent"
                    alias.symlink_to(root, target_is_directory=True)
                    output = alias / "source.txt"
                elif case in ("source_symlink", "publisher_symlink"):
                    selected = source if case == "source_symlink" else tool / "publisher.py"
                    outside = Path(temporary) / "outside-sentinel"
                    outside.write_bytes(selected.read_bytes())
                    selected.unlink()
                    selected.symlink_to(outside)
                elif case == "publisher_modified":
                    (tool / "publisher.py").write_text(
                        "from pathlib import Path\nPath("
                        + repr(str(marker))
                        + ").write_text('executed')\n"
                    )
                elif case == "malformed_manifest":
                    staging.write_text('{"source_sentinel":true}\n')
                    output = staging
                elif case != "safe_output":
                    output = protected[case]
                before = {path: path.read_bytes() for path in protected.values()}
                links = {path: path.is_symlink() for path in protected.values()}
                module_spec = importlib.util.spec_from_file_location(
                    "metadata_verifier_fixture", helper
                )
                module = importlib.util.module_from_spec(module_spec)
                module_spec.loader.exec_module(module)
                argv = [
                    str(helper),
                    "--root",
                    str(root),
                    "--hub-revision",
                    "invalid",
                    "--receipt",
                    str(output),
                ]
                with (
                    patch.object(sys, "argv", argv),
                    patch.dict(sys.modules, {"publisher": publisher}),
                    patch.object(module, "HfApi") as api,
                    redirect_stdout(StringIO()),
                ):
                    self.assertEqual(module.main(), 1)
                api.assert_not_called()
                for path, original in before.items():
                    self.assertEqual(path.read_bytes(), original)
                    self.assertEqual(path.is_symlink(), links[path])
                if case == "safe_output":
                    self.assertEqual(
                        json.loads(output.read_text())["status"], "verification_failed"
                    )
                elif case in ("source_symlink", "publisher_symlink", "publisher_modified"):
                    self.assertFalse(output.exists())
                self.assertFalse(marker.exists())
                if case == "receipt_symlink":
                    self.assertTrue(output.is_symlink())


if __name__ == "__main__":
    unittest.main()
