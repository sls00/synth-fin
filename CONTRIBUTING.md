# Contributing — synth-fin

## Scope
Synthetic CRE/credit data generator for model-risk validation: privacy, utility, and fidelity. The generator is a hand-rolled Gaussian copula on `scipy`/`numpy` — deliberately **not** SDV or `copulas`, both of which carry BSL 1.1 terms incompatible with a public repo (see [`docs/m0_rights_check.md`](docs/m0_rights_check.md)). Do not reintroduce a BSL dependency on the default path.

## Dev setup
```bash
uv sync --group dev
```

## Tests
```bash
uv run pytest -q
```

There is no separate linter configured. CI runs pytest plus a CLI smoke test, so the test suite *is* the gate.

## Run it
```bash
uv run synth-fin generate --scenario base --n 1000 --seed 42 --out /tmp/sf-base
```

## Determinism
Seeded runs must reproduce byte-for-byte. CI generates the same scenario twice and compares. If you touch the generator, sampling order, or column construction, verify a fixed seed still yields identical output before opening a PR.

## Data rules
**Never commit Freddie Mac loan-level data.** `data/raw/` and `data/interim/` are gitignored precisely because MLPD loan-level files are redistribution-restricted. Only these may be tracked:

- `data/aggregates/` — public vintage aggregates transcribed from the MLPD data dictionary, which needs no registration
- `data/samples/` — clearly synthetic, non-reconstructible samples

Read [`docs/m0_rights_check.md`](docs/m0_rights_check.md) before adding anything under `data/`.

## Branching
- `main` — integration branch
- `feat/…`, `fix/…` — short-lived branches; open **draft** PRs early

## Contributor License Agreement
Before your first pull request is merged, read [`CLA.md`](CLA.md) and include this line in the PR description:

> I have read and agree to the Contributor License Agreement in `CLA.md`.

Sign off your commits too (`git commit -s`). You keep the copyright to your work; the CLA grants the Maintainer the right to distribute it, including under different license terms in the future.

## License
[Blue Oak Model License 1.0.0](https://blueoakcouncil.org/license/1.0.0) — Copyright © 2026 Steven L. Sorenson. See `LICENSE`.

The license covers source code. Data artifacts derived from third-party sources carry their own terms; see the README's License section.
