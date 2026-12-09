"""The skills the lab evaluates and how it weights them (product traffic, benchmark coverage)."""

from __future__ import annotations

import numpy as np

from vel import config


def names() -> tuple[str, ...]:
    return tuple(config.evals()["skills"])


def weights(kind: str) -> np.ndarray:
    s = config.evals()["skills"]
    key = {"product": "product_weight", "eval": "eval_share"}[kind]
    w = np.array([s[n][key] for n in names()], dtype=float)
    return w / w.sum()


def allocate(total: int, shares: np.ndarray, minimum: int = 0) -> np.ndarray:
    """Integer counts per skill that sum to total, proportional to shares, each at least minimum."""
    k = len(shares)
    base = np.full(k, minimum, dtype=int)
    rest = total - base.sum()
    if rest < 0:
        raise ValueError("total is smaller than the per-skill minimum")
    raw = shares / shares.sum() * rest
    counts = np.floor(raw).astype(int)
    order = np.argsort(-(raw - counts))
    counts[order[: rest - counts.sum()]] += 1
    return base + counts
