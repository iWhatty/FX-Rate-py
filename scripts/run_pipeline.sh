#!/usr/bin/env bash
set -euo pipefail

# Runs the full FX seed-data build pipeline.
# Usage:
#   ./scripts/run_pipeline.sh
#   ./scripts/run_pipeline.sh 2026-04-24

END_DATE="${1:-$(date +%F)}"

if [ -x ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON="python"
else
  echo "No Python interpreter found. Install Python 3 or run bootstrap_repo_macos.sh first."
  exit 1
fi

echo "[FX-Rate-py] Building seed data through: $END_DATE"
echo "[FX-Rate-py] Using Python: $PYTHON"

"$PYTHON" scripts/fetch_frankfurter.py --end "$END_DATE"
"$PYTHON" scripts/export_android_json.py
"$PYTHON" scripts/validate_seed.py
"$PYTHON" scripts/codegen_manifest.py
"$PYTHON" scripts/export_sqlite.py

echo
echo "[DONE] Built FX seed artifacts:"
ls -lh dist || true
