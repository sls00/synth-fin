# synth-fin — M0 kickoff prompt

Paste everything below into a fresh Claude Code session, cd'd into `/home/sls00/portfolio/synth-fin`.

---

You're starting the M0 spike for **synth-fin**, a synthetic financial-data generator for CRE model-risk validation. This is a from-scratch repo (currently empty, not yet git-initialized). Full design context — problem statement, personas, regulatory grounding, the full stress-scenario and bias-profile catalogs, and every decision made during design/engineering review — lives at:

`/home/sls00/.gstack/projects/synth-fin/sls00-unknown-design-20260724-004934.md`

**Read that file in full before writing any code.** It is the source of truth; everything below is a compressed briefing, not a replacement.

## What M0 is, and only what M0 is

M0 is a **notebook spike**, not the full build. Do not touch the stress-scenario catalog, the bias-injection module, the CLI, or the manifest system yet — those are M1+ and depend on numbers this spike hasn't produced. The design doc's own words: *"Don't touch the stress-scenario catalog or bias-injection module until that spike produces a number you'd defend in an interview."*

M0 has six jobs, not one — treat each as its own checkpoint, don't let "fit the model" swallow the rest:

1. **Redistribution/publication rights check** (not just download rights). Read Freddie Mac Multifamily Loan Performance's actual data-use agreement. Confirm you can publish a public GitHub repo containing a model fit on this data, synthetic samples derived from it, and a notebook referencing it — not just that you're allowed to download it for internal use. This is cheap now and catastrophic to discover at M5. If redistribution is restricted, fall back to Fannie Mae's public multifamily dataset before considering synthetic-from-priors.
2. **Data-wrangling checkpoint.** Freddie Mac multifamily performance data is not one clean CSV — expect multi-file origination/servicing joins and derivation work to land on the deal-level schema below. Budget real time for this before you're "fitting a model" — it's its own job.
3. **Seed field coverage report.** Confirm explicitly which schema fields Freddie Mac actually covers (almost certainly NOI, DSCR, LTV, occupancy, rate) vs. which are synthetic-from-priors constructions no matter what (`borrower_entity_type`, `guarantor_strength_score`, `zip_income_quintile`, `minority_tract_pct`, `adverse_action_flag`). Document the split — don't let the fidelity story later imply full-schema real-seed grounding it doesn't have.
4. **Rare-event / base-rate report.** Report the actual positive-class count for `default_flag` (and `adverse_action_flag`) in the seed sample. If too sparse for stable AUC/KS/MIA metrics at wedge scale, document the limitation explicitly rather than presenting an unstable metric as reliable.
5. **Fit + TSTR baseline.** Fit a Gaussian Copula (via `copulas` or SDV — see licensing note below) on the seed data. Run a train-synthetic-test-real (TSTR) baseline.
6. **Literature-anchored threshold calibration.** Don't just calibrate the validation thresholds (TSTR AUC delta, TRTS ρ, KS p-value, MIA AUC, NN distance) against whatever this pipeline's own M0 output happens to produce — spend 1-2 hours finding a literature or FCA-framework-cited anchor for at least the utility/fidelity thresholds, so the numbers are defensible against an external reference, not just self-consistent.

## Deal-level schema (target for the wrangling step)

| Field group | Fields | Notes |
|---|---|---|
| Property | `property_id`, `property_type`, `market_msa`, `vintage_year`, `total_sf`, `occupancy_pct` | `property_id` synthetic UUID |
| Income | `gross_potential_rent`, `vacancy_loss`, `other_income`, `noi` | `noi` derived with constraint |
| Debt | `loan_amount`, `interest_rate`, `rate_type`, `amort_years`, `io_period_months` | Rates bounded to plausible ranges |
| Risk ratios | `ltv`, `dscr`, `debt_yield` | Cross-field consistency enforced |
| Borrower | `borrower_entity_type`, `guarantor_strength_score` | No real PII; categorical proxies only |
| Outcome | `risk_grade`, `default_flag`, `adverse_action_flag` | Labels for utility testing |
| Fair-lending proxies | `zip_income_quintile`, `minority_tract_pct` | Synthetic census-style proxies, clearly labeled synthetic |

All monetary fields: `Decimal`, never float, from the first line of code — this is a hard constraint, not a later cleanup.

## Initial validation thresholds (to be recalibrated with a literature anchor, per job #6 above)

| Dimension | Metric | Initial target |
|---|---|---|
| Utility | TSTR AUC delta vs. train-on-real baseline | Within ±0.05 AUC |
| Utility | TRTS ranking consistency | Spearman ρ ≥ 0.80 on key features |
| Fidelity | Marginal distribution KS test (NOI, DSCR, LTV, occupancy) | p > 0.05, or documented acceptable deviation |
| Fidelity | Pairwise correlation matrix distance | Frobenius norm within declared tolerance |
| Privacy | Membership inference attack AUC | ≤ 0.55 (near random) |
| Privacy | Nearest-neighbor distance to seed records | No exact matches; min distance above threshold |

## Decision rule — this is the actual point of the spike

**If Copula underperforms** (TSTR AUC delta exceeds ±0.05, or KS tests fail broadly): escalate to CTGAN for the affected fields before proceeding to M1. Don't ship a generator that fails its own declared thresholds. Report this explicitly either way — "Copula passed" and "Copula failed, escalating to CTGAN" are both valid M0 outcomes; "M0 didn't check" is not.

## Licensing note

SDV's license shifted from MIT to Business Source License. Verify BSL terms are compatible with a public portfolio repo before depending on SDV specifically. If it's a blocker, fall back to the plain `copulas` library (permissively licensed, interpretable-only — fine for the wedge, which is Copula-only anyway; CTGAN is an optional stretch generator regardless of this licensing question).

## Repo setup (do this first)

This directory is empty and not yet git-initialized. Set up minimally — full `src/` package structure is M1, not M0:

```
git init
uv init --python 3.11
mkdir -p notebooks data configs docs
```

Put the M0 spike in `notebooks/00_spike_copula_fit.ipynb` (or `.py` if you prefer a script-first approach — your call, this is exploratory). Commit early and often; this repo will run the same CI/reproducibility discipline as `ai-mrg-bench` starting at M1, so get in the habit now.

## What "done" looks like for M0

A committed notebook (or script) that reports, explicitly and in writing:
1. Redistribution rights confirmed (or the Fannie Mae fallback triggered).
2. The data-wrangling steps taken to reach the deal-level schema.
3. The seed field coverage split (real-fitted vs. synthetic-from-priors, per field).
4. The rare-event base-rate numbers for `default_flag`/`adverse_action_flag`.
5. A fitted Copula model + TSTR baseline number.
6. Final validation thresholds, each with either a literature citation or an explicit "self-calibrated, no external anchor found" note.
7. A clear statement of which decision rule fired (Copula held, or escalating to CTGAN).

Don't start M1 (schema/CLI) until all seven exist and you'd defend every number in an interview.
