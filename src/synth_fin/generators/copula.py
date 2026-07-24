"""Gaussian Copula generator + fitted-model cache (eng decision #5 / #7)."""

from __future__ import annotations

import hashlib
import json
import pickle
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

from synth_fin.constraints import ConstraintError


COPULA_FIT_COLS = [
    "loan_amount",
    "interest_rate",
    "ltv",
    "dscr",
    "occupancy_pct",
    "amort_years",
    "io_period_months",
    "total_sf",
    "guarantor_strength_score",
    "minority_tract_pct",
    "vintage_year",
]

FIT_CONFIG = {
    "generator": "GaussianCopula",
    "library": "scipy/numpy",
    "columns": list(COPULA_FIT_COLS),
    "eigval_floor": 1e-6,
}


class GaussianCopula:
    """Permissively licensed Gaussian Copula (scipy/numpy only — no SDV BSL)."""

    def __init__(self, columns: Iterable[str]):
        self.columns = list(columns)
        self.means_: np.ndarray | None = None
        self.stds_: np.ndarray | None = None
        self.corr_: np.ndarray | None = None
        self.mins_: np.ndarray | None = None
        self.maxs_: np.ndarray | None = None

    def fit(self, df: pd.DataFrame) -> GaussianCopula:
        stage = "copula.fit"
        try:
            x = df[self.columns].astype(float).to_numpy()
        except Exception as exc:  # noqa: BLE001
            raise ConstraintError(stage, f"failed to extract fit columns: {exc}") from exc

        if x.shape[0] < 2:
            raise ConstraintError(stage, "need at least 2 rows to fit Copula")

        self.means_ = x.mean(axis=0)
        self.stds_ = x.std(axis=0, ddof=1)
        self.stds_[self.stds_ == 0] = 1.0
        self.mins_ = x.min(axis=0)
        self.maxs_ = x.max(axis=0)

        n = x.shape[0]
        ranks = np.apply_along_axis(stats.rankdata, 0, x)
        u = (ranks - 0.5) / n
        u = np.clip(u, 1e-6, 1 - 1e-6)
        z = stats.norm.ppf(u)
        corr = np.corrcoef(z, rowvar=False)
        if not np.isfinite(corr).all():
            raise ConstraintError(stage, "non-finite correlation matrix from seed")

        eigvals, eigvecs = np.linalg.eigh(corr)
        if np.any(eigvals < -1e-8):
            raise ConstraintError(
                stage,
                f"singular/indefinite correlation (min eigenvalue={eigvals.min():.3e})",
            )
        eigvals = np.clip(eigvals, 1e-6, None)
        corr = eigvecs @ np.diag(eigvals) @ eigvecs.T
        d = np.sqrt(np.diag(corr))
        self.corr_ = corr / np.outer(d, d)
        return self

    def sample(self, n: int, rng: np.random.Generator | None = None) -> pd.DataFrame:
        if self.corr_ is None or self.means_ is None or self.stds_ is None:
            raise ConstraintError("copula.sample", "model not fitted")
        rng = rng or np.random.default_rng()
        z = rng.multivariate_normal(
            mean=np.zeros(len(self.columns)), cov=self.corr_, size=n
        )
        u = stats.norm.cdf(z)
        x = stats.norm.ppf(
            np.clip(u, 1e-6, 1 - 1e-6), loc=self.means_, scale=self.stds_
        )
        x = np.clip(x, self.mins_, self.maxs_)
        return pd.DataFrame(x, columns=self.columns)


def seed_data_fingerprint(df: pd.DataFrame) -> str:
    """Stable fingerprint of seed used for Copula cache keying."""
    cols = [c for c in COPULA_FIT_COLS if c in df.columns]
    subset = df[cols].astype(float).to_numpy().tobytes()
    meta = f"{len(df)}|{','.join(cols)}".encode()
    return hashlib.sha256(meta + subset).hexdigest()


def model_cache_key(seed_fingerprint: str, fit_config: dict | None = None) -> str:
    payload = {
        "seed_fingerprint": seed_fingerprint,
        "fit_config": fit_config or FIT_CONFIG,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()[:24]


def default_cache_dir(repo_root: Path) -> Path:
    return repo_root / "data" / "cache" / "copula"


def load_or_fit_copula(
    seed_df: pd.DataFrame,
    *,
    cache_dir: Path | None = None,
    force_refit: bool = False,
) -> tuple[GaussianCopula, str, bool]:
    """Fit or load cached Copula. Returns (model, cache_key, cache_hit)."""
    fp = seed_data_fingerprint(seed_df)
    key = model_cache_key(fp)
    cache_dir = cache_dir or Path("data/cache/copula")
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"{key}.pkl"

    if not force_refit and path.is_file():
        try:
            with path.open("rb") as f:
                model = pickle.load(f)
            if not isinstance(model, GaussianCopula):
                raise TypeError("unexpected cache payload")
            return model, key, True
        except Exception as exc:  # noqa: BLE001
            raise ConstraintError(
                "copula.cache",
                f"failed to load cached model {path}: {exc}",
            ) from exc

    model = GaussianCopula(COPULA_FIT_COLS).fit(seed_df)
    try:
        with path.open("wb") as f:
            pickle.dump(model, f, protocol=pickle.HIGHEST_PROTOCOL)
    except OSError as exc:
        raise ConstraintError("copula.cache", f"failed to write cache {path}: {exc}") from exc
    return model, key, False
