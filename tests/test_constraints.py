"""Constraint validator tests — fail fast with named stages."""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pytest

from synth_fin.constraints import ConstraintError, validate_deal_row, validate_deals
from synth_fin.decimal_ctx import apply_decimal_context
from synth_fin.derived import recompute_derived_fields, risk_grade_from_ratios


@pytest.fixture(autouse=True)
def _decimal_ctx():
    apply_decimal_context()


def _valid_row(**overrides) -> dict:
    row = {
        "property_id": "test-id",
        "property_type": "multifamily",
        "market_msa": "Dallas-Fort Worth-Arlington, TX",
        "vintage_year": 2018,
        "total_sf": 100_000,
        "occupancy_pct": 0.93,
        "loan_amount": 5_000_000,
        "interest_rate": 0.055,
        "rate_type": "FIX",
        "amort_years": 30,
        "io_period_months": 0,
        "ltv": 0.70,
        "dscr": 1.35,
        "borrower_entity_type": "llc",
        "guarantor_strength_score": 65.0,
        "zip_income_quintile": 3,
        "minority_tract_pct": 0.25,
        "default_flag": 0,
        "adverse_action_flag": 0,
        "elevated_credit_risk": 0,
    }
    row.update(overrides)
    row = recompute_derived_fields(row)
    row["risk_grade"] = risk_grade_from_ratios(row["ltv"], row["dscr"])
    row["elevated_credit_risk"] = int(
        (row["ltv"] > Decimal("0.75")) or (row["dscr"] < Decimal("1.25"))
    )
    return row


def test_valid_row_passes():
    validate_deal_row(_valid_row())


def test_ltv_out_of_bounds_names_stage():
    row = _valid_row()
    row["ltv"] = Decimal("0.95")
    with pytest.raises(ConstraintError, match=r"\[bounds\.ltv\]"):
        validate_deal_row(row)


def test_non_decimal_money_fails():
    row = _valid_row()
    row["loan_amount"] = 5_000_000.0  # float — not allowed
    with pytest.raises(ConstraintError, match=r"\[decimal\.money\]"):
        validate_deal_row(row)


def test_noi_identity_failure():
    row = _valid_row()
    row["noi"] = Decimal("1.00")
    with pytest.raises(ConstraintError, match=r"\[identity\.noi\]"):
        validate_deal_row(row)


def test_validate_deals_empty():
    with pytest.raises(ConstraintError, match=r"\[schema\.empty\]"):
        validate_deals(pd.DataFrame())
