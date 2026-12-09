"""Estimators with honest error bars.

ppi_mean is prediction-powered inference (PPI++, Angelopoulos et al. 2023): a small set of human ratings and a
large set of judge scores give an estimate that is unbiased for the human scale whatever the judge's errors.
The judge only shrinks the interval, by as much as it agrees with the humans.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

from vel import config


def z_value(alpha: float | None = None) -> float:
    a = float(config.evals()["alpha"] if alpha is None else alpha)
    return float(norm.ppf(1 - a / 2))


@dataclass(frozen=True)
class Estimate:
    est: float
    se: float
    n_human: int = 0
    n_judge: int = 0
    corr: float = float("nan")  # judge-human agreement on the anchor (differences)
    weight_on_judge: float = 0.0  # PPI lambda

    def interval(self, z: float) -> tuple[float, float]:
        return self.est - z * self.se, self.est + z * self.se


def mean_se(x: np.ndarray) -> Estimate:
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return Estimate(float("nan"), float("inf"))
    se = float(x.std(ddof=1) / np.sqrt(x.size)) if x.size > 1 else float("inf")
    return Estimate(float(x.mean()), se, n_judge=int(x.size))


def ppi_mean(h: np.ndarray, j_anchor: np.ndarray, j_rest: np.ndarray) -> Estimate:
    """Mean of the human-scale difference, using judge differences on the anchor and on the rest."""
    h, ja, jr = (np.asarray(v, dtype=float) for v in (h, j_anchor, j_rest))
    n, big = h.size, jr.size
    if n < 3:
        return Estimate(float("nan"), float("inf"), n_human=n, n_judge=big)
    corr = float(np.corrcoef(h, ja)[0, 1]) if ja.std() > 0 and h.std() > 0 else 0.0
    if big < 2:
        e = mean_se(h)
        return Estimate(e.est, e.se, n, 0, corr, 0.0)
    cov = float(np.cov(h, ja, ddof=1)[0, 1])
    var_a, var_r = float(ja.var(ddof=1)), float(jr.var(ddof=1))
    lam = (cov / n) / (var_a / n + var_r / big) if (var_a > 0 and var_r > 0) else 0.0
    est = float(h.mean() + lam * (jr.mean() - ja.mean()))
    var = float(np.var(h - lam * ja, ddof=1) / n + lam**2 * var_r / big)
    return Estimate(est, float(np.sqrt(var)), n, big, corr, float(lam))


def combine(estimates: list[Estimate], weights: np.ndarray) -> Estimate:
    """Weighted sum of independent per-skill estimates."""
    w = np.asarray(weights, dtype=float)
    est = float(sum(wi * e.est for wi, e in zip(w, estimates, strict=True)))
    se = float(np.sqrt(sum((wi * e.se) ** 2 for wi, e in zip(w, estimates, strict=True))))
    return Estimate(est, se, sum(e.n_human for e in estimates), sum(e.n_judge for e in estimates))


def wilson(k: int, n: int, z: float) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return float(c - h), float(c + h)
