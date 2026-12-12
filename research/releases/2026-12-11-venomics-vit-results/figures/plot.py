"""Plot every executed aggregate feature; do not refit or select features."""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LogNorm


HERE = Path(__file__).resolve().parent
RELEASE = HERE.parent
SOURCE_SHA256 = "a8880524e1ab82aa7c47324e62f8702307be7a2b4c531a33b429b9403480c9a1"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    source = RELEASE / "payloads/feature-response.csv.gz"
    raw = gzip.decompress(source.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == SOURCE_SHA256
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    assert len(rows) == len({row["feature_key"] for row in rows}) == 18487
    means = np.array([float(row["mean"]) for row in rows])
    shifts = np.array([float(row["loo_max_absolute_shift"]) for row in rows])
    assert np.isfinite(means).all() and np.isfinite(shifts).all()
    assert (shifts >= 0).all()
    receipt = json.loads((RELEASE / "payloads/receipt.json").read_text())
    assert receipt["results"]["eligible_features"] == len(rows)

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "svg.hashsalt": "venomics-vit-complete-family-20261211",
    })
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.6))
    fig.subplots_adjust(left=0.075, right=0.96, bottom=0.23, top=0.78, wspace=0.32)
    fig.suptitle("Whole-blood expression during venom immunotherapy", fontsize=16, y=0.965)
    fig.text(0.5, 0.895, "11 complete participants · all 18,487 deposited features · descriptive benchmark",
             ha="center", fontsize=11, color="#475569")

    counts, edges, _ = axes[0].hist(means, bins=64, color="#247BA0", edgecolor="white", linewidth=0.4)
    assert int(counts.sum()) == len(rows)
    axes[0].axvline(0, color="#1f2937", linewidth=1)
    axes[0].set_title("A. Complete distribution of average differences", loc="left", fontsize=11)
    axes[0].set_xlabel("Mean paired difference (12 months minus prior; log2-RMA)")
    axes[0].set_ylabel("Features")
    axes[0].grid(axis="y", alpha=0.18)
    axes[0].set_axisbelow(True)

    hexes = axes[1].hexbin(np.abs(means), shifts, gridsize=45, mincnt=1,
                          cmap="viridis", norm=LogNorm(), linewidths=0.1)
    assert int(hexes.get_array().sum()) == len(rows)
    axes[1].set_title("B. Dependence on one participant", loc="left", fontsize=11)
    axes[1].set_xlabel("Absolute mean paired difference (log2-RMA)")
    axes[1].set_ylabel("Largest mean shift after omitting one person (log2-RMA)")
    bar = fig.colorbar(hexes, ax=axes[1], pad=0.025, shrink=0.88)
    bar.set_label("Features per bin (log colour scale)")

    fig.text(0.075, 0.11,
             "Every feature is included in both panels; axes retain the full observed ranges. "
             "No top-gene selection or effect threshold is applied.", fontsize=9, color="#475569")
    fig.text(0.075, 0.065,
             "Omission sensitivity is not a confidence interval. These measurements do not estimate "
             "clinical efficacy, causation or natural envenomation injury.", fontsize=9, color="#475569")
    outputs = []
    for extension in ("png", "svg"):
        path = HERE / f"summary.{extension}"
        metadata = {"Date": None} if extension == "svg" else {}
        fig.savefig(path, dpi=180, facecolor="white", metadata=metadata)
        outputs.append({"file": path.name, "bytes": path.stat().st_size, "sha256": digest(path)})
    plt.close(fig)
    provenance = {
        "schema_version": 1,
        "purpose": "Presentation of the complete executed aggregate family; no new effect calculation or selection",
        "source_csv_sha256": SOURCE_SHA256,
        "source_gzip_sha256": digest(source),
        "receipt_sha256": digest(RELEASE / "payloads/receipt.json"),
        "plot_script_sha256": digest(Path(__file__)),
        "features_in_each_panel": len(rows),
        "histogram_bins": 64,
        "histogram_count_sum": int(counts.sum()),
        "hexbin_grid_size": 45,
        "hexbin_count_sum": int(hexes.get_array().sum()),
        "axis_truncation": False,
        "matplotlib_version": matplotlib.__version__,
        "numpy_version": np.__version__,
        "outputs": outputs,
    }
    (HERE / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(json.dumps(provenance))


if __name__ == "__main__":
    main()
