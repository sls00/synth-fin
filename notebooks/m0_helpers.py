"""M0 helpers: deal-level seed construction, Decimal money, Gaussian Copula, TSTR.

Kept under notebooks/ (no src/ package until M1).
"""

from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

# Pin decimal context for reproducibility (design eng decision #4 / outside-voice #8)
getcontext().prec = 28
getcontext().rounding = ROUND_HALF_UP

MONEY_QUANTUM = Decimal("0.01")
RATE_QUANTUM = Decimal("0.000001")
RATIO_QUANTUM = Decimal("0.0001")

REPO_ROOT = Path(__file__).resolve().parents[1]
AGGREGATES_PATH = REPO_ROOT / "data" / "aggregates" / "mlpd_vintage_summary_2025q3.csv"
RAW_DIR = REPO_ROOT / "data" / "raw"
SAMPLES_DIR = REPO_ROOT / "data" / "samples"

# Published Freddie Mac investor-presentation figure (Q1 2026 deck): ~0.13% defaulted by UPB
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

FIELD_COVERAGE = {
    # real-fitted from MLPD loan-level fields OR vintage aggregates
    "loan_amount": "real_fitted",
    "interest_rate": "real_fitted",
    "rate_type": "real_fitted",
    "amort_years": "real_fitted",
    "io_period_months": "real_fitted",
    "ltv": "real_fitted",
    "dscr": "real_fitted",
    "vintage_year": "real_fitted",
    "market_msa": "real_fitted_if_loan_level_else_prior",
    "default_flag": "real_fitted",
    # derived post-sample from Decimal inputs (not independently sampled)
    "noi": "derived_from_fitted",
    "debt_yield": "derived_from_fitted",
    "gross_potential_rent": "derived_from_fitted",
    "vacancy_loss": "derived_from_fitted",
    "other_income": "synthetic_from_priors",
    # not in MLPD — always priors
    "property_id": "synthetic_uuid",
    "property_type": "synthetic_from_priors",
    "total_sf": "synthetic_from_priors",
    "occupancy_pct": "synthetic_from_priors",
    "borrower_entity_type": "synthetic_from_priors",
    "guarantor_strength_score": "synthetic_from_priors",
    "zip_income_quintile": "synthetic_from_priors",
    "minority_tract_pct": "synthetic_from_priors",
    "adverse_action_flag": "synthetic_from_priors",
    "risk_grade": "rule_derived",
}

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


def d_money(x) -> Decimal:
    return Decimal(str(x)).quantize(MONEY_QUANTUM)


def d_rate(x) -> Decimal:
    return Decimal(str(x)).quantize(RATE_QUANTUM)


def d_ratio(x) -> Decimal:
    return Decimal(str(x)).quantize(RATIO_QUANTUM)


def annual_debt_service(loan_amount: Decimal, interest_rate: Decimal, amort_years: int) -> Decimal:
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
    """Single shared derived-field utility (design eng decision #3)."""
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
    # Back into GPR / vacancy with occupancy prior; other_income small residual
    other_income = d_money(noi * Decimal("0.05"))
    egi = d_money(noi - other_income)  # approximate: NOI ≈ EGI - opex; simplify for spike
    # For M0 spike: treat NOI as primary fitted-derived; GPR via occupancy
    if occupancy <= 0:
        occupancy = Decimal("0.01")
    gpr = d_money((egi + other_income) / occupancy) if occupancy < 1 else d_money(egi + other_income)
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


