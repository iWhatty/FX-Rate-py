# scripts/fetch_frankfurter.py

import argparse
import json
import time
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import yaml


DEFAULT_CONFIG = "config/fx_seed.yaml"


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_json(url: str):
    req = Request(
        url,
        headers={
            "User-Agent": "fx-rate-py/1.0 droid-budget-seed-builder",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(req, timeout=45) as res:
            if res.status != 200:
                raise RuntimeError(f"HTTP {res.status}: {url}")
            return json.loads(res.read().decode("utf-8"))
    except HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {url}\n{body}") from e
    except URLError as e:
        raise RuntimeError(f"Network error: {url}\n{e}") from e


def normalize_v2_rates_response(payload, base: str) -> dict[str, dict[str, float]]:
    """
    Converts Frankfurter v2 responses into:

    {
      "2016-01-04": {
        "CAD": 1.39,
        "EUR": 0.92
      }
    }

    The v2 time-series endpoint may return either:
      - a list of daily rate objects, or
      - an object, depending on endpoint/query shape.
    This handles both because APIs love being little chaos goblins.
    """

    rates_by_date: dict[str, dict[str, float]] = {}

    if isinstance(payload, list):
        for item in payload:
            if not isinstance(item, dict):
                raise RuntimeError(f"Unexpected item in Frankfurter list response: {item!r}")

            date_str = item.get("date")
            if not date_str:
                raise RuntimeError(f"Missing date in Frankfurter item: {item!r}")

            # Common shapes:
            # { "date": "...", "base": "USD", "rates": { ... } }
            # { "date": "...", "amount": 1, "base": "USD", "rates": { ... } }
            # Some APIs may flatten quotes directly, so we guard for that too.
            rates = item.get("rates")

            if rates is None:
                rates = {
                    k: v
                    for k, v in item.items()
                    if k not in {"date", "base", "amount", "provider"}
                    and isinstance(v, (int, float))
                }

            rates_by_date[date_str] = {
                str(target).upper(): float(rate)
                for target, rate in rates.items()
            }

        return rates_by_date

    if isinstance(payload, dict):
        # Possible compact shape:
        # { "base": "USD", "rates": { "2016-01-04": { "CAD": 1.39 } } }
        if isinstance(payload.get("rates"), dict):
            rates = payload["rates"]

            # Historical single-date-ish shape:
            # { "date": "2016-01-04", "base": "USD", "rates": { "CAD": 1.39 } }
            if payload.get("date") and all(isinstance(v, (int, float)) for v in rates.values()):
                return {
                    payload["date"]: {
                        str(target).upper(): float(rate)
                        for target, rate in rates.items()
                    }
                }

            # Time-series dict shape:
            # { "rates": { "2016-01-04": { "CAD": 1.39 } } }
            for date_str, daily_rates in rates.items():
                if not isinstance(daily_rates, dict):
                    raise RuntimeError(
                        f"Unexpected rates shape for {date_str}: {daily_rates!r}"
                    )

                rates_by_date[date_str] = {
                    str(target).upper(): float(rate)
                    for target, rate in daily_rates.items()
                }

            return rates_by_date

    raise RuntimeError(f"Unsupported Frankfurter response shape: {type(payload).__name__}")


def fetch_range(api_base: str, start: str, end: str, base: str, targets: list[str]) -> dict:
    quotes = [t for t in targets if t != base]

    params = urlencode(
        {
            "base": base,
            "quotes": ",".join(quotes),
            "from": start,
            "to": end,
        }
    )

    url = f"{api_base.rstrip('/')}/rates?{params}"
    raw_payload = fetch_json(url)

    normalized_rates = normalize_v2_rates_response(raw_payload, base)

    return {
        "schema": 1,
        "provider": "frankfurter",
        "apiVersion": "v2",
        "base": base,
        "requestedStart": start,
        "requestedEnd": end,
        "requestedTargets": quotes,
        "url": url,
        "rates": normalized_rates,
        "rawShape": type(raw_payload).__name__,
    }


def year_ranges(start_date: str, end_date: str) -> list[tuple[str, str]]:
    start_year = int(start_date[:4])
    end_year = int(end_date[:4])

    ranges = []

    for year in range(start_year, end_year + 1):
        start = f"{year}-01-01"
        end = f"{year}-12-31"

        if year == start_year:
            start = start_date
        if year == end_year:
            end = end_date

        ranges.append((start, end))

    return ranges


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--end", default=str(date.today()))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config)

    api_base = config["api_base"]
    start_date = config["start_date"]
    end_date = args.end

    bases = [x.upper() for x in config["bases"]]
    targets = [x.upper() for x in config["targets"]]

    raw_dir = Path(config["output"]["raw_dir"])
    raw_dir.mkdir(parents=True, exist_ok=True)

    sleep_seconds = float(config.get("sleep_seconds", 1.0))

    for base in bases:
        for start, end in year_ranges(start_date, end_date):
            out_file = raw_dir / f"{base}_{start}_{end}.json"

            if out_file.exists() and not args.force:
                print(f"skip cached {out_file}")
                continue

            print(f"fetch {base} {start}..{end}")

            payload = fetch_range(
                api_base=api_base,
                start=start,
                end=end,
                base=base,
                targets=targets,
            )

            payload["_seed_meta"] = {
                "provider": "frankfurter",
                "apiBase": api_base,
                "base": base,
                "requestedStart": start,
                "requestedEnd": end,
                "requestedTargets": targets,
                "fetchedAt": date.today().isoformat(),
            }

            out_file.write_text(
                json.dumps(payload, separators=(",", ":"), sort_keys=True),
                encoding="utf-8",
            )

            time.sleep(sleep_seconds)


if __name__ == "__main__":
    main()