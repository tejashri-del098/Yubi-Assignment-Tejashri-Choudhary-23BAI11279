from datetime import date
from decimal import Decimal, localcontext
import unittest

from src.engine import discount_factor, price_bond
from src.errors import PricingError
from src.io import parse_request
from src.models import Bond, DemandModel, FlatYield, ZeroCurve
from src.schedule import accrued_interest, build_cashflows, unadjusted_coupon_boundaries


def bond(**overrides):
    fields = dict(
        bond_id="TST", issue_date=date(2024, 1, 15), maturity_date=date(2029, 1, 15), coupon_rate=Decimal("0.05"),
        face_value=Decimal("1000"), frequency=2, day_count="30/360-US",
    )
    fields.update(overrides)
    return Bond(**fields)


class PricingInvariantTests(unittest.TestCase):
 def test_clean_dirty_identity_is_exact(self):
    instrument = bond()
    result = price_bond(instrument, date(2026, 3, 15), FlatYield(Decimal("0.06")))
    with localcontext() as context:
        context.prec = 40
        self.assertEqual(result.dirty_price, result.clean_price + result.accrued_interest)


 def test_price_monotonically_falls_when_yield_rises(self):
    instrument = bond()
    low = price_bond(instrument, date(2026, 3, 15), FlatYield(Decimal("0.04"))).dirty_price
    high = price_bond(instrument, date(2026, 3, 15), FlatYield(Decimal("0.08"))).dirty_price
    self.assertGreater(low, high)


 def test_zero_coupon_matches_closed_form_periodic_formula(self):
    instrument = bond(coupon_rate=Decimal("0"), issue_date=date(2025, 1, 1), maturity_date=date(2028, 1, 1), frequency=1, day_count="ACT/365F")
    settlement, y = date(2026, 1, 1), Decimal("0.05")
    actual = price_bond(instrument, settlement, FlatYield(y)).dirty_price
    with localcontext() as context:
        context.prec = 40
        self.assertEqual(actual, Decimal("1000") / (Decimal("1.05") ** 2))


 def test_schedule_is_ordered_and_principal_paid_once(self):
    flows = build_cashflows(bond())
    self.assertEqual([f.payment_date for f in flows], sorted(f.payment_date for f in flows))
    self.assertEqual(sum(f.principal for f in flows), Decimal("1000"))
    self.assertEqual(sum(f.principal > 0 for f in flows), 1)


 def test_settlement_on_coupon_has_no_accrued_interest(self):
    instrument = bond()
    self.assertEqual(accrued_interest(instrument, date(2026, 7, 15)), 0)


 def test_constant_elasticity_reduces_quantity_as_price_rises(self):
    instrument = bond()
    demand = DemandModel(Decimal("1000"), Decimal("1000"), Decimal("-1.2"))
    low_yield = price_bond(instrument, date(2026, 3, 15), FlatYield(Decimal("0.03")), demand).demand_quantity
    high_yield = price_bond(instrument, date(2026, 3, 15), FlatYield(Decimal("0.09")), demand).demand_quantity
    self.assertLess(low_yield, high_yield)  # higher yield -> lower price -> higher demand


 def test_curve_interpolation_and_extrapolation_are_deterministic(self):
    curve = ZeroCurve(((Decimal("0"), Decimal("0.02")), (Decimal("2"), Decimal("0.04"))))
    self.assertEqual(discount_factor(Decimal("1"), curve, 2), (-Decimal("0.03")).exp())
    self.assertEqual(discount_factor(Decimal("3"), curve, 2), (-Decimal("0.12")).exp())


 def test_rejects_invalid_negative_periodic_discount_base(self):
    with self.assertRaises(PricingError):
        discount_factor(Decimal("1"), FlatYield(Decimal("-2")), 2)

 def test_rejects_unsupported_term_sheet_conventions(self):
    raw = {"bond_id":"bad", "issue_date":"2024-01-01", "maturity_date":"2025-01-01", "coupon_rate":"0", "face_value":"100", "frequency":1, "day_count":"ACT/999", "settlement":"2024-01-02", "market":{"annual_yield":"0.01"}}
    with self.assertRaisesRegex(PricingError, "unsupported day_count"):
        parse_request(raw)


 def test_stub_schedule_includes_issue_and_maturity(self):
    instrument = bond(issue_date=date(2024, 3, 20), maturity_date=date(2025, 1, 15), frequency=2)
    boundaries = unadjusted_coupon_boundaries(instrument)
    self.assertEqual(boundaries[0], instrument.issue_date)
    self.assertEqual(boundaries[-1], instrument.maturity_date)

 def test_explicit_first_coupon_rolls_forward_without_losing_maturity(self):
    instrument = bond(issue_date=date(2024, 1, 15), first_coupon_date=date(2024, 4, 15))
    boundaries = unadjusted_coupon_boundaries(instrument)
    self.assertEqual(boundaries[:3], [date(2024, 1, 15), date(2024, 4, 15), date(2024, 10, 15)])
    self.assertEqual(boundaries[-1], date(2029, 1, 15))
