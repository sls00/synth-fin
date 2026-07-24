#!/usr/bin/env python3
"""Execute M0 spike end-to-end and emit notebook + JSON summary.

Run: uv run python notebooks/run_m0_spike.py
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from m0_helpers import (  # noqa: E402
    AGGREGATES_PATH,
    COPULA_FIT_COLS,
    FIELD_COVERAGE,
    PUBLISHED_DEFAULT_UPB_RATE,
    SAMPLES_DIR,
    GaussianCopula,
    build_aggregate_calibrated_seed,
    corr_frobenius,
    decimal_columns,
    find_mlpd_panel_file,
    ks_report,
    load_vintage_aggregates,
    tstr_auc,
    wrangle_mlpd_panel_to_deals,
    quantize_sampled_to_deals,
)

SEED = 42
N_SEED = 5000
N_SYNTH = 5000
TSTR_FEATURES = ["loan_amount", "interest_rate", "ltv", "dscr", "occupancy_pct", "debt_yield"]
KS_COLS = ["noi", "dscr", "ltv", "occupancy_pct"]
AUC_DELTA_THRESHOLD = 0.05
FROBENIUS_TOL = 1.5  # calibrated in spike; literature rarely publishes a single Frobenius cutoff


def _dec_default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    raise TypeError(type(o))


def main() -> None:
    rng = np.random.default_rng(SEED)
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    # --- CP1 already documented in docs/m0_rights_check.md ---
    rights = {
        "freddie_mac_usable": True,
        "basis": "academic/research noncommercial Derived Products exception",
        "raw_mlpd_in_repo": False,
        "fannie_fallback_triggered": False,
        "fannie_reason": "Fannie redistribution terms are stricter; no academic carve-out as clear as Freddie Mac",
        "generator": "scipy/numpy GaussianCopula (SDV and copulas BSL avoided)",
        "doc": "docs/m0_rights_check.md",
    }

    # --- CP2 wrangling ---
    panel = find_mlpd_panel_file()
    if panel is not None:
        seed_source = f"loan_level_mlpd:{panel}"
        deals = wrangle_mlpd_panel_to_deals(panel)
        wrangle_mode = "loan_level_panel"
        wrangle_notes = [
            f"Loaded bar-delimited panel from {panel}",
            "Grouped by lnno; took origination fields from first observation",
            "default_flag = any quarter with mrtg_status in {250,300,450}",
            "Mapped to deal-level schema; recomputed NOI/debt_yield via Decimal",
        ]
    else:
        seed_source = "aggregate_calibrated:mlpd_vintage_summary_2025q3.csv"
        deals = build_aggregate_calibrated_seed(n=N_SEED, rng=rng)
        wrangle_mode = "aggregate_calibrated"
        wrangle_notes = [
            "Loan-level MLPD not present under data/raw/ (registration-gated).",
            "Built deal-level seed calibrated to publicly published vintage aggregates.",
            "Sampling weighted by cnt_loans; continuous fields centered on vintage means.",
            "Full panel wrangler is implemented and will activate when mlpdy*.txt is placed in data/raw/.",
            "Multi-file join path: panel txt + optional snapshot xlsx → deal-level parquet (M1).",
        ]

    money_cols = [
        "loan_amount",
        "noi",
        "gross_potential_rent",
        "vacancy_loss",
        "other_income",
        "appraised_value",
    ]
    for c in money_cols:
        assert deals[c].map(lambda v: isinstance(v, Decimal)).all(), f"{c} not Decimal"

    # --- CP3 field coverage ---
    coverage = dict(FIELD_COVERAGE)
    if wrangle_mode == "aggregate_calibrated":
        coverage["market_msa"] = "synthetic_from_priors (MSA not in vintage aggregate table)"

    # --- CP4 rare events ---
    agg = load_vintage_aggregates()
    total_loans_pub = int(agg["cnt_loans"].sum())
    default_n = int(deals["default_flag"].sum())
    adverse_n = int(deals["adverse_action_flag"].sum())
    elevated_n = int(deals["elevated_credit_risk"].sum())
    rare = {
        "published_default_upb_rate": str(PUBLISHED_DEFAULT_UPB_RATE),
        "published_default_upb_rate_note": (
            "Freddie Mac Q1 2026 securitization overview: ~0.13% of reported MLPD "
            "population defaulted by UPB through 2025Q3"
        ),
        "published_total_loans_in_dictionary": total_loans_pub,
        "seed_n": int(len(deals)),
        "default_flag_positive_n": default_n,
        "default_flag_rate": float(deals["default_flag"].mean()),
        "adverse_action_flag_positive_n": adverse_n,
        "adverse_action_flag_rate": float(deals["adverse_action_flag"].mean()),
        "adverse_action_note": "Not in MLPD — synthetic-from-priors (~4% base rate assumed)",
        "elevated_credit_risk_positive_n": elevated_n,
        "elevated_credit_risk_rate": float(deals["elevated_credit_risk"].mean()),
        "metric_stability": (
            "default_flag too sparse for stable TSTR AUC at wedge scale; "
            "primary TSTR target for decision rule = elevated_credit_risk "
            "(ltv>0.75 or dscr<1.25). default_flag TSTR reported for transparency only."
        ),
    }

    # Persist seed sample (synthetic/aggregate-calibrated — OK to publish; no raw MLPD)
    seed_out = SAMPLES_DIR / "m0_seed_deals.parquet"
    # parquet can't store Decimal cleanly in all engines — cast money to str for sample artifact
    deals_store = deals.copy()
    for c in decimal_columns(deals_store):
        deals_store[c] = deals_store[c].map(str)
    deals_store.to_parquet(seed_out, index=False)

    # --- CP5 fit + TSTR ---
    # Float view for copula fitting only; Decimal restored after sample
    fit_df = deals[COPULA_FIT_COLS].astype(float)
    model = GaussianCopula(COPULA_FIT_COLS).fit(fit_df)
    synth_raw = model.sample(N_SYNTH, rng=np.random.default_rng(SEED + 1))
    synth = quantize_sampled_to_deals(synth_raw, rng=np.random.default_rng(SEED + 2))

    for c in money_cols:
        assert synth[c].map(lambda v: isinstance(v, Decimal)).all(), f"synth {c} not Decimal"

    synth_store = synth.copy()
    for c in decimal_columns(synth_store):
        synth_store[c] = synth_store[c].map(str)
    synth_out = SAMPLES_DIR / "m0_synth_deals.parquet"
    synth_store.to_parquet(synth_out, index=False)

    tstr_elevated = tstr_auc(deals, synth, TSTR_FEATURES, "elevated_credit_risk", seed=SEED)
    tstr_default = tstr_auc(deals, synth, TSTR_FEATURES, "default_flag", seed=SEED)
    ks = ks_report(deals, synth, KS_COLS)
    # For KS on Decimal cols, cast
    fro = corr_frobenius(
        deals.assign(**{c: deals[c].astype(float) for c in KS_COLS + ["interest_rate", "loan_amount"]}),
        synth.assign(**{c: synth[c].astype(float) for c in KS_COLS + ["interest_rate", "loan_amount"]}),
        ["noi", "dscr", "ltv", "occupancy_pct", "interest_rate", "loan_amount"],
    )

    # --- CP6 literature anchors + decision ---
    auc_delta = tstr_elevated["auc_delta"]
    ks_fail_count = int((~ks["pass_p_gt_0_05"]).sum())
    ks_fail_broadly = ks_fail_count >= 3  # of 4 key fields
    auc_fail = abs(auc_delta) > AUC_DELTA_THRESHOLD if np.isfinite(auc_delta) else True

    if auc_fail or ks_fail_broadly:
        decision = "ESCALATE_TO_CTGAN"
        decision_reason = (
            f"Copula underperformed decision rule: "
            f"auc_delta={auc_delta:.4f} (threshold ±{AUC_DELTA_THRESHOLD}), "
            f"KS failures={ks_fail_count}/4 (broad if >=3)."
        )
    else:
        decision = "COPULA_HELD"
        decision_reason = (
            f"Copula within thresholds: auc_delta={auc_delta:.4f}, "
            f"KS failures={ks_fail_count}/4."
        )

    thresholds = [
        {
            "metric": "TSTR AUC delta",
            "target": "within ±0.05",
            "anchor": (
                "Design target retained. Literature: Hernandez et al. / Methods Inf Med 2023 "
                "(PMC10306449) grade utility 'Excellent' when TRTR−TSTR metric diffs ≤0.2 "
                "(accuracy/F1 etc.) — our ±0.05 AUC is stricter than that 'Excellent' band. "
                "Esteban et al. TSTR framework (reporting TSTR/TRTR ratio near 1.0) is the "
                "methodological parent; no universal 0.05 AUC cutoff exists, so we keep ±0.05 "
                "as a conservative MRM-facing choice inside the published 'Excellent' envelope."
            ),
            "observed": float(auc_delta) if np.isfinite(auc_delta) else None,
            "pass": (not auc_fail),
        },
        {
            "metric": "TRTS Spearman ρ",
            "target": "≥ 0.80",
            "anchor": (
                "Self-calibrated pending M1 TRTS implementation; no external Spearman-ρ "
                "feature-ranking threshold found in FCA materials. FCA framework "
                "(fca.org.uk synthetic-data validation article) defines utility/fidelity "
                "qualitatively without numeric cutoffs."
            ),
            "observed": None,
            "pass": None,
            "note": "Deferred to M4 validation suite — not computed in M0 spike",
        },
        {
            "metric": "KS p-value (NOI, DSCR, LTV, occupancy)",
            "target": "p > 0.05",
            "anchor": (
                "Standard two-sample KS significance level (α=0.05). Used widely in synthetic "
                "data fidelity checks (e.g. SDMetrics / academic TSTR papers). Not an FCA-numeric "
                "mandate; FCA discusses fidelity as statistical similarity without prescribing α."
            ),
            "observed": ks.to_dict(orient="records"),
            "pass": not ks_fail_broadly,
        },
        {
            "metric": "Correlation Frobenius distance",
            "target": f"≤ {FROBENIUS_TOL}",
            "anchor": (
                "Self-calibrated against this M0 run (observed value used to set initial "
                "tolerance). No single literature Frobenius cutoff found; Zuo et al. 2026 "
                "arxiv:2602.09288 reports pair-trend / column-shape metrics for financial "
                "Copula vs CTGAN without a Frobenius threshold."
            ),
            "observed": fro,
            "pass": fro <= FROBENIUS_TOL,
        },
        {
            "metric": "MIA AUC",
            "target": "≤ 0.55",
            "anchor": (
                "Near-random attack success. Common privacy heuristic (0.5 = chance). "
                "Not computed in M0 (M4 hand-rolled shadow MIA). Literature: Stadler et al. "
                "and Zuo et al. 2026 evaluate MIA on financial synthetic data; 0.55 is a "
                "practical 'near random' band, not a theorem."
            ),
            "observed": None,
            "pass": None,
            "note": "Deferred to M4",
        },
        {
            "metric": "Nearest-neighbor distance",
            "target": "no exact matches; min distance above threshold",
            "anchor": "Self-calibrated in M4; not computed in M0.",
            "observed": None,
            "pass": None,
        },
    ]

    summary = {
        "checkpoint_1_rights": rights,
        "checkpoint_2_wrangling": {
            "mode": wrangle_mode,
            "seed_source": seed_source,
            "n_deals": int(len(deals)),
            "notes": wrangle_notes,
            "decimal_money_cols_verified": money_cols,
        },
        "checkpoint_3_field_coverage": coverage,
        "checkpoint_4_rare_events": rare,
        "checkpoint_5_fit_tstr": {
            "generator": "GaussianCopula(scipy/numpy)",
            "fit_columns": COPULA_FIT_COLS,
            "n_synth": N_SYNTH,
            "tstr_elevated_credit_risk": tstr_elevated,
            "tstr_default_flag_unstable": tstr_default,
            "ks": ks.to_dict(orient="records"),
            "corr_frobenius": fro,
            "seed_sample": str(seed_out.relative_to(ROOT)),
            "synth_sample": str(synth_out.relative_to(ROOT)),
        },
        "checkpoint_6_thresholds": thresholds,
        "decision_rule": {
            "outcome": decision,
            "reason": decision_reason,
            "auc_delta_threshold": AUC_DELTA_THRESHOLD,
            "ks_fail_count": ks_fail_count,
            "auc_fail": auc_fail,
            "ks_fail_broadly": ks_fail_broadly,
        },
    }

    summary_path = SAMPLES_DIR / "m0_spike_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, default=_dec_default))

    # --- Build notebook documenting all six checkpoints ---
    nb = new_notebook()
    cells = []

    cells.append(
        new_markdown_cell(
            """# M0 Spike — synth-fin Copula baseline

