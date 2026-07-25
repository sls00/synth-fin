# Factory Execution Plan — synth-fin wedge + ai-mrg-bench P5

**Status:** ✅ **COMPLETE** (2026-07-25) — all four phases (A–D) merged; both `synth-fin` and `ai-mrg-bench` are portfolio-complete per §2.5/§8.  
**Mode:** Lit Level-4 factory (agents implement; humans review/merge draft PRs).  
**Doctrine:** local private reference (`docs/factory/DARK_SOFTWARE_FACTORY_RESEARCH.md`, gitignored)  
**Design SoT:** [`docs/design/DESIGN.md`](../design/DESIGN.md) — private local reference (gitignored)  
**Test SoT:** [`docs/design/ENG_REVIEW_TEST_PLAN.md`](../design/ENG_REVIEW_TEST_PLAN.md) — private local reference (gitignored)  
**If SoT docs absent** (fresh clone): each kickoff's `Locked decisions` table is the tracked, authoritative mirror — see [`docs/design/README.md`](../design/README.md)

---

## 0. Approval gate (required before launch)

Reply in chat with one of:

- `APPROVE FACTORY AS WRITTEN`
- `APPROVE FACTORY WITH EDITS:` \<bullet list\>
- `REJECT:` \<reasons\>

Until approved, the lead orchestrator **must not** open phase branches or spawn implementation sessions.

**Sign-off (recorded):** `APPROVE FACTORY AS WRITTEN` — 2026-07-25, reviewed on Opus 5 per the approval session model below. No edits and no amendments to §1–§9; the plan stands as written. Launch is unblocked beginning with **Phase A** (§3 — fresh session on **GPT 5.6 Sol**, paste [`M3_KICKOFF.md`](../../M3_KICKOFF.md)).

**Approval session model (locked):** **Opus 5**. Use a fresh agent session on Opus 5 to review this plan (and any `APPROVE FACTORY WITH EDITS` amendments) before the human posts §0 sign-off. Opus 5 is chosen for escalation judgment, two-layer bias-gate nuance, and scope-boundary enforcement — not raw coding speed.

**Approval implies acceptance of:**

1. **Done = Approach C wedge + P5**, not full 9-scenario / 3-profile / CTGAN catalog.  
2. Stretch items (`M2.2`, `M3.2`, CTGAN, PDF) stay **out of factory scope** unless a later amendment.  
3. Four factory phases (§3), each = fresh context + kickoff + draft PR + green CI.  
4. Human merges draft PRs; **final merge of the last draft PR** labels both projects complete.  
5. Agents may not weaken tests/thresholds to force green.
6. **Model routing** in §2.4 — hybrid assignment per gate/phase; do not substitute ad hoc.

---

## 1. Current-state audit (2026-07-24, `main` @ `65cd7b2`)

### 1.1 synth-fin — shipped

| Milestone | Evidence |
|---|---|
| **M0** | Copula spike, rights check, coverage split, rare-event note, literature anchors, **`COPULA_HELD`**. |
| **M1** | Package, schema, constraints, `ManifestBuilder`/`config_hash`, base `generate`, Copula cache, Decimal discipline, CI smoke + reproducibility, `TODOS.md`. Eng tasks T1–T5, T8, T10, T11, T14 **done**. |
| **M2 wedge** | `rate_shock_200bp` overlay, CLI unstubbed, tests + CI for shock path. |

**Repo facts:** Python 3.11 + `uv`; 27 tests collected; bias profile still errors (`proxy_discrimination_mild → M3`); no `validate`/`report` subcommands yet.

### 1.2 synth-fin — remaining for “done”

| ID | Work | Maps to |
|---|---|---|
| M3.1 | `proxy_discrimination_mild` + manifest ground truth | SC2, SC4 |
| M4.1–M4.3 | Privacy / utility / fidelity; hand-rolled MIA + canary; derived-ratio + stress-tail fidelity | SC3; T6, T7, T9 |
| M5.1–M5.3 | FCA HTML report; README hero chart; demo notebook | SC3, SC7; T12 |
| T13 | README citation-rigor callout | Outside-voice |
| T15 | ai-mrg-bench P5 integration | SC6 |

**Explicitly deferred (stretch, not factory):** M2.2 extra scenarios, M3.2 extra bias profiles, CTGAN, PDF export.

