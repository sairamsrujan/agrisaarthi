"""Step 4: measure the trained model on the test photos it has never seen.

Saves the numbers and charts for the project report in reports/.
Run:  python -m agrisaarthi.evaluate lab    the model after lab photos only
      python -m agrisaarthi.evaluate        the final model
"""
import json

import matplotlib
import numpy as np
import torch
from sklearn.metrics import classification_report, confusion_matrix

from .config import CONFIG
from .model import eval_transform, get_device, load_trained_model, model_to_test
from .train import make_loader

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, SOFT, GREEN = "#16261c", "#55665b", "#17603a"


def short(label):
    """'Tomato___Early_blight' -> 'Tomato: Early blight'"""
    crop, disease = label.replace("Pepper,_bell", "Pepper").split("___")
    disease = disease.replace("Tomato_", "").replace("Spider_mites Two-spotted_spider_mite", "Spider mites")
    return f"{crop}: {disease.replace('_', ' ')}"


@torch.no_grad()
def get_probabilities(checkpoint):
    device = get_device()
    model, classes = load_trained_model(device, checkpoint)
    probabilities, truth = [], []
    for images, labels in make_loader("test", eval_transform, shuffle=False):
        probabilities.append(model(images.to(device)).softmax(1).cpu().numpy())
        truth += labels.tolist()
    return np.concatenate(probabilities), np.array(truth), classes


def calibration(confidence, correct, bins=15):
    """Expected Calibration Error: does '90% sure' really mean right 90% of the time?"""
    which = np.minimum((confidence * bins).astype(int), bins - 1)
    rows = [(confidence[which == b].mean(), correct[which == b].mean(), (which == b).sum())
            for b in range(bins) if (which == b).any()]
    return sum(abs(c - a) * n for c, a, n in rows) / len(confidence), rows


def draw_confusion(matrix, names, file):
    share = matrix / matrix.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(11, 9.5))
    ax.imshow(share, cmap="Greens", vmin=0, vmax=1)
    for i, j in zip(*np.nonzero(matrix)):
        ax.text(j, i, matrix[i, j], ha="center", va="center", fontsize=9, color="white" if share[i, j] > 0.5 else INK)
    ax.set_xticks(range(len(names)), names, rotation=45, ha="right")
    ax.set_yticks(range(len(names)), names)
    ax.set(xlabel="Predicted by the model", ylabel="Correct answer", title="Confusion matrix: number of test photos")
    ax.tick_params(length=0, colors=INK)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(file, dpi=160)


def draw_calibration(rows, ece, file):
    rows = [r for r in rows if r[2] >= 10]  # a group of 2 or 3 photos says nothing
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    ax.plot([0, 1], [0, 1], color=SOFT, linewidth=1, linestyle="--")
    ax.text(0.42, 0.06, "dashed line: confidence is exactly right\nabove it: the model is too modest\n"
            "below it: the model is too sure", color=SOFT, fontsize=9)
    ax.plot([r[0] for r in rows], [r[1] for r in rows], color=GREEN, linewidth=2, marker="o", markersize=8)
    for i, (confidence, share, photos) in enumerate(rows):  # numbers above and below in turn, so they never overlap
        ax.annotate(str(photos), (confidence, share), (0, 9 if i % 2 else -16), textcoords="offset points", ha="center",
                    fontsize=8, color=INK)
    ax.set(xlim=(0, 1.02), ylim=(0, 1.08), xlabel="Model's confidence (number = photos in that group)",
           ylabel="Share that was correct", title=f"Can the confidence be trusted? (ECE = {ece:.3f})")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color="#e3e9e5", linewidth=0.8)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(file, dpi=160)


def main():
    checkpoint, reports = model_to_test()
    probabilities, truth, classes = get_probabilities(checkpoint)
    guess, confidence = probabilities.argmax(1), probabilities.max(1)
    correct = guess == truth
    names = [short(c) for c in classes]
    report = classification_report(truth, guess, target_names=names, output_dict=True, zero_division=0)
    ece, rows = calibration(confidence, correct)
    accepted = confidence >= CONFIG["gate"]["threshold"]

    results = {
        "test_photos": len(truth),
        "accuracy": correct.mean(),
        "macro_precision": report["macro avg"]["precision"],
        "macro_recall": report["macro avg"]["recall"],
        "macro_f1": report["macro avg"]["f1-score"],
        "calibration_error": ece,
        "negative_log_likelihood": -np.log(probabilities[np.arange(len(truth)), truth] + 1e-12).mean(),
        "gate_threshold": CONFIG["gate"]["threshold"],
        "share_sent_to_expert": 1 - accepted.mean(),
        "accuracy_when_advice_is_given": correct[accepted].mean(),
        "wrong_but_confident": int((~correct & accepted).sum()),
    }
    results = {k: round(float(v), 4) if not isinstance(v, int) else v for k, v in results.items()}
    per_class = {n: {k: round(v, 4) for k, v in report[n].items()} for n in names}
    (reports / "metrics.json").write_text(json.dumps({"overall": results, "per_class": per_class}, indent=2))
    draw_confusion(confusion_matrix(truth, guess, labels=range(len(classes))), names, reports / "confusion_matrix.png")
    draw_calibration(rows, ece, reports / "calibration.png")

    for key, value in results.items():
        print(f"{key:32s} {value}")
    print()
    for name in names:
        print(f"{name:32s} precision={per_class[name]['precision']:.3f} recall={per_class[name]['recall']:.3f} "
              f"f1={per_class[name]['f1-score']:.3f} photos={int(per_class[name]['support'])}")


if __name__ == "__main__":
    main()