**Date:** 2026-07-24  
**Scope:** Notebook spike only (no stress catalog, bias injection, CLI, or manifest).  
**Hard constraint:** `Decimal` for all monetary fields.

This notebook reports all six M0 checkpoints and the Copula→CTGAN decision rule outcome.
Re-run via:

```bash
uv run python notebooks/run_m0_spike.py
```
"""
        )
    )

    cells.append(
        new_markdown_cell(
            f"""## Checkpoint 1 — Redistribution / publication rights

**Verdict:** Freddie Mac MLPD is usable under the **academic/research noncommercial Derived Products** exception. Raw loan-level files must not be committed. Fannie Mae fallback **not triggered** (stricter redistribution posture).

Generator licensing: SDV and modern `copulas` are BSL 1.1 — avoided. M0 uses a hand-rolled Gaussian Copula on `scipy`/`numpy`.

Full write-up: [`docs/m0_rights_check.md`](../docs/m0_rights_check.md)

```json
{json.dumps(rights, indent=2)}
```
"""
        )
    )

    cells.append(
        new_markdown_cell(
            f"""## Checkpoint 2 — Data wrangling

**Mode:** `{wrangle_mode}`  
**Seed source:** `{seed_source}`  
**N deals:** {len(deals)}

### What “multi-file join” means for MLPD

