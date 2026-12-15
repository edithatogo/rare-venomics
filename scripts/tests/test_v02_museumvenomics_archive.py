"""Invented archives test bounded identity inspection without quantitative interpretation."""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import platform
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v02_museumvenomics_archive as module

POISON = "UNINTERPRETED_QUANTITY_NOT_A_NUMBER"


def csv_bytes(header: list[str], rows: list[list[str]]) -> bytes:
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows([header, *rows])
    return stream.getvalue().encode()


def pin(raw: bytes) -> module.Pin:
    return (
        len(raw),
        hashlib.sha256(raw).hexdigest(),
        hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest(),
    )


def archived(
    contents: dict[str, bytes],
    *,
    extra: str | zipfile.ZipInfo | None = None,
    compression: int = zipfile.ZIP_DEFLATED,
    directory_data: bytes = b"",
) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=compression) as archive:
        archive.writestr(module.PREFIX, directory_data)
        for name, raw in contents.items():
            archive.writestr(module.PREFIX + name, raw)
        if extra is not None:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                archive.writestr(extra, "extra")
    return stream.getvalue()


def specimen(identifier: str, form: str = "FrozenEthanolGland") -> module.Row:
    return {
        "Sample": "iBAQ " + identifier,
        "D.E.Venom.Collection.Number": "collection " + identifier,
        "Family": "Fictionidae",
        "Genus": "Imaginary",
        "Species": "alpha",
        "Species2": "Imaginary alpha",
        "Form_short": form,
    }


class ArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.omitted = [
            *(f"DEVC_{number}" for number in range(901, 908)),
            "DEVC_908_g",
            "DEVC_909_g",
        ]
        self.retained = ["DEVC_908_v", "DEVC_909_v"]
        self.summary = [
            specimen("DEVC_501", "MilkedVenom"),
            specimen("DEVC_502", "PreservedFixedGland"),
            *(specimen(identifier) for identifier in self.retained),
            {
                **specimen("DEVC_503", "MilkedVenom"),
                "Genus": "Pretend",
                "Species": "beta",
                "Species2": "Pretend beta",
            },
            {
                **specimen("DEVC_504", "PreservedFixedGland"),
                "Genus": "Pretend",
                "Species": "beta",
                "Species2": "Pretend beta",
            },
        ]
        common = [*self.summary[:4], *(specimen(identifier) for identifier in self.omitted)]
        self.mass = [
            {
                "Fasta headers": row["Sample"],
                "D E Venom Collection Number": row["D.E.Venom.Collection.Number"],
                **{field: row[field] for field in module.COMMON_FIELDS},
            }
            for row in common
        ]
        self.literature = [
            {
                **specimen("unused"),
                "Sample": label,
                "D.E.Venom.Collection.Number": reference,
                "Form_short": "PublishedProteome",
                "Reference": reference,
                "DOI": "https://doi.invalid/invented",
            }
            for label, reference in (
                ("Invented 2020", "Invented 2020"),
                ("Profile A", "Repeated 2021"),
                ("Profile B", "Repeated 2021"),
            )
        ]
        self.code = (
            "same_specimen_pairs <- data.frame(\n"
            '  Species = c("Imaginary alpha", "Pretend beta"),\n'
            '  Venom = c("DEVC_501", "DEVC_503"),\n'
            '  Gland = c("DEVC_502", "DEVC_504")\n)\n'
            'age_excluded_glands <- c("DEVC_502")\n'
            'excluded_published_pca <- c("Invented 2020")\n'
        )
        self.readme = (
            "Nine samples that failed quality control are not included: "
            + ", ".join(self.omitted)
            + ", gland tissue whose alternative was analysed instead ("
            + ", ".join(self.retained)
            + ").\n\n### Next section\n"
        )
        self.contents = self.source_contents()
        self.pins = {name: pin(raw) for name, raw in self.contents.items()}
        self.raw = archived(self.contents)
        self.archive = self.root / "invented.zip"
        self.archive.write_bytes(self.raw)

    def source_contents(self) -> dict[str, bytes]:
        contents: dict[str, bytes] = {
            ".gitattributes": b"invented metadata\n",
            "LICENSE": b"invented licence fixture\n",
            module.TREE: b"\xff\x00OPAQUE_TREE_MUST_NOT_BE_DECODED",
            module.CODE: self.code.encode(),
            "README.md": self.readme.encode(),
        }
        for name, records in (
            (module.SUMMARY, self.summary),
            (module.LITERATURE, self.literature),
            (module.MASSSPEC, self.mass),
        ):
            fields = module.FIELDS[name]
            rows = [[row[field] for field in fields] + [POISON] for row in records]
            if name == module.MASSSPEC:
                rows = [
                    [label, *(["ANNOTATION_POISON"] * (len(fields) - 1)), POISON]
                    for label in module.ANNOTATIONS
                ] + rows
            contents[name] = csv_bytes([*fields, "Synthetic quantitative column"], rows)
        return contents

    def fixture_pins(self):
        return patch.multiple(
            module,
            MEMBER_PINS=self.pins,
            ARCHIVE_BYTES=len(self.raw),
            ARCHIVE_SHA256=hashlib.sha256(self.raw).hexdigest(),
            ARCHIVE_MD5=hashlib.md5(self.raw, usedforsecurity=False).hexdigest(),
        )

    def test_complete_receipt_is_small_metadata_and_actual_code_bound(self) -> None:
        with self.fixture_pins():
            result = module.qualify(self.archive)
        self.assertEqual(result["archive"]["regular_files"], 8)
        self.assertEqual(result["archive"]["crc_all_regular_files"], "passed")
        mass = result["tables"][module.MASSSPEC]
        self.assertEqual(
            (
                mass["data_rows_including_annotations"],
                mass["annotation_rows"],
                mass["sample_or_profile_rows"],
            ),
            (20, 7, 13),
        )
        self.assertEqual(result["summary_massspec_join"]["shared_labels"], 4)
        self.assertEqual(result["summary_massspec_join"]["massspec_only_labels"], 9)
        self.assertEqual(result["summary_massspec_join"]["summary_only_labels"], 2)
        self.assertIs(
            result["summary_massspec_join"]["complete_massspec_only_set_equals_readme_omissions"],
            True,
        )
        self.assertIs(
            result["summary_massspec_join"][
                "complete_summary_only_set_equals_absent_declared_pair_members"
            ],
            True,
        )
        self.assertEqual(result["exclusions"]["readme_omitted_ids"], self.omitted)
        self.assertEqual(result["exclusions"]["age_excluded_ids_still_in_summary"], 1)
        self.assertEqual(result["exclusions"]["pca_excluded_profiles_still_in_literature"], 1)
        self.assertEqual(
            result["tables"][module.LITERATURE]["reference_label_counts"][
                "repeated_literal_groups"
            ],
            1,
        )
        self.assertIs(
            result["tables"][module.LITERATURE]["all_collection_labels_equal_reference_literals"],
            True,
        )
        encoded = json.dumps(result)
        for forbidden in (POISON, "ANNOTATION_POISON", "OPAQUE_TREE", "DEVC_601_summary"):
            self.assertNotIn(forbidden, encoded)
        self.assertIsNone(result["physical_animal_count"])
        for key in (
            "analysis_admitted",
            "biological_analysis_performed",
            "author_code_executed",
            "publication_performed",
        ):
            self.assertIs(result[key], False)
        self.assertEqual(result["execution"]["python"], platform.python_version())
        self.assertEqual(
            result["execution"]["script_sha256"],
            hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),
        )
        for name, digest in result["execution"]["helper_sha256"].items():
            self.assertEqual(
                digest, hashlib.sha256((module.ROOT / "scripts" / name).read_bytes()).hexdigest()
            )

    def test_archive_checksum_size_and_provider_md5_fail_closed(self) -> None:
        for key, value in (
            ("ARCHIVE_SHA256", "0" * 64),
            ("ARCHIVE_BYTES", len(self.raw) + 1),
            ("ARCHIVE_MD5", "0" * 32),
        ):
            with self.subTest(key=key), self.fixture_pins(), patch.object(module, key, value):
                with self.assertRaises(ValueError):
                    module.qualify(self.archive)

    def test_unsafe_duplicate_or_unexpected_member(self) -> None:
        for name in (
            "../escape",
            "/absolute",
            module.PREFIX + "a/../b",
            module.PREFIX + "a/./b",
            module.PREFIX + "a//b",
            module.PREFIX + "a\\b",
            "C:/absolute",
            module.PREFIX + "extra",
            module.PREFIX + "LICENSE",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                module.inspect_members(archived(self.contents, extra=name), self.pins)

    def test_member_type_encryption_compression_and_directory_guards(self) -> None:
        link = zipfile.ZipInfo(module.PREFIX + "link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaises(ValueError):
            module.inspect_members(archived(self.contents, extra=link), self.pins)
        encrypted = bytearray(self.raw)
        central = encrypted.index(b"PK\x01\x02")
        encrypted[central + 8] |= 1
        with self.assertRaises(ValueError):
            module.inspect_members(bytes(encrypted), self.pins)
        with self.assertRaises(ValueError):
            module.inspect_members(
                archived(self.contents, compression=zipfile.ZIP_BZIP2), self.pins
            )
        with self.assertRaises(ValueError):
            module.inspect_members(archived(self.contents, directory_data=b"not empty"), self.pins)

    def test_member_count_and_expansion_bounds_precede_reads(self) -> None:
        for key, value in (("MAX_MEMBERS", 1), ("MAX_MEMBER_BYTES", 1), ("MAX_EXPANDED_BYTES", 1)):
            with self.subTest(key=key), patch.object(module, key, value):
                with patch.object(zipfile.ZipFile, "open") as opened:
                    with self.assertRaises(ValueError):
                        module.inspect_members(self.raw, self.pins)
                    opened.assert_not_called()

    def test_missing_member_changed_member_identity_and_crc(self) -> None:
        contents = dict(self.contents)
        del contents["LICENSE"]
        with self.assertRaises(ValueError):
            module.inspect_members(archived(contents), self.pins)
        for field, value in ((0, 500), (1, "0" * 64), (2, "0" * 40)):
            pins = dict(self.pins)
            changed = list(pins["LICENSE"])
            changed[field] = value
            pins["LICENSE"] = tuple(changed)
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.inspect_members(self.raw, pins)
        damaged = bytearray(archived(self.contents, compression=zipfile.ZIP_STORED))
        index = damaged.index(b"invented licence fixture")
        damaged[index] ^= 1
        with self.assertRaises(zipfile.BadZipFile):
            module.inspect_members(bytes(damaged), self.pins)

    def test_csv_structure_rejects_invalid_inputs(self) -> None:
        source = self.contents[module.SUMMARY]
        rows = list(csv.reader(io.StringIO(source.decode())))
        cases = [
            b"",
            source.replace(b"Sample,", b"Missing,", 1),
            csv_bytes(rows[0], [rows[1][:-1]]),
            csv_bytes([*rows[0][:-1], "Sample"], rows[1:]),
            source + b'"unterminated',
            b"\xff,not utf8\n",
        ]
        for raw in cases:
            with self.subTest(raw=raw[:20]), self.assertRaises((ValueError, csv.Error)):
                module.metadata_table(raw, module.SUMMARY)

    def test_annotation_rows_and_exact_sample_prefix(self) -> None:
        source = list(csv.reader(io.StringIO(self.contents[module.MASSSPEC].decode())))
        for label, position in (("Protein", 2), ("iBAQX bad", 8), ("iBAQ ", 8), ("", 8)):
            changed = copy.deepcopy(source)
            changed[position][0] = label
            with self.subTest(label=label), self.assertRaises(ValueError):
                module.metadata_table(csv_bytes(changed[0], changed[1:]), module.MASSSPEC)
        with self.assertRaises(ValueError):
            module.metadata_table(csv_bytes(source[0], source[2:]), module.MASSSPEC)
        changed = copy.deepcopy(source)
        changed.append(changed[-1])
        with self.assertRaises(ValueError):
            module.metadata_table(csv_bytes(changed[0], changed[1:]), module.MASSSPEC)

    def test_literal_joins_preserve_suffixes_and_metadata_differences(self) -> None:
        mass = copy.deepcopy(self.mass)
        mass[0]["D E Venom Collection Number"] += " "
        mass[1]["Family"] = "fictionidae"
        result = module.compare_tables(self.summary, mass)
        self.assertEqual(len(result["shared_metadata_differences"]), 2)
        self.assertEqual(
            result["shared_metadata_differences"][0]["massspec_literal"],
            mass[0]["D E Venom Collection Number"],
        )
        mass[0]["Fasta headers"] += "_suffix"
        self.assertEqual(module.compare_tables(self.summary, mass)["shared_labels"], 3)
        self.summary[1]["D.E.Venom.Collection.Number"] = self.summary[0][
            "D.E.Venom.Collection.Number"
        ]
        raw = self.source_contents()[module.SUMMARY]
        _, counts = module.metadata_table(raw, module.SUMMARY)
        self.assertEqual(counts["collection_label_counts"]["repeated_literal_groups"], 1)
        with self.assertRaises(ValueError):
            module.compare_tables([*self.summary, self.summary[0]], mass)

    def test_complete_inventory_requires_sets_not_just_counts(self) -> None:
        pairs = module.code_pairs(self.code)
        mass = copy.deepcopy(self.mass)
        mass[4]["Fasta headers"] = "iBAQ UNDECLARED"
        with self.assertRaises(ValueError):
            module.verify_inventory(
                self.summary, mass, pairs, self.omitted[1:] + ["UNDECLARED_OTHER"]
            )
        with self.assertRaises(ValueError):
            module.verify_inventory(
                self.summary,
                [*self.mass, {**self.mass[0], "Fasta headers": "iBAQ UNDECLARED"}],
                pairs,
                self.omitted,
            )
        with self.assertRaises(ValueError):
            module.verify_inventory(
                [*self.summary, specimen("UNDECLARED")], self.mass, pairs, self.omitted
            )

    def test_aggregate_taxon_keys_and_literature_identity_are_literal(self) -> None:
        literature = copy.deepcopy(self.literature)
        literature[0]["Species2"] = "Imaginary alpha_A"
        literature[1]["Species2"] = "Imaginary alpha_B"
        counts = module.representation_counts(literature)
        self.assertEqual(counts["distinct_species2_literals"], 3)
        self.assertEqual(counts["distinct_genus_space_species_keys"], 1)
        self.assertEqual(counts["species2_vs_genus_space_species_mismatch_rows"], 2)
        self.assertEqual(module.representation_counts([])["rows"], 0)
        self.literature.append(self.literature[0])
        with self.assertRaises(ValueError):
            module.metadata_table(self.source_contents()[module.LITERATURE], module.LITERATURE)

    def test_pair_key_boundary_escaping_ambiguity_and_metadata(self) -> None:
        rows = [specimen("ID12"), specimen("ID120"), specimen("ID12_suffix2")]
        self.assertEqual(len(module.matching(rows, "ID12")), 2)
        self.assertEqual(len(module.matching([specimen("ID12_suffix")], "ID12_suffix")), 1)
        self.assertEqual(module.matching([specimen("ID12_suffix2")], "ID12_suffix"), [])
        self.assertEqual(len(module.matching([specimen("A[1]")], "A[1]")), 1)
        for bad in ("id12", "ID1", "other ID12"):
            self.assertEqual(module.matching(rows, bad), [])
        for identifier in ("ID12", "missing", ""):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                module.one_match(rows, identifier)
        for field, value in (
            ("Form_short", "milkedvenom"),
            ("Species2", "Imaginary Alpha"),
            ("Genus", "Imaginary "),
            ("Family", "Otheridae"),
        ):
            changed = copy.deepcopy(self.summary)
            changed[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.review_pairs(self.code, changed, self.mass)
        pair = module.review_pairs(self.code, self.summary, [])[0]
        self.assertEqual(pair["massspec_full_label_presence"], {"venom": False, "gland": False})

    def test_source_declarations_are_literal_and_unambiguous(self) -> None:
        for body in ("", '"same", "same"', 'system("command")', '"escaped\\n"'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                module.literal_vector(body)
        for code in ("", self.code + 'age_excluded_glands <- c("another")\n'):
            with self.assertRaises(ValueError):
                module.code_vector(code, "age_excluded_glands")
        for code in (
            "",
            self.code + self.code,
            self.code.replace("Species =", "Taxon ="),
            self.code.replace('"DEVC_501"', '"DEVC_501", "DEVC_503"'),
            self.code.replace('"DEVC_502"', '"DEVC_501"'),
        ):
            with self.subTest(code=code[:30]), self.assertRaises(ValueError):
                module.code_pairs(code)

    def test_scoped_exclusions_preserve_replacements_and_all_source_rows(self) -> None:
        result = module.review_exclusions(
            self.readme, self.code, self.summary, self.mass, self.literature
        )
        self.assertEqual(result["same_gland_replacements"][0]["omitted_id"], "DEVC_908_g")
        self.assertEqual(result["same_gland_replacements"][0]["retained_id"], "DEVC_908_v")
        self.assertEqual(
            result["readme_reason_groups"]["low_content_and_or_divergent_profile"],
            self.omitted[1:7],
        )
        self.assertIs(result["exclusions_applied_to_input_tables"], False)
        self.assertEqual((len(self.summary), len(self.literature)), (6, 3))
        for readme in (
            "",
            self.readme + self.readme,
            self.readme.replace("analysed instead (", "changed ("),
            self.readme.replace("DEVC_901, ", ""),
            self.readme.replace("DEVC_908_g", "DEVC_908_v"),
            self.readme.replace("DEVC_908_g", "DEVC_998"),
        ):
            with self.subTest(readme=readme[:20]), self.assertRaises(ValueError):
                module.readme_ids(readme)
        changes = [
            ([*self.summary, specimen(self.omitted[0])], self.literature),
            ([row for row in self.summary if row["Sample"] != "iBAQ DEVC_908_v"], self.literature),
            (self.summary, self.literature[1:]),
            (self.summary, [*self.literature, self.literature[0]]),
        ]
        for summary, literature in changes:
            with self.assertRaises(ValueError):
                module.review_exclusions(self.readme, self.code, summary, self.mass, literature)
        for index, field, value in ((2, "Species", "different"), (1, "Form_short", "MilkedVenom")):
            summary = copy.deepcopy(self.summary)
            summary[index][field] = value
            with self.assertRaises(ValueError):
                module.review_exclusions(
                    self.readme, self.code, summary, self.mass, self.literature
                )

    def test_cli_creates_exclusively_and_failures_leave_no_success_receipt(self) -> None:
        output = self.root / "output.json"
        args = ["--archive", str(self.archive), "--output", str(output)]
        with self.fixture_pins():
            self.assertEqual(module.main(args), 0)
            original = output.read_bytes()
            with patch("sys.stderr", new_callable=io.StringIO):
                self.assertEqual(module.main(args), 2)
            self.assertEqual(output.read_bytes(), original)
        failed = self.root / "failed.json"
        with patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(
                module.main(["--archive", str(self.archive), "--output", str(failed)]), 2
            )
        self.assertFalse(failed.exists())
        link = self.root / "linked.json"
        link.symlink_to(output)
        with patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(
                module.main(["--archive", str(self.archive), "--output", str(link)]), 2
            )
        result = subprocess.run(
            [
                sys.executable,
                module.__file__,
                "--archive",
                str(self.archive),
                "--output",
                str(failed),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("no completed receipt", result.stderr)
        self.assertFalse(failed.exists())


if __name__ == "__main__":
    unittest.main()
