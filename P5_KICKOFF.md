# ai-mrg-bench — P5 kickoff prompt (Factory Phase D)

Paste everything below into a **fresh** agent session, cd'd into `/home/sls00/portfolio/ai-mrg-bench`.

**Factory context:** Phase D of [`docs/factory/FACTORY_EXECUTION_PLAN.md`](../synth-fin/docs/factory/FACTORY_EXECUTION_PLAN.md) (discovery copy lives in synth-fin). **Prerequisite:** Phase C merged to synth-fin `main`. Open a **draft PR** on branch `feat/p5-synth-fin-cre`.

---

You're starting **P5** for **ai-mrg-bench**: additive CRE fair-lending demo using synth-fin `proxy_discrimination_mild` output. This **complements P4 BISG** — does **not** replace it.

## Read first

1. synth-fin design Approach C integration mechanism: `/home/sls00/.gstack/projects/synth-fin/sls00-unknown-design-20260724-004934.md`
2. ai-mrg-bench: `README.md`, `src/workbench/bias_battery/__init__.py`, `configs/german_credit_baseline.yaml`, `configs/feature_mapping_german_credit.yaml`
3. synth-fin output contract: `src/synth_fin/schema.py`, README quick-start

## Locked decisions

| Decision | Outcome |
|---|---|
| Data source | CLI-generated panel from synth-fin — document regeneration command in both READMEs |
| Methodology | Geography proxy (`minority_tract_pct` / quintile) — **not** surname/BISG |
| Integration | New `configs/feature_mapping_synth_fin_cre.yaml` + run config; **no surgery** to P0–P4 paths |
| `run_bias_battery` | `protected_attribute` is runtime param — verified additive |
| Schema | Additive P5 summary schema if needed; do **not** break German Credit `const:"sex"` report schema |
| CI | **Must gate P5** — unlike P4 notebook-only path |
| Messaging | “Complements P4, does not replace”; no fabricated CFPB circular (R-12) |

## Regenerate panel (document exactly)

```bash
cd /home/sls00/portfolio/synth-fin
uv sync
uv run synth-fin generate \
  --scenario base \
  --bias-profile proxy_discrimination_mild \
  --n <N> \
  --seed 42 \
  --out /tmp/sf-p5-panel
# Commit deals.csv + manifest.json to ai-mrg-bench/data/synthetic_cre/ per plan
```

## Deliverables

| ID | Work |
|---|---|
| D1 | `data/synthetic_cre/` panel + manifest + README |
| D2 | `configs/feature_mapping_synth_fin_cre.yaml` (+ registry entries as needed) |
| D3 | Run config for `workbench validate run` |
| D4 | Protected attribute = geography proxy (e.g. binned `minority_tract_pct`) |
| D5 | P5 summary schema if needed (additive) |
| D6 | Tests `phase5` marker + CI floor |
| D7 | README P5 section |
| D8 | Optional synth-fin README cross-link |

## Suggested mapping hints (finalize in implementation)

| synth-fin field | workbench use |
|---|---|
| `adverse_action_flag` or `approval_binary` derived | decision column |
| `elevated_credit_risk` or `default_flag` | label column |
| `minority_tract_pct` binned | protected attribute |
| Numeric CRE features | model features (exclude protected + labels) |

Train or freeze a small demo model consistent with P0–P3 patterns (joblib + manifest).

## Definition of done

```bash
cd /home/sls00/portfolio/ai-mrg-bench
uv sync --all-extras --dev
uv run pytest -q -m phase5
uv run workbench validate run --config configs/<p5_config>.yaml --output-dir artifacts/synth_fin_cre_p5/
# bias battery summary exists; protected_attribute != BISG path
# CI green on draft PR
```

Add `phase5` marker to `pyproject.toml` if missing; wire CI label `phase:p5` per `docs/dev.md` convention.

## Draft PR

- Branch: `feat/p5-synth-fin-cre`
- Title: `feat(p5): synth-fin CRE fair-lending demo + CI gate`
- **Draft** + test plan evidence

## Escalation

- Non-additive core surgery beyond config/schema → stop factory
- Do not copy P4’s “no CI gate” pattern

## Completion

When this PR merges after synth-fin Phases A–C, **both projects are portfolio-complete** per factory plan §2.4.
