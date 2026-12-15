"""Step 3: measure a trained model on photos it never saw, and calibrate it.

  python -m agrisaarthi.evaluate models/efficientnet_b3.pt

1. Temperature scaling on the validation photos, so "90% sure" means right about 90% of the time.
2. The safety threshold is chosen from a risk-coverage curve on the field validation photos: the lowest
   confidence where at most `gate.target_risk` of the accepted answers are wrong.
3. Every test set is measured on its own: lab, each field source, the never-seen source (Peru),
   and the 16th answer ("not one of our 15") including crops never seen in training.
The temperature and threshold are written into the checkpoint, so the app uses them.
Results and figures go to reports/<model name>/.
"""
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import torch
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from torch.utils.data import DataLoader

from .config import CONFIG, path
from .datasets import CLASSES, OTHER, UNSEEN_CROPS
from .model import eval_transform, get_device, load_trained_model
from .train import Photos, read_manifest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, SOFT, GREEN, AMBER = "#16261c", "#55665b", "#17603a", "#b26b00"
KNOWN = len(CLASSES) - 1  # index of OTHER is the last


@torch.no_grad()
def logits_for(model, rows, device):
    loader = DataLoader(Photos(rows, eval_transform), 64, num_workers=CONFIG["train"]["workers"])
    out = []
    for images, _ in loader:
        with torch.autocast(device, enabled=device == "cuda"):
            out.append(model(images.to(device)).float().cpu())
    return torch.cat(out).numpy()


def softmax(z, t=1.0):
    z = z / t
    e = np.exp(z - z.max(1, keepdims=True))
    return e / e.sum(1, keepdims=True)


def fit_temperature(logits, truth):
    """The single number that best rescales the scores (lowest negative log-likelihood on validation)."""
    z, y = torch.tensor(logits), torch.tensor(truth)
    log_t = torch.zeros(1, requires_grad=True)
    optimizer = torch.optim.LBFGS([log_t], lr=0.1, max_iter=200)

    def step():
        optimizer.zero_grad()
        loss = torch.nn.functional.cross_entropy(z / log_t.exp(), y)
        loss.backward()
        return loss
    optimizer.step(step)
    return float(log_t.detach().exp())


def ece(prob, truth, bins=15):
    conf, correct = prob.max(1), prob.argmax(1) == truth
    which = np.minimum((conf * bins).astype(int), bins - 1)
    return float(sum(abs(conf[which == b].mean() - correct[which == b].mean()) * (which == b).sum()
                     for b in range(bins) if (which == b).any()) / len(truth))


def risk_coverage(prob, truth):
    """For every possible threshold: share of photos answered (coverage) and share of those that are wrong (risk)."""
    conf = prob.max(1)
    order = np.argsort(-conf)
    wrong = (prob.argmax(1) != truth)[order]
    n = np.arange(1, len(truth) + 1)
    return conf[order], n / len(truth), np.cumsum(wrong) / n


def choose_threshold(prob, truth, target):
    conf, _, risk = risk_coverage(prob, truth)
    ok = np.nonzero(risk <= target)[0]
    return float(conf[ok[-1]]) if len(ok) else 0.99


def measure(prob, truth, threshold):
    guess, conf = prob.argmax(1), prob.max(1)
    accepted = (conf >= threshold) & (guess != KNOWN)
    present = sorted(set(truth.tolist()))
    return {
        "photos": int(len(truth)),
        "accuracy": round(float((guess == truth).mean()), 4),
        "macro_f1": round(float(f1_score(truth, guess, labels=present, average="macro", zero_division=0)), 4),
        "ece": round(ece(prob, truth), 4),
        "nll": round(float(-np.log(prob[np.arange(len(truth)), truth] + 1e-12).mean()), 4),
        "answered_share": round(float(accepted.mean()), 4),
        "accuracy_when_answered": round(float((guess == truth)[accepted].mean()), 4) if accepted.any() else None,
        "wrong_but_answered": int(((guess != truth) & accepted).sum()),
    }


def short(label):
    if label == OTHER:
        return "Not supported"
    crop, disease = label.replace("Pepper,_bell", "Pepper").split("___")
    disease = disease.replace("Tomato_", "").replace("Spider_mites Two-spotted_spider_mite", "Spider mites")
    return f"{crop}: {disease.replace('_', ' ')}"


def draw_confusion(truth, guess, file, title):
    matrix = confusion_matrix(truth, guess, labels=range(len(CLASSES)))
    keep = [i for i in range(len(CLASSES)) if matrix[i].sum() or matrix[:, i].sum()]
    matrix = matrix[np.ix_(keep, keep)]
    share = matrix / np.maximum(matrix.sum(1, keepdims=True), 1)
    names = [short(CLASSES[i]) for i in keep]
    fig, ax = plt.subplots(figsize=(11, 9.5))
    ax.imshow(share, cmap="Greens", vmin=0, vmax=1)
    for i, j in zip(*np.nonzero(matrix)):
        ax.text(j, i, matrix[i, j], ha="center", va="center", fontsize=8, color="white" if share[i, j] > 0.5 else INK)
    ax.set_xticks(range(len(names)), names, rotation=45, ha="right")
    ax.set_yticks(range(len(names)), names)
    ax.set(xlabel="Predicted", ylabel="Correct answer", title=title)
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(file, dpi=160)
    plt.close(fig)


