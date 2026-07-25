"""M5 FCA HTML report tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from synth_fin.cli import run_generate
from synth_fin.constraints import ConstraintError
from synth_fin.report import (
    compute_subgroup_shift,
    render_html,
    render_subgroup_chart_png,
    run_report,
)
from synth_fin.validation import run_validate


@pytest.fixture(scope="module")
def base_artifact(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("m5-report-base")
    generated = root / "generated"
    run_generate(scenario="base", n=300, seed=42, out=generated, seed_n=3000)
    run_validate(input_dir=generated, out=generated / "validation.json")
    return generated


@pytest.fixture(scope="module")
def bias_artifact(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("m5-report-bias")
    generated = root / "generated"
    run_generate(
        scenario="base",
        bias_profile="proxy_discrimination_mild",
        n=1000,
        seed=42,
        out=generated,
        seed_n=5000,
    )
    run_validate(input_dir=generated, out=generated / "validation.json")
    return generated


def test_report_renders_all_pillars_and_persistent_disclaimer(base_artifact: Path):
    result = run_report(input_dir=base_artifact, out=base_artifact / "report.html")

    assert result["out"].is_file()
    assert result["out"].stat().st_size > 0
    html = result["html"]
    assert html.count("Not a legal-compliance certification product") == 2
    assert "<h3>Privacy" in html
    assert "<h3>Utility" in html
    assert "<h3>Fidelity" in html
    assert "Overall state" in html


def test_report_notes_bias_not_applicable_without_profile(base_artifact: Path):
    result = run_report(input_dir=base_artifact, out=base_artifact / "report.html")

    assert "No bias profile applied in this run" in result["html"]
    assert "<img" not in result["html"]


def test_report_includes_subgroup_chart_when_bias_applied(bias_artifact: Path):
    result = run_report(input_dir=bias_artifact, out=bias_artifact / "report.html")

    html = result["html"]
    assert "proxy_discrimination_mild" in html
    assert '<img alt="Subgroup adverse-action rate shift"' in html
    assert "base64" in html
    assert "Realized subgroup delta" in html
    assert "Affected rows (top quartile)" in html


def test_report_rejects_missing_validation_json(tmp_path: Path):
    generated = tmp_path / "generated"
    run_generate(scenario="base", n=100, seed=42, out=generated, seed_n=1000)

    with pytest.raises(ConstraintError, match=r"\[report\.input\].*validate"):
        run_report(input_dir=generated, out=tmp_path / "report.html")


def test_report_rejects_missing_manifest(tmp_path: Path):
    empty = tmp_path / "empty"
    empty.mkdir()

    with pytest.raises(ConstraintError, match=r"\[report\.input\].*manifest"):
        run_report(input_dir=empty, out=tmp_path / "report.html")


def test_compute_subgroup_shift_matches_manual_quartile_math():
    deals = pd.DataFrame(
        {
            "minority_tract_pct": [0.9, 0.8, 0.7, 0.1, 0.2, 0.3, 0.5, 0.5],
            "adverse_action_flag": [1, 1, 0, 0, 0, 0, 0, 1],
        }
    )
    bias_stage = {
        "proxy_field": "minority_tract_pct",
        "field": "adverse_action_flag",
        "affected_n": 2,
        "profile_id": "proxy_discrimination_mild",
        "coefficient": 1.2,
    }

    shift = compute_subgroup_shift(deals, bias_stage)

    # Top-2 by proxy: rows with 0.9, 0.8 -> both 1 -> rate 1.0
    # Bottom-2 by proxy: rows with 0.1, 0.2 -> both 0 -> rate 0.0
    assert shift["top_quartile_rate"] == 1.0
    assert shift["bottom_quartile_rate"] == 0.0
    assert shift["delta_pp"] == pytest.approx(100.0)

    png = render_subgroup_chart_png(shift)
    assert png.startswith(b"\x89PNG")


def test_compute_subgroup_shift_rejects_missing_fields():
    deals = pd.DataFrame({"other": [1, 2, 3]})
    bias_stage = {
        "proxy_field": "minority_tract_pct",
        "field": "adverse_action_flag",
        "affected_n": 1,
    }

    with pytest.raises(ValueError, match="missing bias fields"):
        compute_subgroup_shift(deals, bias_stage)


def _minimal_validation(overall_state: str, pillar_state: str) -> dict:
    pillar = {
        "state": pillar_state,
        "metrics": {},
        "hard_failures": [] if pillar_state != "fail" else ["something broke"],
        "qualifications": ["isolated deviation noted"] if pillar_state == "qualified_pass" else [],
        "notes": ["illustrative note"],
    }
    return {
        "schema_version": "1.0",
        "overall_state": overall_state,
        "pillars": {"privacy": pillar, "utility": pillar, "fidelity": pillar},
        "input": {"scenario": "base", "n_synthetic": 10, "generator_seed": 42},
        "field_coverage": {
            "synthetic_from_priors_fields": ["occupancy_pct"],
            "derived_fields": ["noi"],
            "honesty_note": "does not claim full-schema MLPD fit",
        },
    }


def test_render_html_handles_qualified_pass_without_crashing():
    validation = _minimal_validation("qualified_pass", "qualified_pass")
    manifest = {"stages": [], "config_hash": "abc", "output_checksum": "def"}

    html = render_html(validation=validation, manifest=manifest, deals=None)

    assert "QUALIFIED PASS" in html
    assert "isolated deviation noted" in html


def test_render_html_handles_fail_state_without_crashing():
    validation = _minimal_validation("fail", "fail")
    manifest = {"stages": [], "config_hash": "abc", "output_checksum": "def"}

    html = render_html(validation=validation, manifest=manifest, deals=None)

    assert "FAIL" in html
    assert "something broke" in html
