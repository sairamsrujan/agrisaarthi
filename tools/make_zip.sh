#!/bin/bash
# Make a ready-to-run copy for another computer (Windows or Mac):  bash tools/make_zip.sh  ->  release/AgriSaarthi.zip
# It holds the committed code and knowledge files, the built web app, the model the app uses (config.yaml)
# and the demo photos.
# Never the datasets, never .env (your API keys: copy that file by hand if you want AI advice there).
# On the other computer: unzip, then double-click start_windows.bat (or run: bash start_mac.sh).
set -e
cd "$(dirname "$0")/.."
OUT=release/AgriSaarthi
rm -rf release && mkdir -p "$OUT"

(cd frontend && npm run build > /dev/null)
git ls-files | grep -v -e '^models/' -e '^notebooks/' -e '\.docx$' | while read -r f; do
  mkdir -p "$OUT/$(dirname "$f")" && cp "$f" "$OUT/$f"
done
cp -R frontend/dist "$OUT/frontend/dist"
# The demo photos (test photos only, no PlantWild) are not in git; the zip is for your own laptop, so they go in.
[ -d test_photos ] && cp -R test_photos "$OUT/test_photos"
for f in $(.venv/bin/python -c "
from pathlib import Path
from agrisaarthi.config import CONFIG
m = CONFIG['model']
print(m['checkpoint'], m['onnx'], Path(m['onnx']).with_suffix('.json'))"); do
  [ -f "$f" ] && mkdir -p "$OUT/$(dirname "$f")" && cp "$f" "$OUT/$f"
done
(cd release && zip -qr AgriSaarthi.zip AgriSaarthi)
ls -lh release/AgriSaarthi.zip
