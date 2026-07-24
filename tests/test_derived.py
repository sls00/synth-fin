"""Unit tests for recompute_derived_fields and Decimal quantization."""

from __future__ import annotations

from decimal import Decimal

import pytest

from synth_fin.decimal_ctx import MONEY_QUANTUM, apply_decimal_context, d_money
from synth_fin.derived import annual_debt_service, recompute_derived_fields, risk_grade_from_ratios


@pytest.fixture(autouse=True)
def _decimal_ctx():
    apply_decimal_context()


def _base_row(**overrides):
    row = {
        "loan_amount": "5_000_000.00",
        "interest_rate": "0.055000",
        "amort_years": 30,
        "io_period_months": 0,
        "ltv": "0.7000",
        "dscr": "1.3500",
        "occupancy_pct": "0.9300",
    }
    row.update(overrides)
    return row


def test_recompute_noi_equals_dscr_times_ads():
    out = recompute_derived_fields(_base_row())
    ads = annual_debt_service(out["loan_amount"], out["interest_rate"], out["amort_years"])
    assert out["noi"] == d_money(out["dscr"] * ads)


def test_recompute_ltv_identity():
    out = recompute_derived_fields(_base_row())
    assert out["appraised_value"] == d_money(out["loan_amount"] / out["ltv"])


def test_recompute_io_uses_interest_only_ads():
    out = recompute_derived_fields(_base_row(io_period_months=24))
    ads = d_money(out["loan_amount"] * out["interest_rate"])
    assert out["noi"] == d_money(out["dscr"] * ads)


def test_money_quantized_to_cents():
    out = recompute_derived_fields(_base_row(loan_amount="1234567.891"))
    assert out["loan_amount"] == Decimal("1234567.89")
    assert out["loan_amount"] == out["loan_amount"].quantize(MONEY_QUANTUM)


def test_risk_grade_boundaries():
    assert risk_grade_from_ratios(Decimal("0.65"), Decimal("1.50")) == "A"
    assert risk_grade_from_ratios(Decimal("0.70"), Decimal("1.35")) == "B"
    assert risk_grade_from_ratios(Decimal("0.75"), Decimal("1.25")) == "C"
    assert risk_grade_from_ratios(Decimal("0.80"), Decimal("1.10")) == "D"