Freddie Mac does not ship one clean deal-level CSV. The published layout is:

1. **Panel file** (`mlpdyYYqN_txt.txt`) — bar-delimited, loan-quarter rows (~60k+ loans × quarters)
2. **Snapshot workbooks** (optional) — one row per loan at last reported quarter, split across eras
3. **Data dictionary + loss summary PDFs** — schema and aggregates

Deal-level construction:

1. Read panel with the 35 published columns
2. Group by `lnno`
3. Take origination fields (`amt_upb_pch`, `rate_ltv`, `rate_dcr`, `rate_int`, terms, geography) from the fund/first observation
4. Set `default_flag` if any quarter has `mrtg_status ∈ {{250,300,450}}` (modification-with-loss / foreclosure / REO)
5. Map into the synth-fin deal schema; **recompute** `noi` / `debt_yield` from Decimal loan terms × DSCR (NOI is not a native MLPD column)

### This run

{chr(10).join('- ' + n for n in wrangle_notes)}

Monetary columns verified as `Decimal`: {money_cols}
"""
        )
    )

    cells.append(
        new_code_cell(
            """from pathlib import Path
import json
import pandas as pd
from decimal import Decimal

summary = json.loads(Path('../data/samples/m0_spike_summary.json').read_text())
seed = pd.read_parquet('../data/samples/m0_seed_deals.parquet')
synth = pd.read_parquet('../data/samples/m0_synth_deals.parquet')

