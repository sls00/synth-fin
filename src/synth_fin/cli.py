"""CLI: synth-fin generate and validate.

Not a legal-compliance certification product.
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

from synth_fin import DISCLAIMER, __version__
from synth_fin.bias import KNOWN_BIAS_PROFILES, apply_bias_profile
from synth_fin.constraints import ConstraintError, validate_deals
from synth_fin.decimal_ctx import apply_decimal_context
from synth_fin.derived import recompute_derived_fields
from synth_fin.generate import quantize_sampled_to_deals
from synth_fin.generators.copula import (
    FIT_CONFIG,
    default_cache_dir,
    load_or_fit_copula,
    seed_data_fingerprint,
)
from synth_fin.manifest import ManifestBuilder, checksum_file, hash_uv_lock
from synth_fin.report import run_report
from synth_fin.schema import MONEY_FIELDS, SCHEMA_FIELD_NAMES
from synth_fin.seed import load_seed
from synth_fin.stress import KNOWN_SCENARIOS, apply_stress_overlay
from synth_fin.validation import run_validate

REPO_ROOT = Path(__file__).resolve().parents[2]


def _decimal_safe_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Serialize Decimal money/ratio fields as strings for CSV/parquet safety."""
    out = df.copy()
    for col in out.columns:
        if out[col].map(lambda v: isinstance(v, Decimal)).any():
            out[col] = out[col].map(lambda v: str(v) if isinstance(v, Decimal) else v)
    return out


