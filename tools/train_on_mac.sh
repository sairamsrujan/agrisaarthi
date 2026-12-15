#!/bin/bash
# Train and evaluate every model on this MacBook, one after another.
# Measured on an M4 with 16 GB: main model about 8 hours, the four comparison models about 12 hours together.
#
#   bash tools/train_on_mac.sh            (needs data/manifest.csv from: python -m agrisaarthi.datasets)
#
# Safe to stop (Ctrl+C) and start again: training resumes from the last finished epoch.
# caffeinate keeps the Mac awake while it runs; keep it plugged in with the lid open.
# Models go to models/runs/ so the app keeps using its current model until the new one is copied over.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python
OUT=models/runs

train() { caffeinate -is $PY -u -m agrisaarthi.train --out $OUT --resume "$@"; }

# 1. Main model: EfficientNet-B3, 20 epochs, lab + field photos, 16 answers
train
$PY -m agrisaarthi.evaluate $OUT/efficientnet_b3.pt

# 2. Comparisons for the paper (10 epochs each)
for extra in "--arch mobilenet_v3_large" "--arch resnet50" "--lab-only" "--no-other"; do
  train --epochs 10 $extra
done
for name in mobilenet_v3_large resnet50 efficientnet_b3_labonly efficientnet_b3_noother; do
  $PY -m agrisaarthi.evaluate $OUT/$name.pt
done
$PY -m agrisaarthi.evaluate compare
echo "all models trained and evaluated; results in reports/"