### 1.3 ai-mrg-bench — integration surface

| Fact | Implication |
|---|---|
| P0–P3 German Credit path + CI phase floors | Reuse config/CLI patterns |
| P4 BISG = illustrative CSV + notebook, **no CI** | P5 must **not** copy that gap — ship CI gate |
| `run_bias_battery(..., protected_attribute=...)` is runtime-parameterized | Additive P5; no need to replace `const:"sex"` schema for old reports |
| `feature_mapping_german_credit.yaml` + `protected_class_registry.yaml` | Template for `feature_mapping_synth_fin_cre.yaml` |
| Design correction | P5 **complements** P4; does **not** replace BISG panel |

### 1.4 Success criteria → factory coverage

| SC | Covered by |
|---|---|
| 1 Generate base + rate_shock | **Already done** (M1–M2) |
| 2 Bias + ground-truth manifest | Phase A (M3) |
| 3 FCA HTML privacy/utility/fidelity | Phases B–C (M4–M5) |
| 4 Subgroup metric shift | Phase A + C |
| 5 Reproducibility config_hash + checksum | Already + extend CI each phase |
| 6 ai-mrg-bench P5 | Phase D |
| 7 README hero chart | Phase C |

---

## 2. Factory operating model

### 2.1 Roles

| Role | Who | Duty |
|---|---|---|
| **Approver** | Human | §0 sign-off; merge draft PRs; final “complete” label |
| **Lead orchestrator** | Agent (fresh each phase start; model per §2.4) | Open phase session via kickoff; enforce DoD; open **draft** PR; update `TODOS.md`; hand off |
| **Implementer** | Same or child agent in phase session | Code + tests only inside phase scope |
| **Verifier** | CI + optional review subagent | pytest, generate smoke, phase-specific gates |

### 2.2 Hard rules (from research corpus)

1. **One phase · one fresh context · one kickoff paste · one draft PR.**  
2. Kickoff is the immutable `program.md` for that phase — do not reopen locked decisions.  
3. **Keep** only if DoD commands exit 0; else fix or escalate (do not soften gates).  
4. Draft PR body must include **Test plan** with checked boxes and command evidence.  
5. After draft PR opens: orchestrator stops; human reviews; on merge, orchestrator may start next phase.  
6. Cross-repo: Phase D runs only after Phase C merged to synth-fin `main` (panel regeneration command must exist).

### 2.3 Branch / PR naming

| Phase | Branch | Draft PR title |
|---|---|---|
| A | `feat/m3-bias-proxy-mild` | `feat(m3): proxy_discrimination_mild bias + ground-truth manifest` |
| B | `feat/m4-validation-suite` | `feat(m4): privacy/utility/fidelity validation + MIA canary` |
| C | `feat/m5-fca-report-narrative` | `feat(m5): FCA HTML report, hero chart, demo notebook` |
| D | `feat/p5-synth-fin-cre` (in **ai-mrg-bench**) | `feat(p5): synth-fin CRE fair-lending demo + CI gate` |

Optional cleanup PR on synth-fin after D: README link to ai-mrg-bench P5 (tiny; can fold into C if preferred).

### 2.4 Model routing (locked — hybrid)

Select the Cursor model **before** pasting the kickoff. One fresh session per phase; the model must match the row for that gate/phase.

| Gate / phase | Cursor model | Rationale (summary) |
|---|---|---|
| **§0 approval review** | **Opus 5** | Deepest judgment on locked decisions, escalation vs gate-weakening, cross-phase dependencies |
| **A — M3 bias** | **GPT 5.6 Sol** | Statistical bias gates, sampling-noise floors, deterministic + stochastic holdouts |
| **B — M4 validate** | **GPT 5.6 Sol** | ML validation thresholds (TSTR/TRTS/KS/MIA), qualified-pass semantics |
| **C — M5 report** | **Sonnet 5** | HTML/narrative, README hero, demo notebook; strong agentic repo workflow |
| **D — P5 integration** | **Sonnet 5** | Cross-repo config/CI glue, fixture-hash gates, additive schema work |

**Rules**

1. Do **not** continue a prior phase's chat — always fresh context + kickoff paste.  
2. Do **not** swap models mid-phase (orchestrator + implementer share the session model).  
3. Phases A–B and C–D may use **different** models across phases; that is intentional (hybrid routing).  
4. If a phase systematically fails thresholds, **escalate** per §4 — never downgrade model to force green or weaken gates.

