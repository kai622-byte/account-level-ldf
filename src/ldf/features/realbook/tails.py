from dataclasses import dataclass

import numpy as np

FITTED_FACTORS = 4
TERMS = 400
NONE = "none"
DECAY = "decay"
DOUBLE = "double"
TAIL_RULES = (NONE, DECAY, DOUBLE)


@dataclass(frozen=True)
class Tail:
    rule: str
    factor: float
    decay: float
    fallback: bool


def decay_tail(age_to_age: np.ndarray, fitted: int = FITTED_FACTORS) -> Tail:
    excess = np.asarray(age_to_age, dtype=float)[-fitted:] - 1.0
    if len(excess) < 2 or np.any(excess <= 0):
        last = max(float(excess[-1]), 0.0) if len(excess) else 0.0
        return Tail(DECAY, 1.0 + last, np.nan, True)
    position = np.arange(len(excess), dtype=float)
    slope, intercept = np.polyfit(position, np.log(excess), 1)
    decay = float(np.exp(slope))
    if not 0.0 < decay < 1.0:
        return Tail(DECAY, 1.0 + float(excess[-1]), decay, True)
    last = np.exp(intercept + slope * position[-1])
    steps = np.arange(1, TERMS + 1)
    return Tail(DECAY, float(np.prod(1.0 + last * decay**steps)), decay, False)


def tail(age_to_age: np.ndarray, rule: str = DECAY) -> Tail:
    if rule == NONE:
        return Tail(NONE, 1.0, np.nan, False)
    fitted = decay_tail(age_to_age)
    if rule == DECAY:
        return fitted
    if rule == DOUBLE:
        return Tail(DOUBLE, 1.0 + 2.0 * (fitted.factor - 1.0), fitted.decay, fitted.fallback)
    raise ValueError(f"unknown tail rule {rule!r}")
