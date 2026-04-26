# scripts/fetch_frankfurter.py

import argparse
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import yaml


DEFAULT_CONFIG = "config/fx_seed.yaml"


def load_config(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_bytes(url: str) -> tuple[bytes, dict]:
    req = Request(
        url,
        headers={
            "User-Agent": "fx-rate-py/1.0 droid-budget-seed-builder",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(req, timeout=45) as res:
            body = res.read()
            headers = dict(res.headers.items())

            if res.status != 200:
                raise RuntimeError(f"HTTP {res.status}: {url}\n{body.decode('utf-8', errors='replace')}")

            return body, headers

    except HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {url}\n{body}") from e
    except URLError as e:
        raise RuntimeError(f"Network error: {url}\n{e}") from e


def build_url(api_base: str, start: str, end: str, base: str, targets: list[str]) -> str:
    quotes = [t for t in targets if t != base]

    params = urlencode(
        {
            "base": base,
            "quotes": ",".join(quotes),
            "from": start,
            "to": end,
        }
    )

    return f"{api_base.rstrip('/')}/rates?{params}"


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
            stem = f"{base}_{start}_{end}"
            response_file = raw_dir / f"{stem}.response.json"
            meta_file = raw_dir / f"{stem}.meta.json"

            if response_file.exists() and meta_file.exists() and not args.force:
                print(f"skip cached {response_file}")
                continue

            url = build_url(
                api_base=api_base,
                start=start,
                end=end,
                base=base,
                targets=targets,
            )

            print(f"fetch {base} {start}..{end}")

            body, headers = fetch_bytes(url)

            # Validate it is JSON, but save the original parsed/re-serialized body
            # without normalization. This keeps formatting stable for git/diffs.
            parsed = json.loads(body.decode("utf-8"))

            response_file.write_text(
                json.dumps(parsed, separators=(",", ":"), sort_keys=True),
                encoding="utf-8",
            )

            meta = {
                "schema": 1,
                "provider": "frankfurter",
                "apiBase": api_base,
                "url": url,
                "base": base,
                "requestedStart": start,
                "requestedEnd": end,
                "requestedTargets": [t for t in targets if t != base],
                "fetchedAt": datetime.now(timezone.utc).isoformat(),
                "responseFile": response_file.name,
                "responseShape": type(parsed).__name__,
                "responseHeaders": headers,
            }

            meta_file.write_text(
                json.dumps(meta, indent=2, sort_keys=True),
                encoding="utf-8",
            )

            time.sleep(sleep_seconds)


if __name__ == "__main__":
    main()