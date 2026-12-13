"""Step 2: train the disease model.

Run:  python -m agrisaarthi.train            (start)
      python -m agrisaarthi.train --resume   (continue after an interruption)
"""
import argparse
import csv
import time
from collections import Counter

import torch
from PIL import Image
from sklearn.metrics import f1_score
from torch import nn
from torch.utils.data import DataLoader, Dataset

from .config import CONFIG, path
from .model import build_model, eval_transform, get_device, train_transform

T = CONFIG["train"]


class LeafDataset(Dataset):
    def __init__(self, split, transform):
        with open(path(CONFIG["data"]["splits"])) as f:
            rows = list(csv.DictReader(f))
        self.classes = sorted({r["label"] for r in rows})
        self.items = [(r["file"], self.classes.index(r["label"])) for r in rows if r["split"] == split]
        self.folder = path(CONFIG["data"]["images"])
        self.transform = transform

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        file, label = self.items[i]
        return self.transform(Image.open(self.folder / file).convert("RGB")), label


def make_loader(split, transform, shuffle):
    data = LeafDataset(split, transform)
    return DataLoader(data, T["batch_size"], shuffle=shuffle, num_workers=T["workers"],
                      persistent_workers=T["workers"] > 0, drop_last=shuffle)


@torch.no_grad()
def validate(model, loader, device):
    model.eval()
    truth, guess = [], []
    for images, labels in loader:
        guess += model(images.to(device)).argmax(1).cpu().tolist()
        truth += labels.tolist()
    accuracy = sum(t == g for t, g in zip(truth, guess)) / len(truth)
    return accuracy, f1_score(truth, guess, average="macro")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--max-batches", type=int, default=0, help="stop each epoch early, for a quick check")
    args = parser.parse_args()

    torch.manual_seed(CONFIG["data"]["seed"])
    device = get_device()
    train_loader = make_loader("train", train_transform, shuffle=True)
    val_loader = make_loader("val", eval_transform, shuffle=False)
    classes = train_loader.dataset.classes

    # Rare classes get a larger weight, so the model does not ignore them.
    counts = Counter(label for _, label in train_loader.dataset.items)
    weights = torch.tensor([counts[i] ** -0.5 for i in range(len(classes))])
    weights = (weights / weights.mean()).to(device)

    model = build_model(len(classes), pretrained=True).to(device)
    loss_fn = nn.CrossEntropyLoss(weight=weights, label_smoothing=T["label_smoothing"])
    optimizer = torch.optim.AdamW(model.parameters(), lr=T["learning_rate"], weight_decay=T["weight_decay"])
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T["epochs"] * len(train_loader))
    use_amp = device == "cuda"  # mixed precision helps on NVIDIA, but is slower on a Mac
    scaler = torch.amp.GradScaler(enabled=use_amp)

    best_file = path(CONFIG["model"]["lab_checkpoint"])
    last_file = best_file.with_name("last.pt")
    start, best_f1 = 0, 0.0
    if args.resume and last_file.exists():
        saved = torch.load(last_file, map_location=device, weights_only=True)
        model.load_state_dict(saved["model"])
        optimizer.load_state_dict(saved["optimizer"])
        scheduler.load_state_dict(saved["scheduler"])
        start, best_f1 = saved["epoch"], saved["best_f1"]

    print(f"device={device} train={len(train_loader.dataset)} val={len(val_loader.dataset)}", flush=True)
    for epoch in range(start, T["epochs"]):
        model.train()
        began, total, seen = time.time(), 0.0, 0
        for step, (images, labels) in enumerate(train_loader, 1):
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad()
            with torch.autocast(device, enabled=use_amp):
                loss = loss_fn(model(images), labels)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            total, seen = total + loss.item() * len(labels), seen + len(labels)
            if step % 100 == 0:
                speed = seen / (time.time() - began)
                print(f"  epoch {epoch + 1} step {step}/{len(train_loader)} loss={total / seen:.3f} "
                      f"{speed:.1f} images/s", flush=True)
            if step == args.max_batches:
                break

        accuracy, f1 = validate(model, val_loader, device)
        print(f"epoch {epoch + 1}/{T['epochs']} loss={total / seen:.4f} val_accuracy={accuracy:.4f} "
              f"val_f1={f1:.4f} minutes={(time.time() - began) / 60:.1f}", flush=True)
        if args.max_batches:
            continue  # quick check only, do not save
        if f1 > best_f1:
            best_f1 = f1
            torch.save({"model": model.state_dict(), "classes": classes}, best_file)
        torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                    "scheduler": scheduler.state_dict(), "epoch": epoch + 1, "best_f1": best_f1}, last_file)


if __name__ == "__main__":
    main()
