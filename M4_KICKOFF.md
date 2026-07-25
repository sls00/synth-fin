# synth-fin — M4 kickoff prompt (Factory Phase B)

Paste everything below into a **fresh** agent session, cd'd into `/home/sls00/portfolio/synth-fin`.

**Factory context:** Phase B of [`docs/factory/FACTORY_EXECUTION_PLAN.md`](docs/factory/FACTORY_EXECUTION_PLAN.md). **Prerequisite:** Phase A (M3) merged to `main`. Open a **draft PR** on branch `feat/m4-validation-suite`.

**Model (locked):** **GPT 5.6 Sol** — select before pasting this kickoff (factory plan §2.4).

---

You're starting **M4** for **synth-fin**: privacy / utility / fidelity validation suite + `synth-fin validate` CLI. M3 bias injection must already be on `main`.

## Read first

1. Design SoT: `docs/design/DESIGN.md` *(private local reference; if absent, the Locked decisions table below is authoritative)* — §5 thresholds, M4 milestone, T6/T7/T9, field-coverage honesty.
2. Test SoT: `docs/design/ENG_REVIEW_TEST_PLAN.md` *(private local reference)* — validate edge cases, MIA leakage, partial pillar results.
3. M0 anchors: `README.md` M0 table, `data/samples/m0_spike_summary.json`, `notebooks/00_spike_copula_fit.ipynb`.
4. Code: `src/synth_fin/manifest.py`, `src/synth_fin/seed/`, `src/synth_fin/generators/copula.py`.

## Locked decisions

| Decision | Outcome |
|---|---|
| Utility target | **`elevated_credit_risk`** (not sparse `default_flag`) — logistic TSTR; AUC Δ within ±0.05 |
| TRTS | Spearman ρ ≥ 0.80 on documented key features |
| Fidelity | KS on `noi`/`dscr`/`ltv`/`occupancy_pct` (exact schema field names); Frobenius corr distance; **include derived ratios**; stress-tail notes for `rate_shock_200bp` |
| Privacy | NN distance / no exact seed match; **hand-rolled shadow MIA** (~30 lines sklearn, not IBM ART) |
| MIA canary (T7) | Prove shadow classifier works on planted leak before trusting ≤0.55 on real data |
| Pillar states | `pass` / `fail` / `qualified_pass` — partial results must not crash |
| Thresholds | From design + M0 anchors — **do not relax** to force green |
| Output | `validation.json` machine-readable; HTML is Phase C |

## Deliverables

| ID | Work |
|---|---|
| B1 | `synth-fin validate --in <dir> --out validation.json` |
| B2 | Utility: TSTR AUC Δ vs train-on-seed |
| B3 | Utility: TRTS Spearman |
| B4 | Fidelity: marginals + derived ratios + stress-tail |
| B5 | Privacy: NN + hand-rolled MIA + canary |
| B6 | Per-pillar pass/fail/qualified_pass policy documented |
| B7 | Tests + CI job on fresh generate artifact |
| B8 | `TODOS.md` M4.* / T6 T7 T9 → done |

## Definition of done

```bash
uv sync --group dev
uv run pytest -q
uv run synth-fin generate --scenario base --n 500 --seed 42 --out /tmp/sf-val
uv run synth-fin validate --in /tmp/sf-val --out /tmp/sf-val/validation.json
uv run synth-fin generate --scenario rate_shock_200bp --n 500 --seed 42 --out /tmp/sf-val-shock
uv run synth-fin validate --in /tmp/sf-val-shock --out /tmp/sf-val-shock/validation.json
# pytest: MIA canary green
# validation.json: three pillars present with honest field-coverage notes
```

## Draft PR

- Branch: `feat/m4-validation-suite`
- Title: `feat(m4): privacy/utility/fidelity validation + MIA canary`
- **Draft** + test plan evidence

## Escalation

- Systematic threshold failure across pillars → stop; propose design amendment (M0 `COPULA_HELD` pattern)
- Do not weaken CI assertions

## Out of scope

- HTML report (M5), P5 integration, PDF export
