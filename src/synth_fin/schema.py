"""Deal-level schema contract (design §6.1) and field coverage tags."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Literal

CoverageTag = Literal[
    "real_fitted",
    "synthetic_from_priors",
    "derived",
    "derived_from_fitted",
    "synthetic_uuid",
    "rule_derived",
    "real_fitted_if_loan_level_else_prior",
]


class FieldKind(str, Enum):
    MONEY = "money"
    RATE = "rate"
    RATIO = "ratio"
    INT = "int"
    STR = "str"
    FLAG = "flag"
    SCORE = "score"


@dataclass(frozen=True)
class FieldSpec:
    name: str
    kind: FieldKind
    coverage: CoverageTag
    required: bool = True


# Authoritative coverage split from M0 Checkpoint 3 / FIELD_COVERAGE
DEAL_SCHEMA: tuple[FieldSpec, ...] = (
    FieldSpec("property_id", FieldKind.STR, "synthetic_uuid"),
    FieldSpec("property_type", FieldKind.STR, "synthetic_from_priors"),
    FieldSpec("market_msa", FieldKind.STR, "real_fitted_if_loan_level_else_prior"),
    FieldSpec("vintage_year", FieldKind.INT, "real_fitted"),
    FieldSpec("total_sf", FieldKind.INT, "synthetic_from_priors"),
    FieldSpec("occupancy_pct", FieldKind.RATIO, "synthetic_from_priors"),
    FieldSpec("gross_potential_rent", FieldKind.MONEY, "derived_from_fitted"),
    FieldSpec("vacancy_loss", FieldKind.MONEY, "derived_from_fitted"),
    FieldSpec("other_income", FieldKind.MONEY, "synthetic_from_priors"),
    FieldSpec("noi", FieldKind.MONEY, "derived_from_fitted"),
    FieldSpec("loan_amount", FieldKind.MONEY, "real_fitted"),
    FieldSpec("interest_rate", FieldKind.RATE, "real_fitted"),
    FieldSpec("rate_type", FieldKind.STR, "real_fitted"),
    FieldSpec("amort_years", FieldKind.INT, "real_fitted"),
    FieldSpec("io_period_months", FieldKind.INT, "real_fitted"),
    FieldSpec("ltv", FieldKind.RATIO, "real_fitted"),
    FieldSpec("dscr", FieldKind.RATIO, "real_fitted"),
    FieldSpec("debt_yield", FieldKind.RATIO, "derived_from_fitted"),
    FieldSpec("appraised_value", FieldKind.MONEY, "derived"),
    FieldSpec("borrower_entity_type", FieldKind.STR, "synthetic_from_priors"),
    FieldSpec("guarantor_strength_score", FieldKind.SCORE, "synthetic_from_priors"),
    FieldSpec("risk_grade", FieldKind.STR, "rule_derived"),
    FieldSpec("default_flag", FieldKind.FLAG, "real_fitted"),
    FieldSpec("adverse_action_flag", FieldKind.FLAG, "synthetic_from_priors"),
    FieldSpec("elevated_credit_risk", FieldKind.FLAG, "rule_derived"),
    FieldSpec("zip_income_quintile", FieldKind.INT, "synthetic_from_priors"),
    FieldSpec("minority_tract_pct", FieldKind.RATIO, "synthetic_from_priors"),
)

FIELD_COVERAGE: dict[str, CoverageTag] = {f.name: f.coverage for f in DEAL_SCHEMA}
SCHEMA_FIELD_NAMES: tuple[str, ...] = tuple(f.name for f in DEAL_SCHEMA)
MONEY_FIELDS: tuple[str, ...] = tuple(f.name for f in DEAL_SCHEMA if f.kind == FieldKind.MONEY)
RATE_FIELDS: tuple[str, ...] = tuple(f.name for f in DEAL_SCHEMA if f.kind == FieldKind.RATE)
RATIO_FIELDS: tuple[str, ...] = tuple(f.name for f in DEAL_SCHEMA if f.kind == FieldKind.RATIO)

# Bounds enforced by constraint validator
LTV_BOUNDS = (0.35, 0.90)
DSCR_BOUNDS = (0.80, 3.50)
RATE_BOUNDS = (0.015, 0.12)
OCCUPANCY_BOUNDS = (0.70, 0.99)
LOAN_BOUNDS = (500_000.0, 250_000_000.0)
