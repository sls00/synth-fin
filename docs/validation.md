# M4 validation policy

`synth-fin validate --in <generated-dir> --out validation.json` evaluates a
generated panel against the same deterministic seed construction and scenario
recorded in its manifest. The command verifies the generated CSV checksum before
running metrics. It emits machine-readable JSON only; HTML reporting is M5.

## Pillar policy

Each privacy, utility, and fidelity pillar has one of three states:

- `pass`: all required, available metrics meet their locked thresholds.
- `fail`: an available metric breaches a hard threshold.
- `qualified_pass`: no hard threshold is breached, but a metric is unavailable
  or an isolated KS deviation must remain visible.

The overall state is `fail` if any pillar fails, otherwise `qualified_pass` if
any pillar is qualified, otherwise `pass`. The CLI exits non-zero for an invalid
input or an overall hard fail. Qualified results are written and exit zero so a
partial pillar does not crash or disappear.

The M0 `COPULA_HELD` rule remains authoritative for KS aggregation: three or
more failures among the four locked marginal fields are a broad hard failure;
one or two are retained as a `qualified_pass`. No threshold is changed by
scenario or sample result.

## Locked metrics

| Pillar | Metric | Threshold / policy |
|---|---|---|
| Utility | Logistic TSTR on `elevated_credit_risk` | absolute AUC delta ≤ 0.05 versus train-on-seed |
| Utility | TRTS ranking consistency | Spearman rho ≥ 0.80 |
| Fidelity | KS on `noi`, `dscr`, `ltv`, `occupancy_pct` | p > 0.05 per field; broad failure at 3/4 per M0 |
| Fidelity | Correlation matrix distance | Frobenius norm ≤ 1.5 |
| Privacy | Shadow membership inference | effective AUC ≤ 0.55 |
| Privacy | Nearest seed neighbor | no exact match and standardized minimum distance > 1e-6 |

TRTS compares signed, standardized logistic coefficients for the documented key
features `interest_rate`, `ltv`, `dscr`, and `debt_yield`. The broader TSTR
model also includes `loan_amount` and `occupancy_pct`.

The correlation check includes `noi`, `dscr`, `ltv`, and `debt_yield`, ensuring
that deterministic derived values and risk ratios are not omitted. For
`rate_shock_200bp`, the seed reference receives the same locked stress overlay
before threshold comparison. The JSON additionally records 1st/5th/50th/95th/
99th percentiles and DSCR-floor mass for the base reference, stressed reference,
and synthetic panel.

## Privacy scope

The hand-rolled MIA fits one logistic shadow attacker to nearest-synthetic
distance features. Member and independent nonmember candidates are split into
disjoint attack-train and attack-test IDs. Before the real-data attack, a canary
copies member rows into a planted-leak panel and must achieve AUC ≥ 0.80. The
result is illustrative, not a research-grade privacy proof.

Nearest-neighbor distance is measured on the numeric Copula fit fields after
seed-fitted standardization. Synthetic UUIDs are excluded because they would
make exact matching trivially impossible without measuring model leakage.

## Field-coverage honesty

Validation does not claim a full-schema Freddie Mac MLPD fit. `ltv`, `dscr`,
rates, loan terms, and loan amount are seed-fitted. `noi` and `debt_yield` are
deterministically derived. `occupancy_pct`, borrower fields, guarantor fields,
and fair-lending proxies are synthetic from priors. `validation.json` preserves
the complete manifest coverage map and repeats this limitation explicitly.