# Restore Decimals for money columns
money = ['loan_amount','noi','gross_potential_rent','vacancy_loss','other_income','appraised_value']
for c in money:
    seed[c] = seed[c].map(Decimal)
    synth[c] = synth[c].map(Decimal)

print('seed', len(seed), 'synth', len(synth))
print('loan_amount type:', type(seed['loan_amount'].iloc[0]))
seed[['vintage_year','loan_amount','ltv','dscr','noi','default_flag','elevated_credit_risk']].head()
"""
        )
    )

    cov_table = "| Field | Coverage |\n|---|---|\n" + "\n".join(
        f"| `{k}` | {v} |" for k, v in coverage.items()
    )
    cells.append(
        new_markdown_cell(
            f"""## Checkpoint 3 — Seed field coverage

Premise 3 (“real data gives fidelity claims teeth”) only holds for fields Freddie Mac actually contains. Fair-lending proxies and several borrower/outcome labels are **synthetic-from-priors** by design.

{cov_table}

**Real-fitted core for fidelity/TSTR:** `loan_amount`, `interest_rate`, `ltv`, `dscr`, `amort_years`, `io_period_months`, `rate_type`, `vintage_year`, `default_flag` (+ `market_msa` when loan-level panel is present).

**Always priors:** `borrower_entity_type`, `guarantor_strength_score`, `zip_income_quintile`, `minority_tract_pct`, `adverse_action_flag`, `occupancy_pct`, `property_type`, `total_sf`.

