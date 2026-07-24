# synth-fin — M1 kickoff prompt

Paste everything below into a fresh agent session, cd'd into `/home/sls00/portfolio/synth-fin`.

---

You're starting **M1** for **synth-fin**: deal-level schema, constraint validator, and base generation CLI. M0 (Copula spike) is complete and committed — do not re-litigate generator choice or rights unless new evidence appears.

## Read first (in this order)

1. Design (source of truth): `/home/sls00/.gstack/projects/synth-fin/sls00-unknown-design-20260724-004934.md` — especially Data Model, Engineering Review Decisions, Implementation Tasks, Approach C wedge scope.
2. M0 outcomes: `README.md`, `docs/m0_rights_check.md`, `notebooks/00_spike_copula_fit.ipynb`, `data/samples/m0_spike_summary.json`.
3. Reusable spike code to promote into `src/`: `notebooks/m0_helpers.py` (`GaussianCopula`, `recompute_derived_fields`, field coverage map, MLPD wrangler stub).

## M0 locked decisions (do not reopen)

| Decision | Outcome |
|---|---|
| Generator | **Gaussian Copula held** — TSTR AUC Δ ≈ −0.002 on `elevated_credit_risk`; KS failed 1/4 (NOI only, expected as derived). **Do not escalate to CTGAN before/during M1.** |
| Library | scipy/numpy hand-rolled Copula — **not** SDV / `copulas` (BSL). |
| Seed rights | Freddie Mac MLPD OK under academic/noncommercial Derived Products exception; **never commit** raw loan-level files (`data/raw/` gitignored). |
| Fannie fallback | Not triggered. |
| Seed mode today | Aggregate-calibrated from `data/aggregates/mlpd_vintage_summary_2025q3.csv` (loan-level panel registration-gated). Wrangler activates if `mlpdy*.txt` lands in `data/raw/`. |
| Money | **`Decimal` forever** — float only inside Copula fit/sample; quantize immediately; derived fields recomputed from Decimal inputs. |
| Rare events | Published default ≈ 0.13% by UPB; `default_flag` too sparse for stable AUC. Primary utility target remains `elevated_credit_risk` until M4 documents otherwise. |
| Field coverage | Real-fitted vs always-priors split is authoritative — fidelity reports must not imply full-schema MLPD grounding. See M0 Checkpoint 3 / `FIELD_COVERAGE` in helpers. |

## What M1 is (and is not)

**M1 is:** package the spike into a real product skeleton — schema, constraints, `generate` CLI for **base** scenario only, threaded manifest, Decimal discipline, smoke CI.

**M1 is not:** full stress catalog (M2), bias injection (M3), validation suite/MIA (M4), FCA HTML report (M5), or ai-mrg-bench P5 integration (post-wedge fast-follow). A thin `rate_shock_200bp` hook is optional only if it falls out of CLI design for free — prefer stubbing the scenario flag and implementing stress overlays in M2.

Design milestone line: *"M1 — Deal-level schema, constraint validator, base generation CLI (~1-2 wks)."*

Wedge reminder (Approach C): after M1, the thin slice still needs `base` + `rate_shock_200bp` + `proxy_discrimination_mild` + HTML report before calling the portfolio artifact “done.” M1 only ships the foundation those later milestones plug into.

## M1 deliverables (treat as checklist)

1. **`src/synth_fin/` package** (Python 3.11, `uv`)
   - Promote/refine from `notebooks/m0_helpers.py` — do not leave the only implementation in the notebook.
   - Modules roughly: `schema.py`, `constraints.py`, `derived.py` (`recompute_derived_fields` — **one** shared utility), `generators/copula.py`, `seed/` (aggregate + optional MLPD panel), `manifest.py`, `cli.py`.

2. **Deal-level schema** (design §6.1) as the contract — typed fields, Decimal for money, coverage tags (`real_fitted` | `synthetic_from_priors` | `derived`) carried into manifests.

