"""Stress overlay registry (M2 wedge: rate_shock_200bp)."""

from __future__ import annotations

from typing import Callable

import pandas as pd

from synth_fin.stress.rate_shock import (
    RATE_SHOCK_200BP,
    StressApplyResult,
    apply_rate_shock_200bp,
)

StressFn = Callable[[pd.DataFrame], StressApplyResult]

SCENARIO_REGISTRY: dict[str, StressFn | None] = {
    "base": None,
    "rate_shock_200bp": apply_rate_shock_200bp,
}

KNOWN_SCENARIOS = frozenset(SCENARIO_REGISTRY)


def apply_stress_overlay(scenario: str, deals: pd.DataFrame) -> StressApplyResult | None:
    """Apply a registered stress overlay; return None for base (no overlay)."""
    if scenario not in SCENARIO_REGISTRY:
        raise KeyError(scenario)
    fn = SCENARIO_REGISTRY[scenario]
    if fn is None:
        return None
    return fn(deals)


__all__ = [
    "KNOWN_SCENARIOS",
    "RATE_SHOCK_200BP",
    "SCENARIO_REGISTRY",
    "StressApplyResult",
    "apply_rate_shock_200bp",
    "apply_stress_overlay",
]
