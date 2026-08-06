# synth-fin

Synthetic financial-data generator for CRE model-risk validation — privacy-preserving deal-level panels with stress scenarios, bias-injection ground truth, and FCA-aligned privacy / utility / fidelity reporting.

> **Status:** portfolio complete — generation, stress overlay, bias injection, machine-readable privacy / utility / fidelity validation, and the FCA HTML report all ship end-to-end. Cross-repo `ai-mrg-bench` P5 integration ([sls00/ai-mrg-bench#13](https://github.com/sls00/ai-mrg-bench/pull/13)) is merged; see [`TODOS.md`](TODOS.md).

> **Disclaimer:** Not a legal-compliance certification product. Outputs are for research, demo, and model-validation tooling only.

## What a reviewer sees in two minutes

The `proxy_discrimination_mild` bias profile shifts the sampled adverse-action
probability by +7.5 percentage points for the loans in the highest quartile
of a synthetic fair-lending proxy field (`minority_tract_pct`). At
`--n 1000 --seed 42` that produces a realized, measured subgroup gap:

![Subgroup adverse-action rate shift: bottom quartile 3.2% vs top quartile 10.8%, a +7.6 percentage-point realized gap](docs/assets/hero_subgroup_shift.png)

**Bottom quartile (lowest proxy): 3.2% adverse-action rate. Top quartile (highest proxy): 10.8%. Realized gap: +7.6pp on 250 rows/quartile** — reproduced from the committed manifest ground truth, not hand-tuned to clear the CI gate (`>= 3.0pp` floor; see [`M3_KICKOFF.md`](M3_KICKOFF.md)). Regenerate this exact chart with `uv run python scripts/generate_hero_chart.py`. The full `synth-fin report` output renders this same chart alongside privacy/utility/fidelity pillars — see [Report](#report-m5) below.

### Citation rigor: catching a fabricated CFPB circular

The design brief behind this project initially cited a "CFPB Circular
2026-03" as regulatory grounding for the fair-lending bias work. During
design review that citation was traced across four independent sources —
the CFPB guidance index, its newsroom, the Federal Register, and a
cross-project check — and **it does not exist**: no such circular was ever
issued. The claim was corrected to cite the real, binding authority instead
(ECOA / Regulation B), and the fabricated citation was not shipped anywhere
in this repo's docs or reports.

This is called out by name, not buried in a commit message, because
catching a hallucinated regulatory citation before it reaches a report is
exactly the verification discipline a model-risk validator is hired to
have — a stronger signal than any single feature in this pipeline. The same
discipline governs `ai-mrg-bench`'s P5 phase (see
[`P5_KICKOFF.md`](P5_KICKOFF.md)): no fabricated circulars there either.

## Quick start (M1–M5)

```bash
uv sync
uv run synth-fin generate --scenario base --n 1000 --seed 42 --out /tmp/sf-base
uv run synth-fin generate --scenario rate_shock_200bp --n 1000 --seed 42 --out /tmp/sf-shock
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-bias
uv run synth-fin validate --in /tmp/sf-base --out /tmp/sf-base/validation.json
uv run synth-fin report --in /tmp/sf-base --out /tmp/sf-base/report.html
```

Produces:

- `deals.csv` / `deals.parquet` — deal-level panel (monetary fields as Decimal-safe strings)
- `manifest.json` — threaded stage facts + `config_hash` (includes decimal context + `uv.lock` hash)
- `validation.json` — privacy / utility / fidelity metrics and per-pillar state
- `report.html` — FCA-structured report rendering the above (see [Report](#report-m5))

### Scenarios

| Scenario | Description |
|---|---|
| `base` | Copula sample → quantize → derived recompute → validate |
| `rate_shock_200bp` | Same Copula path as `base`, then +200bp parallel shift on `interest_rate` (clipped to bounds), DSCR compression with `dscr_floor=0.80` **clip** policy, shared `recompute_derived_fields()`, refreshed `risk_grade` / `elevated_credit_risk` |

### Bias profile

`--bias-profile proxy_discrimination_mild` selects the highest
`floor(n/4)` rows by `minority_tract_pct` and resamples their
`adverse_action_flag` at 11.5% rather than the 4% base probability. This is a
+7.5 percentage-point midpoint shift, represented by a logistic log-odds
coefficient and recorded with the quartile rule, seed, affected count, and
skip status in the `bias.apply` manifest stage. Use `--bias-profile none` (the
default) for unchanged generation.

### Validation

`validate` checks logistic TSTR AUC delta and TRTS feature ranking, KS
marginals and correlation fidelity (including derived ratios and stress tails),
and nearest-neighbor / hand-rolled membership-inference privacy. A planted-leak
canary must prove the MIA works before the real result is trusted.

Each pillar is `pass`, `fail`, or `qualified_pass`. An isolated KS deviation is
reported as qualified under the locked M0 `COPULA_HELD` policy; hard threshold
breaches return a non-zero CLI status. The output explicitly distinguishes
seed-fitted, derived, and synthetic-from-priors fields instead of claiming
full-schema MLPD fidelity. See [`docs/validation.md`](docs/validation.md) for
thresholds and state policy.

### Report (M5)

`synth-fin report --in <dir> --out report.html` consumes `validation.json` +
`manifest.json` (+ `deals.csv`, when present, for the bias subgroup chart)
and renders a single self-contained HTML file: run summary, the realized
bias subgroup shift chart (or an explicit "not applicable" note when no bias
profile was applied), and privacy / utility / fidelity sections each showing
their `pass` / `fail` / `qualified_pass` state, metrics, and honesty notes.
The non-certification disclaimer is rendered at the top **and** bottom of
every report — it does not scroll out of view. HTML only in this wedge; no
PDF export. `report` always exits `0` on a successful render — `validate`
already owns the pass/fail gate.

## Demo notebook

[`notebooks/01_demo_bias_report.ipynb`](notebooks/01_demo_bias_report.ipynb)
runs the full `generate` (bias panel) → `validate` → `report` critical path
in-process at the same `--n 1000 --seed 42` parameters as the hero chart
above, and renders the resulting `report.html` inline in an isolated
`<iframe>`.

## M0 spike (prior checkpoint)

Notebook: [`notebooks/00_spike_copula_fit.ipynb`](notebooks/00_spike_copula_fit.ipynb)

| Checkpoint | Outcome |
|---|---|
| 1. Redistribution rights | Freddie Mac MLPD usable under academic/noncommercial Derived Products exception; raw loan-level **not** in repo. Fannie fallback not triggered. See [`docs/m0_rights_check.md`](docs/m0_rights_check.md). |
| 2. Data wrangling | Aggregate-calibrated deal seed from public 2025Q3 vintage table + full panel→deal wrangler ready for `data/raw/`. |
| 3. Field coverage | Real-fitted: NOI/DSCR/LTV/rate/loan/default; priors: borrower/guarantor/fair-lending/`adverse_action_flag`. |
| 4. Rare-event base rates | Published default ≈ **0.13% by UPB**; seed `default_flag` n=18/5000 — too sparse for stable AUC. Primary TSTR target = `elevated_credit_risk`. |
| 5. Copula + TSTR | scipy Gaussian Copula; TSTR AUC Δ ≈ **-0.002** on elevated risk. |
| 6. Threshold anchors | ±0.05 AUC retained (stricter than Hernandez et al. 2023 “Excellent” ≤0.2 band); KS α=0.05. |
| **Decision rule** | **`COPULA_HELD`** — do not escalate to CTGAN before/during M1. |

Re-run M0:

```bash
uv sync
uv run python notebooks/run_m0_spike.py
```

## Package layout

```
src/synth_fin/
  schema.py          # deal-level contract + coverage tags
  constraints.py     # fail-fast validator (named stages)
  derived.py         # recompute_derived_fields (single shared utility)
  stress/            # rate_shock_200bp overlay (M2 wedge)
  bias/              # proxy_discrimination_mild overlay (M3 wedge)
  validation.py      # privacy / utility / fidelity suite (M4)
  report.py          # FCA-structured HTML report + bias subgroup chart (M5)
  generators/copula.py
  seed/              # aggregate default + optional MLPD panel
  manifest.py        # ManifestBuilder + config_hash
  cli.py
```

See [`TODOS.md`](TODOS.md) for milestone and eng-review task status.

## Constraints

- `Decimal`, never float, for all monetary fields in public APIs/outputs (Copula fits in float64; values quantized immediately after sampling).
- No institution-confidential / Wells Fargo data as seed.
- No raw Freddie Mac loan-level files in git (`data/raw/` gitignored).
- No SDV / `copulas` BSL dependency on the default path.
- Not a legal-compliance certification product.

## Setup

```bash
uv sync --group dev
uv run pytest
```

Python 3.11+.

## License

**Code:** [Blue Oak Model License 1.0.0](https://blueoakcouncil.org/license/1.0.0) — Copyright © 2026 Steven L. Sorenson. See [`LICENSE`](LICENSE).

**Data:** the license above covers source code only. `data/aggregates/mlpd_vintage_summary_2025q3.csv` is transcribed from Freddie Mac's publicly published MLPD data dictionary and carries its own terms; see [`docs/m0_rights_check.md`](docs/m0_rights_check.md). Raw loan-level MLPD files are excluded from this repository.
