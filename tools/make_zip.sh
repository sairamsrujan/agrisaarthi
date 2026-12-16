#!/bin/bash
# Make a ready-to-run copy of AgriSaarthi for another computer (Windows or Mac):
#   bash tools/make_zip.sh        release/AgriSaarthi.zip       the app only (about 100 MB): code, built web app,
#                                 the model the app uses and the demo photos
#   bash tools/make_zip.sh full   release/AgriSaarthi_Full.zip  everything, to also test, measure and train exactly
#                                 as on this Mac (about 3 GB): adds the dataset photos and manifest, the
#                                 full-precision model, all models and documents, and an empty .env for the
#                                 other person's own API keys. Its first page for them: START_HERE.md
# Both hold uv.exe, so a Windows laptop needs nothing installed first: unzip, double-click start_windows.bat.
# Never in a zip: your .env (API keys), data/raw (18 GB of downloads), your history (data/agrisaarthi.db, data/photos).
set -e
cd "$(dirname "$0")/.."
MODE=${1:-app}
UV_VERSION=0.11.23
if [ "$MODE" = full ]; then STAGE=release/full; ZIP=release/AgriSaarthi_Full.zip
else STAGE=release/app; ZIP=release/AgriSaarthi.zip; fi
OUT=$STAGE/AgriSaarthi
rm -rf "$STAGE" "$ZIP" release/AgriSaarthi && mkdir -p "$OUT"

# uv for Windows downloads Python 3.11 and the packages on the first start. Fetched once, checked, kept.
UV_EXE=tools/windows/uv.exe
if [ ! -f $UV_EXE ]; then
  URL=https://github.com/astral-sh/uv/releases/download/$UV_VERSION/uv-x86_64-pc-windows-msvc.zip
  TMP=$(mktemp -d)
  curl -sSfL "$URL" -o "$TMP/uv.zip" && curl -sSfL "$URL.sha256" -o "$TMP/uv.zip.sha256"
  [ "$(shasum -a 256 "$TMP/uv.zip" | cut -d' ' -f1)" = "$(cut -d' ' -f1 "$TMP/uv.zip.sha256")" ] \
    || { echo "the uv download is damaged"; exit 1; }
  unzip -q -o "$TMP/uv.zip" uv.exe -d tools/windows && rm -rf "$TMP"
fi

(cd frontend && npm run build > /dev/null)
# The project's own files: committed, or new and not ignored (so .env, data/ and .venv never come along)
git ls-files --cached --others --exclude-standard | sort -u | if [ "$MODE" = full ]; then cat
  else grep -v -e '^models/' -e '^notebooks/' -e '\.docx$'; fi | while read -r f; do
  if [ -f "$f" ]; then mkdir -p "$OUT/$(dirname "$f")" && cp "$f" "$OUT/$f"; fi
done
cp -R frontend/dist "$OUT/frontend/dist"
cp $UV_EXE "$OUT/$UV_EXE"
# The demo photos (test photos only, no PlantWild) are not in git; the full zip has them in its photo downloads
[ "$MODE" != full ] && [ -d test_photos ] && cp -R test_photos "$OUT/test_photos"

if [ "$MODE" = full ]; then
  # The same two photo downloads as on the GitHub release; the first start unpacks them
  .venv/bin/python tools/pack_data.py "$OUT"
  cp .env.example "$OUT/.env"                    # empty: the other person puts in their own keys
  if grep -q -E '^[A-Z_]+=.+' "$OUT/.env"; then echo ".env in the zip must have empty keys"; exit 1; fi
else
  for f in $(.venv/bin/python -c "
from pathlib import Path
from agrisaarthi.config import CONFIG
m = CONFIG['model']
print(m['checkpoint'], m['onnx'], Path(m['onnx']).with_suffix('.json'))"); do
    [ -f "$f" ] && mkdir -p "$OUT/$(dirname "$f")" && cp "$f" "$OUT/$f"
  done
fi

find "$OUT" -name .DS_Store -delete
# Windows files with Windows line ends (cmd can misread labels in .bat files without them)
for f in "$OUT"/*.bat "$OUT"/tools/windows/*.bat "$OUT"/*.txt "$OUT"/.env; do
  [ -f "$f" ] && perl -pi -e 's/\r?\n/\r\n/' "$f"
done
# Photos, models and the photo archive are stored as they are: compressing them gains nothing
(cd "$STAGE" && zip -qr -n .tar:.jpg:.jpeg:.png:.pt:.onnx ../"$(basename "$ZIP")" AgriSaarthi)
[ "$MODE" = full ] && rm -rf "$STAGE"   # 3 GB; the zip is what gets shared
ls -lh "$ZIP"
