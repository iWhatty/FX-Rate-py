#!/usr/bin/env bash
set -euo pipefail

RAW_DIR="data/raw/frankfurter"
FORCE="false"

if [ "${1:-}" = "--force" ] || [ "${1:-}" = "-f" ]; then
  FORCE="true"
fi

echo "[FX-Rate-py] WARNING: This will permanently remove the raw Frankfurter cache:"
echo "  $RAW_DIR"
echo

if [ -d "$RAW_DIR" ]; then
  FILE_COUNT="$(find "$RAW_DIR" -type f | wc -l | tr -d ' ')"
  SIZE="$(du -sh "$RAW_DIR" 2>/dev/null | awk '{print $1}')"

  echo "Current cache:"
  echo "  files: $FILE_COUNT"
  echo "  size:  $SIZE"
else
  echo "Current cache:"
  echo "  directory does not exist"
fi

echo

if [ "$FORCE" != "true" ]; then
  printf "Delete raw cache? Type 'yes' to continue: "
  read -r CONFIRM

  if [ "$CONFIRM" != "yes" ]; then
    echo "[ABORTED] Raw cache was not changed."
    exit 0
  fi
else
  echo "[FORCE] Skipping confirmation."
fi

echo "[FX-Rate-py] Removing raw Frankfurter cache..."
rm -rf "$RAW_DIR"
mkdir -p "$RAW_DIR"

echo "[DONE] raw cache cleaned"