def draw_reliability(before, after, truth, file):
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    ax.plot([0, 1], [0, 1], color=SOFT, linewidth=1, linestyle="--")
    for prob, colour, label in ((before, AMBER, "before calibration"), (after, GREEN, "after calibration")):
        conf, correct = prob.max(1), prob.argmax(1) == truth
        which = np.minimum((conf * 15).astype(int), 14)
        pts = [(conf[which == b].mean(), correct[which == b].mean()) for b in range(15) if (which == b).sum() >= 10]
        ax.plot(*zip(*pts), color=colour, linewidth=2, marker="o", markersize=7, label=f"{label} (ECE {ece(prob, truth):.3f})")
    ax.set(xlim=(0, 1.02), ylim=(0, 1.04), xlabel="Model's confidence", ylabel="Share that was correct",
           title="Reliability on field test photos")
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e3e9e5", linewidth=0.8)
    fig.tight_layout()
    fig.savefig(file, dpi=160)
    plt.close(fig)


def draw_risk_coverage(curves, threshold, file):
    fig, ax = plt.subplots(figsize=(6.4, 5.2))
    for (name, (conf, coverage, risk)), colour in zip(curves.items(), (GREEN, AMBER, SOFT)):
        ax.plot(coverage, risk, color=colour, linewidth=2, label=name)
        at = np.searchsorted(-conf, -threshold, side="right") - 1
        if at >= 0:
            ax.plot(coverage[at], risk[at], "o", color=colour, markersize=7)
    ax.set(xlabel="Share of photos answered (coverage)", ylabel="Share of answers that are wrong (risk)",
           title=f"Risk-coverage (dots: threshold {threshold:.2f})", xlim=(0, 1.01), ylim=(0, None))
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e3e9e5", linewidth=0.8)
    fig.tight_layout()
    fig.savefig(file, dpi=160)
    plt.close(fig)


def main():
    checkpoint = sys.argv[1] if len(sys.argv) > 1 else CONFIG["model"]["checkpoint"]
    device = get_device()
    model, classes, _ = load_trained_model(device, checkpoint)
    assert classes == CLASSES, "model classes differ from the dataset's"
    reports = path("reports") / Path(checkpoint).stem
    reports.mkdir(parents=True, exist_ok=True)

    val = read_manifest("val")
    val_logits = logits_for(model, val, device)
    val_truth = np.array([CLASSES.index(r["label"]) for r in val])
    temperature = fit_temperature(val_logits, val_truth)
    field_val = np.array([r["domain"] == "field" and r["label"] != OTHER for r in val])  # the hard photos
    threshold = choose_threshold(softmax(val_logits, temperature)[field_val], val_truth[field_val],
                                 CONFIG["gate"]["target_risk"])

    test = read_manifest("test") + read_manifest("heldout")
    logits = logits_for(model, test, device)
    truth = np.array([CLASSES.index(r["label"]) for r in test])
    before, prob = softmax(logits), softmax(logits, temperature)
    sets = {
        "lab": lambda r: r["domain"] == "lab" and r["label"] != OTHER,
        "field_all": lambda r: r["domain"] == "field" and r["label"] != OTHER and r["split"] == "test",
        **{f"field_{s}": (lambda s: lambda r: r["source"] == s and r["label"] != OTHER and r["split"] == "test")(s)
           for s in sorted({r["source"] for r in test if r["domain"] == "field"})},
        "unseen_source_peru": lambda r: r["split"] == "heldout",
    }
    results = {"checkpoint": checkpoint, "temperature": round(temperature, 4), "threshold": round(threshold, 4),
               "target_risk": CONFIG["gate"]["target_risk"], "sets": {}}
    for name, keep in sets.items():
        idx = np.array([i for i, r in enumerate(test) if keep(r)], dtype=int)
        if len(idx):
            results["sets"][name] = measure(prob[idx], truth[idx], threshold)
            results["sets"][name]["ece_before_calibration"] = round(ece(before[idx], truth[idx]), 4)

    # The 16th answer: are photos that are not one of our 15 refused? (other crops, unseen crops, non-plants)
    other = np.array([i for i, r in enumerate(test) if r["label"] == OTHER])
    known = np.array([i for i, r in enumerate(test) if r["label"] != OTHER])
    refused = lambda i: (prob[i].argmax(1) == KNOWN) | (prob[i].max(1) < threshold)  # noqa: E731
    unseen = np.array([i for i in other if test[i]["source"] == "plantvillage"
                       and test[i]["file"].split("/")[-1].split("_")[0] in UNSEEN_CROPS])
    results["not_supported"] = {
        "photos": int(len(other)),
        "refused_share": round(float(refused(other).mean()), 4),
        "unseen_crops_refused_share": round(float(refused(unseen).mean()), 4) if len(unseen) else None,
        "auroc_other_vs_known": round(float(roc_auc_score(
            np.r_[np.ones(len(other)), np.zeros(len(known))], np.r_[prob[other, KNOWN], prob[known, KNOWN]])), 4),
        "known_photos_wrongly_refused_share": round(float(refused(known).mean()), 4),
    }
    (reports / "metrics.json").write_text(json.dumps(results, indent=2))

    field = np.array([i for i, r in enumerate(test) if r["domain"] == "field" and r["split"] == "test"])
    lab = np.array([i for i, r in enumerate(test) if r["domain"] == "lab" and r["label"] != OTHER])
    draw_confusion(truth[field], prob[field].argmax(1), reports / "confusion_field.png", "Field test photos")
    draw_confusion(truth[lab], prob[lab].argmax(1), reports / "confusion_lab.png", "Lab test photos")
    draw_reliability(before[field], prob[field], truth[field], reports / "reliability_field.png")
    draw_risk_coverage({"lab": risk_coverage(prob[lab], truth[lab]),
                        "field": risk_coverage(prob[field], truth[field])}, threshold, reports / "risk_coverage.png")

    saved = torch.load(path(checkpoint), map_location="cpu", weights_only=True)
    saved.update(temperature=temperature, threshold=threshold, test=results)
    torch.save(saved, path(checkpoint))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