3. **Constraint validator** — fail fast, non-zero exit, name the failed stage (eng decision #2). Examples: LTV/DSCR bounds, rate bounds, Decimal money, cross-field identities after recompute (`noi ≈ dscr × ads`, `ltv = loan/value`), no silent partial output.

4. **`ManifestBuilder`** (eng decision #1) — single object threaded generator → (future stress/bias/validation); stages append facts; finalize + hash once. Include decimal context (precision, rounding) in `config_hash` inputs (eng decision #4 / outside-voice #8). Reproducibility claim = same pinned `uv.lock` environment, not cross-BLAS bit-identity.

5. **CLI** — at minimum:
   ```bash
   synth-fin generate --scenario base --n 1000 --seed 42 --out path/
   ```
   Optional stubs OK: `--scenario rate_shock_200bp` / `--bias-profile none` that error with “M2/M3” unless implemented. Fail-fast on missing seed / singular Copula / interrupted IO.

6. **Copula model cache** (eng decision #5) — fitted artifact keyed by hash(seed data + fit config), separate from raw MLPD; `generate` must not re-fit from scratch every call.

7. **`TODOS.md`** at repo root (implementation task T14) — track remaining M2–M5 + eng-review tasks T1–T15 with status.

8. **CI from M1 onward** (design Distribution Plan) — GitHub Actions: `uv sync` + generate smoke (fixed seed) + `config_hash`/checksum reproducibility check + constraint validator on output. Match the verification-discipline thesis; don’t ship CLI without a gate.

9. **Tests** — unit tests for `recompute_derived_fields`, constraint failures, manifest hash stability under identical inputs, Decimal quantization.

## Hard constraints

- `Decimal`, never float, for monetary fields in all public APIs and outputs.
- No raw Freddie Mac loan-level data in git.
- No CTGAN / SDV BSL dependency for the default path.
- No Wells Fargo / institution-confidential seed.
- Persistent non-certification disclaimer on reports/CLI help when you touch user-facing text.
- Do not start M2 stress catalog or M3 bias module until M1 CLI + schema + constraints + CI are green — unless a one-line stub is required for CLI flag parsing.

## Engineering decisions already made (honor them)

1. Single threaded `ManifestBuilder` (not per-stage fragment merge).
2. Fail fast, name the stage.
3. One `recompute_derived_fields()` shared utility.
4. `config_hash` scoped to pinned `uv.lock` + explicit decimal context.
5. Cache fitted Copula separately from raw seed pull.
6. MIA = hand-rolled later (M4), not IBM ART.
7. Hand-rolled Copula stays default (M0 confirmed).

## Suggested implementation order

1. Create `TODOS.md` from design Implementation Tasks + M1 checklist above.
2. Scaffold `src/synth_fin/` + pyproject scripts entrypoint.
3. Lift `recompute_derived_fields` + schema + Decimal helpers from M0.
4. Constraint validator + tests.
5. Copula generator + model cache + seed loaders (aggregate default; panel if present).
6. `ManifestBuilder` + `generate` CLI for `--scenario base`.
7. GitHub Actions smoke + reproducibility check.
8. README update: M1 quick-start (`uv sync` + `synth-fin generate ...`); keep M0 spike section.

## Definition of done for M1

A reviewer can:

```bash
uv sync
uv run synth-fin generate --scenario base --n 1000 --seed 42 --out /tmp/sf-out
```

…and get: deal-level CSV/parquet with Decimal-safe serialization, a finalized manifest JSON with `config_hash`, constraint validation pass, and CI that re-runs the same command and checks checksum/`config_hash` match on the pinned lockfile. `TODOS.md` exists. No stress/bias implementation required beyond honest stubs.

Commit when the above is true; ask before pushing.

## Out of scope pointers (do not build now)

- M2: 5+ scenarios toward the 9-scenario catalog; wedge only needs `rate_shock_200bp` next.
- M3: `proxy_discrimination_mild` bias + ground-truth manifest fields.
- M4: privacy/utility/fidelity suite, hand-rolled MIA + canary.
- M5: FCA HTML report, README hero chart (Success Criterion 7).
- ai-mrg-bench P5 integration (Success Criterion 6) — after wedge exists.
