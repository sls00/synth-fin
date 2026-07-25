# synth-fin TODOS

Track M1–M5 + eng-review tasks T1–T15. Status: `done` | `in_progress` | `todo` | `blocked` | `deferred`.

**Factory:** see [`docs/factory/FACTORY_EXECUTION_PLAN.md`](docs/factory/FACTORY_EXECUTION_PLAN.md) — **§0 approved as written 2026-07-25**; all four phases merged: A (M3), B (M4), C (M5) to `synth-fin` `main`, and D (P5) to [`ai-mrg-bench` `main`](https://github.com/sls00/ai-mrg-bench/pull/13). Both projects are portfolio-complete per plan §2.5/§8. Kickoffs: `M3_KICKOFF.md`, `M4_KICKOFF.md`, `M5_KICKOFF.md`, `P5_KICKOFF.md`.

## M1 — Schema, constraints, base CLI

| ID | Task | Status |
|---|---|---|
| M1.1 | `src/synth_fin/` package; promote from `notebooks/m0_helpers.py` | done |
| M1.2 | Deal-level schema + coverage tags | done |
| M1.3 | Constraint validator (fail-fast, named stage) | done |
| M1.4 | `ManifestBuilder` + `config_hash` (decimal ctx + uv.lock) | done |
| M1.5 | `synth-fin generate --scenario base` CLI | done |
| M1.6 | Copula model cache (hash-keyed, separate from raw seed) | done |
| M1.7 | Unit tests (derived, constraints, manifest, Decimal) | done |
| M1.8 | GitHub Actions smoke + reproducibility check | done |
| M1.9 | README M1 quick-start | done |

## M2 — Stress engine (wedge: rate_shock_200bp)

| ID | Task | Status |
|---|---|---|
| M2.1 | `rate_shock_200bp` overlay (wedge) | done |
| M2.2 | Additional scenarios toward 9-scenario catalog | deferred |
| M2.3 | Unstub `--scenario` beyond base | done |

## M3 — Bias injection

| ID | Task | Status |
|---|---|---|
| M3.1 | `proxy_discrimination_mild` + ground-truth manifest fields | done |
| M3.2 | Additional bias profiles (stretch) | deferred |

## M4 — Validation suite

| ID | Task | Status |
|---|---|---|
| M4.1 | Privacy / utility / fidelity suite | done |
| M4.2 | Hand-rolled MIA + canary (T6, T7) | done |
| M4.3 | Derived-ratio fidelity under stress (T9) | done |

## M5 — FCA report + portfolio narrative

| ID | Task | Status |
|---|---|---|
| M5.1 | FCA HTML report | done |
| M5.2 | README hero chart (T12 / Success Criterion 7) | done |
| M5.3 | Demo notebook | done |

## Eng-review tasks (T1–T15)

| ID | Task | Milestone | Status |
|---|---|---|---|
| T1 | ManifestBuilder threaded through pipeline | M1 | done |
| T2 | Fail-fast CLI errors (singular Copula, missing seed, IO) | M1 | done |
| T3 | Extract `recompute_derived_fields()` shared utility | M1 | done |
| T4 | Pin decimal context into `config_hash` | M1 | done |
| T5 | Cache fitted Copula model artifact | M1 | done |
| T6 | Hand-roll shadow-model MIA (not ART) | M4 | done |
| T7 | MIA sanity-check canary | M4 | done |
| T8 | Literature-anchor threshold search | M0 | done |
| T9 | Fidelity checks on derived ratios + stress tails | M4 | done |
| T10 | Freddie Mac redistribution/publication rights | M0 | done |
| T11 | Name data-wrangling as own M0 checkpoint | M0 | done |
| T12 | README hero chart (Success Criterion 7) | M5 | done |
| T13 | README citation-rigor callout | M5 | done |
| T14 | Create TODOS.md at M1 | M1 | done |
| T15 | ai-mrg-bench P5 integration (Success Criterion 6) | post-wedge | done |
