# Nested git worktrees

Keep parallel checkouts **inside this repo**, not as siblings under `portfolio/`.

```bash
mkdir -p .worktrees
git fetch origin
git worktree add .worktrees/<short-name> -b <branch> origin/main
git worktree remove .worktrees/<short-name>
```

Do **not** create `../synth-fin-wt-*` directories in the portfolio root.
