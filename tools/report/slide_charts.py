"""Charts for the viva slides, drawn from reports/ (run by build_slides.js; or: python tools/report/slide_charts.py).

Pictures, not PowerPoint charts, so they look the same in PowerPoint, Keynote, Google Slides and the Mac's preview.
"""
import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/slides_assets"
GREEN, AMBER, SAGE, GREY, INK, MUTED = "#2F6B3A", "#C77D02", "#9DB89A", "#9AA39C", "#1B2A1F", "#5F6F62"
plt.rcParams.update({"font.size": 12, "axes.edgecolor": "#C9D3CB", "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})
EPOCH = re.compile(r"^epoch (\d+)/\d+ loss=[\d.]+ lab=([\d.]+) field=([\d.]+) other=([\d.]+) accuracy=[\d.]+ "
                   r"score=([\d.]+) minutes=([\d.]+)")


def read(name):
    return json.loads((ROOT / name).read_text())


def save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=200)
    plt.close(fig)


def sources():
    data = read("reports/dataset_summary.json")["by_source_split"]
    rows = [("PlantVillage", "plantvillage", "lab"), ("PlantWild", "plantwild", "field"), ("PLDD-UP", "pldd_up", "field"),
            ("Imagenette", "imagenette", "not a plant"), ("PlantDoc", "plantdoc", "field"),
            ("Tomato-Village", "tomato_village", "field"), ("Peru", "peru", "test only")]
    colour = {"lab": GREEN, "field": SAGE, "not a plant": GREY, "test only": AMBER}
    totals = [sum(v for k, v in data.items() if k.startswith(key + "/")) for _, key, _ in rows]
    fig, ax = plt.subplots(figsize=(6.0, 3.9))
    bars = ax.barh([r[0] for r in rows], totals, color=[colour[r[2]] for r in rows])
    ax.invert_yaxis()
    ax.bar_label(bars, labels=[f"{t:,}" for t in totals], padding=4, color=INK, fontsize=11)
    ax.set_xlim(0, max(totals) * 1.18)
    ax.xaxis.set_visible(False)
    ax.spines[["bottom"]].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=12, labelcolor=INK)
    for kind, c in colour.items():
        ax.bar(0, 0, color=c, label=kind)
    ax.legend(frameon=False, loc="lower right", fontsize=11)
    save(fig, "chart_sources.png")


def pilot():
    runs, name = {}, None
    for line in (ROOT / "reports/pilot.log").read_text().splitlines():
        start = re.match(r"^pilot_(\w+):", line)
        if start:
            name = start.group(1)
        m = EPOCH.match(line)
        if m and name:
            runs[name] = [float(m.group(i)) for i in (2, 3, 4, 5)]
    models = [("convnext_tiny", "ConvNeXt-Tiny", GREEN), ("efficientnet_b3", "EfficientNet-B3*", AMBER),
              ("dinov2_small", "DINOv2-Small", SAGE)]
    groups = ["Lab F1", "Field F1", "Not-supported\nF1", "Validation\nscore"]
    fig, ax = plt.subplots(figsize=(6.0, 3.9))
    width = 0.26
    for i, (key, label, c) in enumerate(models):
        xs = [g + (i - 1) * width for g in range(len(groups))]
        bars = ax.bar(xs, runs[key], width, color=c, label=label)
        ax.bar_label(bars, labels=[f"{v:.2f}" for v in runs[key]], padding=2, fontsize=8.5, color=INK)
    ax.set_xticks(range(len(groups)), groups, fontsize=11, color=INK)
    ax.set_ylim(0, 1.08)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color="#E3E9E5", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, fontsize=11)
    save(fig, "chart_pilot.png")


def training():
    run = [EPOCH.match(line) for line in (ROOT / "reports/training_convnext_tiny.log").read_text().splitlines()]
    run = [m for m in run if m]
    epochs = [int(m.group(1)) for m in run]
    best = max(run, key=lambda m: float(m.group(5)))
    fig, ax = plt.subplots(figsize=(6.0, 3.9))
    for i, label, c in ((2, "Lab F1", GREEN), (4, "Not-supported F1", SAGE), (3, "Field F1", AMBER)):
        ax.plot(epochs, [float(m.group(i)) for m in run], color=c, linewidth=2.5, marker="o", markersize=5, label=label)
    ax.axvline(int(best.group(1)), color=MUTED, linestyle="--", linewidth=1)
    ax.text(int(best.group(1)) + 0.15, 0.53, f"best: epoch {best.group(1)}", color=MUTED, fontsize=10)
    ax.set_xticks(epochs)
    ax.set_xlabel("Epoch")
    ax.set_ylim(0.5, 1.0)
    ax.grid(axis="y", color="#E3E9E5", linewidth=0.8)
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(0.02, 0.6), fontsize=11)
    save(fig, "chart_training.png")


def results():
    sets = read("reports/convnext_tiny/metrics.json")["sets"]
    rows = [("Lab", "lab"), ("PlantDoc", "field_plantdoc"), ("PlantWild", "field_plantwild"), ("PLDD-UP", "field_pldd_up"),
            ("Tomato-\nVillage", "field_tomato_village"), ("Peru\n(unseen)", "unseen_source_peru")]
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    width = 0.38
    for i, (key, label, c) in enumerate((("accuracy", "Accuracy, all photos", GREEN),
                                         ("accuracy_when_answered", "Accuracy when answered", AMBER))):
        values = [sets[k][key] for _, k in rows]
        bars = ax.bar([g + (i - 0.5) * width for g in range(len(rows))], values, width, color=c, label=label)
        ax.bar_label(bars, labels=[f"{v:.0%}" for v in values], padding=2, fontsize=9.5, color=INK)
    ax.set_xticks(range(len(rows)), [r[0] for r in rows], fontsize=11, color=INK)
    ax.set_ylim(0, 1.1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color="#E3E9E5", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=11)
    save(fig, "chart_results.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for draw in (sources, pilot, training, results):
        draw()
    print("charts written to", OUT.relative_to(ROOT))
