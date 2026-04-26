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
