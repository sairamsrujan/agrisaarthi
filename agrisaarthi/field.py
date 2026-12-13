"""Step 5: real field photos (the PlantDoc dataset).

The first training uses neat lab photos. Real farm photos have soil, hands, shadows
and many leaves. Here we measure how much that hurts, then practise on field photos.

Run in this order:
  python -m agrisaarthi.field split      keep 75% for practice and 25% for the test
  python -m agrisaarthi.field test lab   accuracy before practice
  python -m agrisaarthi.field train      practise on field photos
  python -m agrisaarthi.field test       accuracy after practice
"""
import csv
import json
import random
import sys
import time
from collections import Counter, defaultdict

import imagehash
import numpy as np
import torch
from PIL import Image, ImageOps
from sklearn.metrics import f1_score, roc_auc_score
from torch import nn
from torch.utils.data import DataLoader, Dataset

from .config import CONFIG, path
from .model import eval_transform, get_device, load_trained_model, model_to_test, train_transform

F = CONFIG["field"]
LABELS = {  # PlantDoc folder -> our class. It has no target spot or healthy potato photos.
    "Bell_pepper leaf": "Pepper,_bell___healthy",
    "Bell_pepper leaf spot": "Pepper,_bell___Bacterial_spot",
    "Potato leaf early blight": "Potato___Early_blight",
    "Potato leaf late blight": "Potato___Late_blight",
    "Tomato leaf": "Tomato___healthy",
    "Tomato leaf bacterial spot": "Tomato___Bacterial_spot",
    "Tomato Early blight leaf": "Tomato___Early_blight",
    "Tomato leaf late blight": "Tomato___Late_blight",
    "Tomato mold leaf": "Tomato___Leaf_Mold",
    "Tomato Septoria leaf spot": "Tomato___Septoria_leaf_spot",
    "Tomato leaf yellow virus": "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato leaf mosaic virus": "Tomato___Tomato_mosaic_virus",
}


def open_photo(file):
    return ImageOps.exif_transpose(Image.open(file)).convert("RGB")


def split():
    """Remove duplicate photos, then split the rest into practice (train) and test."""
    folder = path(F["images"])
    photos = [(f, LABELS[f.parent.name]) for part in ("train", "test") for f in sorted((folder / part).glob("*/*"))
              if f.parent.name in LABELS and f.suffix.lower() in (".jpg", ".jpeg", ".png")]

    # A perceptual hash is a short fingerprint of a picture. Near-identical pictures have close fingerprints.
    groups = []
    for file, label in photos:
        print_ = imagehash.phash(open_photo(file))
        matches = [g for g in groups if any(print_ - other <= 6 for other, _, _ in g)]
        merged = [(print_, file, label)] + [item for g in matches for item in g]
        groups = [g for g in groups if g not in matches] + [merged]

    by_label, conflicts = defaultdict(list), 0
    for group in groups:
        if len({label for _, _, label in group}) > 1:
            conflicts += len(group)  # same picture, different disease names: nobody knows which is right
        else:
            by_label[group[-1][2]].append(group[-1][1])

    rng, rows = random.Random(CONFIG["data"]["seed"]), []
    for label, files in sorted(by_label.items()):
        rng.shuffle(files)
        cut = round(len(files) * 0.25)
        rows += [(f.relative_to(folder).as_posix(), label, "test" if i < cut else "train") for i, f in enumerate(files)]
    with open(path(F["splits"]), "w", newline="") as f:
        csv.writer(f).writerows([("file", "label", "split"), *rows])
    print(f"photos={len(photos)} kept={len(rows)} conflicting_labels={conflicts} "
          f"other_duplicates={len(photos) - len(rows) - conflicts}", dict(Counter(r[2] for r in rows)))


def read(splits, images, wanted):
    with open(path(splits)) as f:
        return [(path(images) / r["file"], r["label"]) for r in csv.DictReader(f) if r["split"] == wanted]


class Photos(Dataset):
    def __init__(self, items, classes, transform):
        self.items, self.classes, self.transform = items, classes, transform

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        file, label = self.items[i]
        return self.transform(open_photo(file)), self.classes.index(label)


@torch.no_grad()
def test():
    device = get_device()
    checkpoint, reports = model_to_test()
    model, classes = load_trained_model(device, checkpoint)
    items = read(F["splits"], F["images"], "test")
    loader = DataLoader(Photos(items, classes, eval_transform), CONFIG["train"]["batch_size"])
    chances = np.concatenate([model(x.to(device)).softmax(1).cpu().numpy() for x, _ in loader])
    truth = np.array([classes.index(label) for _, label in items])
    guess, confidence = chances.argmax(1), chances.max(1)
    correct = guess == truth
    same_crop = np.array([classes[g].split("___")[0] == classes[t].split("___")[0] for g, t in zip(guess, truth)])
    accepted = (confidence >= CONFIG["gate"]["threshold"]) & same_crop  # the same two checks as the app
    results = {
        "field_test_photos": len(items),
        "accuracy": correct.mean(),
        "macro_f1": f1_score(truth, guess, average="macro", labels=sorted(set(truth)), zero_division=0),
        "confidence_auroc": roc_auc_score(correct, confidence),
        "share_sent_to_expert": 1 - accepted.mean(),
        "accuracy_when_advice_is_given": correct[accepted].mean() if accepted.any() else 0,
        "wrong_but_confident": int((~correct & accepted).sum()),
    }
    results = {k: v if isinstance(v, int) else round(float(v), 4) for k, v in results.items()}
    (reports / "field_metrics.json").write_text(json.dumps(results, indent=2))
    for key, value in results.items():
        print(f"{key:32s} {value}")


def train():
    """Continue from the lab model, with field photos and some lab photos mixed together."""
    torch.manual_seed(CONFIG["data"]["seed"])
    rng, device = random.Random(CONFIG["data"]["seed"]), get_device()
    model, classes = load_trained_model(device, CONFIG["model"]["lab_checkpoint"])

    lab = defaultdict(list)
    for item in read(CONFIG["data"]["splits"], CONFIG["data"]["images"], "train"):
        lab[item[1]].append(item)
    items = read(F["splits"], F["images"], "train") * F["repeat"]
    for label in classes:  # lab photos stay in the mix, so the model does not forget them
        items += rng.sample(lab[label], min(F["lab_photos_per_class"], len(lab[label])))

    loader = DataLoader(Photos(items, classes, train_transform), CONFIG["train"]["batch_size"], shuffle=True,
                        num_workers=CONFIG["train"]["workers"], persistent_workers=True, drop_last=True)
    loss_fn = nn.CrossEntropyLoss(label_smoothing=CONFIG["train"]["label_smoothing"])
    optimizer = torch.optim.AdamW(model.parameters(), lr=F["learning_rate"], weight_decay=CONFIG["train"]["weight_decay"])
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, F["epochs"] * len(loader))
    print(f"device={device} photos_per_epoch={len(items)}", flush=True)
    for epoch in range(F["epochs"]):
        model.train()
        began, total = time.time(), 0.0
        for images, labels in loader:
            optimizer.zero_grad()
            loss = loss_fn(model(images.to(device)), labels.to(device))
            loss.backward()
            optimizer.step()
            scheduler.step()
            total += loss.item()
        print(f"epoch {epoch + 1}/{F['epochs']} loss={total / len(loader):.4f} "
              f"minutes={(time.time() - began) / 60:.1f}", flush=True)
        torch.save({"model": model.state_dict(), "classes": classes}, path(CONFIG["model"]["checkpoint"]))


if __name__ == "__main__":
    {"split": split, "test": test, "train": train}[sys.argv[1]]()
