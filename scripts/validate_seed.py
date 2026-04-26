# scripts/validate_seed.py

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path


def read_seed(path: Path) -> dict:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)

    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", nargs="?", default="dist/historical_rates.v1.json.gz")
    args = parser.parse_args()

    seed_path = Path(args.seed)
    payload = read_seed(seed_path)

    if payload.get("schema") != 1:
        raise RuntimeError(f"Unsupported schema: {payload.get('schema')}")

    rows = payload.get("rates", [])
    if not rows:
        raise RuntimeError("No rate rows found")

    seen = set()
    pair_counts = Counter()
    date_counts = Counter()
    dates_by_pair = defaultdict(list)

    previous_key = None

    for row in rows:
        if len(row) != 4:
            raise RuntimeError(f"Bad row shape: {row}")

        date_str, base, target, rate = row

        if base == target:
            raise RuntimeError(f"Self-pair found: {row}")

        if not isinstance(rate, (int, float)) or rate <= 0:
            raise RuntimeError(f"Invalid rate: {row}")

        key = (date_str, base, target)

        if key in seen:
            raise RuntimeError(f"Duplicate key: {key}")

        seen.add(key)

        sort_key = (date_str, base, target)
        if previous_key is not None and sort_key < previous_key:
            raise RuntimeError(f"Rows are not sorted near: {row}")

        previous_key = sort_key

        pair = f"{base}/{target}"
        pair_counts[pair] += 1
        date_counts[date_str] += 1
        dates_by_pair[pair].append(date_str)

    declared_count = payload.get("rowCount")
    if declared_count is not None and declared_count != len(rows):
        raise RuntimeError(f"rowCount mismatch: declared={declared_count}, actual={len(rows)}")

    print("seed ok")
    print(f"rows={len(rows):,}")
    print(f"date range={min(date_counts)}..{max(date_counts)}")
    print(f"pairs={len(pair_counts)}")

    print("\nTop pair counts:")
    for pair, count in pair_counts.most_common(20):
        print(f"  {pair}: {count:,}")

    sparse = [pair for pair, count in pair_counts.items() if count < 100]
    if sparse:
        print("\nWARNING: sparse pairs:")
        for pair in sorted(sparse):
            print(f"  {pair}: {pair_counts[pair]:,}")


if __name__ == "__main__":
    main()