#!/usr/bin/env bash
set -euo pipefail

# Copies generated FX seed artifacts into the Android repo.
#
# Usage:
#   ./scripts/copy_to_android.sh ../droid-budget
#
# Expected Android repo paths:
#   app/src/main/assets/currencies/
#   app/src/main/assets/databases/
#   app/src/main/java/com/droidbudget/data/

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 /path/to/droid-budget"
  exit 1
fi

ANDROID_REPO="$1"

JSON_ASSET_SRC="dist/historical_rates.v1.json.gz"
SQLITE_ASSET_SRC="dist/fx_seed.v1.sqlite.gz"
KOTLIN_MANIFEST_SRC="dist/ExchangeRateSeedManifest.kt"

JSON_ASSET_DEST="$ANDROID_REPO/app/src/main/assets/currencies"
SQLITE_ASSET_DEST="$ANDROID_REPO/app/src/main/assets/databases"
KOTLIN_MANIFEST_DEST="$ANDROID_REPO/app/src/main/java/com/droidbudget/data"

missing=false

if [ ! -f "$JSON_ASSET_SRC" ]; then
  echo "Missing $JSON_ASSET_SRC"
  missing=true
fi

if [ ! -f "$SQLITE_ASSET_SRC" ]; then
  echo "Missing $SQLITE_ASSET_SRC"
  missing=true
fi

if [ ! -f "$KOTLIN_MANIFEST_SRC" ]; then
  echo "Missing $KOTLIN_MANIFEST_SRC"
  missing=true
fi

if [ "$missing" = true ]; then
  echo
  echo "Run:"
  echo "  ./scripts/build_dist.sh"
  echo
  echo "Or, if raw data is missing:"
  echo "  ./scripts/run_pipeline.sh 2026-04-24"
  exit 1
fi

mkdir -p "$JSON_ASSET_DEST"
mkdir -p "$SQLITE_ASSET_DEST"
mkdir -p "$KOTLIN_MANIFEST_DEST"

cp "$JSON_ASSET_SRC" "$JSON_ASSET_DEST/historical_rates.v1.json.gz"
cp "$SQLITE_ASSET_SRC" "$SQLITE_ASSET_DEST/fx_seed.v1.sqlite.gz"
cp "$KOTLIN_MANIFEST_SRC" "$KOTLIN_MANIFEST_DEST/ExchangeRateSeedManifest.kt"

echo "[DONE] Copied:"
echo "  $JSON_ASSET_DEST/historical_rates.v1.json.gz"
echo "  $SQLITE_ASSET_DEST/fx_seed.v1.sqlite.gz"
echo "  $KOTLIN_MANIFEST_DEST/ExchangeRateSeedManifest.kt"