# One-command setup + run (Windows PowerShell):  .\setup.ps1   [extra run.py args, default --all]
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv)) { python -m venv .venv }
. .\.venv\Scripts\Activate.ps1
pip install -q -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created .env - put your GEMINI_API_KEY in it and re-run."; exit 1 }
python -m unittest discover tests
if ($args.Count -eq 0) { python run.py --all } else { python run.py @args }
