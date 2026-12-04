"""Overflow probability from quantile forecasts.

The 10th, 50th and 90th percentile forecasts describe a skewed error
distribution. We model it as a split normal: below the median its spread comes
from q50 - q10, above it from q90 - q50. P(overflow) is the chance that the
day's waste exceeds the free space left in the bin.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import norm

Z90 = norm.ppf(0.9)  # 1.2816
MIN_SIGMA_KG = 1.5


def overflow_probability(free_kg, q10, q50, q90):
    free_kg, q10, q50, q90 = (np.asarray(a, dtype=float) for a in (free_kg, q10, q50, q90))
    upper = np.maximum((q90 - q50) / Z90, MIN_SIGMA_KG)
    lower = np.maximum((q50 - q10) / Z90, MIN_SIGMA_KG)
    sigma = np.where(free_kg >= q50, upper, lower)
    return norm.sf((free_kg - q50) / sigma)


def interval(q10, q50, q90):
    """Order-safe 80% interval (quantile models can occasionally cross)."""
    lo = np.minimum(np.minimum(q10, q50), q90)
    hi = np.maximum(np.maximum(q10, q50), q90)
    return np.clip(lo, 0, None), hi


def conformal_offset(lo, hi, y, coverage: float = 0.8) -> float:
    """Split-conformal widening so [lo - q, hi + q] covers `coverage` of validation actuals."""
    scores = np.maximum(np.asarray(lo) - y, np.asarray(y) - np.asarray(hi))
    n = len(scores)
    level = min(1.0, coverage * (n + 1) / n)
    return float(np.quantile(scores, level))


def widen(q10, q90, offset: float):
    """Apply a conformal offset to raw quantile forecasts."""
    return np.clip(np.asarray(q10) - offset, 0, None), np.asarray(q90) + offset


class Calibrator:
    """Maps raw overflow probabilities to calibrated ones ('none', 'platt' or 'isotonic')."""

    def __init__(self, method: str = "none"):
        self.method = method
        self.model = None

    @staticmethod
    def _logit(p):
        p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
        return np.log(p / (1 - p)).reshape(-1, 1)

    def fit(self, raw, outcome):
        if self.method == "platt":
            from sklearn.linear_model import LogisticRegression

            self.model = LogisticRegression(C=1e3).fit(self._logit(raw), outcome)
        elif self.method == "isotonic":
            from sklearn.isotonic import IsotonicRegression

            self.model = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(raw, outcome)
        return self

    def predict(self, raw):
        raw = np.asarray(raw, dtype=float)
        if self.method == "platt":
            return self.model.predict_proba(self._logit(raw))[:, 1]
        if self.method == "isotonic":
            return self.model.predict(raw)
        return raw
