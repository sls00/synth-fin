"""Post-sample quantization + deal assembly from Copula draws."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

import numpy as np
import pandas as pd

from synth_fin.derived import recompute_derived_fields, risk_grade_from_ratios
from synth_fin.seed import ENTITY_TYPES, MSA_PRIORS, PROPERTY_TYPES


def _seeded_uuid(rng: np.random.Generator) -> str:
    """Deterministic UUID from RNG (reproducibility under fixed --seed)."""
    return str(UUID(bytes=rng.bytes(16), version=4))


def quantize_sampled_to_deals(synth: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Immediate Decimal quantization + derived-field recompute after float sampling."""
    rows = []
    for _, s in synth.iterrows():
        ltv = float(np.clip(s["ltv"], 0.35, 0.90))
        dscr = float(np.clip(s["dscr"], 0.80, 3.50))
        row = {
            "property_id": _seeded_uuid(rng),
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
        row["elevated_credit_risk"] = int(
            (row["ltv"] > Decimal("0.75")) or (row["dscr"] < Decimal("1.25"))
        )
        row["risk_grade"] = risk_grade_from_ratios(row["ltv"], row["dscr"])
        row["default_flag"] = int(row["elevated_credit_risk"] and rng.random() < 0.15)
        rows.append(row)
    return pd.DataFrame(rows)
