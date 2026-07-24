"""+200bp parallel rate shock overlay with DSCR compression."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pandas as pd

from synth_fin.decimal_ctx import d_rate, d_ratio
from synth_fin.derived import annual_debt_service, recompute_derived_fields, risk_grade_from_ratios
from synth_fin.schema import DSCR_BOUNDS, RATE_BOUNDS

# Wedge defaults — recorded in manifest stress.apply and config_hash.
RATE_SHOCK_200BP = 200
DSCR_FLOOR = Decimal(str(DSCR_BOUNDS[0]))
DSCR_POLICY = "clip"  # clip dscr to floor when shock compresses below bound
SHOCK_RATE_DELTA = Decimal("0.02")  # 200bp


@dataclass(frozen=True)
class StressApplyResult:
    """Facts returned from a stress overlay for manifest + config_hash."""

    scenario: str
    shock_bp: int
    dscr_floor: Decimal
    policy: str
    affected_n: int
    deals: pd.DataFrame

    def manifest_facts(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "shock_bp": self.shock_bp,
            "dscr_floor": str(self.dscr_floor),
            "policy": self.policy,
            "affected_n": self.affected_n,
        }

    def config_params(self) -> dict[str, Any]:
        return {
            "shock_bp": self.shock_bp,
            "dscr_floor": str(self.dscr_floor),
            "policy": self.policy,
        }


def _clip_rate(rate: Decimal) -> Decimal:
    lo, hi = (Decimal(str(b)) for b in RATE_BOUNDS)
    return d_rate(min(max(rate, lo), hi))


def _row_ads(loan: Decimal, rate: Decimal, amort_years: int, io_months: int) -> Decimal:
    if io_months > 0:
        from synth_fin.decimal_ctx import d_money

        return d_money(loan * rate)
    return annual_debt_service(loan, rate, amort_years)


def apply_rate_shock_200bp(deals: pd.DataFrame) -> StressApplyResult:
    """Parallel +200bp shift on interest_rate; hold NOI, recompute DSCR + derived fields.

  Policy: when post-shock DSCR falls below ``DSCR_FLOOR``, clip DSCR to the floor
  (``affected_n`` counts clipped rows). NOI is then recomputed via the shared
  ``recompute_derived_fields()`` so identities hold at the clipped DSCR.
    """
    affected_n = 0
    rows: list[dict] = []

    for row in deals.to_dict(orient="records"):
        loan = row["loan_amount"]
        old_rate = d_rate(row["interest_rate"])
        amort = int(row["amort_years"])
        io = int(row["io_period_months"])

        pre_noi = row["noi"]
        old_ads = _row_ads(loan, old_rate, amort, io)

        new_rate = _clip_rate(old_rate + SHOCK_RATE_DELTA)
        new_ads = _row_ads(loan, new_rate, amort, io)

        if new_ads > 0:
            new_dscr = d_ratio(pre_noi / new_ads)
        else:
            new_dscr = d_ratio(row["dscr"])

        if new_dscr < DSCR_FLOOR:
            new_dscr = d_ratio(DSCR_FLOOR)
            affected_n += 1

        shocked = dict(row)
        shocked["interest_rate"] = new_rate
        shocked["dscr"] = new_dscr
        shocked = recompute_derived_fields(shocked)

        shocked["risk_grade"] = risk_grade_from_ratios(shocked["ltv"], shocked["dscr"])
        shocked["elevated_credit_risk"] = int(
            (shocked["ltv"] > Decimal("0.75")) or (shocked["dscr"] < Decimal("1.25"))
        )

        rows.append(shocked)

    return StressApplyResult(
        scenario="rate_shock_200bp",
        shock_bp=RATE_SHOCK_200BP,
        dscr_floor=DSCR_FLOOR,
        policy=DSCR_POLICY,
        affected_n=affected_n,
        deals=pd.DataFrame(rows),
    )