### 2.5 Definition of portfolio “complete”

Both projects may be labeled **done / complete** when:

1. Phases A–C merged to `sls00/synth-fin` `main`.  
2. Phase D merged to `sls00/ai-mrg-bench` `main`.  
3. All draft PR test plans checked with green CI.  
4. README of synth-fin shows hero subgroup chart + citation-rigor callout.  
5. ai-mrg-bench README documents P5 alongside P4 (complement, not replacement).  
6. Stretch catalog remains explicitly **not required**.

---

## 3. Phased work packages

### Phase A — M3 Bias injection (`proxy_discrimination_mild`)

**Model:** **GPT 5.6 Sol** (see §2.4).

**Goal.** Unstub `--bias-profile proxy_discrimination_mild`; record ground truth on threaded manifest; prove subgroup adverse-rate shift.

**Tasks**

| Ticket | Work |
|---|---|
| A1 | `src/synth_fin/bias/` — mild profile: top-quartile `minority_tract_pct` → logistic +5–10pp on `adverse_action_flag`; document exact coeff |
| A2 | Thread through `generate` **after** stress, **before** final constraints; call shared `recompute_derived_fields` if needed |
| A3 | Manifest stage `bias.apply` with `field`, `direction`, `magnitude`, `affected_n`, profile id, seed |
| A4 | CLI: allow profile; reject unknown; `none` unchanged |
| A5 | Tests: perturbation math **asserted in [5pp, 10pp]**, `affected_n == 250` at n=1000, zero/one-row quartile edge (no div0 / silent skip), reproducibility with bias, config_hash includes bias params |
| A6 | CI: dual-run generate with bias; checksum/`config_hash` match; stage facts asserted; **realized subgroup delta >= 0.030** |
| A7 | Update `TODOS.md` M3.1 → done; README stub note → live; **fix stale `--bias-profile` CLI help text** ("only 'none' implemented in M1") |

**DoD commands**

```bash
uv sync --group dev
uv run pytest -q
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-bias-1
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-bias-2
# assert config_hash + checksum equal; manifest.bias.apply.affected_n == 250
# assert realized rate(top quartile) - rate(bottom quartile) >= 0.030  (see Bias gate thresholds)
```


**Bias gate thresholds (locked — two-layer).** The design pins a **+5–10pp shift on the sampled *probability*** for top-quartile rows. That is *not* the realized rate delta, so the holdout is split:

| Layer | Assertion | Where | Rationale |
|---|---|---|---|
| Deterministic | `0.05 <= mean(p_after - p_before) <= 0.10` across perturbed rows | unit test | Exact mechanism check; zero sampling noise |
| Deterministic | `affected_n == 250` at `--n 1000` | unit test + manifest | Top quartile of 1000 rows |
| Stochastic | realized `rate(top_quartile) - rate(bottom_quartile) >= 0.030` at `--n 1000 --seed 42` | CI end-to-end | Floor, **not** `> 0`; ~±2.5pp sampling noise on 250 rows |

`>= 0.030` is a **floor, not a target** — do not tune the coefficient to just clear it, and do not lower it to force green (plan §2.2 rule 3).

**Base-rate context (verified against `src/synth_fin/generate.py`).** `adverse_action_flag` is currently sampled at a **4% base rate** (`int(rng.random() < 0.04)`), and the design SoT separately flags rare-event metric stability as a risk. A +5–10pp probability shift therefore takes the top quartile from ~4% to ~9–14% while the bottom stays ~4%, so the realized delta *should* land near the shift itself. At 250 rows/quartile the sampling std of that delta is ~2.4pp, so a coefficient at the very bottom of the design range (+5pp) leaves thin margin over the 3.0pp floor.

Pick the coefficient from the design range **on its merits** (+7.5pp midpoint is the sensible default), *then* measure the realized delta at seed 42. If it lands below 3.0pp, **escalate for a design amendment** — do not raise the coefficient to clear the gate. `--seed 42` makes this deterministic, so the check is reproducible rather than flaky.

**Eval / holdouts**

- Eng-review: bias happy path + empty-quartile edge.  
- Must not break base / rate_shock paths.  
- Decimal money still Decimal-safe in outputs.

**Out of scope:** other bias profiles; validation suite; HTML report.

