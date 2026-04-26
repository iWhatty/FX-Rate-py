FX-Rate-py

Seed-data builder for Droid Budget exchange-rate history.

This repo fetches historical FX reference rates from Frankfurter, caches the exact raw API responses, then builds Android-ready seed assets.

Pipeline

Frankfurter API
  -> data/raw/frankfurter/*.response.json
  -> data/raw/frankfurter/*.meta.json
  -> dist/historical_rates.v1.json.gz
  -> dist/fx_seed.v1.sqlite.gz
  -> dist/ExchangeRateSeedManifest.kt

What this repo produces

The pipeline produces two Android-ready data artifacts:

dist/historical_rates.v1.json.gz

Portable/debug/interchange asset. This is useful for inspecting the normalized rate rows and for fallback import paths.

dist/fx_seed.v1.sqlite.gz

Production runtime asset. This is the preferred Android asset for fast local FX lookup without importing 100k+ rows into the main app database.

It also produces:

dist/ExchangeRateSeedManifest.kt
dist/historical_rates.v1.manifest.json
dist/fx_seed.v1.sqlite.manifest.json

Setup

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

Fetch raw data and build all assets

Use this when raw data is missing or when extending the historical range.

./scripts/run_pipeline.sh 2026-04-24

This will:

1. Fetch raw Frankfurter responses into data/raw/frankfurter/
2. Export normalized JSON
3. Validate normalized JSON
4. Generate Kotlin manifest
5. Export SQLite seed database
6. Gzip the SQLite database

Rebuild dist from cached raw data

Use this when changing normalization, validation, JSON export, SQLite export, or manifest codegen.

./scripts/build_dist.sh

This does not hit the Frankfurter API. It rebuilds dist/ from cached raw responses.

Inspect raw API response shape

.venv/bin/python scripts/inspect_raw_response.py

Or inspect a specific raw response file:

.venv/bin/python scripts/inspect_raw_response.py data/raw/frankfurter/USD_2016-01-01_2016-12-31.response.json

Expected Frankfurter v2 row shape:

{
  "base": "CAD",
  "date": "2016-01-01",
  "quote": "AUD",
  "rate": 0.98716
}

Clean generated dist files

./scripts/clean_generated.sh

This removes generated files from dist/, including:

historical_rates.v1.json
historical_rates.v1.json.gz
historical_rates.v1.manifest.json
fx_seed.v1.sqlite
fx_seed.v1.sqlite.gz
fx_seed.v1.sqlite.manifest.json
ExchangeRateSeedManifest.kt

Clean raw cache

Raw cache is the expensive/source-of-truth-ish local layer. Do not delete it casually.

./scripts/clean_raw.sh

The script requires typing yes before deletion.

Force mode:

./scripts/clean_raw.sh --force

Copy assets to Android repo

./scripts/copy_to_android.sh ../droid-budget

This copies:

dist/historical_rates.v1.json.gz
  -> app/src/main/assets/currencies/historical_rates.v1.json.gz

dist/fx_seed.v1.sqlite.gz
  -> app/src/main/assets/databases/fx_seed.v1.sqlite.gz

dist/ExchangeRateSeedManifest.kt
  -> app/src/main/java/com/droidbudget/data/ExchangeRateSeedManifest.kt

Current dataset configuration

Configured in:

config/fx_seed.yaml

Default range:

2016-01-01 through selected end date

Default bases:

USD, CAD, EUR, GBP

Default targets:

USD, CAD, EUR, GBP, JPY, AUD, CHF, CNY, INR, MXN

For the build ending 2026-04-24, expected output is:

135,612 rows
36 directed currency pairs
2016-01-01..2026-04-24

Why 36 pairs:

4 base currencies x 9 non-self targets = 36 directed pairs

SQLite schema

The SQLite export creates:

CREATE TABLE fx_rates (
    date TEXT NOT NULL,
    base_currency TEXT NOT NULL,
    target_currency TEXT NOT NULL,
    rate REAL NOT NULL,
    source TEXT NOT NULL DEFAULT 'frankfurter',
    PRIMARY KEY (date, base_currency, target_currency)
);

CREATE INDEX idx_fx_rates_lookup
ON fx_rates(base_currency, target_currency, date);

It also creates:

CREATE TABLE fx_seed_metadata (
    key TEXT NOT NULL PRIMARY KEY,
    value TEXT NOT NULL
);

SQLite lookup query

Use this query shape in Android for exact or nearest-prior date lookup:

SELECT rate
FROM fx_rates
WHERE base_currency = ?
  AND target_currency = ?
  AND date <= ?
ORDER BY date DESC
LIMIT 1;

Example sanity check:

sqlite3 dist/fx_seed.v1.sqlite <<'SQL'
SELECT COUNT(*) FROM fx_rates;
SELECT COUNT(*) FROM (
  SELECT base_currency, target_currency
  FROM fx_rates
  GROUP BY base_currency, target_currency
);
SELECT MIN(date), MAX(date) FROM fx_rates;

SELECT date, base_currency, target_currency, rate
FROM fx_rates
WHERE base_currency = 'USD'
  AND target_currency = 'CAD'
  AND date <= '2020-01-04'
ORDER BY date DESC
LIMIT 1;
SQL

Expected shape:

135612
36
2016-01-01|2026-04-24
2020-01-04|USD|CAD|...

Production recommendation

Use the SQLite asset in Android production:

app/src/main/assets/databases/fx_seed.v1.sqlite.gz

Keep the JSON asset as a debug/interchange artifact:

app/src/main/assets/currencies/historical_rates.v1.json.gz

Do not import all seed rows into the main Room database unless there is a strong reason. The seed data is static reference data, not user data.

Recommended Android lookup priority:

1. Manual user-entered rate
2. API/user-profile cached rate
3. Bundled FX seed SQLite lookup
4. Online fetch
5. Ask user / fail gracefully

Notes

Frankfurter v2 responses are cached before normalization. This is intentional.

The fetch stage should stay dumb and lossless:

fetch -> save exact raw response + metadata

Normalization happens downstream during export. If the parser changes, rebuild with:

./scripts/build_dist.sh

Do not re-fetch unless raw data is missing or the desired date range changed.

Common commands

# Setup
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# Fetch + build everything
./scripts/run_pipeline.sh 2026-04-24

# Rebuild dist only
./scripts/build_dist.sh

# Inspect raw response
.venv/bin/python scripts/inspect_raw_response.py

# Validate JSON seed
.venv/bin/python scripts/validate_seed.py

# Export SQLite only
.venv/bin/python scripts/export_sqlite.py

# Clean dist
./scripts/clean_generated.sh

# Copy to Android
./scripts/copy_to_android.sh ../droid-budget