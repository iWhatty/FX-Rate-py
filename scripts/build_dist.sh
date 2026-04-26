cat > scripts/build_dist.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

if [ -x ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON="python"
else
  echo "No Python interpreter found."
  exit 1
fi

echo "[FX-Rate-py] Building dist from cached raw responses..."
echo "[FX-Rate-py] Using Python: $PYTHON"

"$PYTHON" scripts/export_android_json.py
"$PYTHON" scripts/validate_seed.py
"$PYTHON" scripts/codegen_manifest.py
"$PYTHON" scripts/export_sqlite.py

echo
echo "[DONE] Built dist artifacts:"
ls -lh dist || true
EOF

chmod +x scripts/build_dist.sh