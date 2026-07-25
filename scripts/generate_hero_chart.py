#!/usr/bin/env python3
"""Generate the README hero asset: subgroup adverse-action rate shift chart.

Regenerates the `proxy_discrimination_mild` demo panel at the locked
`--n 1000 --seed 42` parameters (same as the M5 DoD command), computes the
realized top/bottom-quartile subgroup shift, and writes a static PNG to
`docs/assets/hero_subgroup_shift.png` for the README hero (Success
Criterion 7). This chart must be visible to a reviewer without cloning or
running anything, so the PNG is committed rather than only generated in CI.

Run: uv run python scripts/generate_hero_chart.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from synth_fin.cli import run_generate  # noqa: E402
from synth_fin.report import compute_subgroup_shift, render_subgroup_chart_png  # noqa: E402

N = 1000
SEED = 42
OUT_PNG = ROOT / "docs" / "assets" / "hero_subgroup_shift.png"
OUT_SUMMARY = ROOT / "docs" / "assets" / "hero_subgroup_shift.json"


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "hero-demo"
        result = run_generate(
            scenario="base",
            bias_profile="proxy_discrimination_mild",
            n=N,
            seed=SEED,
            out=out_dir,
        )
        manifest = result["manifest"]
        bias_stage = next(s for s in manifest["stages"] if s["stage"] == "bias.apply")

        import pandas as pd

        deals = pd.read_csv(result["csv"])
        shift = compute_subgroup_shift(deals, bias_stage)

    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    OUT_PNG.write_bytes(render_subgroup_chart_png(shift))
    OUT_SUMMARY.write_text(json.dumps(shift, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(f"Wrote {OUT_PNG}")
    print(f"Wrote {OUT_SUMMARY}")
    print(
        f"profile={shift['profile_id']} n={N} seed={SEED} "
        f"top={shift['top_quartile_rate'] * 100:.2f}% "
        f"bottom={shift['bottom_quartile_rate'] * 100:.2f}% "
        f"delta={shift['delta_pp']:.2f}pp affected_n={shift['affected_n']}"
    )


if __name__ == "__main__":
    main()
