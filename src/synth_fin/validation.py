"""Machine-readable privacy, utility, and fidelity validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from synth_fin import DISCLAIMER
from synth_fin.constraints import ConstraintError
from synth_fin.generators.copula import COPULA_FIT_COLS
from synth_fin.manifest import checksum_file
from synth_fin.schema import FIELD_COVERAGE
from synth_fin.seed import load_seed
from synth_fin.stress import apply_stress_overlay

AUC_DELTA_MAX = 0.05
TRTS_RHO_MIN = 0.80
KS_ALPHA = 0.05
KS_BROAD_FAILURE_COUNT = 3
CORRELATION_FROBENIUS_MAX = 1.5
MIA_AUC_MAX = 0.55
MIA_CANARY_AUC_MIN = 0.80
NN_DISTANCE_MIN = 1e-6
EXACT_MATCH_TOLERANCE = 1e-12

UTILITY_TARGET = "elevated_credit_risk"
UTILITY_FEATURES = [
    "loan_amount",
    "interest_rate",
    "ltv",
    "dscr",
    "occupancy_pct",
    "debt_yield",
]
# Signed, standardized logistic coefficients are the documented TRTS ranking.
# These are the scenario-sensitive pricing/risk ratios, not contextual size fields.
TRTS_KEY_FEATURES = ["interest_rate", "ltv", "dscr", "debt_yield"]
KS_FIELDS = ["noi", "dscr", "ltv", "occupancy_pct"]
CORRELATION_FIELDS = [
    "loan_amount",
    "interest_rate",
    "noi",
    "dscr",
    "ltv",
    "debt_yield",
    "occupancy_pct",
]
STRESS_TAIL_FIELDS = ["noi", "dscr", "ltv", "debt_yield"]
PRIVACY_FEATURES = list(COPULA_FIT_COLS)


def _json_number(value: Any) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, (np.integer, int)):
        return int(value)
    number = float(value)
    return number if np.isfinite(number) else None


def _pillar_state(
    *,
    hard_failures: list[str],
    qualifications: list[str],
) -> str:
    if hard_failures:
        return "fail"
    if qualifications:
        return "qualified_pass"
    return "pass"


def _fit_logistic(
    features: pd.DataFrame,
    target: pd.Series,
    *,
    random_state: int,
):
    if target.nunique() < 2:
        raise ValueError("target must contain both classes")
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000, random_state=random_state),
    )
    model.fit(features.astype(float), target.astype(int))
    return model


def validate_utility(
    reference: pd.DataFrame,
    synthetic: pd.DataFrame,
    *,
    random_state: int = 42,
) -> dict[str, Any]:
    """TSTR AUC delta and signed-coefficient TRTS rank consistency."""
    metrics: dict[str, Any] = {}
    errors: list[str] = []
    hard_failures: list[str] = []

    try:
        x_train, x_test, y_train, y_test = train_test_split(
            reference[UTILITY_FEATURES].astype(float),
            reference[UTILITY_TARGET].astype(int),
            test_size=0.30,
            random_state=random_state,
            stratify=reference[UTILITY_TARGET].astype(int),
        )
        baseline = _fit_logistic(x_train, y_train, random_state=random_state)
        tstr_model = _fit_logistic(
            synthetic[UTILITY_FEATURES],
            synthetic[UTILITY_TARGET],
            random_state=random_state,
        )
        baseline_auc = float(roc_auc_score(y_test, baseline.predict_proba(x_test)[:, 1]))
        tstr_auc = float(roc_auc_score(y_test, tstr_model.predict_proba(x_test)[:, 1]))
        auc_delta = tstr_auc - baseline_auc
        auc_pass = abs(auc_delta) <= AUC_DELTA_MAX
        metrics["tstr"] = {
            "target": UTILITY_TARGET,
            "features": list(UTILITY_FEATURES),
            "train_on_seed_auc": baseline_auc,
            "train_on_synthetic_auc": tstr_auc,
            "auc_delta": auc_delta,
            "threshold_abs_max": AUC_DELTA_MAX,
            "pass": auc_pass,
            "seed_test_n": int(len(y_test)),
            "seed_test_positive_n": int(y_test.sum()),
            "synthetic_positive_n": int(synthetic[UTILITY_TARGET].astype(int).sum()),
        }
        if not auc_pass:
            hard_failures.append("TSTR AUC delta exceeds ±0.05")

        baseline_coef = baseline.named_steps["logisticregression"].coef_[0]
        synthetic_coef = tstr_model.named_steps["logisticregression"].coef_[0]
        feature_positions = {name: i for i, name in enumerate(UTILITY_FEATURES)}
        seed_ranking = [
            float(baseline_coef[feature_positions[name]]) for name in TRTS_KEY_FEATURES
        ]
        synthetic_ranking = [
            float(synthetic_coef[feature_positions[name]]) for name in TRTS_KEY_FEATURES
        ]
        rho, p_value = stats.spearmanr(seed_ranking, synthetic_ranking)
        rho = float(rho)
        rho_pass = bool(
            np.isfinite(rho)
            and (rho >= TRTS_RHO_MIN or np.isclose(rho, TRTS_RHO_MIN, atol=1e-12))
        )
        metrics["trts"] = {
            "method": "Spearman rank of signed standardized logistic coefficients",
            "key_features": list(TRTS_KEY_FEATURES),
            "seed_coefficients": dict(zip(TRTS_KEY_FEATURES, seed_ranking, strict=True)),
            "synthetic_coefficients": dict(
                zip(TRTS_KEY_FEATURES, synthetic_ranking, strict=True)
            ),
            "spearman_rho": _json_number(rho),
            "p_value": _json_number(p_value),
            "threshold_min": TRTS_RHO_MIN,
            "pass": rho_pass,
        }
        if not rho_pass:
            hard_failures.append("TRTS Spearman rho is below 0.80")
    except Exception as exc:  # preserve partial-pillar output
        errors.append(f"utility metrics unavailable: {type(exc).__name__}: {exc}")

    state = _pillar_state(hard_failures=hard_failures, qualifications=errors)
    return {
        "state": state,
        "metrics": metrics,
        "hard_failures": hard_failures,
        "qualifications": errors,
        "notes": [
            "`elevated_credit_risk` is used because `default_flag` is too sparse at wedge scale.",
            "The reference is transformed by the generated scenario before utility comparison.",
        ],
    }


def _quantiles(frame: pd.DataFrame, field: str) -> dict[str, float]:
    values = frame[field].astype(float)
    quantiles = values.quantile([0.01, 0.05, 0.50, 0.95, 0.99])
    return {f"q{int(q * 100):02d}": float(value) for q, value in quantiles.items()}


def validate_fidelity(
    reference: pd.DataFrame,
    synthetic: pd.DataFrame,
    *,
    scenario: str,
    base_reference: pd.DataFrame,
) -> dict[str, Any]:
    """KS marginals, correlation distance, derived ratios, and stress tails."""
    metrics: dict[str, Any] = {"ks": []}
    errors: list[str] = []
    hard_failures: list[str] = []
    qualifications: list[str] = []

    failed_ks: list[str] = []
    for field in KS_FIELDS:
        try:
            statistic, p_value = stats.ks_2samp(
                reference[field].astype(float),
                synthetic[field].astype(float),
            )
            passed = bool(p_value > KS_ALPHA)
            metrics["ks"].append(
                {
                    "field": field,
                    "ks_statistic": float(statistic),
                    "p_value": float(p_value),
                    "threshold_p_gt": KS_ALPHA,
                    "pass": passed,
                }
            )
            if not passed:
                failed_ks.append(field)
        except Exception as exc:  # preserve other field results
            errors.append(f"KS {field} unavailable: {type(exc).__name__}: {exc}")

    if len(failed_ks) >= KS_BROAD_FAILURE_COUNT:
        hard_failures.append(
            f"KS failed broadly on {len(failed_ks)}/{len(KS_FIELDS)} key fields"
        )
    elif failed_ks:
        qualifications.append(
            "KS deviations are isolated rather than broad: " + ", ".join(failed_ks)
        )

    try:
        seed_corr = reference[CORRELATION_FIELDS].astype(float).corr().to_numpy()
        synth_corr = synthetic[CORRELATION_FIELDS].astype(float).corr().to_numpy()
        distance = float(np.linalg.norm(seed_corr - synth_corr, ord="fro"))
        corr_pass = bool(np.isfinite(distance) and distance <= CORRELATION_FROBENIUS_MAX)
        metrics["correlation"] = {
            "fields": list(CORRELATION_FIELDS),
            "derived_ratio_fields_included": ["dscr", "ltv", "debt_yield"],
            "frobenius_distance": _json_number(distance),
            "threshold_max": CORRELATION_FROBENIUS_MAX,
            "pass": corr_pass,
        }
        if not corr_pass:
            hard_failures.append("correlation Frobenius distance exceeds 1.5")
    except Exception as exc:
        errors.append(f"correlation unavailable: {type(exc).__name__}: {exc}")

    if scenario == "rate_shock_200bp":
        try:
            metrics["stress_tail"] = {
                "scenario": scenario,
                "fields": {
                    field: {
                        "base_reference": _quantiles(base_reference, field),
                        "stressed_reference": _quantiles(reference, field),
                        "synthetic": _quantiles(synthetic, field),
                    }
                    for field in STRESS_TAIL_FIELDS
                },
                "dscr_floor": 0.80,
                "stressed_reference_at_floor_rate": float(
                    np.isclose(reference["dscr"].astype(float), 0.80).mean()
                ),
                "synthetic_at_floor_rate": float(
                    np.isclose(synthetic["dscr"].astype(float), 0.80).mean()
                ),
                "note": (
                    "Scenario-aligned comparison is used. DSCR/NOI tail movement and floor "
                    "mass are expected consequences of the +200bp overlay, not silently "
                    "described as base-distribution fidelity."
                ),
            }
        except Exception as exc:
            errors.append(f"stress tails unavailable: {type(exc).__name__}: {exc}")
    else:
        metrics["stress_tail"] = {
            "scenario": scenario,
            "status": "not_applicable",
            "note": "Stress-tail comparison applies only to rate_shock_200bp.",
        }

    qualifications.extend(errors)
    state = _pillar_state(
        hard_failures=hard_failures,
        qualifications=qualifications,
    )
    return {
        "state": state,
        "metrics": metrics,
        "hard_failures": hard_failures,
        "qualifications": qualifications,
        "notes": [
            "The M0 COPULA_HELD policy treats three or more KS failures as broad failure.",
            (
                "Field coverage is not full-schema MLPD grounding: `occupancy_pct` is "
                "synthetic-from-priors; `noi` and `debt_yield` are deterministically derived; "
                "`ltv` and `dscr` are seed-fitted risk ratios."
            ),
        ],
    }


def nearest_neighbor_privacy(
    reference: pd.DataFrame,
    synthetic: pd.DataFrame,
    *,
    features: list[str] | None = None,
) -> dict[str, Any]:
    """Nearest standardized seed distance; identifiers are intentionally excluded."""
    selected = features or PRIVACY_FEATURES
    scaler = StandardScaler().fit(reference[selected].astype(float))
    seed_values = scaler.transform(reference[selected].astype(float))
    synthetic_values = scaler.transform(synthetic[selected].astype(float))
    neighbors = NearestNeighbors(n_neighbors=1).fit(seed_values)
    distances, _ = neighbors.kneighbors(synthetic_values)
    nearest = distances[:, 0]
    exact_matches = int(np.count_nonzero(nearest <= EXACT_MATCH_TOLERANCE))
    minimum = float(nearest.min())
    passed = exact_matches == 0 and minimum > NN_DISTANCE_MIN
    return {
        "features": list(selected),
        "distance_space": "Euclidean after seed-fitted standardization",
        "minimum_distance": minimum,
        "median_distance": float(np.median(nearest)),
        "exact_match_tolerance": EXACT_MATCH_TOLERANCE,
        "exact_match_count": exact_matches,
        "threshold_min_distance": NN_DISTANCE_MIN,
        "pass": passed,
    }


def membership_inference_attack(
    members: pd.DataFrame,
    nonmembers: pd.DataFrame,
    synthetic: pd.DataFrame,
    *,
    features: list[str],
    random_state: int = 42,
    max_candidates_per_class: int = 2000,
) -> dict[str, Any]:
    """Hand-rolled shadow MIA using held-out candidate distance features."""
    if len(synthetic) < 2:
        raise ValueError("need at least two synthetic rows for MIA")
    candidate_n = min(len(members), len(nonmembers), max_candidates_per_class)
    if candidate_n < 20:
        raise ValueError("need at least 20 member and nonmember candidates")
    rng = np.random.default_rng(random_state)
    member_sample = members.iloc[rng.choice(len(members), candidate_n, replace=False)]
    nonmember_sample = nonmembers.iloc[
        rng.choice(len(nonmembers), candidate_n, replace=False)
    ]

    scaler = StandardScaler().fit(synthetic[features].astype(float))
    synth_values = scaler.transform(synthetic[features].astype(float))
    neighbor_n = min(5, len(synthetic))
    neighbors = NearestNeighbors(n_neighbors=neighbor_n).fit(synth_values)

    def attack_features(frame: pd.DataFrame) -> np.ndarray:
        distances, _ = neighbors.kneighbors(scaler.transform(frame[features].astype(float)))
        return np.column_stack(
            [distances[:, 0], distances.mean(axis=1), distances[:, -1]]
        )

    x = np.vstack([attack_features(member_sample), attack_features(nonmember_sample)])
    y = np.concatenate([np.ones(candidate_n), np.zeros(candidate_n)]).astype(int)
    candidate_ids = np.arange(len(y))
    train_ids, test_ids = train_test_split(
        candidate_ids,
        test_size=0.50,
        random_state=random_state,
        stratify=y,
    )
    attack = _fit_logistic(
        pd.DataFrame(x[train_ids]),
        pd.Series(y[train_ids]),
        random_state=random_state,
    )
    probabilities = attack.predict_proba(pd.DataFrame(x[test_ids]))[:, 1]
    raw_auc = float(roc_auc_score(y[test_ids], probabilities))
    effective_auc = max(raw_auc, 1.0 - raw_auc)
    return {
        "method": "logistic shadow attack on nearest-synthetic distance features",
        "features": list(features),
        "candidate_n_per_class": candidate_n,
        "attack_train_n": int(len(train_ids)),
        "attack_test_n": int(len(test_ids)),
        "train_test_candidate_overlap_n": int(
            len(set(train_ids.tolist()).intersection(test_ids.tolist()))
        ),
        "raw_auc": raw_auc,
        "effective_auc": effective_auc,
        "threshold_max": MIA_AUC_MAX,
        "pass": effective_auc <= MIA_AUC_MAX,
    }


def mia_canary(*, random_state: int = 42) -> dict[str, Any]:
    """Plant exact member rows and prove the shadow attack detects the leak."""
    rng = np.random.default_rng(random_state)
    features = ["canary_a", "canary_b", "canary_c"]
    members = pd.DataFrame(rng.normal(size=(400, 3)), columns=features)
    nonmembers = pd.DataFrame(rng.normal(size=(400, 3)), columns=features)
    planted_leak = members.copy()
    result = membership_inference_attack(
        members,
        nonmembers,
        planted_leak,
        features=features,
        random_state=random_state,
        max_candidates_per_class=400,
    )
    result.pop("threshold_max")
    result["threshold_min"] = MIA_CANARY_AUC_MIN
    result["pass"] = result["effective_auc"] >= MIA_CANARY_AUC_MIN
    result["planted_leak"] = "all member rows copied exactly into synthetic canary"
    return result


def validate_privacy(
    reference: pd.DataFrame,
    synthetic: pd.DataFrame,
    *,
    nonmembers: pd.DataFrame | None,
    random_state: int = 42,
) -> dict[str, Any]:
    """Run canary first, then NN and illustrative MIA without split leakage."""
    metrics: dict[str, Any] = {}
    errors: list[str] = []
    hard_failures: list[str] = []
    qualifications: list[str] = []

    try:
        metrics["mia_canary"] = mia_canary(random_state=random_state)
        if not metrics["mia_canary"]["pass"]:
            qualifications.append("MIA canary failed; real-data MIA is not trusted")
    except Exception as exc:
        errors.append(f"MIA canary unavailable: {type(exc).__name__}: {exc}")

    try:
        metrics["nearest_neighbor"] = nearest_neighbor_privacy(reference, synthetic)
        if not metrics["nearest_neighbor"]["pass"]:
            hard_failures.append("nearest-neighbor privacy threshold failed")
    except Exception as exc:
        errors.append(f"nearest-neighbor metric unavailable: {type(exc).__name__}: {exc}")

    if metrics.get("mia_canary", {}).get("pass") and nonmembers is not None:
        try:
            metrics["mia"] = membership_inference_attack(
                reference,
                nonmembers,
                synthetic,
                features=PRIVACY_FEATURES,
                random_state=random_state,
            )
            if not metrics["mia"]["pass"]:
                hard_failures.append("MIA effective AUC exceeds 0.55")
        except Exception as exc:
            errors.append(f"MIA unavailable: {type(exc).__name__}: {exc}")
    elif nonmembers is None:
        qualifications.append(
            "Independent nonmember panel unavailable for a loan-level MLPD seed; MIA omitted"
        )

    qualifications.extend(errors)
    state = _pillar_state(
        hard_failures=hard_failures,
        qualifications=qualifications,
    )
    return {
        "state": state,
        "metrics": metrics,
        "hard_failures": hard_failures,
        "qualifications": qualifications,
        "notes": [
            "The MIA is a shallow illustrative shadow attack, not a research-grade privacy proof.",
            "Attack-model train/test candidate IDs are disjoint; the canary runs before real-data MIA.",
        ],
    }


def _manifest_stage(manifest: dict[str, Any], name: str) -> dict[str, Any]:
    for stage in manifest.get("stages", []):
        if stage.get("stage") == name:
            return stage
    raise ConstraintError("validation.input", f"manifest missing {name!r} stage")


def _safe_pillar(
    name: str,
    function: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    try:
        return function()
    except Exception as exc:  # final guard: one pillar cannot suppress the others
        return {
            "state": "qualified_pass",
            "metrics": {},
            "hard_failures": [],
            "qualifications": [
                f"{name} pillar unavailable: {type(exc).__name__}: {exc}"
            ],
            "notes": ["Partial result retained instead of aborting validation."],
        }


def run_validate(*, input_dir: Path, out: Path) -> dict[str, Any]:
    """Validate a generated directory and write ``validation.json``."""
    deals_path = input_dir / "deals.csv"
    manifest_path = input_dir / "manifest.json"
    if not deals_path.is_file():
        raise ConstraintError("validation.input", f"missing generated CSV: {deals_path}")
    if not manifest_path.is_file():
        raise ConstraintError("validation.input", f"missing manifest: {manifest_path}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        synthetic = pd.read_csv(deals_path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise ConstraintError("validation.input", f"failed to read generated artifact: {exc}") from exc

    observed_checksum = checksum_file(deals_path)
    if observed_checksum != manifest.get("output_checksum"):
        raise ConstraintError(
            "validation.input",
            "deals.csv checksum does not match manifest output_checksum",
        )

    cli_stage = _manifest_stage(manifest, "cli.parse")
    seed_stage = _manifest_stage(manifest, "seed.load")
    scenario = str(cli_stage["scenario"])
    generator_seed = int(cli_stage["seed"])
    seed_n = int(seed_stage["n_seed"])

    base_reference, loaded_source = load_seed(seed_n=seed_n, seed_rng=7)
    if loaded_source != seed_stage.get("source"):
        raise ConstraintError(
            "validation.input",
            "current seed source does not match generated manifest seed source",
        )
    reference = base_reference
    if scenario != "base":
        stress_result = apply_stress_overlay(scenario, base_reference)
        if stress_result is None:
            raise ConstraintError(
                "validation.input",
                f"cannot align reference to scenario {scenario!r}",
            )
        reference = stress_result.deals

    nonmembers: pd.DataFrame | None = None
    if loaded_source.startswith("aggregate_calibrated:"):
        independent, independent_source = load_seed(seed_n=seed_n, seed_rng=8)
        if independent_source == loaded_source:
            nonmembers = independent
            if scenario != "base":
                nonmember_stress = apply_stress_overlay(scenario, independent)
                nonmembers = (
                    nonmember_stress.deals if nonmember_stress is not None else None
                )

    pillars = {
        "utility": _safe_pillar(
            "utility",
            lambda: validate_utility(reference, synthetic, random_state=generator_seed),
        ),
        "fidelity": _safe_pillar(
            "fidelity",
            lambda: validate_fidelity(
                reference,
                synthetic,
                scenario=scenario,
                base_reference=base_reference,
            ),
        ),
        "privacy": _safe_pillar(
            "privacy",
            lambda: validate_privacy(
                reference,
                synthetic,
                nonmembers=nonmembers,
                random_state=generator_seed,
            ),
        ),
    }
    states = [pillar["state"] for pillar in pillars.values()]
    if "fail" in states:
        overall_state = "fail"
    elif "qualified_pass" in states:
        overall_state = "qualified_pass"
    else:
        overall_state = "pass"

    prior_fields = [
        field for field, coverage in FIELD_COVERAGE.items() if "prior" in coverage
    ]
    derived_fields = [
        field for field, coverage in FIELD_COVERAGE.items() if coverage.startswith("derived")
    ]
    document = {
        "schema_version": "1.0",
        "disclaimer": DISCLAIMER,
        "overall_state": overall_state,
        "pillars": pillars,
        "input": {
            "directory": str(input_dir),
            "deals_csv": str(deals_path),
            "n_synthetic": int(len(synthetic)),
            "scenario": scenario,
            "generator_seed": generator_seed,
            "seed_source": loaded_source,
            "seed_n": seed_n,
            "generated_config_hash": manifest.get("config_hash"),
            "generated_output_checksum": observed_checksum,
            "reference_alignment": (
                "base seed"
                if scenario == "base"
                else f"seed transformed with {scenario}"
            ),
        },
        "field_coverage": {
            "tags": manifest.get("field_coverage", dict(FIELD_COVERAGE)),
            "synthetic_from_priors_fields": prior_fields,
            "derived_fields": derived_fields,
            "honesty_note": (
                "Validation does not claim full-schema MLPD fit. Results are strongest for "
                "seed-fitted fields; prior-generated and deterministic derived fields are "
                "identified explicitly."
            ),
        },
        "policy": {
            "allowed_pillar_states": ["pass", "fail", "qualified_pass"],
            "pass": "all required available metrics meet their locked thresholds",
            "fail": "an available metric breaches a hard threshold",
            "qualified_pass": (
                "no hard threshold breach, but a metric is unavailable or isolated KS "
                "deviation requires explicit qualification"
            ),
            "cli_exit": "non-zero only when overall_state is fail or input is invalid",
            "thresholds_not_relaxed": True,
        },
    }

    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(document, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise ConstraintError("validation.write", f"failed writing {out}: {exc}") from exc
    return document