def _write_outputs(df: pd.DataFrame, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = _decimal_safe_frame(df)
    # Stable column order
    cols = [c for c in SCHEMA_FIELD_NAMES if c in safe.columns]
    extra = [c for c in safe.columns if c not in cols]
    ordered = safe[cols + extra]

    csv_path = out_dir / "deals.csv"
    parquet_path = out_dir / "deals.parquet"
    try:
        ordered.to_csv(csv_path, index=False)
        ordered.to_parquet(parquet_path, index=False)
    except OSError as exc:
        raise ConstraintError("io.write", f"interrupted writing outputs: {exc}") from exc
    return csv_path, parquet_path


def run_generate(
    *,
    scenario: str,
    n: int,
    seed: int,
    out: Path,
    bias_profile: str = "none",
    seed_n: int = 5000,
    force_refit: bool = False,
) -> dict:
    apply_decimal_context()
    manifest = ManifestBuilder()

    if scenario not in KNOWN_SCENARIOS:
        raise ConstraintError(
            "cli.scenario",
            f"scenario={scenario!r} is unknown (known: {sorted(KNOWN_SCENARIOS)})",
        )
    if bias_profile not in KNOWN_BIAS_PROFILES:
        raise ConstraintError(
            "cli.bias_profile",
            f"bias_profile={bias_profile!r} is unknown "
            f"(known: {sorted(KNOWN_BIAS_PROFILES)})",
        )

    manifest.append_stage(
        "cli.parse",
        scenario=scenario,
        n=n,
        seed=seed,
        bias_profile=bias_profile,
    )

    seed_df, seed_source = load_seed(seed_n=seed_n, seed_rng=7)
    manifest.append_stage(
        "seed.load",
        source=seed_source,
        n_seed=len(seed_df),
    )

    fp = seed_data_fingerprint(seed_df)
    cache_dir = default_cache_dir(REPO_ROOT)
    model, cache_key, cache_hit = load_or_fit_copula(
        seed_df, cache_dir=cache_dir, force_refit=force_refit
    )
    manifest.append_stage(
        "copula.fit_or_load",
        cache_key=cache_key,
        cache_hit=cache_hit,
        # Repo-relative: an absolute path pins the manifest to the machine that
        # generated it and leaks that machine's filesystem layout to anyone the
        # manifest is shared with.
        cache_dir=str(
            cache_dir.relative_to(REPO_ROOT)
            if cache_dir.is_relative_to(REPO_ROOT)
            else cache_dir.name
        ),
        fit_config=FIT_CONFIG,
    )

    rng = np.random.default_rng(seed)
    raw = model.sample(n, rng=rng)
    deals = quantize_sampled_to_deals(raw, rng=rng)
    manifest.append_stage("copula.sample", n=n, seed=seed)

    stress_params: dict | None = None
    stress_result = apply_stress_overlay(scenario, deals)
    if stress_result is not None:
        deals = stress_result.deals
        stress_params = stress_result.config_params()
        manifest.append_stage("stress.apply", **stress_result.manifest_facts())

    bias_params: dict | None = None
    bias_result = apply_bias_profile(bias_profile, deals, seed=seed)
    if bias_result is not None:
        deals = bias_result.deals
        bias_params = bias_result.config_params()
        manifest.append_stage("bias.apply", **bias_result.manifest_facts())
        deals = pd.DataFrame(
            recompute_derived_fields(row)
            for row in deals.to_dict(orient="records")
        )

    validate_deals(deals)
    manifest.append_stage("constraints.validate", n_checked=len(deals), status="pass")

    csv_path, parquet_path = _write_outputs(deals, out)
    csv_checksum = checksum_file(csv_path)
    manifest.append_stage(
        "io.write",
        csv=str(csv_path),
        parquet=str(parquet_path),
        csv_checksum=csv_checksum,
    )

    uv_lock_hash = hash_uv_lock(REPO_ROOT)
    config_hash = manifest.compute_config_hash(
        seed=seed,
        n=n,
        scenario=scenario,
        bias_profile=bias_profile,
        fit_config=FIT_CONFIG,
        seed_fingerprint=fp,
        uv_lock_hash=uv_lock_hash,
        stress_params=stress_params,
        bias_params=bias_params,
    )
    manifest.set_fact("seed_source", seed_source)
    manifest.set_fact("money_fields", list(MONEY_FIELDS))
    doc = manifest.finalize(
        config_hash=config_hash,
        output_checksum=csv_checksum,
        extra={"uv_lock_hash": uv_lock_hash},
    )
    manifest_path = out / "manifest.json"
    try:
        manifest.write_json(manifest_path)
    except OSError as exc:
        raise ConstraintError("io.write", f"interrupted writing manifest: {exc}") from exc

    return {
        "manifest": doc,
        "csv": csv_path,
        "parquet": parquet_path,
        "manifest_path": manifest_path,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="synth-fin",
        description=(
            "Synthetic CRE deal-level data generator for model-risk validation. "
            + DISCLAIMER
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser(
        "generate",
        help="Generate a synthetic deal panel",
        description=DISCLAIMER,
    )
    gen.add_argument(
        "--scenario",
        default="base",
        choices=["base", "rate_shock_200bp"],
        help="Stress scenario (base | rate_shock_200bp)",
    )
    gen.add_argument("--n", type=int, default=1000, help="Number of deals to generate")
    gen.add_argument("--seed", type=int, default=42, help="RNG seed for sampling")
    gen.add_argument("--out", type=Path, required=True, help="Output directory")
    gen.add_argument(
        "--bias-profile",
        default="none",
        choices=sorted(KNOWN_BIAS_PROFILES),
        help="Bias profile (none | proxy_discrimination_mild)",
    )
    gen.add_argument(
        "--seed-n",
        type=int,
        default=5000,
        help="Aggregate-calibrated seed size when MLPD panel absent",
    )
    gen.add_argument(
        "--force-refit",
        action="store_true",
        help="Ignore Copula model cache and re-fit",
    )

    validate = sub.add_parser(
        "validate",
        help="Validate a generated panel",
        description=(
            "Run machine-readable privacy, utility, and fidelity validation. "
            + DISCLAIMER
        ),
    )
    validate.add_argument(
        "--in",
        dest="input_dir",
        type=Path,
        required=True,
        help="Generated directory containing deals.csv and manifest.json",
    )
    validate.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output validation.json path",
    )

    report = sub.add_parser(
        "report",
        help="Render the FCA-structured HTML report",
        description=(
            "Render an HTML privacy / utility / fidelity report from a validated "
            "generated directory. " + DISCLAIMER
        ),
    )
    report.add_argument(
        "--in",
        dest="input_dir",
        type=Path,
        required=True,
        help="Generated directory containing deals.csv, manifest.json, validation.json",
    )
    report.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Output report.html path",
    )

    # Deep-link to Evidence Workbench (P3) — PATH exec only; no reverse import.
    ui = sub.add_parser(
        "ui",
        help="Open Evidence Workbench Generator Console (requires evidence-workbench on PATH)",
    )
    ui.add_argument("--host", default="127.0.0.1")
    ui.add_argument("--port", type=int, default=8765)
    return parser


def _exec_evidence_workbench(*, home: str, host: str, port: int) -> int:
    """Exec evidence-workbench by PATH name — never import evidence_workbench."""
    import os
    import shutil

    binary = shutil.which("evidence-workbench")
    if not binary:
        print(
            "ERROR: evidence-workbench not found on PATH.\n"
            "Install the Evidence Workbench package (portfolio sibling evid-wb-ui):\n"
            "  cd ../evid-wb-ui && uv sync && export PATH=\"$(pwd)/.venv/bin:$PATH\"\n"
            "Then re-run: synth-fin ui",
            file=sys.stderr,
        )
        return 127
    argv = [binary, "--home", home, "--host", host, "--port", str(port)]
    os.execv(binary, argv)
    return 0  # unreachable


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "ui":
        return _exec_evidence_workbench(home="generator", host=args.host, port=args.port)

    if args.command == "generate":
        try:
            result = run_generate(
                scenario=args.scenario,
                n=args.n,
                seed=args.seed,
                out=args.out,
                bias_profile=args.bias_profile,
                seed_n=args.seed_n,
                force_refit=args.force_refit,
            )
        except ConstraintError as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("ERROR [io.interrupt] interrupted", file=sys.stderr)
            return 1

        print(DISCLAIMER)
        print(f"Wrote {result['csv']}")
        print(f"Wrote {result['parquet']}")
        print(f"Wrote {result['manifest_path']}")
        print(f"config_hash={result['manifest']['config_hash']}")
        print(f"output_checksum={result['manifest']['output_checksum']}")
        return 0

    if args.command == "validate":
        try:
            result = run_validate(input_dir=args.input_dir, out=args.out)
        except ConstraintError as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("ERROR [validation.interrupt] interrupted", file=sys.stderr)
            return 1

        print(DISCLAIMER)
        print(f"Wrote {args.out}")
        for name, pillar in result["pillars"].items():
            print(f"{name}={pillar['state']}")
        print(f"overall_state={result['overall_state']}")
        return 1 if result["overall_state"] == "fail" else 0

    if args.command == "report":
        try:
            result = run_report(input_dir=args.input_dir, out=args.out)
        except ConstraintError as exc:
            print(f"ERROR {exc}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("ERROR [report.interrupt] interrupted", file=sys.stderr)
            return 1

        print(DISCLAIMER)
        print(f"Wrote {result['out']}")
        print(f"overall_state={result['overall_state']}")
        return 0

    parser.error(f"unknown command {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
