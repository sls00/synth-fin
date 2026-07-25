"""ManifestBuilder config_hash stability under identical inputs."""

from __future__ import annotations

from synth_fin.decimal_ctx import apply_decimal_context, decimal_context_dict
from synth_fin.generators.copula import FIT_CONFIG
from synth_fin.manifest import ManifestBuilder


def test_config_hash_stable_under_identical_inputs():
    apply_decimal_context()
    kwargs = dict(
        seed=42,
        n=1000,
        scenario="base",
        bias_profile="none",
        fit_config=FIT_CONFIG,
        seed_fingerprint="abc123",
        uv_lock_hash="lockhash",
    )
    a = ManifestBuilder().compute_config_hash(**kwargs)
    b = ManifestBuilder().compute_config_hash(**kwargs)
    assert a == b
    assert len(a) == 64


def test_config_hash_changes_with_seed():
    apply_decimal_context()
    base = dict(
        n=1000,
        scenario="base",
        bias_profile="none",
        fit_config=FIT_CONFIG,
        seed_fingerprint="abc123",
        uv_lock_hash="lockhash",
    )
    h1 = ManifestBuilder().compute_config_hash(seed=42, **base)
    h2 = ManifestBuilder().compute_config_hash(seed=43, **base)
    assert h1 != h2


def test_config_hash_changes_with_stress_params():
    apply_decimal_context()
    base = dict(
        seed=42,
        n=1000,
        bias_profile="none",
        fit_config=FIT_CONFIG,
        seed_fingerprint="abc123",
        uv_lock_hash="lockhash",
    )
    h_base = ManifestBuilder().compute_config_hash(scenario="base", stress_params=None, **base)
    h_shock = ManifestBuilder().compute_config_hash(
        scenario="rate_shock_200bp",
        stress_params={"shock_bp": 200, "dscr_floor": "0.80", "policy": "clip"},
        **base,
    )
    assert h_base != h_shock


def test_config_hash_changes_with_bias_params():
    apply_decimal_context()
    base = dict(
        seed=42,
        n=1000,
        scenario="base",
        bias_profile="proxy_discrimination_mild",
        fit_config=FIT_CONFIG,
        seed_fingerprint="abc123",
        uv_lock_hash="lockhash",
    )
    params = {
        "coefficient": 1.1373983137032657,
        "quartile_rule": "top floor(n/4)",
        "seed": 42,
    }
    changed = {**params, "coefficient": 1.2}

    h_mild = ManifestBuilder().compute_config_hash(bias_params=params, **base)
    h_changed = ManifestBuilder().compute_config_hash(bias_params=changed, **base)

    assert h_mild != h_changed


def test_config_hash_includes_decimal_context():
    apply_decimal_context()
    ctx = decimal_context_dict()
    assert ctx["precision"] == 28
    assert "ROUND_HALF_UP" in ctx["rounding"]

    mb = ManifestBuilder()
    mb.append_stage("test")
    h = mb.compute_config_hash(
        seed=1,
        n=10,
        scenario="base",
        bias_profile="none",
        fit_config={},
        seed_fingerprint="x",
        uv_lock_hash=None,
    )
    doc = mb.finalize(config_hash=h, output_checksum="deadbeef")
    assert doc["decimal_context"]["precision"] == 28
    assert doc["config_hash"] == h
