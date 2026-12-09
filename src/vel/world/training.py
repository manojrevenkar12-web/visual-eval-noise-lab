"""Simulated training runs: skills improve along a learning curve; some runs lose a skill or gain a new one."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from vel import config
from vel.lib.rng import stream
from vel.world.world import skills


@dataclass
class Event:
    skill: int
    onset: int
    size: float
    over: int


@dataclass
class TrainingRun:
    split: str
    replicate: int
    index: int
    caps: np.ndarray  # (evals + 1, skills) capability at each checkpoint
    regression: Event | None
    emergence: Event | None


def _ramp(t: np.ndarray, onset: int, over: int) -> np.ndarray:
    return np.clip((t - onset + 1) / over, 0.0, 1.0)


def make_runs(split: str, replicate: int) -> list[TrainingRun]:
    cfg = config.world()
    tr = cfg["training_runs"]
    seed = int(cfg["splits"][split]["seed"])
    k_all = len(skills(split).names)
    t = np.arange(int(tr["evals"]) + 1)
    out = []
    for i in range(int(tr["per_replicate"])):
        rng = stream(seed, "run", replicate, i)
        base = rng.normal(0.0, cfg["quality"]["capability_sd"], k_all)
        gain = rng.uniform(*tr["learning"]["gain"], k_all)
        tau = rng.uniform(*tr["learning"]["tau"], k_all)
        caps = base + gain * (1 - np.exp(-t[:, None] / tau))
        reg = emer = None
        if rng.random() < tr["regression"]["share"]:
            r = tr["regression"]
            reg = Event(
                int(rng.integers(k_all)),
                int(rng.integers(r["onset"][0], r["onset"][1] + 1)),
                float(rng.uniform(*r["drop"])),
                int(r["over"]),
            )
            caps[:, reg.skill] -= reg.size * _ramp(t, reg.onset, reg.over)
        if rng.random() < tr["emergence"]["share"]:
            e = tr["emergence"]
            choices = [k for k in range(k_all) if reg is None or k != reg.skill]
            emer = Event(
                int(rng.choice(choices)),
                int(rng.integers(e["onset"][0], e["onset"][1] + 1)),
                float(rng.uniform(*e["jump"])),
                int(e["over"]),
            )
            caps[:, emer.skill] += emer.size * _ramp(t, emer.onset, emer.over)
        out.append(TrainingRun(split, replicate, i, caps, reg, emer))
    return out
