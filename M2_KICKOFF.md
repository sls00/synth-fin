# synth-fin — M2 kickoff prompt

Paste everything below into a fresh agent session, cd'd into `/home/sls00/portfolio/synth-fin` (on up-to-date `main`).

---

You're starting **M2** for **synth-fin**: stress-scenario engine, with wedge-critical `rate_shock_200bp` first. M0 (Copula spike) and M1 (schema / constraints / base CLI / CI) are **merged to `main`** — do not re-litigate generator, rights, schema shape, ManifestBuilder, or Decimal discipline unless new evidence appears.

## Read first (in this order)

1. Design (source of truth): `/home/sls00/.gstack/projects/synth-fin/sls00-unknown-design-20260724-004934.md` — Approach C wedge scope, eng decisions #1–#5, Success Criterion 1, derived-field DRY (#3), outside-voice #6 (derived ratios under stress).
2. Eng test plan: `/home/sls00/.gstack/projects/synth-fin/sls00-unknown-eng-review-test-plan-20260724-011600.md` — especially `rate_shock_200bp` / `dscr_floor` expectations.
3. Repo state: `README.md`, `TODOS.md`, `M1_KICKOFF.md` (historical), merged PR https://github.com/sls00/synth-fin/pull/1.
4. Implementation to extend (do not fork parallel paths):
   - `src/synth_fin/cli.py` — unstub `--scenario rate_shock_200bp`
   - `src/synth_fin/derived.py` — **only** shared `recompute_derived_fields()` (call again after stress overlay)
   - `src/synth_fin/constraints.py` — validate post-stress rows; fail fast, named stage
   - `src/synth_fin/manifest.py` — append a `stress.apply` stage with shock params
   - `src/synth_fin/generate.py` / `generators/copula.py` — sample base, then overlay (do not re-fit Copula per scenario unless justified)
   - `.github/workflows/ci.yml` — extend smoke to cover `rate_shock_200bp` + reproducibility

## Locked decisions (do not reopen)

| Decision | Outcome |
|---|---|
| Generator | Gaussian Copula held (M0). No CTGAN / SDV BSL. |
| Money | `Decimal` forever; float only inside Copula; quantize immediately; derived fields recomputed from Decimal inputs. |
| Manifest | Single threaded `ManifestBuilder`; stages append; finalize + hash once. Stress is a stage, not a separate fragment merge. |
| Fail-fast | Named stage errors, non-zero exit, no silent partial output. |
| Reproducibility | Same pinned `uv.lock` env; `config_hash` includes decimal context + scenario id + shock params. Not cross-BLAS bit-identity. |
| Seed | Aggregate-calibrated default; raw MLPD never committed. |
| Wedge vs catalog | Approach C wedge needs **`base` + `rate_shock_200bp`**. Full 5+/9-scenario catalog is stretch toward M5 — ship wedge first, then optionally stub/scaffold additional names. |
| Bias | Still M3 — keep `--bias-profile` stubbed except `none`. |

## What M2 is (and is not)

**M2 is:** a stress overlay pipeline on top of M1 base generation — at minimum implement and CI-gate `rate_shock_200bp`; thread facts through `ManifestBuilder`; re-run `recompute_derived_fields` + constraints after overlay; document `dscr_floor` clip-or-error policy explicitly.

**M2 is not:** bias injection (M3), validation suite/MIA (M4), FCA HTML report (M5), ai-mrg-bench P5, or a mandatory full 9-scenario catalog. Extra named scenarios beyond `rate_shock_200bp` are welcome only if they reuse the same overlay abstraction without delaying the wedge.

Design milestone line: *"M2 — Stress engine: 5+ named scenarios …"* — treat **wedge slice** (`rate_shock_200bp`) as DoD; treat 5+ as stretch scaffolding if time allows.

## Suggested `rate_shock_200bp` semantics (implement + document)

Default interpretation unless design/brief contradicts after you read it:

