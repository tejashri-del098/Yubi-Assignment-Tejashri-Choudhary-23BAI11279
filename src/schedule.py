from __future__ import annotations

from datetime import date
from decimal import Decimal

from .conventions import add_months, adjust_business_day, year_fraction
from .errors import PricingError
from .models import Bond, Cashflow


def unadjusted_coupon_boundaries(bond: Bond) -> list[date]:
    """Build an issue-to-maturity schedule backwards, avoiding forward drift."""
    if bond.frequency not in (1, 2, 4, 12):
        raise PricingError("frequency must be one of 1, 2, 4, 12")
    if bond.issue_date >= bond.maturity_date:
        raise PricingError("issue_date must precede maturity_date")
    period_months = 12 // bond.frequency
    if bond.first_coupon_date is not None:
        cursor = bond.first_coupon_date
        if not bond.issue_date < cursor <= bond.maturity_date:
            raise PricingError("first_coupon_date must be after issue and at/before maturity")
        # A supplied first date defines a potentially short first stub; then roll forward.
        boundaries = [bond.issue_date]
        while cursor < bond.maturity_date:
            boundaries.append(cursor)
            cursor = add_months(cursor, period_months)
        boundaries.append(bond.maturity_date)
        return boundaries
    boundaries = [bond.maturity_date]
    cursor = bond.maturity_date
    while True:
        previous = add_months(cursor, -period_months)
        if previous <= bond.issue_date:
            boundaries.append(bond.issue_date)
            break
        boundaries.append(previous)
        cursor = previous
    return sorted(set(boundaries))


def build_cashflows(bond: Bond) -> list[Cashflow]:
    dates = unadjusted_coupon_boundaries(bond)
    cashflows: list[Cashflow] = []
    standard_period = Decimal(1) / Decimal(bond.frequency)
    for start, end in zip(dates, dates[1:]):
        accrual = year_fraction(start, end, bond.day_count)
        # Stub coupons are pro-rated against the standard coupon period.
        coupon = bond.face_value * bond.coupon_rate * (accrual / standard_period) / Decimal(bond.frequency)
        payment = adjust_business_day(end, bond.business_day_convention)
        principal = bond.face_value if end == bond.maturity_date else Decimal(0)
        cashflows.append(Cashflow(payment, coupon, principal, start, end))
    if not cashflows:
        raise PricingError("bond creates no coupon periods")
    return cashflows


def accrued_interest(bond: Bond, settlement: date, cashflows: list[Cashflow] | None = None) -> Decimal:
    cashflows = cashflows or build_cashflows(bond)
    if settlement < bond.issue_date or settlement > bond.maturity_date:
        raise PricingError("settlement must be on or between issue and maturity")
    # A coupon paid on settlement is owned by the seller, so the next period begins then.
    for flow in cashflows:
        if settlement <= flow.payment_date:
            if settlement == flow.payment_date:
                return Decimal(0)
            full = year_fraction(flow.accrual_start, flow.accrual_end, bond.day_count)
            elapsed = year_fraction(flow.accrual_start, settlement, bond.day_count)
            return flow.coupon * elapsed / full if full else Decimal(0)
    return Decimal(0)