**Kickoff file:** [`M3_KICKOFF.md`](../../M3_KICKOFF.md).

---

### Phase B — M4 Validation suite

**Model:** **GPT 5.6 Sol** (see §2.4).

**Goal.** `synth-fin validate` implements privacy / utility / fidelity with design thresholds; hand-rolled MIA + canary; derived-ratio + stress-tail checks; qualified-pass rendering in machine-readable result.

**Tasks**

| Ticket | Work |
|---|---|
| B1 | `validate` CLI: input = generated dir (CSV + manifest); emit `validation.json` |
| B2 | Utility: TSTR AUC Δ vs train-on-seed on `elevated_credit_risk` (logistic); target ±0.05 |
| B3 | Utility: TRTS Spearman ρ ≥ 0.80 on key features (document set) |
| B4 | Fidelity: KS on `noi`/`dscr`/`ltv`/`occupancy_pct`; Frobenius corr distance within declared tol; **include derived ratios**; stress-tail notes for `rate_shock_200bp` |
| B5 | Privacy: NN distance / no exact seed match; hand-rolled shadow MIA (T6); **canary first** (T7) |
| B6 | Per-pillar `pass` / `fail` / `qualified_pass`; non-zero exit only on hard fail policy (document) |
| B7 | Tests + CI job invoking validate on fresh generate artifact |
| B8 | `TODOS.md` M4.* / T6 T7 T9 → done |

**DoD commands**

```bash
uv run pytest -q
uv run synth-fin generate --scenario base --n 500 --seed 42 --out /tmp/sf-val
uv run synth-fin validate --in /tmp/sf-val --out /tmp/sf-val/validation.json
# canary test green in pytest; MIA path documented illustrative
uv run synth-fin generate --scenario rate_shock_200bp --n 500 --seed 42 --out /tmp/sf-val-shock
uv run synth-fin validate --in /tmp/sf-val-shock --out /tmp/sf-val-shock/validation.json
```

**Eval / holdouts**

- Thresholds from design + M0 anchors; no silent relaxation.  
- Field-coverage honesty: fidelity text must not claim full-schema MLPD fit.  
- Partial pillar results → qualified_pass, not crash.

**Out of scope:** HTML template (Phase C consumes `validation.json`); P5.

**Kickoff:** [`M4_KICKOFF.md`](../../M4_KICKOFF.md).

---

### Phase C — M5 FCA report + portfolio narrative

**Model:** **Sonnet 5** (see §2.4).

**Goal.** `synth-fin report` → FCA-structured HTML; README hero (SC7); citation-rigor callout (T13); demo notebook; wire generate→validate→report path.

**Tasks**

| Ticket | Work |
|---|---|
| C1 | HTML template: privacy / utility / fidelity + scenario/bias notes + persistent non-certification disclaimer |
| C2 | `report` CLI from `validation.json` + manifest (+ optional deals for charts) |
| C3 | README hero: rendered chart/number of subgroup adverse shift (commit static image or generate in CI artifact + embed) |
| C4 | README citation-rigor section (fabricated Circular 2026-03 catch) |
| C5 | Demo notebook: generate bias panel → validate → report |
| C6 | CI: report smoke; keep reproducibility gates |
| C7 | `TODOS.md` M5.* / T12 T13 → done; status banner → “wedge complete (pending P5)” |

**DoD commands**

```bash
uv run pytest -q
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-demo
uv run synth-fin validate --in /tmp/sf-demo --out /tmp/sf-demo/validation.json
uv run synth-fin report --in /tmp/sf-demo --out /tmp/sf-demo/report.html
test -s /tmp/sf-demo/report.html
# README contains hero asset + citation callout
```

**Eval / holdouts**

- Eng-review critical path: generate → validate → report.  
- Disclaimer present on report.  
- Hiring-manager 2-minute legibility (SC7).

**Out of scope:** PDF; CTGAN; extra scenarios; P5 code (may document upcoming).

**Kickoff:** [`M5_KICKOFF.md`](../../M5_KICKOFF.md).

---

### Phase D — ai-mrg-bench P5 (T15 / SC6)

**Model:** **Sonnet 5** (see §2.4).

**Repo:** `/home/sls00/portfolio/ai-mrg-bench` (fresh context; different cwd).

**Goal.** Additive fair-lending demo phase using synth-fin `proxy_discrimination_mild` panel + manifest; config-driven; **CI gate** (unlike P4).

