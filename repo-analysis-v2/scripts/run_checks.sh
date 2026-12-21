#!/usr/bin/env bash
# Rebuild everything and run every check. Usage: scripts/run_checks.sh   (needs .venv with pandas + jsonschema)
set -euo pipefail; cd "$(dirname "$0")/.."
if [[ -n "${PY:-}" ]]; then :;
elif [[ -x ".venv/Scripts/python.exe" ]]; then PY=".venv/Scripts/python.exe";
elif [[ -x ".venv/bin/python" ]]; then PY=".venv/bin/python";
else PY="python"; fi
$PY scripts/build_dataset.py --source snapshot
$PY scripts/test_pipeline.py | tail -1
$PY tests/test_live_path.py | tail -1
$PY scripts/validate_pbip.py | grep -E "schema-validated|model:|visual field|No problems|PROBLEMS"
$PY scripts/compute_reference.py > /dev/null && echo "reference values written (docs/EXPECTED_VALUES.md)"
