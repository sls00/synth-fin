"""Shared derived-field recompute (design eng decision #3)."""

from __future__ import annotations

from decimal import Decimal

from synth_fin.decimal_ctx import d_money, d_rate, d_ratio


def annual_debt_service(
    loan_amount: Decimal, interest_rate: Decimal, amort_years: int
) -> Decimal:
    """Standard amortizing annual debt service; IO handled by caller via rate*balance."""
    if amort_years <= 0:
        return d_money(loan_amount * interest_rate)
    r = interest_rate / Decimal(12)
    n = Decimal(amort_years * 12)
    if r == 0:
        monthly = loan_amount / n
    else:
        factor = (Decimal(1) + r) ** n
        monthly = loan_amount * r * factor / (factor - Decimal(1))
    return d_money(monthly * Decimal(12))


def recompute_derived_fields(row: dict) -> dict:
    """Recompute noi / gpr / vacancy / debt_yield / appraised_value from Decimal inputs.

    Called identically after base generation, stress overlay, and bias injection.
    """
    loan = d_money(row["loan_amount"])
    rate = d_rate(row["interest_rate"])
    amort = int(row["amort_years"])
    io = int(row["io_period_months"])
    dscr = d_ratio(row["dscr"])
    ltv = d_ratio(row["ltv"])
    occupancy = d_ratio(row["occupancy_pct"])

    if io > 0:
        ads = d_money(loan * rate)
    else:
        ads = annual_debt_service(loan, rate, amort)

    noi = d_money(dscr * ads)
    other_income = d_money(noi * Decimal("0.05"))
    egi = d_money(noi - other_income)
    if occupancy <= 0:
        occupancy = Decimal("0.01")
    gpr = (
        d_money((egi + other_income) / occupancy)
        if occupancy < 1
        else d_money(egi + other_income)
    )
    vacancy_loss = d_money(gpr * (Decimal(1) - occupancy))
    appraised = d_money(loan / ltv) if ltv > 0 else d_money(0)
    debt_yield = d_ratio(noi / loan) if loan > 0 else d_ratio(0)

    out = dict(row)
    out.update(
        {
            "loan_amount": loan,
            "interest_rate": rate,
            "ltv": ltv,
            "dscr": dscr,
            "occupancy_pct": occupancy,
            "noi": noi,
            "gross_potential_rent": gpr,
            "vacancy_loss": vacancy_loss,
            "other_income": other_income,
            "debt_yield": debt_yield,
            "appraised_value": appraised,
        }
    )
    return out


def risk_grade_from_ratios(ltv: Decimal, dscr: Decimal) -> str:
    if dscr >= Decimal("1.50") and ltv <= Decimal("0.65"):
        return "A"
    if dscr >= Decimal("1.35") and ltv <= Decimal("0.70"):
        return "B"
    if dscr >= Decimal("1.25") and ltv <= Decimal("0.75"):
        return "C"
    return "D"
