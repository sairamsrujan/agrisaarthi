#!/bin/bash
# Start AgriSaarthi on a Mac:  bash start_mac.sh
# The first start installs everything (about 10 minutes, needs internet); later starts take seconds.
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "Installing AgriSaarthi for the first time..."
  if command -v uv >/dev/null; then
    uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python -r requirements.txt
  else
    python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
  fi
fi

if [ ! -f frontend/dist/index.html ]; then
  echo "Building the web app..."
  (cd frontend && npm install && npm run build)
fi

[ -f .env ] || echo "No .env file: the app works with ready-made advice. Copy your .env here for AI advice."
(sleep 12; open http://localhost:8010) &
.venv/bin/python -m agrisaarthi.app