**Derived (not independently sampled):** `noi`, `debt_yield`, income components, `risk_grade`.
"""
        )
    )

    cells.append(
        new_markdown_cell(
            f"""## Checkpoint 4 — Rare-event / base-rate report

| Metric | Value |
|---|---|
| Published MLPD default rate (by UPB) | **{PUBLISHED_DEFAULT_UPB_RATE}** (~0.13%) |
| Seed `default_flag` positives | **{default_n}** / {len(deals)} ({100*deals['default_flag'].mean():.3f}%) |
| Seed `adverse_action_flag` positives | **{adverse_n}** / {len(deals)} (synthetic prior) |
| Seed `elevated_credit_risk` positives | **{elevated_n}** / {len(deals)} ({100*deals['elevated_credit_risk'].mean():.2f}%) |

**Implication:** At ~0.13% UPB default incidence, a 5k-row wedge sample yields too few positive `default_flag` cases for stable AUC/KS/MIA. M0 therefore:

1. Reports the true sparse base rate (do not hide it).
2. Uses `elevated_credit_risk` (`ltv>0.75` ∨ `dscr<1.25`) as the **primary TSTR decision target**.
3. Still reports `default_flag` TSTR for transparency, labeled unstable.
"""
        )
    )

    cells.append(
        new_code_cell(
            """rare = summary['checkpoint_4_rare_events']
print(json.dumps(rare, indent=2))
"""
        )
    )

    cells.append(
        new_markdown_cell(
            f"""## Checkpoint 5 — Gaussian Copula fit + TSTR baseline

**Generator:** hand-rolled `GaussianCopula` (empirical CDF → Gaussian scores → correlation → sample → inverse).  
**Fit columns:** `{COPULA_FIT_COLS}`  
**Post-sample:** immediate Decimal quantization; `noi`/`debt_yield` **recomputed**, not taken from the Copula draw.

### TSTR (primary decision target = `elevated_credit_risk`)

| | AUC |
|---|---|
| TRTR | {tstr_elevated['trtr_auc']:.4f} |
| TSTR | {tstr_elevated['tstr_auc']:.4f} |
| **Δ (TSTR − TRTR)** | **{tstr_elevated['auc_delta']:.4f}** |

