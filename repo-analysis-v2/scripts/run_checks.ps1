Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = if ($env:PY) {
    $env:PY
} elseif (Test-Path ".venv\Scripts\python.exe") {
    ".venv\Scripts\python.exe"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    "python"
} else {
    throw "Python is required. Create a virtual environment and install pandas, jsonschema."
}

& $python scripts\build_dataset.py --source snapshot
& $python scripts\test_pipeline.py
& $python tests\test_live_path.py
& $python scripts\validate_pbip.py
& $python scripts\compute_reference.py snapshot
