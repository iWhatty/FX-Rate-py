#!/usr/bin/env bash
set -euo pipefail

# FX-Rate-py repo bootstrap for macOS.
# Creates config/, data/, dist/, requirements.txt, and helper run scripts.
# Does not overwrite existing Python scripts.

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "[FX-Rate-py] Bootstrapping repo at: $ROOT_DIR"

mkdir -p config
mkdir -p data/raw/frankfurter
mkdir -p data/normalized
mkdir -p dist
mkdir -p scripts
mkdir -p tmp

# -------------------------------------------------------------------
# requirements.txt
# -------------------------------------------------------------------
if [ ! -f requirements.txt ]; then
  cat > requirements.txt <<'EOF'
PyYAML>=6.0.1
EOF
  echo "[OK] wrote requirements.txt"
else
  echo "[SKIP] requirements.txt already exists"
fi

# -------------------------------------------------------------------
# config/fx_seed.yaml
# -------------------------------------------------------------------
if [ ! -f config/fx_seed.yaml ]; then
  cat > config/fx_seed.yaml <<'EOF'
schema: 1

provider: frankfurter
api_base: "https://api.frankfurter.dev/v2"

# Frankfurter/ECB-style reference data is business-day oriented.
# Do not assume every calendar day exists.
start_date: "2016-01-01"

# These are the profile/base currencies we want pre-seeded.
bases:
  - USD
  - CAD
  - EUR
  - GBP

# These are the main currencies we want available from each base.
targets:
  - USD
  - CAD
  - EUR
  - GBP
  - JPY
  - AUD
  - CHF
  - CNY
  - INR
  - MXN

chunk: year

# Be polite. This pipeline should never hammer the API.
sleep_seconds: 1.0

output:
  raw_dir: "data/raw/frankfurter"
  dist_dir: "dist"
  android_asset_name: "historical_rates.v1.json.gz"
EOF
  echo "[OK] wrote config/fx_seed.yaml"
else
  echo "[SKIP] config/fx_seed.yaml already exists"
fi

# -------------------------------------------------------------------
# scripts/run_pipeline.sh
# -------------------------------------------------------------------
if [ ! -f scripts/run_pipeline.sh ]; then
  cat > scripts/run_pipeline.sh <<'EOF'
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
EOF
  chmod +x scripts/run_pipeline.sh
  echo "[OK] wrote scripts/run_pipeline.sh"
else
  echo "[SKIP] scripts/run_pipeline.sh already exists"
fi

# -------------------------------------------------------------------
# scripts/clean_generated.sh
# -------------------------------------------------------------------
if [ ! -f scripts/clean_generated.sh ]; then
  cat > scripts/clean_generated.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

echo "[FX-Rate-py] Removing generated dist files..."
rm -f dist/historical_rates.v1.json
rm -f dist/historical_rates.v1.json.gz
rm -f dist/historical_rates.v1.manifest.json
rm -f dist/ExchangeRateSeedManifest.kt

echo "[DONE] dist cleaned"
EOF
  chmod +x scripts/clean_generated.sh
  echo "[OK] wrote scripts/clean_generated.sh"
else
  echo "[SKIP] scripts/clean_generated.sh already exists"
fi

# -------------------------------------------------------------------
# scripts/clean_raw.sh
# -------------------------------------------------------------------
if [ ! -f scripts/clean_raw.sh ]; then
  cat > scripts/clean_raw.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

echo "[FX-Rate-py] Removing raw Frankfurter cache..."
rm -rf data/raw/frankfurter
mkdir -p data/raw/frankfurter

echo "[DONE] raw cache cleaned"
EOF
  chmod +x scripts/clean_raw.sh
  echo "[OK] wrote scripts/clean_raw.sh"
else
  echo "[SKIP] scripts/clean_raw.sh already exists"
fi

# -------------------------------------------------------------------
# scripts/copy_to_android.sh
# -------------------------------------------------------------------
if [ ! -f scripts/copy_to_android.sh ]; then
  cat > scripts/copy_to_android.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

# Copies generated FX seed artifacts into the Android repo.
#
# Usage:
#   ./scripts/copy_to_android.sh ../droid-budget
#
# Expected Android repo paths:
#   app/src/main/assets/currencies/
#   app/src/main/java/com/droidbudget/data/

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 /path/to/droid-budget"
  exit 1
fi

ANDROID_REPO="$1"

ASSET_SRC="dist/historical_rates.v1.json.gz"
MANIFEST_SRC="dist/ExchangeRateSeedManifest.kt"

ASSET_DEST="$ANDROID_REPO/app/src/main/assets/currencies"
MANIFEST_DEST="$ANDROID_REPO/app/src/main/java/com/droidbudget/data"

if [ ! -f "$ASSET_SRC" ]; then
  echo "Missing $ASSET_SRC"
  echo "Run ./scripts/run_pipeline.sh first."
  exit 1
fi

if [ ! -f "$MANIFEST_SRC" ]; then
  echo "Missing $MANIFEST_SRC"
  echo "Run ./scripts/codegen_manifest.py first."
  exit 1
fi

mkdir -p "$ASSET_DEST"
mkdir -p "$MANIFEST_DEST"

cp "$ASSET_SRC" "$ASSET_DEST/historical_rates.v1.json.gz"
cp "$MANIFEST_SRC" "$MANIFEST_DEST/ExchangeRateSeedManifest.kt"

echo "[DONE] Copied:"
echo "  $ASSET_DEST/historical_rates.v1.json.gz"
echo "  $MANIFEST_DEST/ExchangeRateSeedManifest.kt"
EOF
  chmod +x scripts/copy_to_android.sh
  echo "[OK] wrote scripts/copy_to_android.sh"
else
  echo "[SKIP] scripts/copy_to_android.sh already exists"
fi

# -------------------------------------------------------------------
# Make sure Python scripts are executable where useful.
# -------------------------------------------------------------------
if [ -f scripts/fetch_frankfurter.py ]; then chmod +x scripts/fetch_frankfurter.py || true; fi
if [ -f scripts/export_android_json.py ]; then chmod +x scripts/export_android_json.py || true; fi
if [ -f scripts/validate_seed.py ]; then chmod +x scripts/validate_seed.py || true; fi
if [ -f scripts/codegen_manifest.py ]; then chmod +x scripts/codegen_manifest.py || true; fi

# -------------------------------------------------------------------
# Local venv helper
# -------------------------------------------------------------------
if [ ! -d .venv ]; then
  echo
  echo "[INFO] Creating local Python virtualenv..."
  python3 -m venv .venv
else
  echo "[SKIP] .venv already exists"
fi

echo
echo "[INFO] Installing Python dependencies..."
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo
echo "[DONE] Repo bootstrap complete."
echo
echo "Next commands:"
echo "  source .venv/bin/activate"
echo "  ./scripts/run_pipeline.sh 2026-04-24"
echo
echo "Then copy to Android repo:"
echo "  ./scripts/copy_to_android.sh ../droid-budget"