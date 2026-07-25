"""End-to-end smoke for base generate + cache hit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from synth_fin.cli import run_generate
from synth_fin.constraints import ConstraintError
from synth_fin.decimal_ctx import apply_decimal_context


@pytest.fixture(autouse=True)
def _decimal_ctx():
    apply_decimal_context()


def test_generate_base_smoke(tmp_path: Path):
    out = tmp_path / "out1"
    result = run_generate(scenario="base", n=50, seed=42, out=out, seed_n=200)
    assert result["csv"].is_file()
    assert result["parquet"].is_file()
    assert result["manifest_path"].is_file()

    manifest = json.loads(result["manifest_path"].read_text())
    assert manifest["config_hash"]
    assert manifest["output_checksum"]
    assert manifest["decimal_context"]["precision"] == 28
    stages = {s["stage"] for s in manifest["stages"]}
    assert "constraints.validate" in stages
    assert "copula.fit_or_load" in stages


def test_generate_reproducible_checksum_same_env(tmp_path: Path):
    out1 = tmp_path / "a"
    out2 = tmp_path / "b"
    r1 = run_generate(scenario="base", n=50, seed=42, out=out1, seed_n=200)
    r2 = run_generate(scenario="base", n=50, seed=42, out=out2, seed_n=200)
    assert r1["manifest"]["config_hash"] == r2["manifest"]["config_hash"]
    assert r1["manifest"]["output_checksum"] == r2["manifest"]["output_checksum"]
    assert r1["csv"].read_bytes() == r2["csv"].read_bytes()


def test_scenario_stub_errors(tmp_path: Path):
    with pytest.raises(ConstraintError, match=r"\[cli\.scenario\]"):
        run_generate(
            scenario="unknown_scenario",
            n=10,
            seed=1,
            out=tmp_path / "x",
            seed_n=50,
        )


def test_rate_shock_200bp_smoke(tmp_path: Path):
    out = tmp_path / "shock"
    result = run_generate(scenario="rate_shock_200bp", n=50, seed=42, out=out, seed_n=200)
    manifest = json.loads(result["manifest_path"].read_text())
    stages = {s["stage"]: s for s in manifest["stages"]}
    assert "stress.apply" in stages
    assert stages["stress.apply"]["scenario"] == "rate_shock_200bp"
    assert stages["stress.apply"]["shock_bp"] == 200
    assert stages["stress.apply"]["policy"] == "clip"
    assert stages["constraints.validate"]["status"] == "pass"


def test_rate_shock_reproducible(tmp_path: Path):
    out1 = tmp_path / "a"
    out2 = tmp_path / "b"
    r1 = run_generate(scenario="rate_shock_200bp", n=50, seed=42, out=out1, seed_n=200)
    r2 = run_generate(scenario="rate_shock_200bp", n=50, seed=42, out=out2, seed_n=200)
    assert r1["manifest"]["config_hash"] == r2["manifest"]["config_hash"]
    assert r1["manifest"]["output_checksum"] == r2["manifest"]["output_checksum"]


def test_config_hash_differs_base_vs_shock(tmp_path: Path):
    base = run_generate(scenario="base", n=50, seed=42, out=tmp_path / "base", seed_n=200)
    shock = run_generate(
        scenario="rate_shock_200bp", n=50, seed=42, out=tmp_path / "shock", seed_n=200
    )
    assert base["manifest"]["config_hash"] != shock["manifest"]["config_hash"]
    assert base["manifest"]["output_checksum"] != shock["manifest"]["output_checksum"]


def test_rate_shock_mean_rate_near_base_plus_200bp(tmp_path: Path):
    import pandas as pd

    from synth_fin.decimal_ctx import d_rate

    base = run_generate(scenario="base", n=200, seed=7, out=tmp_path / "base", seed_n=200)
    shock = run_generate(
        scenario="rate_shock_200bp", n=200, seed=7, out=tmp_path / "shock", seed_n=200
    )
    base_rates = pd.read_csv(base["csv"])["interest_rate"].map(d_rate)
    shock_rates = pd.read_csv(shock["csv"])["interest_rate"].map(d_rate)
    delta = (shock_rates - base_rates).mean()
    assert abs(float(delta) - 0.02) < 0.001


def test_unknown_bias_profile_errors(tmp_path: Path):
    with pytest.raises(ConstraintError, match=r"\[cli\.bias_profile\]"):
        run_generate(
            scenario="base",
            n=10,
            seed=1,
            out=tmp_path / "x",
            bias_profile="unknown_profile",
            seed_n=50,
        )


def test_bias_profile_smoke_reproducible(tmp_path: Path):
    kwargs = {
        "scenario": "base",
        "n": 100,
        "seed": 42,
        "bias_profile": "proxy_discrimination_mild",
        "seed_n": 200,
    }
    first = run_generate(out=tmp_path / "bias-a", **kwargs)
    second = run_generate(out=tmp_path / "bias-b", **kwargs)

    assert first["manifest"]["config_hash"] == second["manifest"]["config_hash"]
    assert first["manifest"]["output_checksum"] == second["manifest"]["output_checksum"]
    stages = {stage["stage"]: stage for stage in first["manifest"]["stages"]}
    bias_stage = stages["bias.apply"]
    assert bias_stage["profile_id"] == "proxy_discrimination_mild"
    assert bias_stage["affected_n"] == 25
    assert 0.05 <= bias_stage["magnitude"] <= 0.10
    assert stages["constraints.validate"]["status"] == "pass"


def test_rate_shock_with_bias_passes_constraints(tmp_path: Path):
    result = run_generate(
        scenario="rate_shock_200bp",
        n=50,
        seed=42,
        out=tmp_path / "shock-bias",
        bias_profile="proxy_discrimination_mild",
        seed_n=200,
    )

    stages = {stage["stage"]: stage for stage in result["manifest"]["stages"]}
    assert stages["stress.apply"]["scenario"] == "rate_shock_200bp"
    assert stages["bias.apply"]["profile_id"] == "proxy_discrimination_mild"
    assert stages["constraints.validate"]["status"] == "pass"
