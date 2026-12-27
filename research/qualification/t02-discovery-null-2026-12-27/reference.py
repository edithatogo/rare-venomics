"""Independent numerical comparison of the saved complete-null counts.

Optional diagnostic. Uses NumPy and SciPy only here. No production functions.
The Gaussian generator and the prespecified assumptions are shared.
"""

from __future__ import annotations

import hashlib
import json
import random
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy import stats
from scipy.linalg import toeplitz

N = 4096
STABLE = (0.55, 0.2)
PROFILES = {
    "independent": ((0.0, 0.0), (0.0, 0.0)),
    "stable": (STABLE, STABLE),
    "one_sided": (STABLE, STABLE),
    "statistic_only": (STABLE, STABLE),
    "drift": ((0.15, 0.05), (0.75, 0.35)),
}


def sample(generator, rho, size):
    """Use matrix factors for the two correlation structures."""
    ar, icc = rho
    probes = generator[:, :20].reshape(N, 4, 5)
    z = probes @ np.linalg.cholesky(toeplitz(ar ** np.arange(5))).T
    # Two extra draws for the held region precede the gene vectors.
    data = generator[:, 22:].reshape(N, size, 32)
    groups = data[:, :, :20].reshape(N, size, 4, 5)
    genes = np.sqrt(icc) * groups[..., :1] + np.sqrt(1 - icc) * groups[..., 1:]
    return z, np.concatenate((genes.reshape(N, size, 16), data[:, :, 20:]), axis=2)


def normalize(x):
    x = x - x.mean(axis=-1, keepdims=True)
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def estimate(z, genes, fallback, hold):
    # The two-probe region is held for testing. Its adjacent pair still enters
    # the runner's discovery correlation estimator.
    lag = [
        normalize(np.column_stack((x.reshape(N, -1), hold[:, i])))
        for i, x in enumerate((z[:, :, :-1], z[:, :, 1:]))
    ]
    ar = np.sum(lag[0] * lag[1], axis=1)
    if fallback:
        g = genes[:, 0, :16].reshape(N, 4, 4)
        within = g.var(axis=2, ddof=1).mean(axis=1)
        between = 4 * g.mean(axis=2).var(axis=1, ddof=1)
        icc = (between - within) / (between + 3 * within)
    else:
        residuals = normalize(genes[:, 1:, :16].transpose(0, 2, 1)).reshape(N, 4, 4, 16)
        matrices = residuals @ residuals.transpose(0, 1, 3, 2)
        icc = (matrices.sum(axis=(1, 2, 3)) - 16) / 48
    return np.clip(ar, 0, 0.99), np.clip(icc, 0, 0.99)


def probabilities(z, genes, correlation, one_sided):
    ar, icc = (np.broadcast_to(x, (N, 1)) if np.isscalar(x) else x[:, None] for x in correlation)
    p = stats.norm.sf(z) if one_sided else 2 * stats.norm.sf(abs(z))
    # Four off-diagonals, with 4, 3, 2, 1 entries above the diagonal.
    lag = ar ** np.arange(1, 5)
    cov = np.polyval([0.027, 0.710, 3.263, 0], lag)
    scale = 1 + np.sum(cov * np.arange(4, 0, -1), axis=1, keepdims=True) / 10
    brown = stats.gamma.sf(-np.log(p).sum(axis=2), a=5 / scale, scale=scale)
    t = np.empty_like(brown)
    for j in range(4):
        selected = np.arange(28) // 4 == j
        x, y = genes[:, 0, selected], genes[:, 0, ~selected]
        ss = 3 * x.var(axis=1, ddof=1) / (1 - icc[:, 0]) + 23 * y.var(axis=1, ddof=1)
        variance = ss / 26 * ((1 + 3 * icc[:, 0]) / 4 + 1 / 24)
        t[:, j] = (x.mean(axis=1) - y.mean(axis=1)) / np.sqrt(variance)
    return {"regions": brown, "pathways": 2 * stats.t.sf(abs(t), df=26)}, np.sign(t)


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer count")
    return value


def require_count(item):
    if count(item["pairs"]) != N:
        raise ValueError("Incorrect pair denominator")


def check_event(summary, events):
    require_count(summary)
    k = int(events.sum())
    if (count(summary["events"]), summary["proportion"]) != (k, k / N):
        raise ValueError("Incorrect independent pair count")
    expected = stats.binomtest(k, N).proportion_ci(method="wilson")
    np.testing.assert_allclose(summary["wilson_95"], list(expected), atol=1e-12, rtol=0)


