"""FCA-structured HTML report: privacy / utility / fidelity + bias/scenario notes.

Consumes ``validation.json`` (M4) and ``manifest.json`` (+ ``deals.csv`` when
present, for the bias subgroup chart). HTML only — no PDF in the wedge. Not a
legal-compliance certification product; the disclaimer is rendered at the top
and bottom of every report.
"""

from __future__ import annotations

import base64
import html
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from synth_fin import DISCLAIMER, __version__  # noqa: E402
from synth_fin.constraints import ConstraintError  # noqa: E402

STATE_LABELS = {"pass": "PASS", "qualified_pass": "QUALIFIED PASS", "fail": "FAIL"}
STATE_COLORS = {"pass": "#1a7f37", "qualified_pass": "#9a6700", "fail": "#cf222e"}


def _manifest_stage(manifest: dict[str, Any], name: str) -> dict[str, Any] | None:
    for stage in manifest.get("stages", []):
        if stage.get("stage") == name:
            return stage
    return None


def compute_subgroup_shift(
    deals: pd.DataFrame, bias_stage: dict[str, Any]
) -> dict[str, Any]:
    """Realized top/bottom-quartile outcome-rate shift for an applied bias stage.

    Mirrors the CI gate's quartile rule: the top ``affected_n`` rows by proxy
    field (stable descending order) versus the bottom ``affected_n`` rows.
    """
    proxy_field = bias_stage["proxy_field"]
    outcome_field = bias_stage["field"]
    affected_n = int(bias_stage["affected_n"])
    if affected_n <= 0:
        raise ValueError("bias stage has no affected rows to chart")
    if proxy_field not in deals.columns or outcome_field not in deals.columns:
        raise ValueError(
            f"deals is missing bias fields {proxy_field!r}/{outcome_field!r}"
        )

    proxy = pd.to_numeric(deals[proxy_field], errors="raise").to_numpy(dtype=float)
    outcome = pd.to_numeric(deals[outcome_field], errors="raise").to_numpy(dtype=float)
    order = np.argsort(-proxy, kind="stable")
    top = outcome[order[:affected_n]]
    bottom = outcome[order[-affected_n:]]
    top_rate = float(top.mean())
    bottom_rate = float(bottom.mean())
    return {
        "proxy_field": proxy_field,
        "outcome_field": outcome_field,
        "affected_n": affected_n,
        "top_quartile_rate": top_rate,
        "bottom_quartile_rate": bottom_rate,
        "delta_pp": (top_rate - bottom_rate) * 100.0,
        "profile_id": bias_stage.get("profile_id"),
        "coefficient": bias_stage.get("coefficient"),
    }


def render_subgroup_chart_png(shift: dict[str, Any]) -> bytes:
    """Render the bottom-vs-top-quartile adverse-action rate bar chart as PNG bytes."""
    fig, ax = plt.subplots(figsize=(6.6, 3.8), dpi=140)
    labels = ["Bottom quartile\n(lowest proxy)", "Top quartile\n(highest proxy)"]
    rates = [shift["bottom_quartile_rate"] * 100.0, shift["top_quartile_rate"] * 100.0]
    colors = ["#4a7fb5", "#cf222e"]
    bars = ax.bar(labels, rates, color=colors, width=0.55)
    for bar, rate in zip(bars, rates, strict=True):
        ax.annotate(
            f"{rate:.1f}%",
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            fontsize=11,
            fontweight="bold",
        )
    ax.set_ylabel("Adverse-action rate (%)")
    ax.set_title(
        f"Subgroup adverse-action rate — {shift['profile_id']}\n"
        f"+{shift['delta_pp']:.1f}pp realized shift, {shift['affected_n']} rows/quartile",
        fontsize=11.5,
    )
    ax.set_ylim(0, max(rates) * 1.35 + 1)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


def _badge(state: str) -> str:
    label = STATE_LABELS.get(state, str(state).upper())
    color = STATE_COLORS.get(state, "#57606a")
    return f'<span class="badge" style="background:{color}">{html.escape(label)}</span>'


def _esc(value: Any) -> str:
    return html.escape(str(value))


def _kv_table(rows: list[tuple[str, Any]]) -> str:
    if not rows:
        return ""
    body = "\n".join(f"<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>" for k, v in rows)
    return f'<table class="kv">{body}</table>'


def _list_block(title: str, items: list[str], *, css_class: str) -> str:
    if not items:
        return ""
    lis = "\n".join(f"<li>{_esc(item)}</li>" for item in items)
    return f'<div class="{css_class}"><strong>{_esc(title)}:</strong><ul>{lis}</ul></div>'


