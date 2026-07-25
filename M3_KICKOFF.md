# synth-fin — M3 kickoff prompt (Factory Phase A)

Paste everything below into a **fresh** agent session, cd'd into `/home/sls00/portfolio/synth-fin`.

**Factory context:** Phase A of [`docs/factory/FACTORY_EXECUTION_PLAN.md`](docs/factory/FACTORY_EXECUTION_PLAN.md). Open a **draft PR** on branch `feat/m3-bias-proxy-mild`; do not merge.

---

You're starting **M3** for **synth-fin**: implement `proxy_discrimination_mild` bias injection with ground-truth manifest fields. M0–M2 are complete on `main` — do not re-litigate generator, rights, or stress overlay design.

## Read first (in this order)

1. Design SoT: `/home/sls00/.gstack/projects/synth-fin/sls00-unknown-design-20260724-004934.md` — Bias-injection mechanism, Success Criteria 2 & 4, Engineering Review Decisions.
2. Test SoT: `/home/sls00/.gstack/projects/synth-fin/sls00-unknown-eng-review-test-plan-20260724-011600.md` — bias happy path + quartile edge cases.
3. Repo state: `README.md`, `TODOS.md`, `src/synth_fin/cli.py`, `src/synth_fin/manifest.py`, `src/synth_fin/stress/`, `src/synth_fin/derived.py`.

## Locked decisions (do not reopen)

| Decision | Outcome |
|---|---|
| Profile | **`proxy_discrimination_mild` only** — top-quartile `minority_tract_pct` → logistic +5–10pp on `adverse_action_flag` probability, then resample flag |
| Pipeline order | Copula sample → quantize → stress overlay → **bias apply** → `recompute_derived_fields` if needed → constraints → manifest |
| Manifest | Single threaded `ManifestBuilder`; stage `bias.apply` with `field`, `direction`, `magnitude`, `affected_n`, profile id |
| `config_hash` | Must include bias params (coefficient, quartile rule, seed) |
| Derived fields | Call shared `recompute_derived_fields()` — never duplicate |
| Generator | Copula held; no CTGAN/SDV |
| Money | Decimal-safe outputs |

## What M3 is (and is not)

**M3 is:** unstub `--bias-profile proxy_discrimination_mild`; prove subgroup adverse-rate shift; tests + CI; update `TODOS.md` M3.1 → done.

**M3 is not:** validation suite (M4), HTML report (M5), ai-mrg-bench P5, extra bias profiles, changing stress scenarios.

## Deliverables (checklist)

| ID | Work |
|---|---|
| A1 | `src/synth_fin/bias/` — mild profile implementation |
| A2 | Wire through `generate` after stress, before final constraints |
| A3 | Manifest stage `bias.apply` with ground-truth fields |
| A4 | CLI: allow profile; reject unknown; `none` unchanged |
| A5 | Tests: perturbation math, 0/1-row quartile edge, reproducibility with bias |
| A6 | CI: dual-run generate with bias; checksum/`config_hash` match |
| A7 | Update `TODOS.md`; README stub note → live |

## Edge cases (must handle)

- Top-quartile bucket has 0 or 1 record → no div0, no silent skip; document behavior in manifest if perturbation skipped.
- Bias after `rate_shock_200bp` must still pass constraints.
- Fail fast with named stage on invalid inputs.

## Definition of done (run all; paste output in draft PR)

```bash
uv sync --group dev
uv run pytest -q
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-bias-1
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-bias-2
# assert config_hash + output checksum equal between runs
# assert manifest bias.apply affected_n > 0
# assert adverse_action rate in top minority quartile > bottom quartile (document delta)
uv run synth-fin generate --scenario rate_shock_200bp --bias-profile proxy_discrimination_mild --n 500 --seed 42 --out /tmp/sf-shock-bias
```

## Draft PR requirements

- Branch: `feat/m3-bias-proxy-mild`
- Title: `feat(m3): proxy_discrimination_mild bias + ground-truth manifest`
- Body: include **Test plan** with checked boxes + command evidence (see factory plan §6)
- Open as **draft**; stop after posting PR URL

## Escalation (stop factory)

- Design amendment needed for bias mechanism math
- Cannot make reproducibility + bias params coexist in `config_hash` without reopening eng decision #4

## Out of scope

- M4 validate/report, M5 HTML, P5 ai-mrg-bench, M2.2 extra scenarios, M3.2 extra profiles
