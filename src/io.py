from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from typing import Any

from .errors import PricingError
from .models import Bond, DemandModel, FlatYield, ZeroCurve


def _date(value: Any, name: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise PricingError(f"{name} must be YYYY-MM-DD") from exc


def _decimal(value: Any, name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise PricingError(f"{name} must be a decimal") from exc
    if not result.is_finite():
        raise PricingError(f"{name} must be finite")
    return result


def parse_request(raw: dict[str, Any]) -> tuple[Bond, date, FlatYield | ZeroCurve, DemandModel | None]:
    required = ("bond_id", "issue_date", "maturity_date", "coupon_rate", "face_value", "frequency", "day_count", "settlement", "market")
    missing = [key for key in required if key not in raw]
    if missing:
        raise PricingError("missing fields: " + ", ".join(missing))
    try:
        frequency = int(raw["frequency"])
    except (TypeError, ValueError) as exc:
        raise PricingError("frequency must be an integer") from exc
    if str(raw["frequency"]) not in {str(frequency), f"{frequency}.0"}:
        raise PricingError("frequency must be an integer")
    day_count = str(raw["day_count"])
    if day_count not in {"ACT/ACT-ISDA", "ACT/360", "ACT/365F", "30/360-US", "30E/360"}:
        raise PricingError("unsupported day_count")
    business_day_convention = str(raw.get("business_day_convention", "UNADJUSTED"))
    if business_day_convention not in {"UNADJUSTED", "FOLLOWING", "MODIFIED_FOLLOWING"}:
        raise PricingError("unsupported business_day_convention")
    bond = Bond(
        bond_id=str(raw["bond_id"]), issue_date=_date(raw["issue_date"], "issue_date"), maturity_date=_date(raw["maturity_date"], "maturity_date"),
        coupon_rate=_decimal(raw["coupon_rate"], "coupon_rate"), face_value=_decimal(raw["face_value"], "face_value"), frequency=frequency,
        day_count=day_count, business_day_convention=business_day_convention,
        first_coupon_date=_date(raw["first_coupon_date"], "first_coupon_date") if raw.get("first_coupon_date") else None,
    )
    if bond.face_value <= 0 or bond.coupon_rate < 0:
        raise PricingError("face_value must be positive and coupon_rate non-negative")
    market_raw = raw["market"]
    if not isinstance(market_raw, dict):
        raise PricingError("market must be an object")
    if market_raw.get("type", "flat") == "flat":
        compounding = str(market_raw.get("compounding", "PERIODIC"))
        if compounding not in {"PERIODIC", "CONTINUOUS"}:
            raise PricingError("market.compounding must be PERIODIC or CONTINUOUS")
        market = FlatYield(_decimal(market_raw.get("annual_yield"), "annual_yield"), compounding)
    elif market_raw.get("type") == "zero_curve":
        knots = tuple((_decimal(item["time"], "curve time"), _decimal(item["rate"], "curve rate")) for item in market_raw.get("knots", []))
        market = ZeroCurve(knots)
    else:
        raise PricingError("market.type must be flat or zero_curve")
    demand = None
    if raw.get("demand") is not None:
        d = raw["demand"]
        demand = DemandModel(_decimal(d["base_quantity"], "base_quantity"), _decimal(d["reference_price"], "reference_price"), _decimal(d["own_price_elasticity"], "own_price_elasticity"))
    return bond, _date(raw["settlement"], "settlement"), market, demand


def encode_result(result: dict[str, Any]) -> str:
    return json.dumps(result, separators=(",", ":"), sort_keys=True, allow_nan=False)