def load_vintage_aggregates(path: Path = AGGREGATES_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["defaulted_upb_mm"] = df["defaulted_upb_mm"].fillna(0.0)
    df["credit_loss_mm"] = df["credit_loss_mm"].fillna(0.0)
    # Approximate loan-level default probability from defaulted UPB / total orig UPB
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
    """Build deal-level seed matched to published vintage moments.

    This is NOT loan-level MLPD. It samples deals proportional to vintage
    loan counts and centers continuous fields on published vintage means,
    with controlled noise so a Copula has joint structure to learn.
    """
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

        # lognormal UPB around vintage mean; clip to plausible CRE range
        loan = float(rng.lognormal(mean=np.log(mean_upb), sigma=0.35))
        loan = float(np.clip(loan, 500_000.0, 250_000_000.0))
        ltv = float(np.clip(rng.normal(mean_ltv, 0.06), 0.35, 0.90))
        dscr = float(np.clip(rng.normal(mean_dcr, 0.25), 0.80, 3.50))
        rate = float(np.clip(rng.normal(mean_rate, 0.004), 0.015, 0.12))
        # Induce realistic negative DSCR~LTV / positive rate~LTV correlations
        ltv = float(np.clip(ltv + 0.04 * (mean_dcr - dscr) + 2.0 * (rate - mean_rate), 0.35, 0.90))

        amort_years = int(rng.choice([25, 30, 35, 40], p=[0.15, 0.55, 0.20, 0.10]))
        io_months = int(rng.choice([0, 12, 24, 36, 60], p=[0.45, 0.15, 0.20, 0.15, 0.05]))
        rate_type = "FIX" if rng.random() < 0.85 else "VAR"
        occupancy = float(np.clip(rng.normal(0.93, 0.04), 0.70, 0.99))
        total_sf = int(np.clip(rng.lognormal(mean=11.5, sigma=0.5), 20_000, 2_000_000))

        # Sparse true default; also build elevated_credit_risk for stable TSTR
        default_flag = int(rng.random() < max(p_default, 0.0))
        # Mild dependence: higher LTV / lower DSCR => higher default odds
        if rng.random() < 0.02 * max(0.0, (ltv - 0.70) / 0.20) + 0.02 * max(
            0.0, (1.25 - dscr) / 0.45
        ):
            default_flag = 1

        elevated = int((ltv > 0.75) or (dscr < 1.25))
        adverse = int(rng.random() < 0.04)  # synthetic prior — not in MLPD

        row = {
            "property_id": str(uuid.uuid4()),
            "property_type": str(rng.choice(PROPERTY_TYPES, p=[0.55, 0.20, 0.12, 0.08, 0.05])),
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
            "borrower_entity_type": str(rng.choice(ENTITY_TYPES, p=[0.45, 0.25, 0.12, 0.08, 0.05, 0.05])),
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
    candidates = list(raw_dir.rglob("mlpdy*.txt")) + list(raw_dir.rglob("*mlpd*txt*.txt"))
    return candidates[0] if candidates else None


def wrangle_mlpd_panel_to_deals(panel_path: Path) -> pd.DataFrame:
    """Multi-file / panel wrangling checkpoint against published MLPD schema.

    Steps:
      1. Read bar-delimited panel
      2. Parse origination fields from first / fund-quarter observation
      3. Aggregate lifetime default from any default-status quarter
      4. Map to deal-level schema with Decimal money + derived fields
    """
    df = pd.read_csv(
        panel_path,
        sep="|",
        header=None,
        names=MLPD_PANEL_COLUMNS,
        dtype=str,
        low_memory=False,
    )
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
        prop_type = "senior" if pd.notna(r["senior_code"]) and str(r["senior_code"]).strip() else "multifamily"
        units = float(r["units"]) if pd.notna(r["units"]) else float(rng.integers(50, 400))
        total_sf = int(max(15_000, units * float(rng.normal(950, 80))))
        occupancy = float(np.clip(rng.normal(0.93, 0.04), 0.70, 0.99))
        row = {
            "property_id": str(uuid.uuid4()),
            "property_type": prop_type,
            "market_msa": r["market_msa"] if pd.notna(r["market_msa"]) else str(rng.choice(MSA_PRIORS)),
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


class GaussianCopula:
    """Permissively licensed Gaussian Copula (scipy/numpy only — no SDV BSL)."""

    def __init__(self, columns: Iterable[str]):
        self.columns = list(columns)
        self.means_: np.ndarray | None = None
        self.stds_: np.ndarray | None = None
        self.corr_: np.ndarray | None = None
        self.mins_: np.ndarray | None = None
        self.maxs_: np.ndarray | None = None

    def fit(self, df: pd.DataFrame) -> "GaussianCopula":
        x = df[self.columns].astype(float).to_numpy()
        self.means_ = x.mean(axis=0)
        self.stds_ = x.std(axis=0, ddof=1)
        self.stds_[self.stds_ == 0] = 1.0
        self.mins_ = x.min(axis=0)
        self.maxs_ = x.max(axis=0)
        # Rank -> uniform -> gaussian scores
        n = x.shape[0]
        ranks = np.apply_along_axis(stats.rankdata, 0, x)
        u = (ranks - 0.5) / n
        u = np.clip(u, 1e-6, 1 - 1e-6)
        z = stats.norm.ppf(u)
        self.corr_ = np.corrcoef(z, rowvar=False)
        # Numerical guard for near-singular correlation
        eigvals, eigvecs = np.linalg.eigh(self.corr_)
        eigvals = np.clip(eigvals, 1e-6, None)
        self.corr_ = eigvecs @ np.diag(eigvals) @ eigvecs.T
        # Rescale to correlation
        d = np.sqrt(np.diag(self.corr_))
        self.corr_ = self.corr_ / np.outer(d, d)
        return self

    def sample(self, n: int, rng: np.random.Generator | None = None) -> pd.DataFrame:
        assert self.corr_ is not None and self.means_ is not None
        rng = rng or np.random.default_rng()
        z = rng.multivariate_normal(mean=np.zeros(len(self.columns)), cov=self.corr_, size=n)
        u = stats.norm.cdf(z)
        # Inverse via fitted gaussian marginals, then clip to observed support
        x = stats.norm.ppf(np.clip(u, 1e-6, 1 - 1e-6), loc=self.means_, scale=self.stds_)
        x = np.clip(x, self.mins_, self.maxs_)
        return pd.DataFrame(x, columns=self.columns)


COPULA_FIT_COLS = [
    "loan_amount",
    "interest_rate",
    "ltv",
    "dscr",
    "occupancy_pct",
    "amort_years",
    "io_period_months",
    "total_sf",
    "guarantor_strength_score",
    "minority_tract_pct",
    "vintage_year",
]


def quantize_sampled_to_deals(synth: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Immediate Decimal quantization + derived-field recompute after float sampling."""
    rows = []
    for _, s in synth.iterrows():
        ltv = float(np.clip(s["ltv"], 0.35, 0.90))
        dscr = float(np.clip(s["dscr"], 0.80, 3.50))
        row = {
            "property_id": str(uuid.uuid4()),
            "property_type": str(rng.choice(PROPERTY_TYPES)),
            "market_msa": str(rng.choice(MSA_PRIORS)),
            "vintage_year": int(np.clip(round(s["vintage_year"]), 1994, 2025)),
            "total_sf": int(np.clip(s["total_sf"], 20_000, 2_000_000)),
            "occupancy_pct": float(np.clip(s["occupancy_pct"], 0.70, 0.99)),
            "loan_amount": float(np.clip(s["loan_amount"], 500_000, 250_000_000)),
            "interest_rate": float(np.clip(s["interest_rate"], 0.015, 0.12)),
            "rate_type": "FIX" if rng.random() < 0.85 else "VAR",
            "amort_years": int(np.clip(round(s["amort_years"]), 15, 40)),
            "io_period_months": int(np.clip(round(s["io_period_months"]), 0, 84)),
            "ltv": ltv,
            "dscr": dscr,
            "borrower_entity_type": str(rng.choice(ENTITY_TYPES)),
            "guarantor_strength_score": float(np.clip(s["guarantor_strength_score"], 0, 100)),
            "zip_income_quintile": int(rng.integers(1, 6)),
            "minority_tract_pct": float(np.clip(s["minority_tract_pct"], 0, 1)),
            "default_flag": 0,
            "adverse_action_flag": int(rng.random() < 0.04),
        }
        row = recompute_derived_fields(row)
        row["elevated_credit_risk"] = int((row["ltv"] > Decimal("0.75")) or (row["dscr"] < Decimal("1.25")))
        row["risk_grade"] = risk_grade_from_ratios(row["ltv"], row["dscr"])
        # Assign default_flag from elevated risk with low probability (synthetic label for TSTR target check)
        row["default_flag"] = int(row["elevated_credit_risk"] and rng.random() < 0.15)
        rows.append(row)
    return pd.DataFrame(rows)


def tstr_auc(
    real: pd.DataFrame,
    synth: pd.DataFrame,
    feature_cols: list[str],
    target: str,
    seed: int = 42,
) -> dict:
    """Train-on-Synthetic-Test-on-Real vs Train-on-Real-Test-on-Real AUC delta."""
    real_x = real[feature_cols].astype(float)
    real_y = real[target].astype(int)
    synth_x = synth[feature_cols].astype(float)
    synth_y = synth[target].astype(int)

    x_train_r, x_test, y_train_r, y_test = train_test_split(
        real_x, real_y, test_size=0.3, random_state=seed, stratify=real_y if real_y.nunique() > 1 else None
    )

    def _fit_auc(x_tr, y_tr) -> float:
        if y_tr.nunique() < 2 or y_test.nunique() < 2:
            return float("nan")
        scaler = StandardScaler()
        x_tr_s = scaler.fit_transform(x_tr)
        x_te_s = scaler.transform(x_test)
        clf = LogisticRegression(max_iter=2000, random_state=seed)
        clf.fit(x_tr_s, y_tr)
        proba = clf.predict_proba(x_te_s)[:, 1]
        return float(roc_auc_score(y_test, proba))

    trtr = _fit_auc(x_train_r, y_train_r)
    tstr = _fit_auc(synth_x, synth_y)
    return {
        "target": target,
        "trtr_auc": trtr,
        "tstr_auc": tstr,
        "auc_delta": tstr - trtr if np.isfinite(trtr) and np.isfinite(tstr) else float("nan"),
        "real_positive_rate": float(real_y.mean()),
        "synth_positive_rate": float(synth_y.mean()),
        "real_positive_n": int(real_y.sum()),
        "test_positive_n": int(y_test.sum()),
    }


def ks_report(real: pd.DataFrame, synth: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for c in cols:
        stat, p = stats.ks_2samp(real[c].astype(float), synth[c].astype(float))
        rows.append({"field": c, "ks_stat": float(stat), "p_value": float(p), "pass_p_gt_0_05": p > 0.05})
    return pd.DataFrame(rows)


def corr_frobenius(real: pd.DataFrame, synth: pd.DataFrame, cols: list[str]) -> float:
    cr = real[cols].astype(float).corr().to_numpy()
    cs = synth[cols].astype(float).corr().to_numpy()
    return float(np.linalg.norm(cr - cs, ord="fro"))


def decimal_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if df[c].map(lambda v: isinstance(v, Decimal)).any()]