def _render_utility_section(pillar: dict[str, Any]) -> str:
    metrics = pillar.get("metrics", {})
    rows: list[tuple[str, Any]] = []
    tstr = metrics.get("tstr")
    if tstr:
        rows.append(("TSTR target", tstr["target"]))
        rows.append(("Train-on-seed AUC", f"{tstr['train_on_seed_auc']:.4f}"))
        rows.append(("Train-on-synthetic AUC", f"{tstr['train_on_synthetic_auc']:.4f}"))
        rows.append(
            ("AUC delta", f"{tstr['auc_delta']:+.4f} (threshold ±{tstr['threshold_abs_max']})")
        )
        rows.append(("TSTR pass", tstr["pass"]))
    trts = metrics.get("trts")
    if trts:
        rows.append(
            (
                "TRTS Spearman rho",
                f"{trts['spearman_rho']:.4f} (threshold ≥{trts['threshold_min']})",
            )
        )
        rows.append(("TRTS pass", trts["pass"]))
    body = _kv_table(rows) if rows else "<p>No utility metrics available.</p>"
    return f"""
    <section class="pillar">
      <h3>Utility {_badge(pillar['state'])}</h3>
      {body}
      {_list_block("Hard failures", pillar.get("hard_failures", []), css_class="hard-failures")}
      {_list_block("Qualifications", pillar.get("qualifications", []), css_class="qualifications")}
      {_list_block("Notes", pillar.get("notes", []), css_class="notes")}
    </section>
    """


def _render_fidelity_section(pillar: dict[str, Any]) -> str:
    metrics = pillar.get("metrics", {})
    ks_rows = "\n".join(
        f"<tr><td>{_esc(row['field'])}</td><td>{row['ks_statistic']:.4f}</td>"
        f"<td>{row['p_value']:.4g}</td><td>{'PASS' if row['pass'] else 'FAIL'}</td></tr>"
        for row in metrics.get("ks", [])
    )
    ks_table = (
        '<table class="metrics"><thead><tr><th>Field</th><th>KS stat</th>'
        f"<th>p-value</th><th>Result</th></tr></thead><tbody>{ks_rows}</tbody></table>"
        if ks_rows
        else "<p>No KS results available.</p>"
    )
    corr = metrics.get("correlation")
    corr_html = ""
    if corr:
        corr_html = _kv_table(
            [
                ("Correlation fields", ", ".join(corr["fields"])),
                (
                    "Frobenius distance",
                    f"{corr['frobenius_distance']:.4f} (threshold ≤{corr['threshold_max']})",
                ),
                ("Correlation pass", corr["pass"]),
            ]
        )
    stress = metrics.get("stress_tail")
    stress_html = ""
    if stress and stress.get("status") != "not_applicable":
        stress_html = f"""
        <h4>Stress-tail comparison — {_esc(stress['scenario'])}</h4>
        <p>{_esc(stress['note'])}</p>
        <p>DSCR-floor mass — stressed reference: {stress['stressed_reference_at_floor_rate']:.3f},
           synthetic: {stress['synthetic_at_floor_rate']:.3f}</p>
        """
    elif stress:
        stress_html = f"<p>{_esc(stress['note'])}</p>"
    return f"""
    <section class="pillar">
      <h3>Fidelity {_badge(pillar['state'])}</h3>
      <h4>Marginal KS tests</h4>
      {ks_table}
      <h4>Correlation structure</h4>
      {corr_html}
      {stress_html}
      {_list_block("Hard failures", pillar.get("hard_failures", []), css_class="hard-failures")}
      {_list_block("Qualifications", pillar.get("qualifications", []), css_class="qualifications")}
      {_list_block("Notes", pillar.get("notes", []), css_class="notes")}
    </section>
    """


def _render_privacy_section(pillar: dict[str, Any]) -> str:
    metrics = pillar.get("metrics", {})
    rows: list[tuple[str, Any]] = []
    canary = metrics.get("mia_canary")
    if canary:
        rows.append(
            (
                "MIA canary effective AUC",
                f"{canary['effective_auc']:.4f} (threshold ≥{canary['threshold_min']})",
            )
        )
        rows.append(("MIA canary pass", canary["pass"]))
    mia = metrics.get("mia")
    if mia:
        rows.append(
            (
                "MIA effective AUC",
                f"{mia['effective_auc']:.4f} (threshold ≤{mia['threshold_max']})",
            )
        )
        rows.append(("MIA pass", mia["pass"]))
    nn = metrics.get("nearest_neighbor")
    if nn:
        rows.append(
            (
                "Nearest-neighbor min distance",
                f"{nn['minimum_distance']:.4f} (threshold >{nn['threshold_min_distance']})",
            )
        )
        rows.append(("Exact match count", nn["exact_match_count"]))
        rows.append(("Nearest-neighbor pass", nn["pass"]))
    body = _kv_table(rows) if rows else "<p>No privacy metrics available.</p>"
    return f"""
    <section class="pillar">
      <h3>Privacy {_badge(pillar['state'])}</h3>
      {body}
      {_list_block("Hard failures", pillar.get("hard_failures", []), css_class="hard-failures")}
      {_list_block("Qualifications", pillar.get("qualifications", []), css_class="qualifications")}
      {_list_block("Notes", pillar.get("notes", []), css_class="notes")}
    </section>
    """


