"""Network-free Cellosaurus projected TSV contract tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cellosaurus_reference import parse_record

HEADER = "id\tac\tacas\tox\thi\tca\tko\tdt\tprob\tcaution\n"


def record(name="Fixture ASAH1 partial KO", ac="CVCL_AAAA", aliases="CVCL_AAAA"):
    return (
        HEADER
        + f"{name}\t{ac}\t{aliases}\tNCBI_TaxID=9606; ! Homo sapiens (Human)"
        + "\tCVCL_BBBB ! Fixture parent\tCancer cell line"
        + "\tMethod=CRISPR/Cas9; HGNC; HGNC:735; ASAH1."
        + "\tVersion=2\t\t\n"
    )


class ReferenceContract(unittest.TestCase):
    def test_exact_primary_and_declared_relationships(self):
        result = parse_record(record(), "CVCL_AAAA", ["ASAH1"])
        self.assertEqual(result["primary_accession"], "CVCL_AAAA")
        self.assertEqual(result["identity_relation"], "primary")
        self.assertEqual(result["parent_accessions"], ["CVCL_BBBB"])
        self.assertEqual(result["taxon_ids"], ["9606"])
        self.assertEqual(result["knockout_gene_labels"], ["ASAH1"])
        self.assertEqual(result["perturbation_name_signal"], "partial_KO")
        self.assertEqual(result["gene_signal_relation"], "concordant")
        self.assertFalse(result["scientific_admission"])

    def test_explicit_secondary_accession_and_unreported_gene(self):
        result = parse_record(record(aliases="CVCL_AAAA; CVCL_CCCC"), "CVCL_CCCC", [])
        self.assertEqual(result["identity_relation"], "secondary")
        self.assertEqual(result["gene_signal_relation"], "workbook_gene_unreported")

    def test_mismatch_and_invalid_projection_fail_closed(self):
        for value in (
            record(ac="CVCL_CCCC", aliases="CVCL_CCCC"),
            record() + record().splitlines()[1] + "\n",
            record().replace("id\tac", "id\tid"),
            record().replace("CVCL_BBBB", "unknown parent"),
            "<html>unavailable</html>",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_record(value, "CVCL_AAAA", ["ASAH1"])

    def test_gene_discordance_and_control_label_not_inferred(self):
        result = parse_record(record(), "CVCL_AAAA", ["NPC1"])
        self.assertEqual(result["gene_signal_relation"], "discordant_or_incomplete")
        data = record(name="Fixture parent").replace(
            "Method=CRISPR/Cas9; HGNC; HGNC:735; ASAH1.", ""
        )
        result = parse_record(data, "CVCL_AAAA", ["ASAH1"])
        self.assertEqual(result["perturbation_name_signal"], "unreported")
        self.assertEqual(result["gene_signal_relation"], "registry_gene_unreported")
        self.assertFalse(result["scientific_admission"])


if __name__ == "__main__":
    unittest.main()
