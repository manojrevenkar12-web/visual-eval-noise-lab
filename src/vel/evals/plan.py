"""How many prompts per skill, which prompts humans rate, and where extra human ratings go."""

from __future__ import annotations

import numpy as np
from scipy.stats import norm

from vel import config
from vel.evals import skills
from vel.evals.estimators import Estimate


def prompt_counts(design: dict) -> np.ndarray:
    """Prompts per skill. The benchmark mix by default; product weights with a floor if the design says so."""
    if design.get("allocation") == "product":
        return skills.allocate(int(design["prompts"]), skills.weights("product"), int(design.get("min_prompts", 0)))
    return skills.allocate(int(design["prompts"]), skills.weights("eval"))


def anchor_rows(skill: np.ndarray, per_skill: dict[int, int], taken: np.ndarray | None = None) -> np.ndarray:
    """The next prompts of each skill for humans to rate, skipping rows already rated."""
    taken_set = set() if taken is None else set(int(r) for r in taken)
    rows: list[int] = []
    for k, want in per_skill.items():
        if want <= 0:
            continue
        free = [int(r) for r in np.flatnonzero(skill == k) if int(r) not in taken_set]
        rows.extend(free[:want])
    return np.array(sorted(rows), dtype=int)


def extra_ratings(per_skill: dict[int, Estimate], budget: int, free: dict[int, int]) -> dict[int, int]:
    """Spend extra human-rated prompts where a skill is measured too loosely to catch a guard-sized loss.

    The regression test (decide.decide_platform) holds when est + z_family * se < 0. To catch a loss of one guard
    about four times in five, a skill needs se <= guard / (z_family + 0.84). Each skill's need is the number of
    prompts that would get it there if its spread stays the same; the budget is shared in proportion to need.
    """
    if budget <= 0:
        return {}
    cfg = config.evals()
    guard = float(cfg["guard"])
    k_all = len(per_skill)
    z_family = float(norm.ppf(1 - float(cfg["regression_test"]["family_alpha"]) / max(k_all, 1)))
    target = guard / (z_family + 0.84)
    need: dict[int, float] = {}
    for k, e in per_skill.items():
        if not np.isfinite(e.se) or e.n_human == 0:
            continue
        if e.se > target:
            need[k] = e.n_human * ((e.se / target) ** 2 - 1)
    if not need:
        return {}
    total = sum(need.values())
    scale = min(1.0, budget / total)
    out = {k: int(min(free.get(k, 0), round(v * scale))) for k, v in need.items()}
    return {k: v for k, v in out.items() if v > 0}
