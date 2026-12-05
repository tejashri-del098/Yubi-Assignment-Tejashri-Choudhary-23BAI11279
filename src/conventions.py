from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from .errors import PricingError

ZERO = Decimal("0")


def add_months(value: date, months: int) -> date:
    """Calendar-month addition with end-of-month clipping."""
    total = value.year * 12 + value.month - 1 + months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    return date(year, month, min(value.day, monthrange(year, month)[1]))


def is_business_day(value: date) -> bool:
    # Deliberately calendar-only: an exchange holiday calendar must be supplied upstream.
    return value.weekday() < 5


def adjust_business_day(value: date, convention: str) -> date:
    if convention == "UNADJUSTED":
        return value
    original_month = value.month
    adjusted = value
    while not is_business_day(adjusted):
        adjusted += timedelta(days=1)
    if convention == "MODIFIED_FOLLOWING" and adjusted.month != original_month:
        adjusted = value
        while not is_business_day(adjusted):
            adjusted -= timedelta(days=1)
    return adjusted


def days_in_year(year: int) -> int:
    return 366 if date(year, 12, 31).timetuple().tm_yday == 366 else 365


def year_fraction(start: date, end: date, convention: str) -> Decimal:
    """Return signed year fraction. End-date is excluded, matching market accrual."""
    if start == end:
        return ZERO
    if end < start:
        return -year_fraction(end, start, convention)
    if convention == "ACT/360":
        return Decimal((end - start).days) / Decimal(360)
    if convention == "ACT/365F":
        return Decimal((end - start).days) / Decimal(365)
    if convention == "30E/360":
        d1, d2 = min(start.day, 30), min(end.day, 30)
        return Decimal(360 * (end.year - start.year) + 30 * (end.month - start.month) + d2 - d1) / Decimal(360)
    if convention == "30/360-US":
        d1 = 30 if start.day == 31 else start.day
        d2 = 30 if end.day == 31 and d1 == 30 else end.day
        return Decimal(360 * (end.year - start.year) + 30 * (end.month - start.month) + d2 - d1) / Decimal(360)
    if convention == "ACT/ACT-ISDA":
        total = ZERO
        cursor = start
        while cursor < end:
            boundary = min(end, date(cursor.year + 1, 1, 1))
            total += Decimal((boundary - cursor).days) / Decimal(days_in_year(cursor.year))
            cursor = boundary
        return total
    raise PricingError(f"unsupported day count: {convention}")
