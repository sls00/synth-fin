"""Threaded ManifestBuilder (eng decision #1) with config_hash (eng decision #4)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from synth_fin import DISCLAIMER, __version__
from synth_fin.decimal_ctx import decimal_context_dict
from synth_fin.schema import FIELD_COVERAGE


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


class ManifestBuilder:
    """Single object threaded generator → (future stress/bias/validation).

    Stages append facts; finalize + hash once. Do not merge per-stage fragments.
    """

    def __init__(self) -> None:
        self._stages: list[dict[str, Any]] = []
        self._facts: dict[str, Any] = {
            "package_version": __version__,
            "disclaimer": DISCLAIMER,
            "field_coverage": dict(FIELD_COVERAGE),
            "decimal_context": decimal_context_dict(),
            "reproducibility_scope": (
                "Same pinned uv.lock environment; not cross-BLAS bit-identity."
            ),
        }
        self._finalized: dict[str, Any] | None = None

    def append_stage(self, name: str, **facts: Any) -> None:
        if self._finalized is not None:
            raise RuntimeError("ManifestBuilder already finalized")
        entry = {"stage": name, **facts}
        self._stages.append(entry)

    def set_fact(self, key: str, value: Any) -> None:
        if self._finalized is not None:
            raise RuntimeError("ManifestBuilder already finalized")
        self._facts[key] = value

    def compute_config_hash(
        self,
        *,
        seed: int,
        n: int,
        scenario: str,
        bias_profile: str,
        fit_config: dict[str, Any],
        seed_fingerprint: str,
        uv_lock_hash: str | None,
        stress_params: dict[str, Any] | None = None,
        bias_params: dict[str, Any] | None = None,
    ) -> str:
        payload = {
            "seed": seed,
            "n": n,
            "scenario": scenario,
            "bias_profile": bias_profile,
            "fit_config": fit_config,
            "seed_fingerprint": seed_fingerprint,
            "decimal_context": decimal_context_dict(),
            "package_version": __version__,
            "uv_lock_hash": uv_lock_hash,
            "stress_params": stress_params,
        }
        if bias_params is not None:
            payload["bias_params"] = bias_params
        return _sha256_bytes(_canonical_json(payload).encode("utf-8"))

    def finalize(
        self,
        *,
        config_hash: str,
        output_checksum: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if self._finalized is not None:
            return self._finalized
        doc = {
            **self._facts,
            "stages": list(self._stages),
            "config_hash": config_hash,
            "output_checksum": output_checksum,
            "finalized_at": datetime.now(timezone.utc).isoformat(),
        }
        if extra:
            doc.update(extra)
        self._finalized = doc
        return doc

    def to_dict(self) -> dict[str, Any]:
        if self._finalized is None:
            raise RuntimeError("ManifestBuilder not yet finalized")
        return self._finalized

    def write_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2, sort_keys=True, default=str) + "\n",
            encoding="utf-8",
        )


def hash_uv_lock(repo_root: Path) -> str | None:
    lock = repo_root / "uv.lock"
    if not lock.is_file():
        return None
    return _sha256_file(lock)


def checksum_file(path: Path) -> str:
    return _sha256_file(path)


def fingerprint_bytes(data: bytes) -> str:
    return _sha256_bytes(data)
