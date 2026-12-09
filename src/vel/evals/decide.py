"""Ship-or-hold decisions, one rule per design in configs/evals.yml.

Code decides. Every rule returns its reason in words, so a project lead can see why a checkpoint was held.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.stats import norm

from vel import config
from vel.evals import skills
from vel.evals.estimators import Estimate, combine, mean_se, ppi_mean, wilson, z_value
from vel.evals.observations import PairedScores, Ratings


@dataclass
class SkillResult:
    skill: str
    est: float
    lo: float
    hi: float
    n_human: int
    n_prompts: int
    corr: float
    judge_blind: bool
    scale: str  # "human" (rubric points) or "judge" (judge units)

    def as_dict(self) -> dict:
        return {k: (round(v, 5) if isinstance(v, float) and np.isfinite(v) else v) for k, v in self.__dict__.items()}


@dataclass
class Decision:
    ship: bool
    reason: str
    estimate: float | None = None
    lo: float | None = None
    hi: float | None = None
    skills: list[SkillResult] = field(default_factory=list)
    blind: list[str] = field(default_factory=list)  # skills the judge cannot see, found from the anchor
    unresolved: list[str] = field(default_factory=list)  # skills measured too loosely to see a guard-sized loss
    regressed: list[str] = field(default_factory=list)  # skills with evidence of a material loss


def decide_auto(clip: PairedScores, fid_a: float, fid_b: float) -> Decision:
    d = float(clip.prompt_diff().mean())
    ship = d > 0 and fid_b < fid_a
    return Decision(ship, f"CLIP {d:+.4f}, FID {fid_a:.2f} -> {fid_b:.2f}", estimate=d)


def decide_arena(b_wins: np.ndarray) -> Decision:
    k, n = int(b_wins.sum()), int(b_wins.size)
    rate = k / max(n, 1)
    lo, hi = wilson(k, n, z_value())
    return Decision(rate > 0.5, f"candidate preferred in {100 * rate:.1f}% of {n} votes", rate, lo, hi)


def decide_judge_mean(judge: PairedScores) -> Decision:
    d = float((judge.b - judge.a).mean())
    return Decision(d > 0, f"judge mean {d:+.4f}", estimate=d)


def _per_skill_judge(judge: PairedScores) -> list[Estimate]:
    diff = judge.prompt_diff()
    return [mean_se(diff[judge.skill == k]) for k in range(len(skills.names()))]


def decide_judge_ci(judge: PairedScores) -> Decision:
    z = z_value()
    per = _per_skill_judge(judge)
    w = skills.weights("eval")
    tot = combine(per, w)
    lo, hi = tot.interval(z)
    return Decision(lo > 0, f"judge {tot.est:+.4f} [{lo:+.4f}, {hi:+.4f}]", tot.est, lo, hi)


def skill_estimates(judge: PairedScores, ratings: Ratings) -> dict[int, Estimate]:
    """Per skill: PPI on the human scale where humans rated enough prompts, else the judge alone."""
    diff = judge.prompt_diff()
    seed0 = judge.b[:, 0] - judge.a[:, 0]
    rated = set(int(r) for r in ratings.rows)
    out: dict[int, Estimate] = {}
    for k in range(len(skills.names())):
        rows = np.flatnonzero(judge.skill == k)
        mine = np.isin(ratings.rows, rows)
        if mine.sum() >= 3:
            anchor = ratings.rows[mine]
            rest = np.array([r for r in rows if int(r) not in rated], dtype=int)
            out[k] = ppi_mean(ratings.diff[mine], seed0[anchor], diff[rest])
        else:
            out[k] = mean_se(diff[rows])
    return out


def decide_platform(judge: PairedScores, ratings: Ratings, design: dict) -> Decision:
    """Ship when the product-weighted gain is shown and no skill shows evidence of a material regression.

    A skill is held on only if its estimate is below a share of the guard and its upper bound, corrected for testing
    every skill at once, is below zero. A skill whose interval is wider than the guard is reported as unresolved:
    the eval cannot see a guard-sized loss there, and the project lead is told so instead of being told it is fine.
    """
    cfg = config.evals()
    z, guard = z_value(), float(cfg["guard"])
    blind_cfg, test = cfg["blind"], cfg["regression_test"]
    names = skills.names()
    z_family = float(norm.ppf(1 - float(test["family_alpha"]) / len(names)))
    per = skill_estimates(judge, ratings)
    w = skills.weights(design.get("weights", "product"))
    tot = combine([per[k] for k in range(len(names))], w)
    lo, hi = tot.interval(z)
    results, blind, unresolved, regressed = [], [], [], []
    for k, name in enumerate(names):
        e = per[k]
        klo, khi = e.interval(z)
        is_blind = e.n_human >= int(blind_cfg["min_anchor"]) and (
            not np.isfinite(e.corr) or e.corr < float(blind_cfg["min_correlation"])
        )
        if is_blind:
            blind.append(name)
        results.append(
            SkillResult(
                name,
                e.est,
                klo,
                khi,
                e.n_human,
                int((judge.skill == k).sum()),
                e.corr,
                is_blind,
                "human" if e.n_human >= 3 else "judge",
            )
        )
        if z * e.se > guard:
            unresolved.append(name)
        if design.get("guard", True) and e.est < -float(test["material"]) * guard and e.est + z_family * e.se < 0:
            regressed.append(name)
    if lo <= 0 or regressed:
        parts = []
        if regressed:
            parts.append("regression on " + ", ".join(regressed))
        if lo <= 0:
            parts.append(f"overall gain not shown: {tot.est:+.4f} [{lo:+.4f}, {hi:+.4f}]")
        ship, reason = False, "; ".join(parts)
    else:
        ship, reason = True, f"gain {tot.est:+.4f} [{lo:+.4f}, {hi:+.4f}]"
        if unresolved:
            reason += "; too loosely measured to see a guard-sized loss: " + ", ".join(unresolved)
    return Decision(ship, reason, tot.est, lo, hi, results, blind, unresolved, regressed)
