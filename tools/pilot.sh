#!/bin/bash
# Short trial to choose the main model: three models, the same photos and the same small budget
# (3 epochs of 6,000 photos), measured on the validation photos. About 1 hour on an M4 MacBook Air.
#
#   bash tools/pilot.sh            results: reports/pilot.log (the "field" score matters most)
set -e
cd "$(dirname "$0")/.."
for arch in dinov2_small convnext_tiny efficientnet_b3; do
  caffeinate -is .venv/bin/python -u -m agrisaarthi.train --arch $arch --name pilot_$arch --out models/pilot \
    --epochs 3 --photos-per-epoch 6000 --ema-decay 0.99
done
