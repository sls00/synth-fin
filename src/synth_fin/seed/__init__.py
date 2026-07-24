"""Seed loaders: aggregate-calibrated default + optional MLPD panel."""

from __future__ import annotations

import uuid
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

from synth_fin.constraints import ConstraintError
from synth_fin.derived import recompute_derived_fields, risk_grade_from_ratios

REPO_ROOT = Path(__file__).resolve().parents[3]
AGGREGATES_PATH = REPO_ROOT / "data" / "aggregates" / "mlpd_vintage_summary_2025q3.csv"
RAW_DIR = REPO_ROOT / "data" / "raw"

PUBLISHED_DEFAULT_UPB_RATE = Decimal("0.0013")

MLPD_PANEL_COLUMNS = [
    "lnno",
    "quarter",
    "mrtg_status",
    "amt_upb_endg",
    "liq_dte",
    "liq_upb_amt",
    "dt_sold",
    "cd_fxfltr",
    "cnt_amtn_per",
    "cnt_blln_term",
    "cnt_io_per",
    "dt_io_end",
    "cnt_mrtg_term",
    "cnt_rsdntl_unit",
    "cnt_yld_maint",
    "code_int",
    "rate_dcr",
    "rate_int",
    "rate_ltv",
    "amt_upb_pch",
    "dt_fund",
    "dt_mty",
    "code_st",
    "geographical_region",
    "id_link_grp",
    "Lien_number",
    "Code_sr",
    "REO_Operating_ExpInc",
    "PreFcl_Fcl_ExpInc",
    "Selling_ExpInc",
    "Sales_Price",
    "Dealname",
    "Securitized",
    "Flag_Defeased",
    "Credit_loss",
]

DEFAULT_STATUS_CODES = {"250", "300", "450"}

ENTITY_TYPES = np.array(
    ["llc", "lp", "corporation", "reit", "individual", "trust"], dtype=object
)
PROPERTY_TYPES = np.array(
    ["multifamily", "garden", "midrise", "highrise", "senior"], dtype=object
)
MSA_PRIORS = np.array(
    [
        "New York-Newark-Jersey City, NY-NJ-PA",
        "Los Angeles-Long Beach-Anaheim, CA",
        "Chicago-Naperville-Elgin, IL-IN-WI",
        "Dallas-Fort Worth-Arlington, TX",
        "Houston-The Woodlands-Sugar Land, TX",
        "Washington-Arlington-Alexandria, DC-VA-MD-WV",
        "Miami-Fort Lauderdale-Pompano Beach, FL",
        "Atlanta-Sandy Springs-Alpharetta, GA",
        "Phoenix-Mesa-Chandler, AZ",
        "Boston-Cambridge-Newton, MA-NH",
    ],
    dtype=object,
)


def load_vintage_aggregates(path: Path = AGGREGATES_PATH) -> pd.DataFrame:
    if not path.is_file():
        raise ConstraintError(
            "seed.aggregates",
            f"missing aggregate seed file: {path}",
        )
    df = pd.read_csv(path)
    df["defaulted_upb_mm"] = df["defaulted_upb_mm"].fillna(0.0)
    df["credit_loss_mm"] = df["credit_loss_mm"].fillna(0.0)
    df["approx_default_rate"] = np.where(
        df["total_orig_upb_mm"] > 0,
        df["defaulted_upb_mm"].clip(lower=0) / df["total_orig_upb_mm"],
        0.0,
    )
    return df


