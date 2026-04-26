# scripts/export_sqlite.py

import argparse
import gzip
import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import yaml


DEFAULT_CONFIG = "config/fx_seed.yaml"


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)

    return h.hexdigest()


def read_json_asset(path: Path) -> dict:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)

    return json.loads(path.read_text(encoding="utf-8"))


def create_sqlite_db(db_path: Path, rows: list[list], metadata: dict) -> None:
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))

    try:
        cur = conn.cursor()

        # Build fast, compact, deterministic DB.
        cur.execute("PRAGMA journal_mode = OFF")
        cur.execute("PRAGMA synchronous = OFF")
        cur.execute("PRAGMA temp_store = MEMORY")
        cur.execute("PRAGMA foreign_keys = OFF")

        cur.execute(
            """
            CREATE TABLE fx_rates (
                date TEXT NOT NULL,
                base_currency TEXT NOT NULL,
                target_currency TEXT NOT NULL,
                rate REAL NOT NULL,
                source TEXT NOT NULL DEFAULT 'frankfurter',
                PRIMARY KEY (date, base_currency, target_currency)
            )
            """
        )

        cur.execute(
            """
            CREATE INDEX idx_fx_rates_lookup
            ON fx_rates(base_currency, target_currency, date)
            """
        )

        cur.execute(
            """
            CREATE TABLE fx_seed_metadata (
                key TEXT NOT NULL PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        insert_rows = [
            (
                str(date),
                str(base),
                str(target),
                float(rate),
                "frankfurter",
            )
            for date, base, target, rate in rows
        ]

        cur.executemany(
            """
            INSERT INTO fx_rates(date, base_currency, target_currency, rate, source)
            VALUES (?, ?, ?, ?, ?)
            """,
            insert_rows,
        )

        metadata_rows = [(str(k), str(v)) for k, v in metadata.items()]

        cur.executemany(
            """
            INSERT INTO fx_seed_metadata(key, value)
            VALUES (?, ?)
            """,
            metadata_rows,
        )

        conn.commit()

        # Confirm integrity before finalizing.
        integrity = cur.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")

        cur.execute("PRAGMA optimize")
        conn.commit()

    finally:
        conn.close()

    # VACUUM needs to run outside the main write transaction.
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("VACUUM")
        conn.commit()
    finally:
        conn.close()


def gzip_file(src: Path, dest: Path) -> None:
    if dest.exists():
        dest.unlink()

    with src.open("rb") as f_in:
        with gzip.open(dest, "wb", compresslevel=9) as f_out:
            shutil.copyfileobj(f_in, f_out)


def validate_sqlite_db(db_path: Path, expected_row_count: int) -> dict:
    conn = sqlite3.connect(str(db_path))

    try:
        cur = conn.cursor()

        row_count = cur.execute("SELECT COUNT(*) FROM fx_rates").fetchone()[0]
        pair_count = cur.execute(
            """
            SELECT COUNT(*)
            FROM (
                SELECT base_currency, target_currency
                FROM fx_rates
                GROUP BY base_currency, target_currency
            )
            """
        ).fetchone()[0]

        min_date, max_date = cur.execute(
            "SELECT MIN(date), MAX(date) FROM fx_rates"
        ).fetchone()

        bad_rate_count = cur.execute(
            "SELECT COUNT(*) FROM fx_rates WHERE rate <= 0"
        ).fetchone()[0]

        self_pair_count = cur.execute(
            "SELECT COUNT(*) FROM fx_rates WHERE base_currency = target_currency"
        ).fetchone()[0]

        suspicious_target_count = cur.execute(
            """
            SELECT COUNT(*)
            FROM fx_rates
            WHERE target_currency IN ('RATE', 'DATE', 'BASE', 'QUOTE', 'AMOUNT')
            """
        ).fetchone()[0]

        sample_lookup = cur.execute(
            """
            SELECT rate
            FROM fx_rates
            WHERE base_currency = 'USD'
              AND target_currency = 'CAD'
              AND date <= '2020-01-04'
            ORDER BY date DESC
            LIMIT 1
            """
        ).fetchone()

        integrity = cur.execute("PRAGMA integrity_check").fetchone()[0]

    finally:
        conn.close()

    if integrity != "ok":
        raise RuntimeError(f"SQLite integrity check failed: {integrity}")

    if row_count != expected_row_count:
        raise RuntimeError(
            f"SQLite row count mismatch: expected={expected_row_count}, actual={row_count}"
        )

    if bad_rate_count:
        raise RuntimeError(f"SQLite has non-positive rates: {bad_rate_count}")

    if self_pair_count:
        raise RuntimeError(f"SQLite has self-pairs: {self_pair_count}")

    if suspicious_target_count:
        raise RuntimeError(f"SQLite has suspicious target currencies: {suspicious_target_count}")

    if sample_lookup is None:
        raise RuntimeError("SQLite sample lookup failed: missing USD/CAD <= 2020-01-04")

    return {
        "rowCount": row_count,
        "pairCount": pair_count,
        "startDate": min_date,
        "endDate": max_date,
        "sampleUsdCadOnOrBefore2020_01_04": sample_lookup[0],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--input", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    config = load_config(args.config)

    dist_dir = Path(config["output"]["dist_dir"])
    dist_dir.mkdir(parents=True, exist_ok=True)

    input_path = Path(args.input) if args.input else dist_dir / "historical_rates.v1.json.gz"
    sqlite_path = Path(args.out) if args.out else dist_dir / "fx_seed.v1.sqlite"
    gzip_path = sqlite_path.with_suffix(sqlite_path.suffix + ".gz")
    manifest_path = dist_dir / "fx_seed.v1.sqlite.manifest.json"

    if not input_path.exists():
        raise RuntimeError(f"Missing input asset: {input_path}")

    payload = read_json_asset(input_path)

    if payload.get("schema") != 1:
        raise RuntimeError(f"Unsupported JSON asset schema: {payload.get('schema')}")

    rows = payload.get("rates", [])
    if not rows:
        raise RuntimeError("No rates found in JSON asset")

    metadata = {
        "schema": 1,
        "provider": payload.get("provider", "frankfurter"),
        "sourceKind": payload.get("sourceKind", "reference_rate"),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "jsonAsset": input_path.name,
        "jsonRowCount": payload.get("rowCount", len(rows)),
        "startDate": payload.get("startDate"),
        "endDate": payload.get("endDate"),
        "sqliteAsset": gzip_path.name,
    }

    create_sqlite_db(sqlite_path, rows, metadata)
    validation = validate_sqlite_db(sqlite_path, expected_row_count=len(rows))
    gzip_file(sqlite_path, gzip_path)

    manifest = {
        "schema": 1,
        "asset": gzip_path.name,
        "sqliteFile": sqlite_path.name,
        "provider": metadata["provider"],
        "sourceKind": metadata["sourceKind"],
        "generatedAt": metadata["generatedAt"],
        "startDate": validation["startDate"],
        "endDate": validation["endDate"],
        "rowCount": validation["rowCount"],
        "pairCount": validation["pairCount"],
        "sqliteBytes": sqlite_path.stat().st_size,
        "gzipBytes": gzip_path.stat().st_size,
        "sqliteSha256": sha256_file(sqlite_path),
        "gzipSha256": sha256_file(gzip_path),
        "sampleUsdCadOnOrBefore2020_01_04": validation[
            "sampleUsdCadOnOrBefore2020_01_04"
        ],
    }

    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    print("sqlite seed ok")
    print(f"rows={manifest['rowCount']:,}")
    print(f"pairs={manifest['pairCount']:,}")
    print(f"dates={manifest['startDate']}..{manifest['endDate']}")
    print(f"sqlite={manifest['sqliteBytes']:,} bytes")
    print(f"gzip={manifest['gzipBytes']:,} bytes")
    print(f"sha256={manifest['gzipSha256']}")


if __name__ == "__main__":
    main()