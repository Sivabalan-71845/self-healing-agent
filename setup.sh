#!/usr/bin/env bash
# One-command setup + run (Linux/macOS/Git-Bash):  ./setup.sh   [extra run.py args, default --all]
set -e
python3 -m venv .venv 2>/dev/null || python -m venv .venv
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
pip install -q -r requirements.txt
[ -f .env ] || { cp .env.example .env; echo "Created .env - put your GEMINI_API_KEY in it and re-run."; exit 1; }
python -m unittest discover tests
python run.py "${@:---all}"