**Tasks**

| Ticket | Work |
|---|---|
| D1 | Documented regeneration at **`--n 5000 --seed 42`**; commit `data/synthetic_cre/` panel + manifest (+ README) + `manifests/synth_fin_cre_fixture_manifest.yaml` |
| D2 | `configs/feature_mapping_synth_fin_cre.yaml` (+ registry entries as needed) |
| D3 | Run config **`configs/synth_fin_cre_baseline.yaml`** for workbench validate path (or thin notebook **plus** CLI) |
| D4 | Protected attribute: geography proxy (e.g. binned `minority_tract_pct` or quintile) — **not** sex/BISG |
| D5 | Schema for P5 summary if needed (additive; do not break German Credit `const:sex` report schema) |
| D6 | Tests marked `phase5` + CI label/`-m` floor; generalize `scripts/check_fixture_hashes.sh` to glob `manifests/*_fixture_manifest.yaml` so the existing `fixture-hash` job gates P5 |
| D7 | README: P5 section; explicit “complements P4, does not replace” |
| D8 | Optional synth-fin README cross-link PR |

**DoD commands** (ai-mrg-bench)

```bash
uv sync --all-extras --dev
uv run pytest -q -m phase5   # or agreed marker
uv run workbench validate run --config configs/synth_fin_cre_baseline.yaml --output-dir artifacts/synth_fin_cre_p5/
bash scripts/check_fixture_hashes.sh   # must cover the P5 panel, not just german_credit
# bias battery summary exists; protected_attribute != surname/BISG path
```


**Locked P5 parameters (no placeholders).**

| Param | Value | Why |
|---|---|---|
| Panel size | `--n 5000` | 1,250 rows/quartile for stable subgroup stats; ~5× german_credit fixture scale, still <1 MB |
| Seed | `42` | Matches existing fixture convention (`fixture_version`/`seed: 42`) |
| Scenario / bias | `base` + `proxy_discrimination_mild` | Wedge profile, no new bias math |
| Panel path | `data/synthetic_cre/deals.csv` + `manifest.json` | Mirrors flat `data/*.csv` fixture convention |
| Feature mapping | `configs/feature_mapping_synth_fin_cre.yaml` | Mirrors `feature_mapping_german_credit.yaml` |
| Run config | `configs/synth_fin_cre_baseline.yaml` | Mirrors `german_credit_baseline.yaml` |
| Test marker | `phase5` | Extends `phase0`–`phase4` in `pyproject.toml` |

**Panel drift gate (locked).** Reuse ai-mrg-bench's **existing** fixture-integrity pattern; do **not** add a cross-repo CI dependency on synth-fin:

| Artifact | Requirement |
|---|---|
| `manifests/synth_fin_cre_fixture_manifest.yaml` | New; same shape as `german_credit_fixture_manifest.yaml` (`fixture_version`, `seed`, `files[].{path,role,rows,sha256}`) |
| `scripts/check_fixture_hashes.sh` | Generalize from the hardcoded `german_credit` manifest path to iterate `manifests/*_fixture_manifest.yaml` |
| CI job `fixture-hash` | **Already exists** and runs that script — no new job required; it gates P5 once the new manifest is listed |
| `config_hash` | Pin synth-fin's panel `config_hash` in the P5 fixture manifest; a `phase5` test asserts the committed `manifest.json` still carries it |

CI must fail if panel bytes, row count, or `config_hash` drift without the fixture manifest being regenerated. Regeneration is a deliberate reviewed act, never automatic.

**Eval / holdouts**

- Design outside-voice: additive integration, ~glue only — **no new bias math**.  
- Messaging hygiene: no fabricated CFPB circular.  
- CI must fail if panel/mapping drifts without update.

**Kickoff:** [`P5_KICKOFF.md`](../../P5_KICKOFF.md) (lives in synth-fin docs for discovery; instructs `cd` to ai-mrg-bench).

---

## 4. Orchestrator runbook (per phase)

```text
1. Confirm previous phase merged (or this is Phase A).
2. Open NEW agent chat / context window; select the locked model for this gate/phase (§2.4).
3. Paste the phase kickoff file in full.
4. Agent implements → runs DoD → updates TODOS.md.
5. Agent opens DRAFT PR with Test plan evidence.
6. Agent posts PR URL + residual risks; STOPS.
7. Human reviews; requests fixes in-thread or approves merge.
8. On merge: human (or orchestrator) starts next phase at step 1.
```

