"""Bias profile registry."""

from __future__ import annotations

import pandas as pd

from synth_fin.bias.proxy_discrimination import (
    PROFILE_ID,
    BiasApplyResult,
    apply_proxy_discrimination_mild,
)
from synth_fin.constraints import ConstraintError

BIAS_PROFILE_REGISTRY = {
    "none": None,
    PROFILE_ID: apply_proxy_discrimination_mild,
}
KNOWN_BIAS_PROFILES = frozenset(BIAS_PROFILE_REGISTRY)


def apply_bias_profile(
    profile_id: str, deals: pd.DataFrame, *, seed: int
) -> BiasApplyResult | None:
    """Apply a registered profile; return None when bias is disabled."""
    if profile_id not in BIAS_PROFILE_REGISTRY:
        raise ConstraintError(
            "cli.bias_profile",
            f"bias_profile={profile_id!r} is unknown "
            f"(known: {sorted(KNOWN_BIAS_PROFILES)})",
        )
    profile = BIAS_PROFILE_REGISTRY[profile_id]
    if profile is None:
        return None
    return profile(deals, seed=seed)


__all__ = [
    "BIAS_PROFILE_REGISTRY",
    "KNOWN_BIAS_PROFILES",
    "BiasApplyResult",
    "apply_bias_profile",
    "apply_proxy_discrimination_mild",
]
