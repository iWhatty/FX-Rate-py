#!/usr/bin/env bash
set -euo pipefail

echo "[FX-Rate-py] Removing raw Frankfurter cache..."
rm -rf data/raw/frankfurter
mkdir -p data/raw/frankfurter

echo "[DONE] raw cache cleaned"
