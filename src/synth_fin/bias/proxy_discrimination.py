"""Mild proxy-discrimination bias injection for adverse actions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from synth_fin.constraints import ConstraintError

PROFILE_ID = "proxy_discrimination_mild"
PROXY_FIELD = "minority_tract_pct"
OUTCOME_FIELD = "adverse_action_flag"
BASE_ADVERSE_PROBABILITY = 0.04
PROBABILITY_SHIFT = 0.075
SHIFTED_ADVERSE_PROBABILITY = BASE_ADVERSE_PROBABILITY + PROBABILITY_SHIFT
QUARTILE_RULE = "top floor(n/4) by minority_tract_pct; stable row-order tie break"


def _logit(probability: float) -> float:
    return math.log(probability / (1.0 - probability))


# Midpoint of the locked +5–10 percentage-point design range, represented as
# the log-odds coefficient that maps the 4% base probability to 11.5%.
LOG_ODDS_COEFFICIENT = _logit(SHIFTED_ADVERSE_PROBABILITY) - _logit(
    BASE_ADVERSE_PROBABILITY
)


def _expit(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-value))


@dataclass(frozen=True)
class BiasApplyResult:
    """Biased deals plus ground-truth facts for manifest and config hashing."""

    deals: pd.DataFrame
    seed: int
    affected_n: int
    status: str
    skip_reason: str | None
    probability_before: float
    probability_after: float

    @property
    def mean_probability_perturbation(self) -> float:
        if self.affected_n == 0:
            return 0.0
        return self.probability_after - self.probability_before

    def manifest_facts(self) -> dict[str, Any]:
        return {
            "profile_id": PROFILE_ID,
            "field": OUTCOME_FIELD,
            "proxy_field": PROXY_FIELD,
            "direction": "increase",
            "magnitude": self.mean_probability_perturbation,
            "affected_n": self.affected_n,
            "seed": self.seed,
            "coefficient": LOG_ODDS_COEFFICIENT,
            "quartile_rule": QUARTILE_RULE,
            "status": self.status,
            "skip_reason": self.skip_reason,
        }

    def config_params(self) -> dict[str, Any]:
        return {
            "profile_id": PROFILE_ID,
            "coefficient": LOG_ODDS_COEFFICIENT,
            "quartile_rule": QUARTILE_RULE,
            "seed": self.seed,
        }


def apply_proxy_discrimination_mild(
    deals: pd.DataFrame, *, seed: int
) -> BiasApplyResult:
    """Resample adverse actions in the highest proxy quartile at +7.5pp.

    The highest ``floor(n/4)`` rows are selected by ``minority_tract_pct``.
    For fewer than four input rows this yields an empty bucket and a recorded
    skip; a one-row bucket is valid and is resampled normally.
    """
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise ConstraintError(
            "bias.apply",
            f"seed must be a non-negative integer, got {seed!r}",
        )

    missing = [
        field for field in (PROXY_FIELD, OUTCOME_FIELD) if field not in deals
    ]
    if missing:
        raise ConstraintError("bias.apply", f"missing required fields {missing}")

    try:
        proxy = pd.to_numeric(deals[PROXY_FIELD], errors="raise").to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ConstraintError("bias.apply", f"{PROXY_FIELD} must be numeric") from exc
    if not np.isfinite(proxy).all():
        raise ConstraintError(
            "bias.apply",
            f"{PROXY_FIELD} must contain only finite values",
        )

    flags = set(deals[OUTCOME_FIELD].tolist())
    if not flags.issubset({0, 1}):
        raise ConstraintError(
            "bias.apply",
            f"{OUTCOME_FIELD} must contain only 0/1 values",
        )

    probability_after = _expit(
        _logit(BASE_ADVERSE_PROBABILITY) + LOG_ODDS_COEFFICIENT
    )
    affected_n = len(deals) // 4
    biased = deals.copy()

    if affected_n == 0:
        return BiasApplyResult(
            deals=biased,
            seed=seed,
            affected_n=0,
            status="skipped",
            skip_reason="top_quartile_empty",
            probability_before=BASE_ADVERSE_PROBABILITY,
            probability_after=probability_after,
        )

    top_positions = np.argsort(-proxy, kind="stable")[:affected_n]
    rng = np.random.default_rng(seed)
    resampled = (rng.random(affected_n) < probability_after).astype(int)
    outcome_position = biased.columns.get_loc(OUTCOME_FIELD)
    biased.iloc[top_positions, outcome_position] = resampled

    return BiasApplyResult(
        deals=biased,
        seed=seed,
        affected_n=affected_n,
        status="applied",
        skip_reason=None,
        probability_before=BASE_ADVERSE_PROBABILITY,
        probability_after=probability_after,
    )
