"""The simulated world: checkpoints whose true quality on every skill is known.

A sample's quality on its skill is Phi(capability - prompt difficulty + seed noise). Two nearby checkpoints
run with the same seed produce correlated samples, as diffusion and flow models do from the same initial noise.
The true expected quality of a checkpoint on a skill has a closed form, so the truth needs no sampling.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.stats import norm

from vel import config
from vel.lib.rng import stream


@dataclass(frozen=True)
class SkillTable:
    names: tuple[str, ...]
    product_weight: np.ndarray
    eval_share: np.ndarray
    judge_sensitivity: np.ndarray
    clip_sensitivity: np.ndarray
    video: np.ndarray

    def index(self, name: str) -> int:
        return self.names.index(name)

    @property
    def blind(self) -> np.ndarray:
        return self.judge_sensitivity < float(config.world()["blind_below"])


def skills(split: str = "dev") -> SkillTable:
    cfg = config.world()
    s = cfg["skills"]
    names = tuple(s)
    judge = np.array([s[n]["judge_sensitivity"] for n in names], dtype=float)
    for name, value in (cfg["splits"][split].get("judge_shift") or {}).items():
        judge[names.index(name)] = float(value)
    return SkillTable(
        names=names,
        product_weight=np.array([s[n]["product_weight"] for n in names], dtype=float),
        eval_share=np.array([s[n]["eval_share"] for n in names], dtype=float),
        judge_sensitivity=judge,
        clip_sensitivity=np.array([s[n]["clip_sensitivity"] for n in names], dtype=float),
        video=np.array([s[n]["modality"] == "video" for n in names]),
    )


def _scale() -> float:
    q = config.world()["quality"]
    return float(np.sqrt(1.0 + q["difficulty_sd"] ** 2 + q["seed_sd"] ** 2))


def expected_quality(capability: np.ndarray) -> np.ndarray:
    """E[Phi(c - d + s)] over prompt difficulty and seed noise, per skill."""
    return norm.cdf(np.asarray(capability) / _scale())


@dataclass(frozen=True)
class Truth:
    delta_quality: np.ndarray  # per skill, candidate minus baseline (0..1 quality points)
    delta_utility: float  # product-weighted
    ship: bool
    worst_skill: str
    worst_delta: float


@dataclass
class Comparison:
    split: str
    replicate: int
    index: int
    kind: str
    base: np.ndarray
    delta: np.ndarray
    meta: dict = field(default_factory=dict)

    @property
    def candidate(self) -> np.ndarray:
        return self.base + self.delta

    def truth(self) -> Truth:
        cfg = config.world()["truth"]
        sk = skills(self.split)
        dq = expected_quality(self.candidate) - expected_quality(self.base)
        du = float(sk.product_weight @ dq)
        worst = int(np.argmin(dq))
        ship = du > float(cfg["ship_margin"]) and float(dq.min()) > -float(cfg["guard"])
        return Truth(dq, du, ship, sk.names[worst], float(dq[worst]))


def _kind_order(rng: np.random.Generator, n: int) -> list[str]:
    kinds = config.world()["comparisons"]["kinds"]
    names = list(kinds)
    shares = np.array([kinds[k]["share"] for k in names], dtype=float)
    counts = np.floor(shares / shares.sum() * n).astype(int)
    counts[0] += n - counts.sum()
    out = [k for k, c in zip(names, counts, strict=True) for _ in range(c)]
    rng.shuffle(out)
    return out


def make_comparisons(split: str, replicate: int) -> list[Comparison]:
    cfg = config.world()
    seed = int(cfg["splits"][split]["seed"])
    sk = skills(split)
    k_all = len(sk.names)
    n = int(cfg["comparisons"]["per_replicate"])
    kinds = cfg["comparisons"]["kinds"]
    order = _kind_order(stream(seed, "kinds", replicate), n)
    out = []
    for i, kind in enumerate(order):
        rng = stream(seed, "comparison", replicate, i)
        base = rng.normal(0.0, cfg["quality"]["capability_sd"], k_all)
        delta = np.zeros(k_all)
        meta: dict = {}
        spec = kinds[kind]
        if kind in ("broad_win", "small_win"):
            m = int(rng.integers(spec["skills"][0], spec["skills"][1] + 1))
            pick = rng.choice(k_all, size=m, replace=False)
            delta[pick] = rng.uniform(*spec["delta"], size=m)
        elif kind == "aesthetic_tradeoff":
            for name, (lo, hi) in spec["up"].items():
                delta[sk.index(name)] = rng.uniform(lo, hi)
            others = [j for j in range(k_all) if sk.names[j] not in spec["up"]]
            hurt = int(rng.choice(others))
            delta[hurt] = -rng.uniform(*spec["down"])
            meta["hurt"] = sk.names[hurt]
        elif kind == "hidden_regression":
            m = int(rng.integers(spec["up_skills"][0], spec["up_skills"][1] + 1))
            up = rng.choice(k_all, size=m, replace=False)
            delta[up] = rng.uniform(*spec["up"], size=m)
            rest = [j for j in range(k_all) if j not in set(up.tolist())]
            hurt = int(rng.choice(rest))
            delta[hurt] = -rng.uniform(*spec["down"])
            meta["hurt"] = sk.names[hurt]
        out.append(Comparison(split, replicate, i, kind, base, delta, meta))
    return out
