"""M4 privacy, utility, fidelity, and partial-result policy tests."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from synth_fin.cli import run_generate
from synth_fin.constraints import ConstraintError
from synth_fin.seed import load_seed
from synth_fin.stress import apply_stress_overlay
from synth_fin.validation import (
    AUC_DELTA_MAX,
    CORRELATION_FROBENIUS_MAX,
    KS_ALPHA,
    MIA_AUC_MAX,
    TRTS_RHO_MIN,
    mia_canary,
    nearest_neighbor_privacy,
    run_validate,
    validate_fidelity,
    validate_utility,
)


def test_locked_thresholds_are_not_relaxed():
    assert AUC_DELTA_MAX == 0.05
    assert TRTS_RHO_MIN == 0.80
    assert KS_ALPHA == 0.05
    assert CORRELATION_FROBENIUS_MAX == 1.5
    assert MIA_AUC_MAX == 0.55


def test_mia_canary_detects_planted_exact_leak_without_split_overlap():
    result = mia_canary(random_state=42)

    assert result["effective_auc"] >= result["threshold_min"]
    assert result["pass"] is True
    assert result["train_test_candidate_overlap_n"] == 0
    assert "copied exactly" in result["planted_leak"]


def test_nearest_neighbor_rejects_exact_seed_match():
    features = ["a", "b"]
    reference = pd.DataFrame({"a": [0.0, 1.0, 2.0], "b": [1.0, 2.0, 4.0]})
    synthetic = pd.DataFrame({"a": [1.0, 1.5], "b": [2.0, 3.0]})

    result = nearest_neighbor_privacy(reference, synthetic, features=features)

    assert result["exact_match_count"] == 1
    assert result["pass"] is False


def test_utility_uses_elevated_risk_and_passes_identical_distribution():
    reference, _ = load_seed(seed_n=1000, seed_rng=7)

    result = validate_utility(reference, reference.copy(), random_state=42)

    assert result["state"] == "pass"
    assert result["metrics"]["tstr"]["target"] == "elevated_credit_risk"
    assert abs(result["metrics"]["tstr"]["auc_delta"]) <= 0.05
    assert result["metrics"]["trts"]["spearman_rho"] >= 0.80


def test_partial_fidelity_result_is_qualified_instead_of_crashing():
    reference, _ = load_seed(seed_n=300, seed_rng=7)
    incomplete = reference.drop(columns=["occupancy_pct"])

    result = validate_fidelity(
        reference,
        incomplete,
        scenario="base",
        base_reference=reference,
    )

    assert result["state"] == "qualified_pass"
    assert result["hard_failures"] == []
    assert any("occupancy_pct" in note for note in result["qualifications"])
    assert {row["field"] for row in result["metrics"]["ks"]} == {
        "noi",
        "dscr",
        "ltv",
    }


def test_rate_shock_fidelity_includes_derived_ratio_tails():
    base, _ = load_seed(seed_n=300, seed_rng=7)
    stress = apply_stress_overlay("rate_shock_200bp", base)
    assert stress is not None

    result = validate_fidelity(
        stress.deals,
        stress.deals.copy(),
        scenario="rate_shock_200bp",
        base_reference=base,
    )

    assert result["state"] == "pass"
    correlation = result["metrics"]["correlation"]
    assert correlation["derived_ratio_fields_included"] == ["dscr", "ltv", "debt_yield"]
    assert set(result["metrics"]["stress_tail"]["fields"]) == {
        "noi",
        "dscr",
        "ltv",
        "debt_yield",
    }


@pytest.fixture(scope="module")
def validated_base_artifact(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("m4-validation")
    generated = root / "generated"
    result = run_generate(
        scenario="base",
        n=500,
        seed=42,
        out=generated,
        seed_n=5000,
    )
    validation_path = generated / "validation.json"
    validation = run_validate(input_dir=generated, out=validation_path)
    return result, validation_path, validation


def test_validate_writes_all_three_pillars_with_honest_coverage(
    validated_base_artifact,
):
    _, validation_path, validation = validated_base_artifact

    assert validation_path.is_file()
    assert set(validation["pillars"]) == {"privacy", "utility", "fidelity"}
    assert validation["pillars"]["utility"]["state"] == "pass"
    assert validation["pillars"]["privacy"]["state"] == "pass"
    assert validation["overall_state"] == "qualified_pass"
    assert "does not claim full-schema MLPD fit" in validation["field_coverage"][
        "honesty_note"
    ]
    assert validation["policy"]["thresholds_not_relaxed"] is True


def test_validate_rejects_checksum_mismatch(
    validated_base_artifact,
    tmp_path: Path,
):
    generated_result, _, _ = validated_base_artifact
    copied = tmp_path / "tampered"
    copied.mkdir()
    (copied / "manifest.json").write_bytes(
        generated_result["manifest_path"].read_bytes()
    )
    original = pd.read_csv(generated_result["csv"])
    original.loc[0, "ltv"] = float(original.loc[0, "ltv"]) + 0.01
    original.to_csv(copied / "deals.csv", index=False)

    with pytest.raises(ConstraintError, match="checksum"):
        run_validate(input_dir=copied, out=copied / "validation.json")


def test_validation_json_is_machine_readable(validated_base_artifact):
    _, validation_path, _ = validated_base_artifact
    parsed = json.loads(validation_path.read_text(encoding="utf-8"))

    assert parsed["schema_version"] == "1.0"
    assert parsed["pillars"]["privacy"]["metrics"]["mia_canary"]["pass"] is True
    assert np.isfinite(parsed["pillars"]["privacy"]["metrics"]["mia"]["effective_auc"])
