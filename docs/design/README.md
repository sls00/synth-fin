# Design sources of truth (private local reference)

This directory holds the two design SoT documents the factory phases read before
implementing. **Both are gitignored** — they are private working documents, not
repo-distributed artifacts, same treatment as
`docs/factory/DARK_SOFTWARE_FACTORY_RESEARCH.md`.

| File | Contents | Tracked? |
|---|---|---|
| `DESIGN.md` | Approach C wedge scope, data model, bias-injection mechanism, success criteria, integration stance | no (gitignored) |
| `ENG_REVIEW_TEST_PLAN.md` | Eng-review test plan: happy paths, edge cases, holdouts | no (gitignored) |
| `README.md` (this file) | Provenance + what to do when the docs are absent | **yes** |

## Provenance

Both are copies of gstack session artifacts, renamed for stable referencing:

```bash
GS=~/.gstack/projects/synth-fin
cp "$GS/sls00-unknown-design-20260724-004934.md"                docs/design/DESIGN.md
cp "$GS/sls00-unknown-eng-review-test-plan-20260724-011600.md"  docs/design/ENG_REVIEW_TEST_PLAN.md
```

Phase kickoffs reference them by **repo-relative** path (`docs/design/DESIGN.md`),
never by absolute `~/.gstack/...` path — so the reference survives the repo moving,
and a missing file fails loudly instead of silently resolving to someone else's disk.

## If these files are absent (fresh clone, different machine)

**Do not block, and do not guess.** Every decision a phase actually needs is mirrored
in the tracked **`Locked decisions`** table at the top of that phase's kickoff file
(`M3_KICKOFF.md`, `M4_KICKOFF.md`, `M5_KICKOFF.md`, `P5_KICKOFF.md`). Those tables are
authoritative for implementation and are version-controlled.

The SoT docs add *rationale and context* — why a threshold is what it is, what
adversarial review rejected, what the field-coverage caveats are. They are valuable
for judgment calls, but no phase's Definition of Done depends on reading them.

Escalate to the human only if a decision is genuinely absent from both the kickoff
table and this repo — per `docs/factory/FACTORY_EXECUTION_PLAN.md` §4, that is a
design-amendment trigger, not something an agent resolves on its own.
