"""Render the four complete reviewed aggregate panels; fit no new analyses."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter

INPUTS = {
    "v01/results.json": "9015d19bc0749ce5db4a02915fe3973ea16d481e4c46ae6b7304f58b49d6b4ec",
    "bothrops/results.json": "33d7aebf0033b94e9e4ed577907ad87da99b390a9fdac9ee7061da0081c3f7b1",
    "t06/receipt.json": "6e5188c0f711b57498333e1d034990e0c71e3685c8cc94a9132ec4d3c52ad9f6",
}
BLUE, GREEN, ORANGE, GREY = "#2166ac", "#00876c", "#df8a36", "#b7bfc9"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(repo_root, output_dir):
    payloads = repo_root / "research/releases/2026-12-11-venomics-first-results/payloads"
    data = {}
    for name, expected in INPUTS.items():
        source = payloads / name
        if digest(source) != expected:
            raise ValueError(f"Reviewed aggregate changed: {name}")
        data[name] = json.loads(source.read_text())
    clinical = data["v01/results.json"]["clinical"]
    bothrops = data["bothrops/results.json"]
    response = data["t06/receipt.json"]["results"]
    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.titlesize": 15,
            "axes.labelsize": 11,
            "xtick.labelsize": 10,
            "ytick.labelsize": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
            "svg.hashsalt": "venomics-first-results-2026-12-11",
        }
    )
    fig = plt.figure(figsize=(18, 16), facecolor="white")
    grid = fig.add_gridspec(
        2, 2, left=0.08, right=0.975, top=0.91, bottom=0.055, hspace=0.22, wspace=0.28
    )
    fig.suptitle("Rare venomics: first bounded analyses", fontsize=23, y=0.978)
    fig.text(
        0.5,
        0.946,
        "11 December 2026 · Complete frozen analysis families",
        ha="center",
        fontsize=14,
        color="#334155",
    )

    def panel(slot, title, caption):
        # Separate rows prevent legends, axis labels and captions from colliding.
        inner = grid[slot].subgridspec(4, 1, height_ratios=[10, 1.1, 1.1, 2.0], hspace=0.03)
        ax = fig.add_subplot(inner[0])
        ax.set_title(title, loc="left", pad=13)
        legend_ax = fig.add_subplot(inner[2])
        note_ax = fig.add_subplot(inner[3])
        legend_ax.axis("off")
        note_ax.axis("off")
        note_ax.text(
            0, 0.95, caption, va="top", ha="left", fontsize=10, linespacing=1.45, color="#334155"
        )
        return ax, legend_ax

    change = clinical["paired_evaluable_flag_count_change"]
    ax, _ = panel(
        0,
        "A  Clinical ascertainment | 116 patients",
        "Cells are patients; U = unassessable across the three markers.\n"
        f"{change['increased']}/{change['denominator']} paired-evaluable patients accumulate additional flags.\n"
        "FIB <1.5 g/L; INR >1.2; DD >1.0 µg/mL DDU.\n"
        "Longer ascertainment does not measure recovery or treatment effect.",
    )
    transition = clinical["composite_transition_all_patients"]
    counts = transition["counts"]
    assert len(counts) == 5 and all(len(row) == 5 for row in counts)
    assert sum(map(sum, counts)) == transition["denominator"] == 116
    ax.imshow(counts, cmap="Blues", vmin=0, vmax=max(map(max, counts)), aspect="auto")
    for y, row in enumerate(counts):
        for x, value in enumerate(row):
            ax.text(
                x,
                y,
                str(value),
                ha="center",
                va="center",
                fontsize=14,
                color="white" if value > 30 else "#26394d",
            )
    ax.set_xticks(range(5), ["0", "1", "2", "3", "U"])
    ax.set_yticks(range(5), ["0", "1", "2", "3", "U"])
    ax.set_xlabel("Flags recorded over the full admission", labelpad=8)
    ax.set_ylabel("Flags in the first 24 hours of admission")

    ax, legend_ax = panel(
        1,
        "B  Animal profiles | 14 culprit snakes",
        "Points: medians; bars: between-animal interquartile ranges.\n"
        "All 11 families; SVMP classes combined once; Control excluded.\n"
        "Both representations use the same 14 animals.\n"
        "Spectral shares are not venom mass fractions or delivered doses.",
    )
    for metric, color, offset, label in [
        ("total_spectra", BLUE, -0.13, "Total spectra"),
        ("exclusive_unique_spectra", GREEN, 0.13, "Exclusive unique spectra"),
    ]:
        rows = bothrops["animal"][metric]["primary_11_families"]["families"]
        assert len(rows) == 11
        ax.errorbar(
            [r["median"] for r in rows],
            [i + offset for i in range(11)],
            xerr=[[r["median"] - r["q1"] for r in rows], [r["q3"] - r["median"] for r in rows]],
            fmt="o",
            color=color,
            markersize=5,
            capsize=3,
            linewidth=1.8,
            label=label,
        )
    ax.set_yticks(range(11), [r["group"] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(-0.015, 0.55)
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xlabel("Share of normalised spectral signal", labelpad=8)
    legend_ax.legend(
        *ax.get_legend_handles_labels(), loc="center left", ncol=2, frameon=False, fontsize=10
    )

    joint = bothrops["joint"]["primary_complete_family"]
    ax, _ = panel(
        2,
        "C  Linked pilot | The same 14 snake–patient pairs",
        "Points: full-cohort association; bars: all 14 omission ranges.\n"
        "Ranges describe influence; they are not confidence intervals.\n"
        f"All 13 Holm-adjusted p-values ≥{min(r['holm_exact'] for r in joint):.3f}; no causal claim.\n"
        "Recorded unclottable blood is not an adjudicated VICC diagnosis.",
    )
    assert len(joint) == 13 and all(r["leave_one_pair"]["runs"] == 14 for r in joint)
    for i, row in enumerate(joint):
        influence = row["leave_one_pair"]["rank_biserial"]
        ax.hlines(i, influence["minimum"], influence["maximum"], color="#7b889c", lw=2.5)
        ax.plot(row["rank_biserial"], i, "o", color=BLUE, markersize=6)
    ax.axvline(0, color="#a7b2bf", linewidth=1)
    ax.set_yticks(range(13), [r["group"] for r in joint])
    ax.invert_yaxis()
    ax.set_xlim(-1, 1)
    ax.set_xticks([-1, -0.5, 0, 0.5, 1])
    ax.set_xlabel("Association with recorded unclottable blood (rank-biserial r)", labelpad=8)

    order = ["low_4", "high_4", "low_24", "high_24"]
    n = response["eligible_features"]
    rows = [response["contrasts"][key] for key in order]
    assert n == 15557 and all(row["features"] == n for row in rows)
    stable = [row["loo_sign_stable"] for row in rows]
    reversed_ = [row["loo_sign_reversal"] for row in rows]
    other = [n - a - b for a, b in zip(stable, reversed_, strict=True)]
    assert all(value >= 0 for value in other)
    ax, legend_ax = panel(
        3,
        "D  Response sensitivity | Four reported donors",
        "Four donor omissions per feature and contrast; 24 assays.\n"
        f"Other / near-zero features, top to bottom: {', '.join(map(str, other))}.\n"
        "Matched vehicle contrasts; culture and batch allocation unrecorded.\n"
        "Descriptive direction checks; no population significance test.",
    )
    left = [0.0] * 4
    handles = []
    for values, color, label in [
        (stable, BLUE, "Mean direction retained"),
        (reversed_, ORANGE, "Direction reversed"),
        (other, GREY, "Other / near zero"),
    ]:
        shares = [value / n for value in values]
        ax.barh(range(4), shares, left=left, color=color, height=0.62)
        for i, width in enumerate(shares):
            if width > 0.05:
                ax.text(
                    left[i] + width / 2,
                    i,
                    f"{width:.1%}",
                    ha="center",
                    va="center",
                    color="white" if color == BLUE else "#17212e",
                    fontsize=12,
                )
        left = [a + b for a, b in zip(left, shares, strict=True)]
        handles.append(Patch(color=color, label=label))
    ax.set_yticks(range(4), ["Low / 4 h", "High / 4 h", "Low / 24 h", "High / 24 h"])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xlabel(f"Proportion of all {n:,} eligible features", labelpad=8)
    legend_ax.legend(
        handles=handles, loc="center left", ncol=3, frameon=False, fontsize=10, columnspacing=1.6
    )
    fig.text(
        0.08,
        0.018,
        "Finite-source summaries only. Full results and source limitations accompany the release; "
        "no selected features, new tests or population inference.",
        fontsize=10,
        color="#475569",
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / "summary.png", dpi=180, facecolor="white")
    fig.savefig(output_dir / "summary.svg", facecolor="white", metadata={"Date": None})
    plt.close(fig)
    provenance = {
        "schema_version": 1,
        "purpose": "Presentation-only spacing repair of complete reviewed aggregate panels",
        "matplotlib": matplotlib.__version__,
        "python": platform.python_version(),
        "input_sha256": INPUTS,
        "script_sha256": digest(Path(__file__)),
        "panels": {
            "A": "All 25 transition cells, 116 patients",
            "B": "All 11 families in both representations, 14 animals",
            "C": "All 13 effects and 14-omission ranges per effect, same 14 pairs",
            "D": "All four contrasts, all 15557 eligible features; retained/reversed/other categories",
        },
        "intervals": "B: between-animal IQR. C: omission influence range, not confidence interval.",
        "layout": "Dedicated axis-label space, legend row and caption row in every panel; no legend covers a caption.",
        "statistical_reanalysis": False,
        "outputs": {
            name: {"bytes": (output_dir / name).stat().st_size, "sha256": digest(output_dir / name)}
            for name in ["summary.png", "summary.svg"]
        },
    }
    (output_dir / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    render(args.repo_root, args.output_dir)
