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
            scenario="rate_shock_200bp",
            n=10,
            seed=1,
            out=tmp_path / "x",
            seed_n=50,
        )


def test_bias_stub_errors(tmp_path: Path):
    with pytest.raises(ConstraintError, match=r"\[cli\.bias_profile\]"):
        run_generate(
            scenario="base",
            n=10,
            seed=1,
            out=tmp_path / "x",
            bias_profile="proxy_discrimination_mild",
            seed_n=50,
        )