1. Start from the same Copula sample path as `base` (same `--seed` / `--n` / seed fingerprint / model cache).
2. Apply a **+200bp** parallel shift to `interest_rate` (Decimal), clip to schema rate bounds.
3. **Do not** resample derived fields from the Copula — call `recompute_derived_fields()` so NOI/DSCR/debt_yield/LTV identities hold.
4. DSCR will compress via higher ADS; enforce a documented `dscr_floor` (clip vs fail-fast — pick one, record in manifest, test both the happy path and the floor edge).
5. Refresh `risk_grade` / `elevated_credit_risk` from post-shock ratios.
6. Manifest `stress.apply` facts must include at least: `scenario`, `shock_bp`, `dscr_floor`, `affected_n`, `policy` (clip|error).

## M2 deliverables (checklist)

1. **`src/synth_fin/stress/`** (or equivalent) — overlay module(s); `rate_shock_200bp` fully implemented; optional registry for future scenario names.
2. **CLI** — `synth-fin generate --scenario rate_shock_200bp --n … --seed … --out …` works; unknown scenarios still fail with named stage.
3. **Manifest** — stress stage appended; `config_hash` differs from `base` under identical seed/n when scenario differs; identical inputs → stable hash/checksum on same `uv.lock`.
4. **Constraints** — post-stress validation; stage names like `stress.apply` / `constraints.validate`.
5. **Tests** — unit tests for +200bp rate shift, derived recompute after shock, `dscr_floor` policy, manifest hash divergence base vs shock, CLI smoke.
6. **CI** — extend Actions: generate `base` + `rate_shock_200bp` (fixed seeds), constraint pass, reproducibility check for shock scenario.
7. **`TODOS.md`** — mark M2.1/M2.3 done (and M2.2 if you ship extras); leave M3–M5 untouched.
8. **README** — document both scenarios; keep non-certification disclaimer.

## Hard constraints

- Call **one** shared `recompute_derived_fields()` after stress (eng decision #3).
- No float money in public outputs; no raw MLPD in git; no CTGAN/SDV; no Wells Fargo seed.
- Persistent non-certification disclaimer on user-facing CLI text you touch.
- Do not start M3 bias logic beyond keeping the honest stub.
- Prefer feature branch + draft PR workflow (M1 pattern): `feat/m2-stress-engine` from `origin/main`, not committing straight through local `main` without PR.

## Suggested implementation order

1. Branch from latest `origin/main`; update `TODOS.md` M2 rows to `in_progress`.
2. Add stress overlay module + `dscr_floor` policy tests first (TDD-friendly).
3. Wire overlay into `run_generate` after Copula sample / quantize, before validate/write.
4. Unstub CLI `--scenario rate_shock_200bp`; keep other catalog names as explicit M2-stretch stubs or omit.
5. Extend unit tests + CI smoke/repro for shock.
6. README + TODOS; run full local test plan; push; open **draft** PR; ask before mark-ready/merge/push policy if unclear.

## Definition of done for M2 (wedge)

A reviewer can:

```bash
uv sync --group dev
uv run pytest -q
uv run synth-fin generate --scenario base --n 1000 --seed 42 --out /tmp/sf-base
uv run synth-fin generate --scenario rate_shock_200bp --n 1000 --seed 42 --out /tmp/sf-shock
```

…and get: both panels + manifests; shock manifest records stress params; post-shock constraints pass; mean/median `interest_rate` ≈ base + 0.02 (within quantization); derived identities hold; `config_hash` differs across scenarios; second identical shock run matches checksum/`config_hash` on same lockfile; CI green on the PR branch.

Commit on the feature branch when true; open draft PR; ask before pushing if remote state is unclear; **ask before mark-ready / merge**.

## Out of scope pointers (do not build now)

- M3: `proxy_discrimination_mild` bias + ground-truth fields.
- M4: privacy/utility/fidelity suite, MIA + canary, derived-ratio fidelity battery (T9 can note hooks but full suite waits).
- M5: FCA HTML report, README hero chart.
- ai-mrg-bench P5 integration.
- Full 9-scenario catalog as a merge blocker (stretch only).

## Git / worktree hygiene (from M1 lessons)

- Start: `git fetch origin && git checkout main && git pull` (ensure `main` tracks `origin/main`).
- Work on `feat/m2-stress-engine` (worktree optional).
- Keep local `main` == `origin/main` while PR is open.
- Draft PR with checked test plan after local + CI green.

---

End of paste block.
