"""Step 2: train the disease model on lab and field photos, with 16 answers.

Run on this Mac (bash tools/train_on_mac.sh runs everything) or a Colab GPU (notebooks/train_colab.ipynb):
  python -m agrisaarthi.train                              main model
  python -m agrisaarthi.train --arch mobilenet_v3_large    comparison model
  python -m agrisaarthi.train --lab-only                   ablation: no field photos
  python -m agrisaarthi.train --no-other                   ablation: no 16th answer
Add --resume to continue after a disconnect. Checkpoints go to --out (for example a Google Drive folder).
"""
import argparse
import csv
import math
import time
from collections import Counter
from pathlib import Path

import torch
from PIL import Image
from sklearn.metrics import f1_score
from torch import nn
from torch.optim.swa_utils import AveragedModel, get_ema_multi_avg_fn
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from torchvision import transforms

from .config import CONFIG, path
from .datasets import CLASSES, OTHER
from .model import ARCHS, MEAN, STD, build_model, eval_transform, get_device, parameter_groups

T = CONFIG["train"]

def strong_transform(size):
    """Field photos are messy, so training photos are changed a lot: crops, colours, blur, blocked patches."""
    return transforms.Compose([
        transforms.RandomResizedCrop(size, scale=(0.3, 1.0)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandAugment(num_ops=2, magnitude=9),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
        transforms.RandomErasing(p=0.25),
    ])


def read_manifest(split, lab_only=False, no_other=False):
    with open(path(CONFIG["dataset"]["manifest"])) as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    if lab_only:
        rows = [r for r in rows if r["domain"] == "lab"]
    if no_other:
        rows = [r for r in rows if r["label"] != OTHER]
    return rows


class Photos(Dataset):
    def __init__(self, rows, transform):
        self.rows, self.transform = rows, transform
        self.folder = path(CONFIG["dataset"]["images"])

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        return self.transform(Image.open(self.folder / r["file"]).convert("RGB")), CLASSES.index(r["label"])


def balanced_sampler(rows, per_epoch):
    """Each photo's chance of being picked: rare classes more often (1/sqrt of class size, as in the report),
    and lab and field photos equally often in total, so the many lab photos do not drown out the field photos."""
    per_class = Counter((r["domain"], r["label"]) for r in rows)
    weights = [1 / math.sqrt(per_class[(r["domain"], r["label"])]) for r in rows]
    shares = {d: T["domain_share"][d] for d in {r["domain"] for r in rows}}   # lab 45%, field 45%, non-plant 10%
    for domain, share in shares.items():
        total = sum(w for w, r in zip(weights, rows) if r["domain"] == domain)
        weights = [w * share / total if r["domain"] == domain else w for w, r in zip(weights, rows)]
    return WeightedRandomSampler(weights, num_samples=per_epoch, replacement=True)


@torch.no_grad()
def validate(model, rows, device, size):
    """Macro-F1 separately on lab, field and 'other' photos; the score is their average."""
    model.eval()
    loader = DataLoader(Photos(rows, eval_transform(size)), T["batch_size"] * 2, num_workers=T["workers"])
    guess = []
    for images, _ in loader:
        with torch.autocast(device, enabled=device == "cuda"):
            guess += model(images.to(device)).argmax(1).cpu().tolist()
    truth = [CLASSES.index(r["label"]) for r in rows]
    scores = {}
    for name, keep in (("lab", lambda r: r["domain"] == "lab" and r["label"] != OTHER),
                       ("field", lambda r: r["domain"] == "field" and r["label"] != OTHER),
                       ("other", lambda r: r["label"] == OTHER)):
        idx = [i for i, r in enumerate(rows) if keep(r)]
        if idx:
            scores[name] = f1_score([truth[i] for i in idx], [guess[i] for i in idx], average="macro",
                                    labels=sorted({truth[i] for i in idx}), zero_division=0)
    scores["accuracy"] = sum(t == g for t, g in zip(truth, guess)) / len(truth)
    parts = [scores[k] for k in ("lab", "field", "other") if k in scores]  # no "other" without the 16th answer
    scores["score"] = sum(parts) / len(parts)
    return scores


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arch", default="efficientnet_b3")
    parser.add_argument("--epochs", type=int, default=T["epochs"])
    parser.add_argument("--lab-only", action="store_true")
    parser.add_argument("--no-other", action="store_true")
    parser.add_argument("--out", default="models")
    parser.add_argument("--name", default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--photos-per-epoch", type=int, default=T["photos_per_epoch"])
    parser.add_argument("--ema-decay", type=float, default=T["ema_decay"])  # lower it for short trial runs
    args = parser.parse_args()
    name = args.name or args.arch + ("_labonly" if args.lab_only else "") + ("_noother" if args.no_other else "")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(CONFIG["data"]["seed"])
    device = get_device()
    train_rows = read_manifest("train", args.lab_only, args.no_other)
    val_rows = read_manifest("val", args.lab_only, args.no_other)
    size = ARCHS[args.arch]["size"]
    loader = DataLoader(Photos(train_rows, strong_transform(size)), T["batch_size"], num_workers=T["workers"],
                        sampler=balanced_sampler(train_rows, args.photos_per_epoch), drop_last=True,
                        pin_memory=device == "cuda", persistent_workers=T["workers"] > 0)

    model = build_model(len(CLASSES), pretrained=True, arch=args.arch).to(device)
    ema = AveragedModel(model, multi_avg_fn=get_ema_multi_avg_fn(args.ema_decay))
    loss_fn = nn.CrossEntropyLoss(label_smoothing=T["label_smoothing"])
    optimizer = torch.optim.AdamW(parameter_groups(model, args.arch, T["learning_rate"]), weight_decay=T["weight_decay"])
    steps = args.epochs * len(loader)
    warmup = len(loader)  # one epoch of slowly rising learning rate, then a cosine decrease
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min(1.0, (s + 1) / warmup) * 0.5 * (1 + math.cos(math.pi * min(s, steps) / steps)))
    scaler = torch.amp.GradScaler(enabled=device == "cuda")

    last, best_file = out / f"{name}_last.pt", out / f"{name}.pt"
    start, best = 0, -1.0
    if args.resume and last.exists():
        saved = torch.load(last, map_location=device, weights_only=True)
        model.load_state_dict(saved["model"])
        ema.load_state_dict(saved["ema"])
        optimizer.load_state_dict(saved["optimizer"])
        scheduler.load_state_dict(saved["scheduler"])
        start, best = saved["epoch"], saved["best"]

    print(f"{name}: device={device} size={size} train={len(train_rows)} val={len(val_rows)} "
          f"per_epoch={args.photos_per_epoch} epochs={args.epochs}", flush=True)
    for epoch in range(start, args.epochs):
        model.train()
        began, total = time.time(), 0.0
        for step, (images, labels) in enumerate(loader, 1):
            images, labels = images.to(device, non_blocking=True), labels.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device, enabled=device == "cuda"):
                loss = loss_fn(model(images), labels)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            ema.update_parameters(model)
            total += loss.item()
        scores = validate(ema.module, val_rows, device, size)
        print(f"epoch {epoch + 1}/{args.epochs} loss={total / len(loader):.4f} "
              + " ".join(f"{k}={v:.4f}" for k, v in scores.items())
              + f" minutes={(time.time() - began) / 60:.1f}", flush=True)
        if scores["score"] > best:
            best = scores["score"]
            torch.save({"model": ema.module.state_dict(), "classes": CLASSES, "arch": args.arch,
                        "lab_only": args.lab_only, "no_other": args.no_other,
                        "val": scores, "epoch": epoch + 1}, best_file)
        torch.save({"model": model.state_dict(), "ema": ema.state_dict(), "optimizer": optimizer.state_dict(),
                    "scheduler": scheduler.state_dict(), "epoch": epoch + 1, "best": best}, last)
    print("best validation score", round(best, 4), "saved to", best_file)


if __name__ == "__main__":
    main()
