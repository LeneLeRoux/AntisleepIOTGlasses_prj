#!/usr/bin/env bash
set -e

command -v python >/dev/null 2>&1 || { echo "Python 3.10–3.12 required"; exit 1; }

# Create venv if missing
[ -d venv ] || python -m venv venv

# Activate venv (Windows path works in Git Bash)
source venv/Scripts/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

mkdir -p assets

# Pass through CLI args (e.g. --stream --no-display)
python anti_sleep_eyes_mesh.py "$@"
