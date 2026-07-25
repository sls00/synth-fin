# synth-fin — M5 kickoff prompt (Factory Phase C)

Paste everything below into a **fresh** agent session, cd'd into `/home/sls00/portfolio/synth-fin`.

**Factory context:** Phase C of [`docs/factory/FACTORY_EXECUTION_PLAN.md`](docs/factory/FACTORY_EXECUTION_PLAN.md). **Prerequisite:** Phase B (M4) merged to `main`. Open a **draft PR** on branch `feat/m5-fca-report-narrative`.

**Model (locked):** **Sonnet 5** — select before pasting this kickoff (factory plan §2.4).

---

You're starting **M5** for **synth-fin**: FCA-structured HTML report, portfolio narrative, demo notebook. Completing this phase = **synth-fin wedge done** (pending P5 cross-repo).

## Read first

1. Design SoT (`docs/design/DESIGN.md`, private local reference; if absent the Locked decisions table below is authoritative) — Success Criteria 3, 4, 7; FCA privacy/utility/fidelity structure (§9); persistent non-certification disclaimer.
2. Test SoT (`docs/design/ENG_REVIEW_TEST_PLAN.md`, private local reference) — critical path: generate → validate → report; qualified-pass rendering; disclaimer present.
3. `validation.json` schema from M4; `src/synth_fin/manifest.py`.

## Locked decisions

| Decision | Outcome |
|---|---|
| Report format | **HTML only** (no PDF in wedge) |
| CLI | `synth-fin report --in <dir> --out report.html` consumes `validation.json` + manifest (+ deals for charts) |
| README hero (SC7) | Static chart/number showing bias subgroup adverse shift — visible without running |
| Citation rigor (T13) | Named README section on fabricated CFPB Circular 2026-03 catch |
| Disclaimer | Persistent non-certification on report + CLI |
| Status banner | README → “wedge complete (pending P5)” |

## Deliverables

| ID | Work |
|---|---|
| C1 | HTML template: privacy / utility / fidelity + scenario/bias notes |
| C2 | `report` CLI |
| C3 | README hero asset (committed image or CI-generated + embedded) |
| C4 | README citation-rigor callout |
| C5 | Demo notebook: generate bias panel → validate → report |
| C6 | CI: report smoke; keep reproducibility gates |
| C7 | `TODOS.md` M5.* / T12 T13 → done |

## Definition of done

```bash
uv sync --group dev
uv run pytest -q
uv run synth-fin generate --scenario base --bias-profile proxy_discrimination_mild --n 1000 --seed 42 --out /tmp/sf-demo
uv run synth-fin validate --in /tmp/sf-demo --out /tmp/sf-demo/validation.json
uv run synth-fin report --in /tmp/sf-demo --out /tmp/sf-demo/report.html
test -s /tmp/sf-demo/report.html
# README contains hero asset + citation callout + disclaimer
```

## Draft PR

- Branch: `feat/m5-fca-report-narrative`
- Title: `feat(m5): FCA HTML report, hero chart, demo notebook`
- **Draft** + test plan evidence

## Hiring-manager legibility (SC7)

A reviewer skimming README in 2 minutes must see: (1) what the tool does, (2) one number/chart proving bias subgroup shift, (3) verification discipline callout.

## Out of scope

- PDF, CTGAN, extra scenarios, P5 code (may document upcoming link)
