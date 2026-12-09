"""Watching a training run from an independent standpoint.

Each eval compares the newest checkpoint with the one `lag` evals before it, on the same prompts and seeds, so a
loss shows up as a run of negative changes for as long as the older checkpoint still had the skill. A one-sided
CUSUM per skill and direction turns those changes into alarms with a known false-alarm rate.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from vel.evals.estimators import mean_se
from vel.evals.observations import PairedScores, Ratings


@dataclass
class Cusum:
    """Two one-sided CUSUMs. The upward side is measured against the skill's own recent trend, because every skill
    improves while training goes well; only a jump beyond that trend is an emerging capability."""

    k: float
    h: float
    trend_window: int = 4
    down: float = 0.0
    up: float = 0.0
    history: list[float] = field(default_factory=list)

    def update(self, z: float) -> tuple[bool, bool]:
        """Feed one standardised change; returns (alarm_down, alarm_up) and resets a side that alarmed."""
        if not np.isfinite(z):
            return False, False
        recent = self.history[-self.trend_window :]
        trend = float(np.median(recent)) if len(recent) >= 2 else float("inf")
        self.history.append(z)
        self.down = max(0.0, self.down - z - self.k)
        if np.isfinite(trend):
            self.up = max(0.0, self.up + (z - max(trend, 0.0)) - self.k)
        a_down, a_up = self.down > self.h, self.up > self.h
        if a_down:
            self.down = 0.0
        if a_up:
            self.up = 0.0
        return a_down, a_up


def skill_changes(judge: PairedScores, n_skills: int) -> np.ndarray:
    """Standardised change per skill from judge scores (mean difference over its standard error)."""
    diff = judge.prompt_diff()
    z = np.full(n_skills, np.nan)
    for k in range(n_skills):
        e = mean_se(diff[judge.skill == k])
        if np.isfinite(e.se) and e.se > 0:
            z[k] = e.est / e.se
    return z


def human_change(ratings: Ratings) -> float:
    e = mean_se(ratings.diff)
    return float(e.est / e.se) if np.isfinite(e.se) and e.se > 0 else float("nan")


def aggregate_change(judge: PairedScores, weights: np.ndarray) -> float:
    diff = judge.prompt_diff()
    est, var = 0.0, 0.0
    for k, w in enumerate(weights):
        e = mean_se(diff[judge.skill == k])
        if np.isfinite(e.se):
            est += w * e.est
            var += (w * e.se) ** 2
    return float(est / np.sqrt(var)) if var > 0 else float("nan")


@dataclass
class Alarm:
    eval: int
    skill: str
    direction: str  # "down" or "up"
    source: str  # "judge", "human" or "aggregate"


@dataclass
class MonitorLog:
    alarms: list[Alarm] = field(default_factory=list)
    z: list[dict[str, float]] = field(default_factory=list)