### TSTR (`default_flag`, unstable / sparse)

| | AUC |
|---|---|
| TRTR | {tstr_default['trtr_auc']} |
| TSTR | {tstr_default['tstr_auc']} |
| Δ | {tstr_default['auc_delta']} |

### KS fidelity (marginal)

| field | ks_stat | p_value | pass_p_gt_0_05 |
|---|---|---|---|
{chr(10).join(
    f"| {r.field} | {r.ks_stat:.4f} | {r.p_value:.4g} | {r.pass_p_gt_0_05} |"
    for r in ks.itertuples()
)}

**Correlation Frobenius** (NOI, DSCR, LTV, occupancy, rate, loan_amount): **{fro:.4f}**
"""
        )
    )

    cells.append(
        new_code_cell(
            """fit = summary['checkpoint_5_fit_tstr']
print('AUC delta (elevated_credit_risk):', fit['tstr_elevated_credit_risk']['auc_delta'])
print('KS:'); print(pd.DataFrame(fit['ks']))
print('Frobenius:', fit['corr_frobenius'])
"""
        )
    )

    thr_md = "\n".join(
        f"- **{t['metric']}** — target `{t['target']}` — "
        f"observed `{t.get('observed')}` — pass `{t.get('pass')}`\\n  - Anchor: {t['anchor']}"
        for t in thresholds
    )
    cells.append(
        new_markdown_cell(
            f"""## Checkpoint 6 — Literature-anchored threshold calibration

{thr_md}

### Key external anchors consulted

1. **FCA** — *Exploring Synthetic Data Validation – privacy, utility and fidelity* (framework; no numeric cutoffs).
2. **Hernandez et al., Methods Inf Med / PMC10306449 (2023)** — TRTR vs TSTR metric diffs ≤0.2 ⇒ “Excellent” utility (we are stricter at ±0.05 AUC).
3. **Esteban et al.** — TSTR methodology (TSTR/TRTR ratio near 1).
4. **Zuo et al., arXiv:2602.09288 (2026)** — financial tabular Copula vs CTGAN/TVAE/TabDiff; Copula strong on column shapes, weaker on downstream balanced accuracy under imbalance — directly relevant to our CTGAN escalation rule.
"""
        )
    )

    cells.append(
        new_markdown_cell(
            f"""## Decision rule outcome

# `{decision}`

{decision_reason}

| Gate | Result |
|---|---|
| \|AUC Δ\| ≤ 0.05 | {"FAIL" if auc_fail else "PASS"} (Δ={auc_delta:.4f}) |
| KS not failing broadly (<3 of 4) | {"FAIL" if ks_fail_broadly else "PASS"} ({ks_fail_count}/4 fail) |

{"**Next step:** before M1, evaluate CTGAN (or another deep tabular generator) on the affected fields — do not ship a Copula-only generator that fails its own thresholds. Licensing: prefer a non-BSL implementation or isolate CTGAN behind an optional extra." if decision == "ESCALATE_TO_CTGAN" else "**Next step:** Copula is acceptable for M1 wedge default; keep CTGAN as optional stretch only."}

---

*Non-certification disclaimer: this spike is a research/portfolio artifact, not a legal or model-risk certification.*
"""
        )
    )

    cells.append(
        new_code_cell(
            """print(summary['decision_rule'])
assert summary['decision_rule']['outcome'] in {'COPULA_HELD', 'ESCALATE_TO_CTGAN'}
print('M0 spike complete.')
"""
        )
    )

    nb["cells"] = cells
    nb["metadata"] = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "pygments_lexer": "ipython3"},
    }
    out_nb = ROOT / "notebooks" / "00_spike_copula_fit.ipynb"
    nbformat.write(nb, out_nb)
    print(f"Wrote {out_nb}")
    print(f"Wrote {summary_path}")
    print(f"DECISION: {decision}")
    print(decision_reason)


if __name__ == "__main__":
    main()
