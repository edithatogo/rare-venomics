"""Independent arithmetic and fail-closed cases for synthetic family receiving."""

import contextlib
import copy
import hashlib
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rare_disease_receiving as receiving
from named_artifact_receiving import FIT_FIELDS, INPUTS, OUTPUTS, STUDIES

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "research/qualification/rare-disease-foundations-2026-12-14"
NATIVE = REPO / "research/qualification/t07-synthetic-native-acceptance-2026-12-07/native-named"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keys(path, values):
    path.write_text("key\tvalue\n" + "".join(f"{key}\t{value}\n" for key, value in values.items()))


class SyntheticFamilyReceiving(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "native"
        self.root.mkdir()
        self.meta = {
            "genome_build": "synthetic-coordinate-build-v1",
            "scale": "M_log2_ratio",
            "contrast": "case_minus_control",
        }
        studies = []
        for study in STUDIES:
            subdir = self.root / study
            subdir.mkdir()
            for name in INPUTS:
                (subdir / name).write_text("synthetic-test-placeholder\n")
            (subdir / "samples.tsv").write_text(
                f"sample\tcase\n{study}-sample-0\t0\n{study}-sample-1\t1\n"
            )
            if study != "accepted":
                studies.append(
                    {
                        "role": study,
                        "study_id": study,
                        "control_group_id": study + "-controls",
                        **self.meta,
                        "units": [
                            {
                                "sample": f"{study}-sample-{i}",
                                "person": f"{study}-person-{i}",
                                "family": f"{study}-family-{i}",
                                "case": i,
                            }
                            for i in range(2)
                        ],
                    }
                )
        for name in OUTPUTS:
            (self.root / name).write_text("synthetic-test-placeholder\n")
        self.frozen = {f"r{i}": [f"r{i}-p{j}" for j in range(3)] for i in range(1, 4)}
        members = "region\tprobe\n"
        (self.root / "frozen-membership.tsv").write_text(
            members + "".join(f"{r}\t{p}\n" for r, ps in self.frozen.items() for p in ps)
        )
        (self.root / "common-region-members.tsv").write_text(
            members + "".join(f"{r}\t{p}\n" for r in ("r1", "r2") for p in self.frozen[r])
        )
        self.audit_header = (
            "region\tdiscovery_count\tcommon_count\tabsent_count\tconflicting_count\tstatus\n"
        )
        (self.root / "common-region-audit.tsv").write_text(
            self.audit_header
            + "r1\t3\t3\t0\t0\ttested\nr2\t3\t3\t0\t0\ttested\n"
            + "r3\t3\t0\t3\t0\tinsufficient_common\n"
        )
        self.fit_header = "\t".join(["id", *FIT_FIELDS]) + "\n"
        # Hand-chosen sufficient statistics: equal ordinary SEs with effects
        # 1 and 3 give FE mean 2, SE sqrt(1/2), Q=2 and DL/PM tau-squared=1.
        # Deliberately unequal moderated SEs expose accidental substitution.
        (self.root / "common-discovery-fit.tsv").write_text(
            self.fit_header
            + "r1\t1\t1\t2\t6\t9\t0.1\t0.2\t-9\t11\n"
            + "r2\t0\t2\t3\t6\t10\t1\t1\t-10\t10\n"
        )
        (self.root / "common-replication-fit.tsv").write_text(
            self.fit_header
            + "r1\t3\t1\t4\t6\t10\t0.2\t0.3\t-7\t13\n"
            + "r2\t0\t2\t3\t6\t10\t1\t1\t-10\t10\n"
        )
        self.contract = {
            "schema_version": 1,
            "scope": "synthetic_only",
            "scientific_admission": False,
            "clinical_inference": False,
            "n1_frozen": False,
            "native_summary_sha256": "",
            **self.meta,
            "meta_se_field": "ordinary_se",
            "covariance_assumption": "declared_zero_for_synthetic_fixture",
            "studies": studies,
            "region_family": [{"region": r, "probes": ps} for r, ps in self.frozen.items()],
            "region_inputs": [
                {
                    "region": r,
                    "status": "tested" if r != "r3" else "held",
                    "reason": None if r != "r3" else "insufficient_common",
                    "probe_ids": ps if r != "r3" else None,
                    "p_values": [math.exp(-1), math.exp(-2), 1] if r != "r3" else None,
                    "correlation_probe_ids": ps if r != "r3" else None,
                    "correlation": [[1, 0, 0], [0, 1, 0], [0, 0, 1]] if r != "r3" else None,
                }
                for r, ps in self.frozen.items()
            ],
            "gene_universe": ["a", "b", "c", "d"],
            "gene_statistics": {"genes": ["a", "b", "c", "d"], "values": [1, 3, -1, 1]},
            "pathway_family": [
                {"pathway": "pathway-test", "genes": ["a", "b"]},
                {"pathway": "pathway-held", "genes": ["b", "c"]},
            ],
            "pathway_inputs": [
                {
                    "pathway": "pathway-test",
                    "status": "tested",
                    "reason": None,
                    "mean_inter_gene_correlation": 0,
                },
                {
                    "pathway": "pathway-held",
                    "status": "held",
                    "reason": "correlation_missing",
                    "mean_inter_gene_correlation": None,
                },
            ],
        }
        self.repin()

    def repin(self):
        for study in STUDIES:
            subdir = self.root / study
            keys(
                subdir / "manifest.tsv",
                {
                    "scope": "synthetic_only",
                    "scale": "M_log2_ratio",
                    **{name: digest(subdir / name) for name in INPUTS},
                },
            )
        files = sorted(
            list(OUTPUTS) + [f"{s}/{n}" for s in STUDIES for n in (*INPUTS, "manifest.tsv")]
        )
        (self.root / "output-hashes.tsv").write_text(
            "path\tbytes\tsha256\n"
            + "".join(
                f"{name}\t{(self.root / name).stat().st_size}\t{digest(self.root / name)}\n"
                for name in files
            )
        )
        keys(
            self.root / "summary.tsv",
            {
                "scope": "synthetic_only",
                "status": "passed",
                "clinical_inference": "false",
                "scientific_admission": "false",
                "n1_frozen": "false",
                **{f"{s}_manifest_sha256": digest(self.root / s / "manifest.tsv") for s in STUDIES},
                "frozen_membership_sha256": digest(self.root / "frozen-membership.tsv"),
                "output_inventory_sha256": digest(self.root / "output-hashes.tsv"),
            },
        )
        self.pin = digest(self.root / "summary.tsv")
        self.contract["native_summary_sha256"] = self.pin

    def receive(self, contract=None):
        return receiving.receive(
            self.root, self.pin, contract if contract is not None else self.contract
        )

    def reject(self, mutate, message=None):
        changed = copy.deepcopy(self.contract)
        mutate(changed)
        with self.assertRaisesRegex(ValueError, message or ".+"):
            self.receive(changed)

    def test_independent_arithmetic_and_full_family_denominators(self):
        result = self.receive()
        meta = result["t03_synthetic_meta"]
        tested = meta["results"][0]
        full = tested["meta"]["full"]
        self.assertAlmostEqual(full["fixed_effect"]["estimate"], 2)
        self.assertAlmostEqual(full["fixed_effect"]["se"], math.sqrt(0.5))
        self.assertAlmostEqual(full["fixed_effect"]["p_value"], math.erfc(2))
        self.assertAlmostEqual(full["fixed_effect"]["q"], 2)
        for method in ("random_effects_dl", "random_effects_pm"):
            self.assertAlmostEqual(full[method]["tau_squared"], 1, places=10)
            self.assertAlmostEqual(full[method]["se"], 1, places=10)
        folds = tested["meta"]["folds"]
        self.assertEqual([fold["fixed_effect"]["estimate"] for fold in folds], [3, 1])
        self.assertIsNone(folds[0]["hksj_dl"])
        bh = meta["bh_full_family"]["fixed_effect"]
        self.assertEqual((bh["family_size"], bh["tested_count"], bh["missing_count"]), (3, 2, 1))
        self.assertAlmostEqual(bh["results"][0]["q_bh"], 3 * math.erfc(2))
        self.assertIsNone(bh["results"][2]["q_bh"])
        brown = result["t02_regions"]["results"][0]["brown"]
        self.assertAlmostEqual(brown["fisher_stat"], 6)
        self.assertAlmostEqual(brown["effective_df"], 6)
        self.assertAlmostEqual(brown["p_brown"], 8.5 * math.exp(-3))
        camera = result["t02_pathways"]["results"][0]["camera"]
        self.assertAlmostEqual(camera["t_camera"], math.sqrt(2))
        self.assertEqual(camera["df"], 2)
        self.assertAlmostEqual(camera["p_camera"], 1 - 1 / math.sqrt(2))
        path_bh = result["t02_pathways"]["bh_full_family"]
        self.assertEqual((path_bh["family_size"], path_bh["missing_count"]), (2, 1))
        self.assertAlmostEqual(path_bh["results"][0]["q_bh"], 2 * (1 - 1 / math.sqrt(2)))

    def test_retains_uncertainty_audit_and_non_admission(self):
        result = self.receive()
        self.assertEqual(result["scope"], receiving.SCOPE)
        for key in ("scientific_admission", "clinical_inference", "n1_frozen"):
            self.assertIs(result[key], False)
        self.assertEqual(result["biological_independence"], "not_established")
        self.assertEqual(result["native_receipt"]["independence"], "not_assessed")
        self.assertEqual(result["native_receipt"]["summary_sha256"], self.pin)
        rows = result["t03_synthetic_meta"]["results"]
        self.assertEqual([row["region"] for row in rows], ["r1", "r2", "r3"])
        source = rows[0]["source"]
        self.assertEqual(source["discovery"]["ordinary_se"], 1)
        self.assertEqual(source["discovery"]["moderated_se"], 2)
        self.assertEqual(source["replication"]["moderated_se"], 4)
        self.assertEqual(source["replication"]["moderated_df"], 10)
        self.assertIsNone(rows[2]["meta"])
        self.assertIsNone(rows[2]["source"]["discovery"])
        self.assertIsNone(rows[2]["source"]["common_probes"])
        self.assertEqual(rows[2]["source"]["absent_count"], 3)
        self.assertNotIn("p_value", rows[0]["meta"]["full"]["hksj_dl"])

    def test_all_held_family_is_valid_and_has_no_invented_statistics(self):
        (self.root / "common-region-members.tsv").write_text("region\tprobe\n")
        (self.root / "common-region-audit.tsv").write_text(
            self.audit_header
            + "".join(f"r{i}\t3\t0\t3\t0\tinsufficient_common\n" for i in range(1, 4))
        )
        for role in ("discovery", "replication"):
            (self.root / f"common-{role}-fit.tsv").write_text(self.fit_header)
        self.repin()
        for row in self.contract["region_inputs"]:
            row.update(
                status="held",
                reason="missing_values",
                probe_ids=None,
                p_values=None,
                correlation_probe_ids=None,
                correlation=None,
            )
        self.contract["gene_statistics"]["values"] = [None] * 4
        for row in self.contract["pathway_inputs"]:
            row.update(status="held", reason="missing_values", mean_inter_gene_correlation=None)
        result = self.receive()
        for key in ("t02_regions", "t02_pathways"):
            self.assertEqual(result[key]["bh_full_family"]["tested_count"], 0)
        for summary in result["t03_synthetic_meta"]["bh_full_family"].values():
            self.assertEqual((summary["family_size"], summary["missing_count"]), (3, 3))
        self.assertTrue(all(row["meta"] is None for row in result["t03_synthetic_meta"]["results"]))

    def test_source_identity_tamper_and_native_status_rejected(self):
        path = self.root / "common-discovery-fit.tsv"
        path.write_text(path.read_text().replace("r1\t1\t1", "r1\t2\t1"))
        with self.assertRaises(ValueError):
            self.receive()
        self.repin()
        self.receive()
        path = self.root / "common-region-audit.tsv"
        path.write_text(path.read_text().replace("insufficient_common", "tested"))
        self.repin()
        with self.assertRaises(ValueError):
            self.receive()

    def test_zero_ordinary_se_not_substituted_with_moderated(self):
        path = self.root / "common-discovery-fit.tsv"
        path.write_text(path.read_text().replace("r1\t1\t1\t2", "r1\t1\t0\t2"))
        self.repin()
        with self.assertRaisesRegex(ValueError, "positive"):
            self.receive()

    def test_contract_schema_scope_estimand_and_covariance_are_explicit(self):
        cases = {
            "schema_version": [True, 2, "1"],
            "scope": ["human", "synthetic"],
            "scientific_admission": [True, 0, "false"],
            "clinical_inference": [True],
            "n1_frozen": [True],
            "genome_build": ["", " unknown", None],
            "scale": ["beta", None],
            "contrast": ["control_minus_case"],
            "meta_se_field": ["moderated_se", None],
            "covariance_assumption": [None, "unknown", "estimated_zero", [[1, 0], [0, 1]]],
            "native_summary_sha256": ["0" * 64],
        }
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.reject(lambda spec, f=field, v=value: spec.update({f: v}))
        self.reject(lambda spec: spec.pop("studies"))
        self.reject(lambda spec: spec.update(extra=True))
        for invalid in ([], "contract", None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                receiving.receive(self.root, self.pin, invalid)

    def test_declared_shared_controls_studies_samples_people_and_families_rejected(self):
        for field in ("study_id", "control_group_id"):
            with self.subTest(field=field):
                self.reject(
                    lambda s, f=field: s["studies"][1].update({f: s["studies"][0][f]}), "shared"
                )
        for field in ("sample", "person", "family"):
            with self.subTest(field=field):
                self.reject(
                    lambda s, f=field: s["studies"][1]["units"][0].update(
                        {f: s["studies"][0]["units"][0][f]}
                    ),
                    "shared",
                )
        self.reject(
            lambda s: s["studies"][0]["units"][1].update(
                person=s["studies"][0]["units"][0]["person"]
            ),
            "shared",
        )

    def test_study_metadata_and_native_sample_alignment_rejected(self):
        self.reject(lambda s: s.update(studies=[]))
        self.reject(lambda s: s["studies"].append(s["studies"][0]))
        self.reject(lambda s: s["studies"][0].update(role="unbound"))
        for field in ("genome_build", "scale", "contrast"):
            self.reject(lambda s, f=field: s["studies"][0].update({f: "different"}))
        self.reject(lambda s: s["studies"][0]["units"].pop())
        self.reject(lambda s: s["studies"][0]["units"].reverse())
        self.reject(lambda s: s["studies"][0]["units"][0].update(sample="other"))
        for value in (True, "0", 2, None):
            self.reject(lambda s, v=value: s["studies"][0]["units"][0].update(case=v))
        self.reject(lambda s: s["studies"][0]["units"][0].update(case=1))
        path = self.root / "discovery/samples.tsv"
        for text in ("", "person\tcase\nx\t0\n", "sample\tcase\n"):
            path.write_text(text)
            self.repin()
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.receive()

    def test_family_definitions_and_rows_reject_missing_extra_duplicate_or_invalid(self):
        for family in ("region_family", "pathway_family"):
            self.reject(lambda s, f=family: s.update({f: []}))
            self.reject(lambda s, f=family: s[f].append(s[f][0]))
            self.reject(lambda s, f=family: s.update({f: "not a list"}))
        for family, member in (("region_family", "probes"), ("pathway_family", "genes")):
            for value in ([], [" "], ["x", "x"], [1], "x"):
                self.reject(lambda s, f=family, m=member, v=value: s[f][0].update({m: v}))
        for inputs in ("region_inputs", "pathway_inputs"):
            self.reject(lambda s, f=inputs: s[f].pop())
            self.reject(lambda s, f=inputs: s[f].append(s[f][0]))
            self.reject(lambda s, f=inputs: s[f][0].update(extra="unexpected"))
        self.reject(lambda s: s["region_inputs"][0].update(region="extra"))
        self.reject(lambda s: s["pathway_inputs"][0].update(pathway="extra"))

    def test_native_family_and_membership_must_match_frozen_contract(self):
        def remove_region(spec):
            spec["region_family"].pop()
            spec["region_inputs"].pop()

        self.reject(remove_region, "native regional family")

        def change_members(spec):
            spec["region_family"][2]["probes"][0] = "invented-substitution"

        self.reject(change_members, "native regional membership")

    def test_region_axes_missing_values_and_invalid_correlations_rejected(self):
        for field in ("probe_ids", "correlation_probe_ids"):
            self.reject(
                lambda s, f=field: s["region_inputs"][0].update({f: ["r1-p2", "r1-p1", "r1-p0"]})
            )
        for values in (
            [],
            [0.1],
            [0.1, None, 0.2],
            [0.1, 0, 0.2],
            [0.1, True, 0.2],
            [0.1, float("nan"), 0.2],
            [0.1, float("inf"), 0.2],
            [0.1, 10**400, 0.2],
            [0.1, "0.2", 0.2],
            [0.1, 1.1, 0.2],
        ):
            self.reject(lambda s, v=values: s["region_inputs"][0].update(p_values=v))
        for matrix in (
            None,
            [],
            [[1]],
            [[1, 0.2, 0], [0, 1, 0], [0, 0, 1]],
            [[1, 1, -1], [1, 1, 1], [-1, 1, 1]],
            [[1, 2, 0], [2, 1, 0], [0, 0, 1]],
            [[0, 0, 0], [0, 1, 0], [0, 0, 1]],
        ):
            self.reject(lambda s, v=matrix: s["region_inputs"][0].update(correlation=v))

    def test_held_and_tested_status_require_consistent_nulls_and_reasons(self):
        for name in ("region_inputs", "pathway_inputs"):
            self.reject(lambda s, n=name: s[n][0].update(status="skipped"))
            self.reject(lambda s, n=name: s[n][0].update(reason="selected_out"))
            self.reject(lambda s, n=name: s[n][-1].update(reason=None))
        self.reject(lambda s: s["region_inputs"][-1].update(p_values=[0, 0, 0]))
        self.reject(lambda s: s["pathway_inputs"][-1].update(mean_inter_gene_correlation=0))

    def test_frozen_pathway_universe_does_not_silently_drop_or_impute(self):
        for genes in (["unknown"], ["a", "b", "c", "d"], ["a", "a"]):
            self.reject(lambda s, v=genes: s["pathway_family"][0].update(genes=v))
        self.reject(lambda s: s["gene_statistics"].update(genes=["b", "a", "c", "d"]))
        self.reject(lambda s: s["gene_statistics"]["values"].pop())
        self.reject(lambda s: s["gene_statistics"]["values"].__setitem__(0, None), "missing gene")
        self.reject(lambda s: s["gene_statistics"]["values"].__setitem__(0, float("nan")))
        for value in (None, True, -1, 1.1, float("inf")):
            self.reject(
                lambda s, v=value: s["pathway_inputs"][0].update(mean_inter_gene_correlation=v)
            )
        self.reject(lambda s: s["gene_statistics"].update(values=[1e308, -1e308, 1e308, -1e308]))

    def test_underflow_overflow_and_nonfinite_method_outputs_reject_receipt(self):
        for side_effect in (OverflowError, ZeroDivisionError):
            with patch.object(receiving, "brown_region_test", side_effect=side_effect):
                with self.assertRaisesRegex(ValueError, "finite numerical range"):
                    self.receive()
        with patch.object(receiving, "brown_region_test", return_value={"p_brown": float("nan")}):
            with self.assertRaises(ValueError):
                self.receive()

    def test_cli_serialization_pin_hash_determinism_and_existing_output_protection(self):
        contract = self.directory / "contract.json"
        contract.write_text(json.dumps(self.contract))
        outputs = [self.directory / "new" / f"receipt-{i}.json" for i in range(2)]
        base = [
            "--native-root",
            str(self.root),
            "--summary-sha256",
            self.pin,
            "--contract",
            str(contract),
        ]
        for output in outputs:
            self.assertEqual(receiving.main([*base, "--output", str(output)]), 0)
        self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())
        result = json.loads(outputs[0].read_bytes())
        self.assertEqual(result["contract_sha256"], digest(contract))
        self.assertEqual(result["native_receipt"]["summary_sha256"], self.pin)
        previous = outputs[0].read_bytes()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
            receiving.main([*base, "--output", str(outputs[0])])
        self.assertEqual(failure.exception.code, 2)
        self.assertEqual(outputs[0].read_bytes(), previous)

    def test_cli_rejects_duplicate_nonfinite_invalid_json_and_bad_pin_without_output(self):
        contract = self.directory / "bad.json"
        output = self.directory / "receipt.json"
        arguments = [
            "--native-root",
            str(self.root),
            "--summary-sha256",
            self.pin,
            "--contract",
            str(contract),
            "--output",
            str(output),
        ]
        texts = [
            '{"scope":"synthetic_only","scope":"human"}',
            '{"value":NaN}',
            '{"value":Infinity}',
            '{"value":-Infinity}',
            "{invalid",
        ]
        for text in texts:
            contract.write_text(text)
            with (
                self.subTest(text=text),
                contextlib.redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                receiving.main(arguments)
            self.assertFalse(output.exists())
        contract.write_text(json.dumps(self.contract))
        arguments[3] = "0" * 64
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            receiving.main(arguments)
        self.assertFalse(output.exists())

    def test_committed_native_fixture_cli_end_to_end(self):
        contract = EVIDENCE / "statistical-fixture.json"
        frozen = "7bd44ba942a83f0a6af676cbf5f7b92684bb43134b5384e1baee64bfed101ec9"
        self.assertEqual(digest(contract), frozen)
        spec = json.loads(contract.read_text())
        output = self.directory / "committed-fixture-receipt.json"
        command = [
            sys.executable,
            str(REPO / "scripts/rare_disease_receiving.py"),
            "--native-root",
            str(NATIVE),
            "--summary-sha256",
            spec["native_summary_sha256"],
            "--contract",
            str(contract),
            "--output",
            str(output),
        ]
        completed = subprocess.run(command, text=True, capture_output=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(output.read_text())
        self.assertEqual(result["contract_sha256"], frozen)
        summary = result["t03_synthetic_meta"]["bh_full_family"]["fixed_effect"]
        self.assertEqual(
            (summary["family_size"], summary["tested_count"], summary["missing_count"]), (5, 2, 3)
        )
        self.assertEqual(result["t02_regions"]["bh_full_family"]["family_size"], 5)
        self.assertEqual(result["t02_pathways"]["bh_full_family"]["family_size"], 3)
        self.assertFalse(result["scientific_admission"])


if __name__ == "__main__":
    unittest.main()
