# ai-mrg-bench — P5 kickoff prompt (Factory Phase D)

Paste everything below into a **fresh** agent session, cd'd into `/home/sls00/portfolio/ai-mrg-bench`.

**Factory context:** Phase D of [`docs/factory/FACTORY_EXECUTION_PLAN.md`](../synth-fin/docs/factory/FACTORY_EXECUTION_PLAN.md) (discovery copy lives in synth-fin). **Prerequisite:** Phase C merged to synth-fin `main`. Open a **draft PR** on branch `feat/p5-synth-fin-cre`.

**Model (locked):** **Sonnet 5** — select before pasting this kickoff (factory plan §2.4).

---

You're starting **P5** for **ai-mrg-bench**: additive CRE fair-lending demo using synth-fin `proxy_discrimination_mild` output. This **complements P4 BISG** — does **not** replace it.

## Read first

1. synth-fin design Approach C integration mechanism: `../synth-fin/docs/design/DESIGN.md` *(private local reference; if absent, the Locked decisions table below is authoritative)*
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
| CI | **Must gate P5** — unlike P4 notebook-only path. Reuse the **existing** `fixture-hash` job + `manifests/synth_fin_cre_fixture_manifest.yaml`; **no cross-repo CI dependency on synth-fin** |
| Panel params | `--n 5000 --seed 42`, scenario `base`, profile `proxy_discrimination_mild` |
| Config names | `configs/synth_fin_cre_baseline.yaml` + `configs/feature_mapping_synth_fin_cre.yaml` |
| Messaging | “Complements P4, does not replace”; no fabricated CFPB circular (R-12) |

## Regenerate panel (document exactly)

```bash
cd /home/sls00/portfolio/synth-fin
uv sync
uv run synth-fin generate \
  --scenario base \
  --bias-profile proxy_discrimination_mild \
  --n 5000 \
  --seed 42 \
  --out /tmp/sf-p5-panel
# Commit deals.csv + manifest.json to ai-mrg-bench/data/synthetic_cre/ per plan
# Then freeze hashes into manifests/synth_fin_cre_fixture_manifest.yaml (see Drift gate below)
```

## Deliverables

| ID | Work |
|---|---|
| D1 | `data/synthetic_cre/` panel (`--n 5000 --seed 42`) + manifest + README |
| D2 | `configs/feature_mapping_synth_fin_cre.yaml` (+ registry entries as needed) |
| D3 | Run config `configs/synth_fin_cre_baseline.yaml` for `workbench validate run` |
| D4 | Protected attribute = geography proxy (e.g. binned `minority_tract_pct`) |
| D5 | P5 summary schema if needed (additive) |
| D6 | Tests `phase5` marker + CI floor + fixture-hash drift gate (below) |
| D7 | README P5 section |
| D8 | Optional synth-fin README cross-link |

## Suggested mapping hints (finalize in implementation)

| synth-fin field | workbench use |
|---|---|
| `adverse_action_flag` | decision column — **schema field; there is no `approval_binary`** |
| `elevated_credit_risk` or `default_flag` | label column |
| `minority_tract_pct` binned | protected attribute |
| Numeric CRE features | model features (exclude protected + labels) |

Train or freeze a small demo model consistent with P0–P3 patterns (joblib + manifest).

## Definition of done

```bash
cd /home/sls00/portfolio/ai-mrg-bench
uv sync --all-extras --dev
uv run pytest -q -m phase5
uv run workbench validate run --config configs/synth_fin_cre_baseline.yaml --output-dir artifacts/synth_fin_cre_p5/
bash scripts/check_fixture_hashes.sh   # must cover the P5 panel, not just german_credit
# bias battery summary exists; protected_attribute != BISG path
# CI green on draft PR
```

## Panel drift gate (locked — reuse existing pattern)

ai-mrg-bench **already has** fixture integrity: CI job `fixture-hash` → `scripts/check_fixture_hashes.sh` → `manifests/german_credit_fixture_manifest.yaml` (`fixture_version`, `seed`, `files[].{path,role,rows,sha256}`). P5 extends it — it does not invent a new mechanism, and it does **not** make ai-mrg-bench CI depend on synth-fin.

| Step | Work |
|---|---|
| 1 | Add `manifests/synth_fin_cre_fixture_manifest.yaml` with sha256 + row count for `data/synthetic_cre/deals.csv` and `manifest.json` |
| 2 | Generalize `scripts/check_fixture_hashes.sh` from the hardcoded german_credit path to iterate `manifests/*_fixture_manifest.yaml` |
| 3 | Pin synth-fin's panel `config_hash` in the fixture manifest; a `phase5` test asserts the committed `manifest.json` still carries it |

CI must fail if panel bytes, row count, or `config_hash` drift without the fixture manifest being regenerated.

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
