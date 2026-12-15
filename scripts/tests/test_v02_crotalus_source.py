"""Invented rows test source identity, missingness and private output boundaries."""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import v02_crotalus_source as module


def encoded(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True) + "\n").encode()


def csv_bytes(rows: list[list[str]], delimiter: str = ",") -> bytes:
    stream = io.StringIO(newline="")
    csv.writer(stream, delimiter=delimiter, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode()


class SourceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.aliases = {"unpublished-alpha": "A007"}
        self.alias_review = {
            "schema_version": 1,
            "review_basis": "Invented fixture identity review",
            "associations": [
                {
                    "source": "unpublished-alpha",
                    "target": "A007",
                    "basis": "Invented explicit alias",
                }
            ],
        }
        self.peptides = [list(module.PEPTIDE_HEADER)]
        for original, geo in (("unpublished-alpha", "north"), ("B020", "south"), ("C003", "east")):
            self.peptides.extend([["ignored"] * 13 + [original, geo] for _ in range(2)])
        self.crosswalk = [list(module.UPPER_HEADER), list(module.LOWER_HEADER)]
        self.metadata = [list(module.SELECTED_METADATA)]
        assay_specs = (
            ("TRANSCRIPTOMIC", "RNA-Seq", "PolyA", "single", "PACBIO_SMRT", "vg_RNA", "vg_ISO"),
            ("TRANSCRIPTOMIC", "RNA-Seq", "PolyA", "paired", "ILLUMINA", "vg_RNA", "vg_PE"),
            (
                "GENOMIC",
                "Targeted-Capture",
                "Hybrid Selection",
                "single",
                "PACBIO_SMRT",
                "bd_DNA",
                "dv_DNA",
            ),
            (
                "GENOMIC",
                "Targeted-Capture",
                "Hybrid Selection",
                "single",
                "PACBIO_SMRT",
                "bd_DNA",
                "io_DNA",
            ),
        )
        for animal, (specimen, geo, present) in enumerate(
            (("A007", "north", (0, 1, 2, 3)), ("B020", "south", (1, 2, 3)), ("C003", "east", ()))
        ):
            runs = [""] * 4
            for column in present:
                source, strategy, selection, layout, platform, sample, library = assay_specs[column]
                run = f"SRR{900001 + 4 * animal + column}"
                runs[column] = run
                self.metadata.append(
                    [
                        run,
                        module.STUDY,
                        module.BIOPROJECT,
                        f"SAMN{800001 + 2 * animal + (column >= 2)}",
                        f"atx{specimen}{sample}",
                        f"atx{specimen}{library}",
                        strategy,
                        source,
                        selection,
                        layout,
                        platform,
                        "Illumina HiSeq 2500"
                        if column == 1
                        else ("Sequel" if column == 0 else "Sequel II"),
                        "new",
                    ]
                )
            self.crosswalk.append([geo, specimen, *runs])

    def raws(self) -> dict[str, bytes]:
        return {
            "peptides": csv_bytes(self.peptides, "\t"),
            "crosswalk": csv_bytes(self.crosswalk),
            "submission": csv_bytes(self.metadata),
        }

    def pin(self, name: str, raw: bytes) -> dict[str, object]:
        (self.root / name).write_bytes(raw)
        return {"file": name, "size_bytes": len(raw), "sha256": module.digest(raw)}

    def fixture_contract(self) -> dict[str, object]:
        sources: list[dict[str, object]] = []
        for index, (role, raw) in enumerate(self.raws().items(), 1):
            name = role + ".txt"
            provider = {
                "id": index,
                "version": 1,
                "doi": f"10.6084/m9.figshare.{index}.v1",
                "license": {"value": None, "name": None, "url": None},
                "files": [
                    {
                        "id": index + 100,
                        "name": name,
                        "size": len(raw),
                        "download_url": f"https://ndownloader.figshare.com/files/{index + 100}",
                        "computed_md5": hashlib.md5(raw, usedforsecurity=False).hexdigest(),
                    }
                ],
            }
            sources.append(
                {
                    "role": role,
                    "article_id": index,
                    "file_id": index + 100,
                    "raw": self.pin(name, raw),
                    "provider_metadata": self.pin(role + ".json", encoded(provider)),
                }
            )
        return {
            "schema_version": 1,
            "source_id": module.SOURCE_ID,
            "article_doi": module.DOI,
            "bioproject": module.BIOPROJECT,
            "study": module.STUDY,
            "sources": sources,
            "aliases": self.pin("aliases.private.json", encoded(self.alias_review)),
        }

    def execute(self, contract: object) -> tuple[module.Record, module.Record]:
        raw = encoded(contract)
        path = self.root / "contract.json"
        path.write_bytes(raw)
        return module.qualify(path, module.digest(raw), self.root)

    def test_cardinality_unknowns_and_explicit_alias(self) -> None:
        counts, records = module.build(self.raws(), self.aliases)
        self.assertEqual(
            {
                k: counts[k]
                for k in (
                    "source_specimen_labels",
                    "unique_runs",
                    "unique_biosamples",
                    "known_assay_slots",
                    "unknown_assay_slots",
                    "peptide_rows",
                )
            },
            {
                "source_specimen_labels": 3,
                "unique_runs": 7,
                "unique_biosamples": 4,
                "known_assay_slots": 7,
                "unknown_assay_slots": 5,
                "peptide_rows": 6,
            },
        )
        self.assertEqual(counts["known_slots_by_assay"], [1, 2, 2, 2])
        self.assertEqual(counts["source_labels_without_sequencing_accession"], 1)
        self.assertIsNone(counts["independent_animal_count"])
        self.assertEqual(records[0]["peptide_specimen_id"], "unpublished-alpha")
        for assay in records[-1]["assays"]:
            self.assertIsNone(assay["accession"])
            self.assertIsNone(assay["metadata"])
            self.assertEqual(assay["state"], "source_not_supplied_unknown")
        first, second = records[0]["assays"][0]["metadata"], records[0]["assays"][1]["metadata"]
        assert first is not None and second is not None
        self.assertEqual(first["biosample_accession"], second["biosample_accession"])

    def test_permutations_preserve_cardinalities(self) -> None:
        expected, _ = module.build(self.raws(), self.aliases)
        self.peptides[1:] = reversed(self.peptides[1:])
        self.crosswalk[2:] = reversed(self.crosswalk[2:])
        self.metadata[1:] = reversed(self.metadata[1:])
        self.assertEqual(module.build(self.raws(), self.aliases)[0], expected)

    def test_run_membership_assay_and_biosample_fail_closed(self) -> None:
        cases = [
            ("accession", "SRR999999"),
            ("accession", " SRR900001"),
            ("study", "SRP2"),
            ("bioproject_accession", "PRJNA2"),
            ("biosample_accession", "0"),
            ("sample_name", "atxB020vg_RNA"),
            ("library_ID", "atxA007vg_PE"),
            ("library_source", "GENOMIC"),
            ("library_strategy", "OTHER"),
            ("library_selection", "Hybrid Selection"),
            ("library_layout", "paired"),
            ("platform", "ILLUMINA"),
        ]
        original = copy.deepcopy(self.metadata)
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.metadata = copy.deepcopy(original)
                self.metadata[1][self.metadata[0].index(field)] = value
                with self.assertRaises(ValueError):
                    module.build(self.raws(), self.aliases)
        for row in (3, 5):
            self.metadata = copy.deepcopy(original)
            self.metadata[row][3] = original[1][3]
            with self.assertRaises(ValueError):
                module.build(self.raws(), self.aliases)
        self.metadata = original + [original[1]]
        with self.assertRaises(ValueError):
            module.build(self.raws(), self.aliases)

    def test_crosswalk_conflicts_and_no_automatic_normalization(self) -> None:
        original = copy.deepcopy(self.crosswalk)
        for row, column, value in (
            (2, 0, "other"),
            (2, 1, "A7"),
            (2, 2, "0"),
            (3, 1, "A007"),
            (3, 2, original[2][2]),
            (2, 0, " north"),
        ):
            self.crosswalk = copy.deepcopy(original)
            self.crosswalk[row][column] = value
            with self.subTest(row=row, column=column), self.assertRaises(ValueError):
                module.build(self.raws(), self.aliases)
        self.crosswalk = original
        for aliases in ({}, {**self.aliases, "unused": "NEW"}):
            with self.assertRaises(ValueError):
                module.build(self.raws(), aliases)
        self.peptides.append(["ignored"] * 13 + ["A007", "north"])
        with self.assertRaises(ValueError):
            module.build(self.raws(), self.aliases)

    def test_incomplete_or_ambiguous_tables(self) -> None:
        good = self.raws()
        for role, raw in (
            ("peptides", b""),
            ("peptides", csv_bytes(self.peptides[:1], "\t")),
            ("crosswalk", b"wrong,header\na,b\n"),
            ("submission", csv_bytes([self.metadata[0] + ["accession"], self.metadata[1] + ["x"]])),
            ("submission", csv_bytes([self.metadata[0], self.metadata[1][:-1]])),
            ("submission", csv_bytes(self.metadata[1:])),
        ):
            with self.subTest(role=role), self.assertRaises(ValueError):
                module.build({**good, role: raw}, self.aliases)
        self.peptides.append(["ignored"] * 13 + ["unknown", "north"])
        with self.assertRaises(ValueError):
            module.build(self.raws(), self.aliases)

    def test_private_rows_excluded_from_aggregate(self) -> None:
        summary, private = self.execute(self.fixture_contract())
        self.assertNotIn(b"unpublished-alpha", encoded(summary))
        self.assertNotIn(b"SRR900001", encoded(summary))
        self.assertIn(b"unpublished-alpha", encoded(private))
        self.assertFalse(summary["analysis_admitted"])
        self.assertEqual(summary["clinical_pairs_added"], 0)

    def test_each_pinned_input_rejects_changed_bytes(self) -> None:
        for name in (
            "peptides.txt",
            "crosswalk.txt",
            "submission.txt",
            "peptides.json",
            "crosswalk.json",
            "submission.json",
            "aliases.private.json",
        ):
            contract = self.fixture_contract()
            path = self.root / name
            path.write_bytes(path.read_bytes() + b" ")
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.execute(contract)
        contract = self.fixture_contract()
        raw = encoded(contract)
        path = self.root / "contract.json"
        path.write_bytes(raw)
        with self.assertRaises(ValueError):
            module.qualify(path, "0" * 64, self.root)

    def test_provider_identity_and_license_evidence(self) -> None:
        contract = self.fixture_contract()
        source = module.record(module.items(contract["sources"])[0])
        raw = (self.root / "peptides.txt").read_bytes()
        provider = module.json_source((self.root / "peptides.json").read_bytes())
        for field, value in (
            ("id", True),
            ("id", 2),
            ("version", True),
            ("version", 2),
            ("doi", "wrong"),
            ("files", []),
            ("files", [None]),
            ("license", {"name": "CC0", "value": 1, "url": "source"}),
        ):
            changed = {**provider, field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.provider_identity(source, raw, encoded(changed))
        for field, value in (
            ("id", True),
            ("id", 102),
            ("name", "other"),
            ("size", True),
            ("size", 1),
            ("download_url", "https://invalid.example/file"),
            ("computed_md5", "0" * 32),
        ):
            changed = copy.deepcopy(provider)
            file = module.record(module.items(changed["files"])[0])
            file[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.provider_identity(source, raw, encoded(changed))
        for field, value in (("article_id", True), ("file_id", 0), ("article_id", "1")):
            with self.assertRaises(ValueError):
                module.provider_identity({**source, field: value}, raw, encoded(provider))
        with self.assertRaises(ValueError):
            module.provider_identity(source, raw, b'{"id":1,"id":1}')

    def test_alias_schema_and_collisions(self) -> None:
        valid = {"source": "alpha", "target": "A", "basis": "Explicit review"}
        for associations in (
            [valid, valid],
            [valid, {**valid, "source": "beta"}],
            [valid, {"source": "A", "target": "C", "basis": "Chained"}],
            [{**valid, "target": "alpha"}],
            [{**valid, "source": " alpha"}],
            [{**valid, "target": " A"}],
            [{**valid, "basis": ""}],
            [None],
        ):
            with self.subTest(associations=associations), self.assertRaises(ValueError):
                module.reviewed_aliases(
                    encoded({**self.alias_review, "associations": associations})
                )
        for schema in (True, 2, [], None):
            with self.assertRaises(ValueError):
                module.reviewed_aliases(encoded({**self.alias_review, "schema_version": schema}))
        self.assertEqual(
            module.reviewed_aliases(encoded({**self.alias_review, "associations": []}))[0], {}
        )

    def test_contract_shape_roles_and_source_size(self) -> None:
        contract = self.fixture_contract()
        for field, value in (
            ("schema_version", True),
            ("schema_version", []),
            ("source_id", "other"),
            ("article_doi", "other"),
            ("bioproject", "other"),
            ("study", "other"),
            ("sources", []),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.execute({**contract, field: value})
        sources = module.items(contract["sources"])
        for values in ([sources[0], sources[0]], [{**module.record(sources[0]), "role": "other"}]):
            with self.assertRaises(ValueError):
                self.execute({**contract, "sources": values})
        source = module.record(sources[0])
        pin = module.record(source["raw"])
        for field, value in (
            ("file", "../escape"),
            ("file", "a\\b"),
            ("file", "."),
            ("size_bytes", True),
            ("size_bytes", -1),
            ("size_bytes", module.MAX_BYTES + 1),
            ("size_bytes", 1),
            ("sha256", "wrong"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                module.pinned(self.root, {**pin, field: value})

    def test_source_links_missing_files_and_empty_sources_rejected(self) -> None:
        with self.assertRaises(ValueError):
            module.checked_bytes(self.root / "missing", "0" * 64)
        empty = self.root / "empty"
        empty.touch()
        with self.assertRaises(ValueError):
            module.checked_bytes(empty, module.digest(b""))
        source = self.root / "real"
        source.write_bytes(b"x")
        link = self.root / "link"
        link.symlink_to(source)
        with self.assertRaises(ValueError):
            module.checked_bytes(link, module.digest(b"x"))
        folder_link = self.root / "folder-link"
        folder_link.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            module.checked_bytes(folder_link / "real", module.digest(b"x"))

    def test_output_rejection_precedes_input_processing(self) -> None:
        existing = self.root / "exists"
        existing.mkdir()
        for output in (
            existing,
            self.root / "missing-parent" / "out",
            module.ROOT / "private-output",
        ):
            with patch.object(module, "qualify") as qualify, self.assertRaises(ValueError):
                module.run(self.root / "unused", "0" * 64, self.root, output)
            qualify.assert_not_called()
        link = self.root / "output-link"
        link.symlink_to(existing, target_is_directory=True)
        with self.assertRaises(ValueError):
            module.fresh_private_directory(link / "out")

    def test_completed_private_output_and_cli_do_not_print_rows(self) -> None:
        # Suppress ResourceWarnings that may be emitted during garbage collection
        # of HTTP response objects (e.g., from urllib in other test modules).
        # These are not actionable test failures.
        warnings.filterwarnings("ignore", category=ResourceWarning)
        contract = self.fixture_contract()
        raw = encoded(contract)
        path = self.root / "contract.json"
        path.write_bytes(raw)
        output = self.root / "result"
        argv = [
            "qualify",
            "--contract",
            str(path),
            "--contract-sha256",
            module.digest(raw),
            "--source-dir",
            str(self.root),
            "--output",
            str(output),
        ]
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.object(sys, "argv", argv),
            patch.object(sys, "stdout", stdout),
            patch.object(sys, "stderr", stderr),
        ):
            self.assertEqual(module.main(), 0)
        self.assertEqual(stderr.getvalue(), "")
        receipt = json.loads(stdout.getvalue())
        self.assertFalse(receipt["analysis_admitted"])
        self.assertFalse(receipt["publication_performed"])
        self.assertNotIn("unpublished-alpha", stdout.getvalue())
        for row in receipt["outputs"]:
            data = (output / row["file"]).read_bytes()
            self.assertEqual(module.digest(data), row["sha256"])
            self.assertEqual(len(data), row["size_bytes"])
        before = {p.name: p.read_bytes() for p in output.iterdir()}
        with (
            patch.object(sys, "argv", argv),
            patch.object(sys, "stdout", io.StringIO()),
            patch.object(sys, "stderr", stderr),
        ):
            self.assertEqual(module.main(), 2)
        self.assertNotIn("unpublished-alpha", stderr.getvalue())
        self.assertNotIn(str(self.root), stderr.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_late_output_failure_has_no_completion_receipt(self) -> None:
        contract = self.fixture_contract()
        raw = encoded(contract)
        path = self.root / "contract.json"
        path.write_bytes(raw)
        output = self.root / "partial"
        with (
            patch.object(Path, "chmod", side_effect=OSError("invented filesystem failure")),
            self.assertRaises(OSError),
        ):
            module.run(path, module.digest(raw), self.root, output)
        self.assertFalse((output / "execution-receipt.json").exists())

    def test_receipt_finalization_failure_has_no_completed_receipt(self) -> None:
        contract = self.fixture_contract()
        raw = encoded(contract)
        path = self.root / "contract.json"
        path.write_bytes(raw)
        original_chmod = Path.chmod

        def receipt_chmod_failure(target: Path, mode: int) -> None:
            if target.name == "execution-receipt.pending":
                raise OSError("Invented final receipt permission failure")
            original_chmod(target, mode)

        for name, method, replacement in (
            ("permission-failure", "chmod", receipt_chmod_failure),
            ("rename-failure", "rename", OSError("Invented final rename failure")),
        ):
            output = self.root / name
            options = (
                {"side_effect": replacement}
                if isinstance(replacement, OSError)
                else {"new": replacement}
            )
            with patch.object(Path, method, **options), self.assertRaises(OSError):
                module.run(path, module.digest(raw), self.root, output)
            self.assertFalse((output / "execution-receipt.json").exists())


if __name__ == "__main__":
    unittest.main()
