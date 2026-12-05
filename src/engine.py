from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
from math import exp

from .conventions import year_fraction
from .errors import PricingError
from .models import Bond, DemandModel, FlatYield, ZeroCurve
from .schedule import accrued_interest, build_cashflows

ZERO, ONE = Decimal(0), Decimal(1)


def _decimal_exp(value: Decimal) -> Decimal:
    # Decimal.exp is deterministic across supported CPython Decimal implementations.
    return value.exp()


def _curve_rate(curve: ZeroCurve, time: Decimal) -> Decimal:
    knots = curve.knots
    if not knots or any(t < ZERO for t, _ in knots):
        raise PricingError("curve must contain non-negative time/rate knots")
    if tuple(sorted(knots)) != knots or len({t for t, _ in knots}) != len(knots):
        raise PricingError("curve times must be strictly increasing")
    if time <= knots[0][0]:
        return knots[0][1]
    if time >= knots[-1][0]:
        return knots[-1][1]
    for (t0, r0), (t1, r1) in zip(knots, knots[1:]):
        if t0 <= time <= t1:
            return r0 + (r1 - r0) * (time - t0) / (t1 - t0)
    raise AssertionError("unreachable")


def discount_factor(time: Decimal, market: FlatYield | ZeroCurve, frequency: int) -> Decimal:
    if time < ZERO:
        raise PricingError("cannot discount a past cashflow")
    if isinstance(market, ZeroCurve):
        return _decimal_exp(-_curve_rate(market, time) * time)
    if market.compounding == "CONTINUOUS":
        return _decimal_exp(-market.annual_yield * time)
    base = ONE + market.annual_yield / Decimal(frequency)
    if base <= ZERO:
        raise PricingError("periodic yield must be greater than -frequency")
    return base ** (-Decimal(frequency) * time)


@dataclass(frozen=True)
class PriceResult:
    bond_id: str
    settlement: date
    clean_price: Decimal
    dirty_price: Decimal
    accrued_interest: Decimal
    macaulay_duration: Decimal
    modified_duration: Decimal | None
    convexity: Decimal
    dv01: Decimal | None
    demand_quantity: Decimal | None

    def as_dict(self) -> dict[str, str]:
        values = self.__dict__.copy()
        return {
            key: value.isoformat() if isinstance(value, date) else (format(value, "f") if isinstance(value, Decimal) else value)
            for key, value in values.items()
        }


def price_bond(bond: Bond, settlement: date, market: FlatYield | ZeroCurve, demand: DemandModel | None = None) -> PriceResult:
    """Price in currency units per bond, with all intermediate arithmetic in Decimal."""
    with localcontext() as context:
        context.prec = 40
        flows = build_cashflows(bond)
        present_values: list[tuple[Decimal, Decimal]] = []
        for flow in flows:
            if flow.payment_date > settlement:
                t = year_fraction(settlement, flow.payment_date, bond.day_count)
                present_values.append((t, flow.amount * discount_factor(t, market, bond.frequency)))
        if not present_values:
            raise PricingError("settlement is after final payment")
        dirty = sum((pv for _, pv in present_values), ZERO)
        accrued = accrued_interest(bond, settlement, flows)
        clean = dirty - accrued
        macaulay = sum((t * pv for t, pv in present_values), ZERO) / dirty
        convexity = sum((t * t * pv for t, pv in present_values), ZERO) / dirty
        modified: Decimal | None = None
        dv01: Decimal | None = None
        if isinstance(market, FlatYield) and market.compounding == "PERIODIC":
            denominator = ONE + market.annual_yield / Decimal(bond.frequency)
            modified = macaulay / denominator
            dv01 = dirty * modified * Decimal("0.0001")
        quantity: Decimal | None = None
        if demand is not None:
            if demand.reference_price <= ZERO or demand.base_quantity < ZERO:
                raise PricingError("demand reference_price must be positive and base_quantity non-negative")
            # Constant-elasticity demand. Price is dirty so coupon entitlement is not hidden.
            if dirty <= ZERO:
                raise PricingError("positive price required for demand model")
            quantity = demand.base_quantity * (dirty / demand.reference_price) ** demand.own_price_elasticity
        return PriceResult(bond.bond_id, settlement, clean, dirty, accrued, macaulay, modified, convexity, dv01, quantity)
