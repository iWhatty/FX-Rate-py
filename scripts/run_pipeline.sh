#!/usr/bin/env bash
set -euo pipefail

# Runs the full FX seed-data build pipeline.
# Usage:
#   ./scripts/run_pipeline.sh
#   ./scripts/run_pipeline.sh 2026-04-24

END_DATE="${1:-$(date +%F)}"

echo "[FX-Rate-py] Building seed data through: $END_DATE"

python scripts/fetch_frankfurter.py --end "$END_DATE"
python scripts/export_android_json.py
python scripts/validate_seed.py
python scripts/codegen_manifest.py

echo
echo "[DONE] Built FX seed artifacts:"
ls -lh dist || true
