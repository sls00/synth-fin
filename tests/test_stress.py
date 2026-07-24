"""Unit tests for rate_shock_200bp stress overlay."""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pytest

from synth_fin.decimal_ctx import apply_decimal_context, d_money, d_rate, d_ratio
from synth_fin.derived import annual_debt_service, recompute_derived_fields
from synth_fin.stress.rate_shock import (
    DSCR_FLOOR,
    DSCR_POLICY,
    RATE_SHOCK_200BP,
    SHOCK_RATE_DELTA,
    apply_rate_shock_200bp,
)


@pytest.fixture(autouse=True)
def _decimal_ctx():
    apply_decimal_context()


def _sample_deal(**overrides) -> dict:
    row = recompute_derived_fields(
        {
            "loan_amount": "10_000_000.00",
            "interest_rate": "0.050000",
            "amort_years": 30,
            "io_period_months": 0,
            "ltv": "0.7000",
            "dscr": "1.3500",
            "occupancy_pct": "0.9300",
            "property_id": "test-id",
            "property_type": "MULTIFAMILY",
            "market_msa": "NYC",
            "vintage_year": 2020,
            "total_sf": 100_000,
            "rate_type": "FIX",
            "borrower_entity_type": "LLC",
            "guarantor_strength_score": 70.0,
            "zip_income_quintile": 3,
            "minority_tract_pct": 0.25,
            "default_flag": 0,
            "adverse_action_flag": 0,
            "elevated_credit_risk": 0,
            "risk_grade": "C",
        }
    )
    row.update(overrides)
    return row


def test_rate_shift_plus_200bp():
    deals = pd.DataFrame([_sample_deal()])
    result = apply_rate_shock_200bp(deals)
    row = result.deals.iloc[0]

    assert row["interest_rate"] == d_rate(Decimal("0.050000") + SHOCK_RATE_DELTA)
    assert result.shock_bp == RATE_SHOCK_200BP
    assert result.policy == DSCR_POLICY
    assert result.dscr_floor == DSCR_FLOOR


def test_dscr_compresses_holding_noi_path():
    deals = pd.DataFrame([_sample_deal()])
    pre = deals.iloc[0]
    pre_noi = pre["noi"]
    pre_rate = pre["interest_rate"]

    result = apply_rate_shock_200bp(deals)
    row = result.deals.iloc[0]

    new_rate = d_rate(pre_rate + SHOCK_RATE_DELTA)
    ads = annual_debt_service(row["loan_amount"], new_rate, int(row["amort_years"]))
    expected_dscr = d_ratio(pre_noi / ads)

    assert row["dscr"] == expected_dscr
    assert row["dscr"] < pre["dscr"]
    # NOI may drift slightly from pre-shock due to dscr quantization; identity must hold.
    assert row["noi"] == d_money(row["dscr"] * ads)
    assert abs(row["noi"] - pre_noi) <= d_money("10.00")


def test_derived_identities_hold_after_shock():
    deals = pd.DataFrame([_sample_deal(), _sample_deal(dscr="1.0500")])
    result = apply_rate_shock_200bp(deals)

    for _, row in result.deals.iterrows():
        ads = annual_debt_service(
            row["loan_amount"], row["interest_rate"], int(row["amort_years"])
        )
        assert row["noi"] == d_money(row["dscr"] * ads)
        assert row["appraised_value"] == d_money(row["loan_amount"] / row["ltv"])


def test_dscr_floor_clip_policy():
    # High rate + low DSCR → post-shock DSCR below floor; should clip.
    deals = pd.DataFrame(
        [
            _sample_deal(
                interest_rate="0.100000",
                dscr="1.0000",
            )
        ]
    )
    result = apply_rate_shock_200bp(deals)
    row = result.deals.iloc[0]

    assert row["dscr"] == DSCR_FLOOR
    assert result.affected_n == 1
    assert result.policy == "clip"


def test_risk_grade_refreshed_after_shock():
    deals = pd.DataFrame([_sample_deal(dscr="1.5000", ltv="0.6000")])
    result = apply_rate_shock_200bp(deals)
    row = result.deals.iloc[0]

    assert row["risk_grade"] in {"A", "B", "C", "D"}
    assert row["elevated_credit_risk"] in {0, 1}
