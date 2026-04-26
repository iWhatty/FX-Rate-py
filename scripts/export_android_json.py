# scripts/export_android_json.py

import gzip
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml


DEFAULT_CONFIG = "config/fx_seed.yaml"


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    config = load_config(DEFAULT_CONFIG)

    raw_dir = Path(config["output"]["raw_dir"])
    dist_dir = Path(config["output"]["dist_dir"])
    dist_dir.mkdir(parents=True, exist_ok=True)

    rows: list[list] = []
    seen: set[tuple[str, str, str]] = set()

    min_date = None
    max_date = None
    raw_files = sorted(raw_dir.glob("*.json"))

    if not raw_files:
        raise RuntimeError(f"No raw files found in {raw_dir}")

    for path in raw_files:
        payload = json.loads(path.read_text(encoding="utf-8"))

        base = payload.get("base")
        if not base:
            # v2 should include base. If this trips, inspect the raw file.
            raise RuntimeError(f"Missing base in {path}")

        rates_by_date = payload.get("rates", {})

        for date_str, rates in rates_by_date.items():
            min_date = date_str if min_date is None else min(min_date, date_str)
            max_date = date_str if max_date is None else max(max_date, date_str)

            for target, rate in rates.items():
                if target == base:
                    continue

                key = (date_str, base, target)
                if key in seen:
                    raise RuntimeError(f"Duplicate row: {key}")

                seen.add(key)

                numeric_rate = float(rate)

                if numeric_rate <= 0:
                    raise RuntimeError(f"Invalid non-positive rate: {key}={numeric_rate}")

                rows.append([date_str, base, target, numeric_rate])

    rows.sort(key=lambda r: (r[0], r[1], r[2]))

    output = {
        "schema": 1,
        "provider": "frankfurter",
        "sourceKind": "reference_rate",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "startDate": min_date,
        "endDate": max_date,
        "rowCount": len(rows),
        "bases": sorted(set(r[1] for r in rows)),
        "targets": sorted(set(r[2] for r in rows)),
        "rates": rows,
    }

    json_bytes = json.dumps(output, separators=(",", ":"), sort_keys=False).encode("utf-8")

    json_path = dist_dir / "historical_rates.v1.json"
    gzip_path = dist_dir / "historical_rates.v1.json.gz"
    manifest_path = dist_dir / "historical_rates.v1.manifest.json"

    json_path.write_bytes(json_bytes)

    with gzip.open(gzip_path, "wb", compresslevel=9) as f:
        f.write(json_bytes)

    gzip_bytes = gzip_path.read_bytes()

    manifest = {
        "schema": 1,
        "asset": gzip_path.name,
        "provider": "frankfurter",
        "sourceKind": "reference_rate",
        "generatedAt": output["generatedAt"],
        "startDate": min_date,
        "endDate": max_date,
        "rowCount": len(rows),
        "jsonBytes": len(json_bytes),
        "gzipBytes": len(gzip_bytes),
        "jsonSha256": sha256_bytes(json_bytes),
        "gzipSha256": sha256_bytes(gzip_bytes),
    }

    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    print(f"rows={len(rows):,}")
    print(f"dates={min_date}..{max_date}")
    print(f"json={len(json_bytes):,} bytes")
    print(f"gzip={len(gzip_bytes):,} bytes")
    print(f"sha256={manifest['gzipSha256']}")


if __name__ == "__main__":
    main()