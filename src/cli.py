from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .engine import price_bond
from .errors import PricingError
from .io import encode_result, parse_request


def process_line(line: str) -> dict:
    raw = json.loads(line)
    if not isinstance(raw, dict):
        raise PricingError("each JSONL record must be an object")
    bond, settlement, market, demand = parse_request(raw)
    return price_bond(bond, settlement, market, demand).as_dict()


def process_indexed_line(item: tuple[int, str]) -> tuple[int, dict | None, str | None]:
    """Pickle-safe worker boundary; it keeps parallel output deterministic by index."""
    line_number, line = item
    try:
        return line_number, process_line(line), None
    except (PricingError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return line_number, None, str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic JSONL bond pricing engine")
    parser.add_argument("--input", default="-", help="JSON Lines input path, or - for stdin")
    parser.add_argument("--workers", type=int, default=1, help="independent pricing processes (default: 1)")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    source = sys.stdin if args.input == "-" else Path(args.input).open(encoding="utf-8")
    failures = 0
    try:
        records = ((line_number, line) for line_number, line in enumerate(source, 1) if line.strip())
        if args.workers == 1:
            completed = map(process_indexed_line, records)
            for line_number, result, error in completed:
                if error is not None:
                    failures += 1
                    print(encode_result({"error": error, "line": line_number}), file=sys.stderr)
                else:
                    print(encode_result(result))
        else:
            # executor.map yields in input order despite execution completing out of order.
            with ProcessPoolExecutor(max_workers=args.workers) as executor:
                completed = executor.map(process_indexed_line, records, chunksize=128)
                for line_number, result, error in completed:
                    if error is not None:
                        failures += 1
                        print(encode_result({"error": error, "line": line_number}), file=sys.stderr)
                    else:
                        print(encode_result(result))
    finally:
        if source is not sys.stdin:
            source.close()
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
