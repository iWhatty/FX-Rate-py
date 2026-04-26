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


def normalize_frankfurter_response(payload, meta: dict) -> dict[str, dict[str, float]]:
    """
    Returns:
    {
      "2016-01-04": {
        "CAD": 1.39,
        "EUR": 0.92
      }
    }

    This function is the only place where Frankfurter response interpretation
    should happen. Fetcher stays dumb. Exporter does the parsing.
    """

    rates_by_date: dict[str, dict[str, float]] = {}

    base = str(meta["base"]).upper()

    def add_rate(date_str: str, target: str, rate: float) -> None:
        target = str(target).upper()

        if target == base:
            return

        if target in {"RATE", "DATE", "BASE", "QUOTE", "AMOUNT"}:
            raise RuntimeError(
                f"Suspicious target currency {target!r}; parser is likely wrong."
            )

        rates_by_date.setdefault(date_str, {})[target] = float(rate)

    if isinstance(payload, list):
        for item in payload:
            if not isinstance(item, dict):
                raise RuntimeError(f"Unexpected item in list response: {item!r}")

            date_str = item.get("date")
            if not date_str:
                raise RuntimeError(f"Missing date in item: {item!r}")

            # Expected Frankfurter v2 row shape:
            # { "date": "...", "base": "USD", "quote": "CAD", "rate": 1.39 }
            if "quote" in item and "rate" in item:
                add_rate(date_str, item["quote"], item["rate"])
                continue

            # Possible grouped shape:
            # { "date": "...", "base": "USD", "rates": { "CAD": 1.39 } }
            if isinstance(item.get("rates"), dict):
                for target, rate in item["rates"].items():
                    add_rate(date_str, target, rate)
                continue

            # Possible grouped shape:
            # { "date": "...", "base": "USD", "quotes": { "CAD": 1.39 } }
            if isinstance(item.get("quotes"), dict):
                for target, rate in item["quotes"].items():
                    add_rate(date_str, target, rate)
                continue

            raise RuntimeError(f"Unsupported list item shape: {item!r}")

        return rates_by_date

    if isinstance(payload, dict):
        # Single-row shape:
        # { "date": "...", "base": "USD", "quote": "CAD", "rate": 1.39 }
        if "date" in payload and "quote" in payload and "rate" in payload:
            add_rate(payload["date"], payload["quote"], payload["rate"])
            return rates_by_date

        # Single-date grouped shape:
        # { "date": "...", "base": "USD", "rates": { "CAD": 1.39 } }
        if payload.get("date") and isinstance(payload.get("rates"), dict):
            for target, rate in payload["rates"].items():
                add_rate(payload["date"], target, rate)
            return rates_by_date

        # Time-series grouped shape:
        # { "rates": { "2016-01-04": { "CAD": 1.39 } } }
        if isinstance(payload.get("rates"), dict):
            for date_str, daily_rates in payload["rates"].items():
                if not isinstance(daily_rates, dict):
                    raise RuntimeError(
                        f"Unexpected daily rates shape for {date_str}: {daily_rates!r}"
                    )

                for target, rate in daily_rates.items():
                    add_rate(date_str, target, rate)

            return rates_by_date

    raise RuntimeError(f"Unsupported Frankfurter response shape: {type(payload).__name__}")


def main() -> None:
    config = load_config(DEFAULT_CONFIG)

    raw_dir = Path(config["output"]["raw_dir"])
    dist_dir = Path(config["output"]["dist_dir"])
    dist_dir.mkdir(parents=True, exist_ok=True)

    rows: list[list] = []
    seen: set[tuple[str, str, str]] = set()

    min_date = None
    max_date = None

    response_files = sorted(raw_dir.glob("*.response.json"))

    if not response_files:
        raise RuntimeError(f"No raw .response.json files found in {raw_dir}")

    for response_path in response_files:
        meta_path = response_path.with_name(
            response_path.name.replace(".response.json", ".meta.json")
        )

        if not meta_path.exists():
            raise RuntimeError(f"Missing metadata file for {response_path}: {meta_path}")

        payload = json.loads(response_path.read_text(encoding="utf-8"))
        meta = json.loads(meta_path.read_text(encoding="utf-8"))

        base = str(meta["base"]).upper()
        rates_by_date = normalize_frankfurter_response(payload, meta)

        for date_str, rates in rates_by_date.items():
            min_date = date_str if min_date is None else min(min_date, date_str)
            max_date = date_str if max_date is None else max(max_date, date_str)

            for target, rate in rates.items():
                target = str(target).upper()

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