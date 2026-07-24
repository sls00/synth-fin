"""Constraint validator — fail fast, name the stage (eng decision #2)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pandas as pd

from synth_fin.decimal_ctx import MONEY_QUANTUM, d_money, d_rate, d_ratio
from synth_fin.derived import annual_debt_service
from synth_fin.schema import (
    DSCR_BOUNDS,
    LOAN_BOUNDS,
    LTV_BOUNDS,
    MONEY_FIELDS,
    OCCUPANCY_BOUNDS,
    RATE_BOUNDS,
    SCHEMA_FIELD_NAMES,
)


class ConstraintError(RuntimeError):
    """Raised when a named validation stage fails."""

    def __init__(self, stage: str, message: str):
        self.stage = stage
        super().__init__(f"[{stage}] {message}")


def _as_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def validate_deal_row(row: dict, *, row_index: int | None = None) -> None:
    """Validate a single deal-level row. Raises ConstraintError on first failure."""
    loc = f"row={row_index}" if row_index is not None else "row"

    missing = [f for f in SCHEMA_FIELD_NAMES if f not in row]
    if missing:
        raise ConstraintError(
            "schema.required_fields",
            f"{loc}: missing fields {missing}",
        )

    # Monetary fields must be Decimal (or Decimal-string already quantized)
    for field in MONEY_FIELDS:
        val = row[field]
        if not isinstance(val, Decimal):
            raise ConstraintError(
                "decimal.money",
                f"{loc}: {field} must be Decimal, got {type(val).__name__}",
            )
        if val != val.quantize(MONEY_QUANTUM):
            raise ConstraintError(
                "decimal.money",
                f"{loc}: {field}={val} not quantized to {MONEY_QUANTUM}",
            )

    loan = d_money(row["loan_amount"])
    rate = d_rate(row["interest_rate"])
    ltv = d_ratio(row["ltv"])
    dscr = d_ratio(row["dscr"])
    occ = d_ratio(row["occupancy_pct"])
    noi = d_money(row["noi"])
    appraised = d_money(row["appraised_value"])

    lo, hi = LOAN_BOUNDS
    if not (Decimal(str(lo)) <= loan <= Decimal(str(hi))):
        raise ConstraintError(
            "bounds.loan_amount",
            f"{loc}: loan_amount={loan} outside [{lo}, {hi}]",
        )

    lo, hi = RATE_BOUNDS
    if not (Decimal(str(lo)) <= rate <= Decimal(str(hi))):
        raise ConstraintError(
            "bounds.interest_rate",
            f"{loc}: interest_rate={rate} outside [{lo}, {hi}]",
        )

    lo, hi = LTV_BOUNDS
    if not (Decimal(str(lo)) <= ltv <= Decimal(str(hi))):
        raise ConstraintError(
            "bounds.ltv",
            f"{loc}: ltv={ltv} outside [{lo}, {hi}]",
        )

    lo, hi = DSCR_BOUNDS
    if not (Decimal(str(lo)) <= dscr <= Decimal(str(hi))):
        raise ConstraintError(
            "bounds.dscr",
            f"{loc}: dscr={dscr} outside [{lo}, {hi}]",
        )

    lo, hi = OCCUPANCY_BOUNDS
    if not (Decimal(str(lo)) <= occ <= Decimal(str(hi))):
        raise ConstraintError(
            "bounds.occupancy_pct",
            f"{loc}: occupancy_pct={occ} outside [{lo}, {hi}]",
        )

    # Cross-field identities after recompute
    io = int(row["io_period_months"])
    amort = int(row["amort_years"])
    if io > 0:
        ads = d_money(loan * rate)
    else:
        ads = annual_debt_service(loan, rate, amort)
    expected_noi = d_money(dscr * ads)
    if noi != expected_noi:
        raise ConstraintError(
            "identity.noi",
            f"{loc}: noi={noi} != dscr*ads={expected_noi}",
        )

    if ltv > 0:
        expected_ltv = d_ratio(loan / appraised) if appraised > 0 else None
        if expected_ltv is not None and expected_ltv != ltv:
            raise ConstraintError(
                "identity.ltv",
                f"{loc}: ltv={ltv} != loan/appraised={expected_ltv}",
            )


def validate_deals(df: pd.DataFrame, *, max_rows: int | None = None) -> None:
    """Validate all rows; fail fast on first constraint violation."""
    if df.empty:
        raise ConstraintError("schema.empty", "output DataFrame is empty")

    n = len(df) if max_rows is None else min(len(df), max_rows)
    for i in range(n):
        row = df.iloc[i].to_dict()
        validate_deal_row(row, row_index=i)
