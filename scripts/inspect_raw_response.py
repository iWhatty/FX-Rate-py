# scripts/inspect_raw_response.py

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "file",
        nargs="?",
        default=None,
        help="Optional raw response file to inspect",
    )
    args = parser.parse_args()

    if args.file:
        path = Path(args.file)
    else:
        files = sorted(Path("data/raw/frankfurter").glob("*.response.json"))
        if not files:
            raise RuntimeError("No .response.json files found in data/raw/frankfurter")
        path = files[0]

    payload = json.loads(path.read_text(encoding="utf-8"))

    print(f"file: {path}")
    print(f"top-level type: {type(payload).__name__}")

    if isinstance(payload, list):
        print(f"list length: {len(payload)}")
        if payload:
            print("\nfirst item:")
            print(json.dumps(payload[0], indent=2)[:4000])

            if len(payload) > 1:
                print("\nsecond item:")
                print(json.dumps(payload[1], indent=2)[:4000])

    elif isinstance(payload, dict):
        print(f"top keys: {list(payload.keys())}")

        print("\npreview:")
        print(json.dumps(payload, indent=2)[:4000])

    else:
        print(repr(payload))


if __name__ == "__main__":
    main()