def build_aggregate_calibrated_seed(
    n: int = 5000,
    rng: np.random.Generator | None = None,
    aggregates: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Deal-level seed matched to published vintage moments (not loan-level MLPD)."""
    rng = rng or np.random.default_rng(42)
    agg = aggregates if aggregates is not None else load_vintage_aggregates()
    weights = agg["cnt_loans"].to_numpy(dtype=float)
    weights = weights / weights.sum()
    idxs = rng.choice(len(agg), size=n, replace=True, p=weights)

    rows: list[dict] = []
    for i in idxs:
        v = agg.iloc[int(i)]
        year = int(v["year"])
        mean_upb = float(v["avg_orig_upb_mm"]) * 1_000_000.0
        mean_ltv = float(v["avg_ltv"])
        mean_dcr = float(v["avg_dcr"])
        mean_rate = float(v["avg_interest_rate"])
        p_default = float(v["approx_default_rate"])

        loan = float(rng.lognormal(mean=np.log(mean_upb), sigma=0.35))
        loan = float(np.clip(loan, 500_000.0, 250_000_000.0))
        ltv = float(np.clip(rng.normal(mean_ltv, 0.06), 0.35, 0.90))
        dscr = float(np.clip(rng.normal(mean_dcr, 0.25), 0.80, 3.50))
        rate = float(np.clip(rng.normal(mean_rate, 0.004), 0.015, 0.12))
        ltv = float(
            np.clip(
                ltv + 0.04 * (mean_dcr - dscr) + 2.0 * (rate - mean_rate),
                0.35,
                0.90,
            )
        )

        amort_years = int(rng.choice([25, 30, 35, 40], p=[0.15, 0.55, 0.20, 0.10]))
        io_months = int(rng.choice([0, 12, 24, 36, 60], p=[0.45, 0.15, 0.20, 0.15, 0.05]))
        rate_type = "FIX" if rng.random() < 0.85 else "VAR"
        occupancy = float(np.clip(rng.normal(0.93, 0.04), 0.70, 0.99))
        total_sf = int(np.clip(rng.lognormal(mean=11.5, sigma=0.5), 20_000, 2_000_000))

        default_flag = int(rng.random() < max(p_default, 0.0))
        if rng.random() < 0.02 * max(0.0, (ltv - 0.70) / 0.20) + 0.02 * max(
            0.0, (1.25 - dscr) / 0.45
        ):
            default_flag = 1

        elevated = int((ltv > 0.75) or (dscr < 1.25))
        adverse = int(rng.random() < 0.04)

        row = {
            "property_id": str(uuid.uuid4()),
            "property_type": str(
                rng.choice(PROPERTY_TYPES, p=[0.55, 0.20, 0.12, 0.08, 0.05])
            ),
            "market_msa": str(rng.choice(MSA_PRIORS)),
            "vintage_year": year,
            "total_sf": total_sf,
            "occupancy_pct": occupancy,
            "loan_amount": loan,
            "interest_rate": rate,
            "rate_type": rate_type,
            "amort_years": amort_years,
            "io_period_months": io_months,
            "ltv": ltv,
            "dscr": dscr,
            "borrower_entity_type": str(
                rng.choice(ENTITY_TYPES, p=[0.45, 0.25, 0.12, 0.08, 0.05, 0.05])
            ),
            "guarantor_strength_score": float(np.clip(rng.normal(65, 15), 0, 100)),
            "zip_income_quintile": int(rng.integers(1, 6)),
            "minority_tract_pct": float(np.clip(rng.beta(2.0, 5.0), 0, 1)),
            "default_flag": default_flag,
            "adverse_action_flag": adverse,
            "elevated_credit_risk": elevated,
        }
        row = recompute_derived_fields(row)
        row["risk_grade"] = risk_grade_from_ratios(row["ltv"], row["dscr"])
        rows.append(row)

    return pd.DataFrame(rows)


def find_mlpd_panel_file(raw_dir: Path = RAW_DIR) -> Path | None:
    if not raw_dir.is_dir():
        return None
    candidates = list(raw_dir.rglob("mlpdy*.txt")) + list(raw_dir.rglob("*mlpd*txt*.txt"))
    return candidates[0] if candidates else None


def wrangle_mlpd_panel_to_deals(panel_path: Path) -> pd.DataFrame:
    """Panel wrangler against published MLPD schema (activates when raw file present)."""
    try:
        df = pd.read_csv(
            panel_path,
            sep="|",
            header=None,
            names=MLPD_PANEL_COLUMNS,
            dtype=str,
            low_memory=False,
        )
    except OSError as exc:
        raise ConstraintError(
            "seed.mlpd_read",
            f"interrupted/failed reading {panel_path}: {exc}",
        ) from exc

    for col in ["rate_dcr", "rate_int", "rate_ltv", "amt_upb_pch", "cnt_amtn_per", "cnt_io_per"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["is_default_q"] = df["mrtg_status"].isin(DEFAULT_STATUS_CODES)
    lifetime = df.groupby("lnno", as_index=False).agg(
        default_flag=("is_default_q", "max"),
        market_msa=("geographical_region", "first"),
        rate_type=("code_int", "first"),
        dscr=("rate_dcr", "first"),
        interest_rate=("rate_int", "first"),
        ltv=("rate_ltv", "first"),
        loan_amount=("amt_upb_pch", "first"),
        amort_months=("cnt_amtn_per", "first"),
        io_period_months=("cnt_io_per", "first"),
        dt_fund=("dt_fund", "first"),
        units=("cnt_rsdntl_unit", "first"),
        senior_code=("Code_sr", "first"),
    )
    lifetime = lifetime.dropna(subset=["loan_amount", "interest_rate", "ltv", "dscr"])
    lifetime["vintage_year"] = pd.to_datetime(lifetime["dt_fund"], errors="coerce").dt.year
    lifetime["amort_years"] = (lifetime["amort_months"].fillna(360) / 12).round().astype(int)
    lifetime["io_period_months"] = lifetime["io_period_months"].fillna(0).astype(int)
    lifetime["default_flag"] = lifetime["default_flag"].astype(int)

    rows = []
    rng = np.random.default_rng(7)
    for _, r in lifetime.iterrows():
        prop_type = (
            "senior"
            if pd.notna(r["senior_code"]) and str(r["senior_code"]).strip()
            else "multifamily"
        )
        units = float(r["units"]) if pd.notna(r["units"]) else float(rng.integers(50, 400))
        total_sf = int(max(15_000, units * float(rng.normal(950, 80))))
        occupancy = float(np.clip(rng.normal(0.93, 0.04), 0.70, 0.99))
        row = {
            "property_id": str(uuid.uuid4()),
            "property_type": prop_type,
            "market_msa": r["market_msa"]
            if pd.notna(r["market_msa"])
            else str(rng.choice(MSA_PRIORS)),
            "vintage_year": int(r["vintage_year"]) if pd.notna(r["vintage_year"]) else 2015,
            "total_sf": total_sf,
            "occupancy_pct": occupancy,
            "loan_amount": float(r["loan_amount"]),
            "interest_rate": float(r["interest_rate"]),
            "rate_type": r["rate_type"] if pd.notna(r["rate_type"]) else "FIX",
            "amort_years": int(r["amort_years"]),
            "io_period_months": int(r["io_period_months"]),
            "ltv": float(r["ltv"]),
            "dscr": float(r["dscr"]),
            "borrower_entity_type": str(rng.choice(ENTITY_TYPES)),
            "guarantor_strength_score": float(np.clip(rng.normal(65, 15), 0, 100)),
            "zip_income_quintile": int(rng.integers(1, 6)),
            "minority_tract_pct": float(np.clip(rng.beta(2.0, 5.0), 0, 1)),
            "default_flag": int(r["default_flag"]),
            "adverse_action_flag": 0,
        }
        row["elevated_credit_risk"] = int((row["ltv"] > 0.75) or (row["dscr"] < 1.25))
        row = recompute_derived_fields(row)
        row["risk_grade"] = risk_grade_from_ratios(row["ltv"], row["dscr"])
        rows.append(row)
    return pd.DataFrame(rows)


def load_seed(
    *,
    seed_n: int = 5000,
    seed_rng: int = 7,
    raw_dir: Path = RAW_DIR,
    aggregates_path: Path = AGGREGATES_PATH,
) -> tuple[pd.DataFrame, str]:
    """Load seed: MLPD panel if present, else aggregate-calibrated.

    Returns (seed_df, seed_source_label).
    """
    panel = find_mlpd_panel_file(raw_dir)
    if panel is not None:
        df = wrangle_mlpd_panel_to_deals(panel)
        return df, f"mlpd_panel:{panel.name}"

    agg = load_vintage_aggregates(aggregates_path)
    rng = np.random.default_rng(seed_rng)
    df = build_aggregate_calibrated_seed(n=seed_n, rng=rng, aggregates=agg)
    return df, f"aggregate_calibrated:{aggregates_path.name}"
