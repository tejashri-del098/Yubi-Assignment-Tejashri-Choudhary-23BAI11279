from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

DayCount = Literal["ACT/ACT-ISDA", "ACT/360", "ACT/365F", "30/360-US", "30E/360"]
BusinessDayConvention = Literal["UNADJUSTED", "FOLLOWING", "MODIFIED_FOLLOWING"]


@dataclass(frozen=True)
class Bond:
    bond_id: str
    issue_date: date
    maturity_date: date
    coupon_rate: Decimal
    face_value: Decimal
    frequency: int
    day_count: DayCount
    business_day_convention: BusinessDayConvention = "UNADJUSTED"
    first_coupon_date: date | None = None


@dataclass(frozen=True)
class FlatYield:
    annual_yield: Decimal
    compounding: Literal["PERIODIC", "CONTINUOUS"] = "PERIODIC"


@dataclass(frozen=True)
class ZeroCurve:
    """Continuously compounded zero rates with linear interpolation in time."""
    knots: tuple[tuple[Decimal, Decimal], ...]


@dataclass(frozen=True)
class DemandModel:
    base_quantity: Decimal
    reference_price: Decimal
    own_price_elasticity: Decimal


@dataclass(frozen=True)
class Cashflow:
    payment_date: date
    coupon: Decimal
    principal: Decimal
    accrual_start: date
    accrual_end: date

    @property
    def amount(self) -> Decimal:
        return self.coupon + self.principal

