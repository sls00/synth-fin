# synth-fin

Synthetic financial-data generator for CRE model-risk validation — privacy-preserving deal-level panels with stress scenarios, bias-injection ground truth, and FCA-aligned privacy / utility / fidelity reporting.

> **Status:** M0 spike complete. M1 (schema / CLI) not started.

## M0 spike (this checkpoint)

Notebook: [`notebooks/00_spike_copula_fit.ipynb`](notebooks/00_spike_copula_fit.ipynb)

| Checkpoint | Outcome |
|---|---|
| 1. Redistribution rights | Freddie Mac MLPD usable under academic/noncommercial Derived Products exception; raw loan-level **not** in repo. Fannie fallback not triggered. See [`docs/m0_rights_check.md`](docs/m0_rights_check.md). |
| 2. Data wrangling | Aggregate-calibrated deal seed from public 2025Q3 vintage table + full panel→deal wrangler ready for `data/raw/`. |
| 3. Field coverage | Real-fitted: NOI/DSCR/LTV/rate/loan/default; priors: borrower/guarantor/fair-lending/`adverse_action_flag`. |
| 4. Rare-event base rates | Published default ≈ **0.13% by UPB**; seed `default_flag` n=18/5000 — too sparse for stable AUC. Primary TSTR target = `elevated_credit_risk`. |
| 5. Copula + TSTR | scipy Gaussian Copula; TSTR AUC Δ ≈ **-0.002** on elevated risk. |
| 6. Threshold anchors | ±0.05 AUC retained (stricter than Hernandez et al. 2023 “Excellent” ≤0.2 band); KS α=0.05. |
| **Decision rule** | **`COPULA_HELD`** — do not escalate to CTGAN before M1. |

Re-run:

```bash
uv sync
uv run python notebooks/run_m0_spike.py
```

## Constraints

- `Decimal`, never float, for all monetary fields (Copula fits in float64; values quantized immediately after sampling).
- No institution-confidential / Wells Fargo data as seed.
- Not a legal-compliance certification product.

## Setup

```bash
uv sync
```

Python 3.11+. Full `src/` package layout starts at M1.