**Escalation (stop factory, return to human):**

- Thresholds systematically fail → need design amendment (like M0 `COPULA_HELD` rule).  
- ai-mrg-bench requires non-additive core surgery beyond config/schema.  
- License / data-rights conflict.  
- CI cannot be made green without weakening holdouts.

---

## 5. Cross-phase dependency graph

```text
[main: M0–M2 done]
        │
        ▼
   Phase A (M3) ──draft PR──► merge
        │
        ▼
   Phase B (M4) ──draft PR──► merge
        │
        ▼
   Phase C (M5) ──draft PR──► merge  === synth-fin wedge DONE
        │
        ▼
   Phase D (P5 on ai-mrg-bench) ──draft PR──► merge  === BOTH COMPLETE
```

---

## 6. Test-plan templates (must appear on every draft PR)

### 6.1 Shared synth-fin footer

```markdown
## Test plan
- [ ] `uv sync --group dev`
- [ ] `uv run pytest -q` (all green)
- [ ] Base generate smoke + reproducibility (CI or local dual-run)
- [ ] No Decimal/float regression on money fields
- [ ] TODOS.md updated
- [ ] CI green on draft PR
```

### 6.2 Phase-specific additions

Paste the phase DoD commands from §3 into the PR body and check each box after running.

---

## 7. Kickoff prompts

Full pasteable prompts: `M3_KICKOFF.md`, `M4_KICKOFF.md`, `M5_KICKOFF.md`, `P5_KICKOFF.md` at repo root (same pattern as `M0_KICKOFF.md` / `M1_KICKOFF.md`).

Lead orchestrator **must** begin each phase by launching a fresh session on the §2.4 model and pasting that file — not by continuing a prior chat.

---

## 8. Post-completion checklist (human)

- [x] All four draft PRs merged — [synth-fin#10](https://github.com/sls00/synth-fin/pull/10) (M3), [synth-fin#11](https://github.com/sls00/synth-fin/pull/11) (M4), [synth-fin#12](https://github.com/sls00/synth-fin/pull/12) (M5), [ai-mrg-bench#13](https://github.com/sls00/ai-mrg-bench/pull/13) (P5)  
- [x] synth-fin README status → complete (wedge + linked P5)  
- [x] ai-mrg-bench README lists P5 with CI  
- [ ] Tag or release notes optional  
- [x] Stretch backlog left in `TODOS.md` as `deferred`  
- [x] Archive factory status: **COMPLETE** in this file header  

---

## 9. Amendment log

| Date | Change |
|---|---|
| 2026-07-24 | Initial plan from design + eng-review + repo audit + factory research corpus |
| 2026-07-24 | Kickoff prompts added: `M3_KICKOFF.md`, `M4_KICKOFF.md`, `M5_KICKOFF.md`, `P5_KICKOFF.md` |
| 2026-07-24 | Pre-launch review: 5 gaps closed — (1) design SoT vendored to `docs/design/` (gitignored) and all absolute `~/.gstack` paths repointed; (2) M3 bias holdout given a two-layer numeric floor ([5pp,10pp] deterministic + >=3.0pp realized) replacing bare `>`; (3) Phase D drift gate pinned to the existing `fixture-hash` job + `manifests/*_fixture_manifest.yaml`, no cross-repo CI dependency; (4) Phase D placeholders resolved (`--n 5000`, `configs/synth_fin_cre_baseline.yaml`); (5) field-name drift fixed (`occupancy_pct`, removed non-existent `approval_binary`), stale CLI help text assigned to A7, stretch items marked `deferred` |
| 2026-07-25 | Locked hybrid model routing (§2.4): Opus 5 for §0 approval review; GPT 5.6 Sol for Phases A–B; Sonnet 5 for Phases C–D; kickoffs updated |
| 2026-07-25 | §0 signed `APPROVE FACTORY AS WRITTEN` (no edits); status → approved; Phase A launch unblocked |
| 2026-07-25 | Phase D ([ai-mrg-bench#13](https://github.com/sls00/ai-mrg-bench/pull/13)) merged with green CI; all four phases (A–D) complete; §8 post-completion checklist closed out; status → **COMPLETE** |