def check_result(result, left, right):
    flags = {}
    for side, (values, _) in zip(("discovery", "replication"), (left, right), strict=True):
        for kind, p in values.items():
            # Assign the hold probability one only within this reference calculation.
            full = np.column_stack((p, np.ones(N)))
            q = stats.false_discovery_control(full, axis=1, method="bh")[:, :4]
            raw, adjusted = p < 0.05, q < 0.05
            flags[side, kind] = raw, adjusted
            record = result[f"{side}_{kind}"]
            actual = [count(record[k]) for k in ("planned", "tested", "held", "raw", "adjusted")]
            if actual != [5 * N, 4 * N, N, raw.sum(), adjusted.sum()]:
                raise ValueError("Inconsistent single-cohort count")
            check_event(record["any_adjusted"], adjusted.any(axis=1))
    for kind in ("regions", "pathways"):
        record = result["joint_" + kind]
        for i, key in enumerate(("nominal", "bh")):
            joint = flags["discovery", kind][i] & flags["replication", kind][i]
            if kind == "pathways":
                joint &= left[1] * right[1] > 0
            if count(record[key]) != joint.sum():
                raise ValueError("Inconsistent joint count")
            check_event(record["any_" + key], joint.any(axis=1))
    return {k: flags["replication", k][1].any(axis=1) for k in ("regions", "pathways")}


def check_source(data):
    root = Path(__file__).resolve().parents[3]
    paths = (
        "research/qualification/t02-discovery-null-2026-12-27/design.md",
        "scripts/tests/t02_discovery_null.py",
        "scripts/t02_regional_pathway_runner.py",
        "scripts/t02_regional_pathway_inference.py",
        "scripts/t02_dmr_pathway_harness.py",
    )
    if data["source_sha256"] != {
        p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths
    }:
        raise ValueError("Restore the exact recorded sources before numerical comparison")
    if (
        data["scope"] != "synthetic_complete_null"
        or data["alpha"] != 0.05
        or data["independent_uniform_reference"] != 0.04
        or count(data["schema_version"]) != 1
        or any(
            data[k] is not False
            for k in ("real_clinical_data", "scientific_admission", "promotes_t02_results")
        )
    ):
        raise ValueError("Unexpected scope or admission")


def compare(data):
    check_source(data)
    if (
        count(data["seed"]) != 20261227
        or count(data["pairs_per_row"]) != N
        or data["full_design"] is not True
    ):
        raise ValueError("Unexpected design")
    if [s["scenario"]["name"] for s in data["rows"]] != list(PROFILES):
        raise ValueError("Missing scenario")
    gen = random.Random(20261227)
    u = np.fromiter((gen.gauss(0, 1) for _ in range(N * 620)), dtype=float).reshape(N, 620)
    for row in data["rows"]:
        name = row["scenario"]["name"]
        a, b = PROFILES[name]
        scenario = row["scenario"]
        if (
            tuple(scenario["discovery"]) != a
            or tuple(scenario["replication"]) != b
            or scenario["two_sided"] is not (name != "one_sided")
            or scenario["residuals"] is not (name != "statistic_only")
            or row["estimator"]
            != (
                "discovery_pathway_stat_icc"
                if name == "statistic_only"
                else "discovery_pathway_residual_pairwise_pearson"
            )
        ):
            raise ValueError("Unexpected scenario")
        discovery = sample(u[:, :566], a, 17)
        replication = sample(u[:, 566:], b, 1)
        hold = u[:, 20:22] @ np.linalg.cholesky(toeplitz([1.0, a[0]])).T
        fitted = estimate(*discovery, name == "statistic_only", hold)
        for key, x in zip(("ar1", "set_correlation"), fitted, strict=True):
            obs = row["discovery_estimates"][key]
            require_count(obs)
            np.testing.assert_allclose(obs["mean"], x.mean(), atol=1e-12, rtol=0)
            if (count(obs["at_zero"]), count(obs["at_ceiling"])) != (
                (x == 0).sum(),
                (x == 0.99).sum(),
            ):
                raise ValueError("Incorrect correlation boundary count")
        params = {"discovery_estimate": (fitted, fitted), "generating": (a, b)}
        if name == "drift":
            params["discovery_generating"] = a, a
        if set(params) != set(row["results"]):
            raise ValueError("Incomplete setting coverage")
        events = {}
        for label, (d, r) in params.items():
            left = probabilities(*discovery, d, name == "one_sided")
            right = probabilities(*replication, r, name == "one_sided")
            events[label] = check_result(row["results"][label], left, right)
        expected = [(x, y, k) for x, y in combinations(params, 2) for k in ("regions", "pathways")]
        for item, keys in zip(row["replication_any_adjusted_contrasts"], expected, strict=True):
            first, second, k = keys
            require_count(item)
            if (item["first"], item["second"], item["family"]) != keys:
                raise ValueError("Incorrect pairing")
            diff = events[first][k].astype(float) - events[second][k]
            if (count(item["first_only"]), count(item["second_only"])) != (
                (diff > 0).sum(),
                (diff < 0).sum(),
            ):
                raise ValueError("Incorrect discordant counts")
            np.testing.assert_allclose(
                [item["difference"], item["paired_mcse"]],
                [diff.mean(), diff.std(ddof=1) / np.sqrt(N)],
                atol=1e-12,
                rtol=0,
            )
        print(name, len(params), "settings checked")


if __name__ == "__main__":
    compare(json.loads(Path(__file__).with_name("synthetic.json").read_bytes()))