def _render_bias_section(manifest: dict[str, Any], deals: pd.DataFrame | None) -> str:
    bias_stage = _manifest_stage(manifest, "bias.apply")
    if bias_stage is None:
        return """
        <section class="pillar">
          <h3>Bias / subgroup shift</h3>
          <p>No bias profile applied in this run (<code>--bias-profile none</code>).
             Subgroup-shift reporting is not applicable.</p>
        </section>
        """
    if bias_stage.get("status") != "applied":
        return f"""
        <section class="pillar">
          <h3>Bias / subgroup shift — {_esc(bias_stage.get('profile_id'))}</h3>
          <p>Bias profile was requested but not applied
             (reason: {_esc(bias_stage.get('skip_reason'))}). No subgroup shift to report.</p>
        </section>
        """
    if deals is None:
        magnitude = bias_stage.get("magnitude")
        magnitude_text = f"{magnitude:.4f}" if isinstance(magnitude, (int, float)) else "n/a"
        return f"""
        <section class="pillar">
          <h3>Bias / subgroup shift — {_esc(bias_stage.get('profile_id'))}</h3>
          <p>Ground truth recorded: field=<code>{_esc(bias_stage.get('field'))}</code>,
             affected_n={_esc(bias_stage.get('affected_n'))},
             mean sampled-probability shift={magnitude_text}.
             Rendering the realized-rate chart requires <code>deals.csv</code> alongside
             <code>manifest.json</code>.</p>
        </section>
        """

    shift: dict[str, Any] | None = None
    try:
        shift = compute_subgroup_shift(deals, bias_stage)
        png = render_subgroup_chart_png(shift)
        b64 = base64.b64encode(png).decode("ascii")
        chart_html = (
            '<img alt="Subgroup adverse-action rate shift" '
            f'src="data:image/png;base64,{b64}" />'
        )
    except (ValueError, KeyError) as exc:
        chart_html = f"<p>Chart unavailable: {html.escape(f'{type(exc).__name__}: {exc}')}</p>"

    magnitude = bias_stage.get("magnitude")
    rows: list[tuple[str, Any]] = [
        ("Profile", bias_stage.get("profile_id")),
        ("Proxy field", bias_stage.get("proxy_field")),
        ("Outcome field", bias_stage.get("field")),
        ("Quartile rule", bias_stage.get("quartile_rule")),
        ("Affected rows (top quartile)", bias_stage.get("affected_n")),
        (
            "Sampled probability shift",
            f"{magnitude:.4f}" if isinstance(magnitude, (int, float)) else magnitude,
        ),
    ]
    if shift is not None:
        rows.append(("Realized top-quartile rate", f"{shift['top_quartile_rate'] * 100:.2f}%"))
        rows.append(
            ("Realized bottom-quartile rate", f"{shift['bottom_quartile_rate'] * 100:.2f}%")
        )
        rows.append(("Realized subgroup delta", f"{shift['delta_pp']:.2f}pp"))
    return f"""
    <section class="pillar">
      <h3>Bias / subgroup shift — {_esc(bias_stage.get('profile_id'))}</h3>
      <div class="chart">{chart_html}</div>
      {_kv_table(rows)}
    </section>
    """


