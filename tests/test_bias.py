"""Unit tests for proxy_discrimination_mild bias injection."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from synth_fin.bias.proxy_discrimination import (
    OUTCOME_FIELD,
    PROFILE_ID,
    PROXY_FIELD,
    apply_proxy_discrimination_mild,
)
from synth_fin.constraints import ConstraintError


def _bias_frame(n: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            PROXY_FIELD: np.linspace(0.0, 1.0, n),
            OUTCOME_FIELD: np.zeros(n, dtype=int),
        }
    )


def test_mild_probability_shift_and_quartile_size():
    result = apply_proxy_discrimination_mild(_bias_frame(1000), seed=42)

    assert 0.05 <= result.mean_probability_perturbation <= 0.10
    assert result.affected_n == 250
    facts = result.manifest_facts()
    assert facts["profile_id"] == PROFILE_ID
    assert facts["field"] == OUTCOME_FIELD
    assert facts["direction"] == "increase"
    assert facts["magnitude"] == result.mean_probability_perturbation
    assert facts["affected_n"] == 250
    assert facts["status"] == "applied"
    assert facts["skip_reason"] is None


def test_mild_profile_is_reproducible():
    frame = _bias_frame(100)
    first = apply_proxy_discrimination_mild(frame, seed=17)
    second = apply_proxy_discrimination_mild(frame, seed=17)

    pd.testing.assert_frame_equal(first.deals, second.deals)
    assert first.config_params() == second.config_params()


def test_empty_top_quartile_records_skip_reason():
    empty = _bias_frame(0)
    result = apply_proxy_discrimination_mild(empty, seed=42)

    assert result.affected_n == 0
    assert result.status == "skipped"
    assert result.skip_reason == "top_quartile_empty"
    assert result.manifest_facts()["magnitude"] == 0.0


def test_one_row_top_quartile_is_applied_without_division_error():
    result = apply_proxy_discrimination_mild(_bias_frame(4), seed=42)

    assert result.affected_n == 1
    assert result.status == "applied"
    assert result.skip_reason is None
    assert 0.05 <= result.mean_probability_perturbation <= 0.10


@pytest.mark.parametrize(
    ("frame", "message"),
    [
        (pd.DataFrame({OUTCOME_FIELD: [0]}), "missing required fields"),
        (
            pd.DataFrame({PROXY_FIELD: [float("nan")], OUTCOME_FIELD: [0]}),
            "only finite",
        ),
        (pd.DataFrame({PROXY_FIELD: [0.5], OUTCOME_FIELD: [2]}), "only 0/1"),
    ],
)
def test_invalid_bias_inputs_fail_at_named_stage(frame: pd.DataFrame, message: str):
    with pytest.raises(ConstraintError, match=rf"\[bias\.apply\].*{message}"):
        apply_proxy_discrimination_mild(frame, seed=42)
