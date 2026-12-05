# Deterministic Bond Pricing Engine

A dependency-free Python 3.12 engine for deterministic fixed-rate bond valuation. It consumes JSON Lines, emits one canonical JSON result per input record, and separates parsing, convention calculation, schedule construction, pricing, and the CLI adapter.

## One-command execution

```sh
make run
```

This prices `data/sample_requests.jsonl` end-to-end. It completes in well under three minutes and requires only Python 3.12+. For the pinned production image, use `make docker-run`. The image is pinned to `python:3.12.8-slim-bookworm` and has no runtime packages to resolve.

## Verify invariants

```sh
make test
```

The test suite uses the Python standard library, so it has no unpinned development dependency.

## Input contract

Each input line is a JSON object. Decimal fields should be supplied as strings to prevent a caller's binary floating-point conversion. Required fields are `bond_id`, `issue_date`, `maturity_date`, `coupon_rate`, `face_value`, `frequency`, `day_count`, `settlement`, and `market`.

`day_count` supports `ACT/ACT-ISDA`, `ACT/360`, `ACT/365F`, `30/360-US`, and `30E/360`. Coupon frequency is 1, 2, 4, or 12. `business_day_convention` is `UNADJUSTED`, `FOLLOWING`, or `MODIFIED_FOLLOWING`; this self-contained implementation handles weekends and deliberately requires an upstream holiday calendar for market-specific holidays.

`market` is either `{ "type": "flat", "annual_yield": "0.061", "compounding": "PERIODIC" }` or `{ "type": "zero_curve", "knots": [{"time":"1", "rate":"0.04"}] }`. Curve rates are continuously compounded, linearly interpolated in time, and flat-extrapolated outside supplied knots. An optional `demand` object supplies `base_quantity`, `reference_price`, and `own_price_elasticity` for a constant-elasticity demand estimate.

## Architecture flow

```text
JSONL -> strict parse/Decimal validation -> term-sheet conventions -> coupon schedule
      -> discounted future cash flows -> clean/dirty price + risk + demand -> canonical JSONL
```

The engine never uses binary float for financial math. It evaluates each request independently, making it safe to shard by input line while retaining deterministic output for a given record.

For CPU-bound batch pricing, pass `--workers N` (for example, `python3 -m src.cli --input portfolio.jsonl --workers 8`). It uses isolated processes and order-preserving collection, so parallel output matches single-worker output byte-for-byte.

## Operational notes

Malformed records are reported to stderr with their input line and return a non-zero process status; valid independent records are still emitted. Output numeric values are decimal strings to preserve precision across systems.
