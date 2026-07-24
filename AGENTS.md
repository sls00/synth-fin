# AGENTS.md

## Cursor Cloud specific instructions

`synth-fin` is a headless Python 3.11 CLI (no web/GUI service) that generates
synthetic CRE deal-level panels. It is managed with `uv`; the pinned Python
(3.11, via `.python-version`) is provisioned by `uv` itself.

- Setup/lint/test/run commands are documented in `README.md` and mirrored by CI
  in `.github/workflows/ci.yml`. Prefer those as the source of truth.
- `uv` installs to `~/.local/bin`. If `uv` is not on `PATH` in a fresh shell,
  run `export PATH="$HOME/.local/bin:$PATH"` (the startup update script installs
  it there). Everything then runs via `uv run ...`.
- Tests: `uv run pytest -q`. There is no separate linter configured — CI only
  runs pytest + CLI smoke, so "lint" here means the test suite.
- Run the app: `uv run synth-fin generate --scenario base --n 1000 --seed 42 --out /tmp/sf-base`
  (also `--scenario rate_shock_200bp`). Output is `deals.csv` / `deals.parquet`
  / `manifest.json` written to `--out`.
- Reproducibility is a hard contract: same `--seed` must yield identical
  `config_hash` + `output_checksum` (asserted in CI). Do not introduce
  nondeterminism into the generate pipeline.
- Only `base` and `rate_shock_200bp` scenarios are implemented; other scenarios /
  `--bias-profile` are stubbed until later milestones (see `TODOS.md`).