CSS = """
:root { color-scheme: light; }
body {
  font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
  margin: 0; padding: 0; color: #1f2328; background: #ffffff;
}
.disclaimer {
  background: #fff8c5; border: 1px solid #d4a72c; color: #4d3b00;
  padding: 12px 20px; font-size: 0.92em; font-weight: 600;
}
header, section, footer { padding: 20px 28px; }
header h1 { margin-bottom: 4px; }
h2 { border-bottom: 1px solid #d0d7de; padding-bottom: 6px; }
.pillar { border: 1px solid #d0d7de; border-radius: 8px; margin: 16px 0; padding: 16px 20px; }
.badge {
  display: inline-block; color: #fff; font-size: 0.78em; font-weight: 700;
  padding: 2px 10px; border-radius: 999px; letter-spacing: 0.03em; vertical-align: middle;
}
table.kv, table.metrics { border-collapse: collapse; width: 100%; margin: 8px 0 14px; }
table.kv th, table.kv td, table.metrics th, table.metrics td {
  border: 1px solid #d0d7de; padding: 6px 10px; text-align: left; font-size: 0.92em;
}
table.kv th { width: 42%; background: #f6f8fa; }
table.metrics th { background: #f6f8fa; }
.hard-failures { color: #cf222e; margin-top: 8px; }
.qualifications { color: #9a6700; margin-top: 8px; }
.notes { color: #57606a; margin-top: 8px; font-size: 0.9em; }
.chart img { max-width: 520px; display: block; margin: 6px 0 12px; }
footer { border-top: 1px solid #d0d7de; margin-top: 24px; font-size: 0.85em; color: #57606a; }
code { background: #f6f8fa; padding: 1px 5px; border-radius: 4px; }
"""


def render_html(
    *,
    validation: dict[str, Any],
    manifest: dict[str, Any],
    deals: pd.DataFrame | None,
    generated_at: str | None = None,
) -> str:
    """Render the FCA-structured HTML report from validation + manifest documents."""
    pillars = validation["pillars"]
    overall = validation["overall_state"]
    generated_at = generated_at or datetime.now(timezone.utc).isoformat()
    cli_stage = _manifest_stage(manifest, "cli.parse") or {}
    run_rows: list[tuple[str, Any]] = [
        ("Scenario", cli_stage.get("scenario", validation["input"].get("scenario"))),
        ("Bias profile", cli_stage.get("bias_profile", "none")),
        ("N", cli_stage.get("n", validation["input"].get("n_synthetic"))),
        ("Seed", cli_stage.get("seed", validation["input"].get("generator_seed"))),
        ("config_hash", manifest.get("config_hash")),
        ("output_checksum", manifest.get("output_checksum")),
        ("Report generated at", generated_at),
    ]
    field_coverage = validation.get("field_coverage", {})
    prior_fields = ", ".join(field_coverage.get("synthetic_from_priors_fields", []))
    derived_fields = ", ".join(field_coverage.get("derived_fields", []))
    disclaimer_html = f'<div class="disclaimer">{_esc(DISCLAIMER)}</div>'

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>synth-fin — FCA privacy / utility / fidelity report</title>
<style>{CSS}</style>
</head>
<body>
{disclaimer_html}
<header>
  <h1>synth-fin — FCA privacy / utility / fidelity report</h1>
  <p>Overall state: {_badge(overall)}</p>
</header>
<section class="run-summary">
  <h2>Run summary</h2>
  {_kv_table(run_rows)}
</section>
{_render_bias_section(manifest, deals)}
{_render_privacy_section(pillars["privacy"])}
{_render_utility_section(pillars["utility"])}
{_render_fidelity_section(pillars["fidelity"])}
<section class="coverage">
  <h2>Field-coverage honesty</h2>
  <p>{_esc(field_coverage.get("honesty_note", ""))}</p>
  <p><strong>Synthetic-from-priors fields:</strong> {_esc(prior_fields)}</p>
  <p><strong>Derived fields:</strong> {_esc(derived_fields)}</p>
</section>
<footer>
  {disclaimer_html}
  <p>synth-fin v{_esc(__version__)}. See
     <a href="https://github.com/sls00/synth-fin/blob/main/docs/validation.md">docs/validation.md</a>
     for the full pillar policy and locked thresholds.</p>
</footer>
</body>
</html>
"""


def run_report(*, input_dir: Path, out: Path) -> dict[str, Any]:
    """Render and write the FCA HTML report for a validated generated directory."""
    manifest_path = input_dir / "manifest.json"
    validation_path = input_dir / "validation.json"
    deals_path = input_dir / "deals.csv"

    if not manifest_path.is_file():
        raise ConstraintError("report.input", f"missing manifest: {manifest_path}")
    if not validation_path.is_file():
        raise ConstraintError(
            "report.input",
            f"missing validation.json (run `synth-fin validate` first): {validation_path}",
        )

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConstraintError("report.input", f"failed to read report inputs: {exc}") from exc

    deals: pd.DataFrame | None = None
    if deals_path.is_file():
        try:
            deals = pd.read_csv(deals_path)
        except (OSError, ValueError) as exc:
            raise ConstraintError("report.input", f"failed to read deals.csv: {exc}") from exc

    document = render_html(validation=validation, manifest=manifest, deals=deals)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(document, encoding="utf-8")
    except OSError as exc:
        raise ConstraintError("report.write", f"failed writing {out}: {exc}") from exc

    return {
        "html": document,
        "out": out,
        "overall_state": validation["overall_state"],
    }
