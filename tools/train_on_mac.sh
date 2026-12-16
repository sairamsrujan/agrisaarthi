#!/bin/bash
# Train and evaluate every model on this MacBook, one after another (about 27 hours on an M4 MacBook Air).
#
#   bash tools/train_on_mac.sh                  all models (needs data/manifest.csv from: python -m agrisaarthi.datasets)
#   bash tools/train_on_mac.sh convnext_tiny    one model only
#
# Every model gets the same photos and the same budget (config.yaml: 12 epochs of 24,000 photos), so the
# comparison is fair. The main model is the candidate with the best VALIDATION score; the test photos are only
# used to report results.
# Safe to stop (Ctrl+C) and start again: training resumes from the last finished epoch.
# caffeinate keeps the Mac awake while it runs; keep it plugged in with the lid open.
# Models go to models/runs/ so the app keeps using its current model until the new one is copied over.
set -e
cd "$(dirname "$0")/.."
PY=.venv/bin/python
OUT=models/runs

train() { caffeinate -is $PY -u -m agrisaarthi.train --out $OUT --resume "$@"; }
evaluate() { $PY -m agrisaarthi.evaluate $OUT/$1.pt; }

# Only one model, for example:  bash tools/train_on_mac.sh convnext_tiny   (about 5 hours)
if [ -n "$1" ]; then
  train --arch "$1"
  evaluate "$1"
  $PY -m agrisaarthi.evaluate compare
  exit 0
fi

# 1. Three candidates: ConvNeXt-Tiny, DINOv2-Small and EfficientNet-B3 (the Stage-1 report's model)
for arch in convnext_tiny dinov2_small efficientnet_b3; do
  train --arch $arch
  evaluate $arch
done
MAIN=$($PY -m agrisaarthi.evaluate compare | tail -1)
echo "main model (best validation score): $MAIN"

# 2. What each design choice adds, measured on the main model, and a small model for phones
train --arch $MAIN --lab-only
train --arch $MAIN --no-other
train --arch mobilenet_v3_large
for name in ${MAIN}_labonly ${MAIN}_noother mobilenet_v3_large; do
  evaluate $name
done
$PY -m agrisaarthi.evaluate compare
echo "all models trained and evaluated; results in reports/comparison.md"
