# synth-fin

Synthetic financial-data generator for CRE model-risk validation — privacy-preserving deal-level panels with stress scenarios, bias-injection ground truth, and FCA-aligned privacy / utility / fidelity reporting.

> **Status:** M4 wedge — generation + bias injection + machine-readable privacy / utility / fidelity validation.

> **Disclaimer:** Not a legal-compliance certification product. Outputs are for research, demo, and model-validation tooling only.

## Quick start (M1–M4)

```bash
uv sync
uv run synth-fin generate --scenario base --n 1000 --seed 42 --out /tmp/sf-base
uv run synth-fin generate --scenario rate_shock_200bp --n 1000 --seed 42 --out /tmp/sf-shock
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-bias
uv run synth-fin validate --in /tmp/sf-base --out /tmp/sf-base/validation.json
```

Produces:

- `deals.csv` / `deals.parquet` — deal-level panel (monetary fields as Decimal-safe strings)
- `manifest.json` — threaded stage facts + `config_hash` (includes decimal context + `uv.lock` hash)
- `validation.json` — privacy / utility / fidelity metrics and per-pillar state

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
