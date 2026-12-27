"""Test the synthetic diagnostic, including denominators and intentional falsifiers."""

from __future__ import annotations

import copy
import math
import random
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import t02_discovery_null as diagnostic  # noqa: E402


class DiscoveryNullTests(unittest.TestCase):
    def test_family_preserves_holds_and_ties(self):
        bh = diagnostic.harness.benjamini_hochberg
        record = bh([0.012, 0.044, 0.044, 0.8, None])
        self.assertEqual(
            diagnostic.check_family(record),
            dict(planned=5, tested=4, held=1, raw=3, adjusted=0, any_adjusted=0),
        )
        self.assertEqual(diagnostic.check_family(bh([0.003, 0.01, 0.6, 1.0, None]))["adjusted"], 2)
        for change in (
            lambda v: v.update(family_size=4),
            lambda v: v["results"].pop(),
            lambda v: v["results"][-1].update(q_bh=1.0),
            lambda v: v["results"][0].update(p_raw=math.nan),
            lambda v: v["results"][0].update(index=4),
            lambda v: v["results"][0].update(q_bh=0.048),
        ):
            altered = copy.deepcopy(record)
            change(altered)
            with self.assertRaises(ValueError):
                diagnostic.check_family(altered)

    def test_paired_uncertainty_uses_whole_simulations(self):
        empty = diagnostic.wilson(0, 5)
        full = diagnostic.wilson(5, 5)
        self.assertEqual(empty["wilson_95"][0], 0.0)
        self.assertEqual(full["wilson_95"][1], 1.0)
        self.assertAlmostEqual(empty["wilson_95"][1], 0.43448246478317476)
        self.assertAlmostEqual(diagnostic.paired(2, 1, 4)["paired_mcse"], math.sqrt(2.75 / 12))
        self.assertEqual(diagnostic.paired(2, 1, 4)["difference"], 0.25)
        self.assertEqual(diagnostic.paired(0, 0, 4)["paired_mcse"], 0.0)

    def test_same_draws_across_parameters_and_only_discovery_residuals(self):
        def pair(arm):
            rng = random.Random(diagnostic.SEED)
            return [diagnostic.draw(rng, arm, replication=r) for r in (False, True)]

        base, replicate = pair(diagnostic.GRID[1])
        one, _ = pair(diagnostic.GRID[2])
        fallback, other = pair(diagnostic.GRID[3])
        self.assertNotEqual(base["probes"][0]["effect"], replicate["probes"][0]["effect"])
        self.assertEqual(replicate, other)
        self.assertEqual(fallback["probes"], base["probes"])
        self.assertTrue(all(x["residuals"] is None for x in fallback["genes"] + replicate["genes"]))
        self.assertTrue(all(len(x["residuals"]) == 16 for x in base["genes"]))
        for a, b in zip(base["probes"], one["probes"], strict=True):
            self.assertEqual(a["effect"], b["effect"])
            self.assertAlmostEqual(a["pval"], 2 * min(b["pval"], 1 - b["pval"]))
        original = diagnostic.runner.freeze_discovery_config(base, diagnostic.PATHWAYS)
        snapshot = copy.deepcopy(original)
        altered = diagnostic.known(original, (0.75, 0.35))
        self.assertEqual(0.75, altered["regional"]["ar1_rho"])
        self.assertEqual(0.35, altered["pathway"]["mean_inter_gene_corr"])
        self.assertEqual(original, snapshot)

    def test_small_replay_cannot_receive_full_credit(self):
        a = diagnostic.report(6)
        self.assertEqual(a, diagnostic.report(6))
        for key in (
            "scientific_admission",
            "real_clinical_data",
            "promotes_t02_results",
            "full_design",
        ):
            self.assertIs(a[key], False)
        self.assertEqual([len(v["results"]) for v in a["rows"]], [2, 2, 2, 2, 3])
        for row in a["rows"]:
            for data in row["results"].values():
                for kind in ("regions", "pathways"):
                    for role in ("discovery", "replication"):
                        counts = data[f"{role}_{kind}"]
                        self.assertEqual((counts["tested"], counts["held"]), (24, 6))
                        self.assertEqual(counts["any_adjusted"]["pairs"], 6)
                    self.assertEqual(data["joint_" + kind]["any_bh"]["pairs"], 6)
        self.assertEqual(
            a["rows"][1]["results"]["generating"], a["rows"][3]["results"]["generating"]
        )
        for invalid in (1, True, 2.0, diagnostic.PAIRS + 1):
            with self.assertRaises(ValueError):
                diagnostic.report(invalid)
        with patch.object(diagnostic, "DESIGN_SHA256", "0" * 64), self.assertRaises(ValueError):
            diagnostic.report(2)

    def test_failed_grid_never_returns_a_partial_receipt(self):
        runner = diagnostic.runner
        freeze = runner.freeze_discovery_config
        transfer = runner.build_transfer_receipt

        def wrong_method(*args):
            return {**freeze(*args), "inter_gene_corr_estimation_method": "different"}

        with (
            patch.object(runner, "freeze_discovery_config", wrong_method),
            self.assertRaises(ValueError),
        ):
            diagnostic.report(2)
        for field in ("matched_tested_regions", "nominal_replicated_pathways"):

            def wrong_family(*args, field=field, **kwargs):
                result = transfer(*args, **kwargs)
                result["summary"][field] = 9
                return result

            with (
                patch.object(runner, "build_transfer_receipt", wrong_family),
                self.assertRaises(ValueError),
            ):
                diagnostic.report(2)
