#!/usr/bin/env bash
set -euo pipefail

echo "[FX-Rate-py] Removing generated dist files..."

rm -f dist/historical_rates.v1.json
rm -f dist/historical_rates.v1.json.gz
rm -f dist/historical_rates.v1.manifest.json

rm -f dist/fx_seed.v1.sqlite
rm -f dist/fx_seed.v1.sqlite.gz
rm -f dist/fx_seed.v1.sqlite.manifest.json

rm -f dist/ExchangeRateSeedManifest.kt

echo "[DONE] dist cleaned"