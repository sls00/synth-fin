"""Pinned Decimal context and money/rate/ratio quantization helpers."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, getcontext

# Design eng decision #4 / outside-voice #8 — pin at import / generator startup
DECIMAL_PRECISION = 28
DECIMAL_ROUNDING = ROUND_HALF_UP

MONEY_QUANTUM = Decimal("0.01")
RATE_QUANTUM = Decimal("0.000001")
RATIO_QUANTUM = Decimal("0.0001")


def apply_decimal_context() -> dict:
    """Set process decimal context; return the values included in config_hash."""
    getcontext().prec = DECIMAL_PRECISION
    getcontext().rounding = DECIMAL_ROUNDING
    return decimal_context_dict()


def decimal_context_dict() -> dict:
    return {
        "precision": DECIMAL_PRECISION,
        "rounding": str(DECIMAL_ROUNDING),
        "money_quantum": str(MONEY_QUANTUM),
        "rate_quantum": str(RATE_QUANTUM),
        "ratio_quantum": str(RATIO_QUANTUM),
    }


def d_money(x) -> Decimal:
    return Decimal(str(x)).quantize(MONEY_QUANTUM)


def d_rate(x) -> Decimal:
    return Decimal(str(x)).quantize(RATE_QUANTUM)


def d_ratio(x) -> Decimal:
    return Decimal(str(x)).quantize(RATIO_QUANTUM)
