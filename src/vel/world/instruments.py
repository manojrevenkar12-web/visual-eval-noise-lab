"""Generate samples for two checkpoints and read them with each instrument.

What leaves this module is only what an instrument would return in a real lab: judge scores, human ratings,
arena votes, embedding-similarity scores and a distribution distance. True quality stays here.
Random draws are keyed by (purpose, tag), so designs that ask for the same thing see the same luck.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

from vel import config
from vel.lib.rng import stream
from vel.world.world import SkillTable, skills


@dataclass(frozen=True)
class Samples:
    """Samples of two checkpoints on the same prompts; arrays are (prompts, seeds)."""

    skill: np.ndarray
    qa: np.ndarray
    qb: np.ndarray
    aa: np.ndarray
    ab: np.ndarray

    @property
    def prompts(self) -> int:
        return int(self.skill.size)

    @property
    def seeds(self) -> int:
        return int(self.qa.shape[1])


class Bench:
    """Everything a lab can do with two checkpoints of one comparison."""

    def __init__(self, split: str, key: tuple, cap_a: np.ndarray, cap_b: np.ndarray, rho: float | None = None):
        self.split = split
        self.key = key
        self.seed = int(config.world()["splits"][split]["seed"])
        self.cap_a = np.asarray(cap_a, dtype=float)
        self.cap_b = np.asarray(cap_b, dtype=float)
        self.sk: SkillTable = skills(split)
        q = config.world()["quality"]
        self.q = q
        self.rho = float(q["seed_correlation"] if rho is None else rho)
        self.inst = config.world()["instruments"]
        self.aes = self.sk.index("aesthetics")

    def _rng(self, *keys: object) -> np.random.Generator:
        return stream(self.seed, *self.key, *keys)

    def prompt_skills(self, counts: np.ndarray, tag: str) -> np.ndarray:
        """Skill index of each prompt, in a shuffled order, for the requested count per skill."""
        skill = np.repeat(np.arange(len(counts)), np.asarray(counts, dtype=int))
        self._rng("order", tag).shuffle(skill)
        return skill

    def sample(self, skill: np.ndarray, seeds: int, paired: bool, tag: str) -> Samples:
        p = skill.size
        rng = self._rng("samples", tag)
        diff = rng.normal(0.0, self.q["difficulty_sd"], p)
        ea = rng.normal(size=(p, seeds))
        eta = rng.normal(size=(p, seeds))
        eb = self.rho * ea + np.sqrt(1 - self.rho**2) * eta if paired else rng.normal(size=(p, seeds))
        fa = rng.normal(size=(p, seeds))
        feta = rng.normal(size=(p, seeds))
        fb = self.rho * fa + np.sqrt(1 - self.rho**2) * feta if paired else rng.normal(size=(p, seeds))
        sd, asd = self.q["seed_sd"], self.q["aesthetic_seed_sd"]
        za = self.cap_a[skill][:, None] - diff[:, None] + sd * ea
        zb = self.cap_b[skill][:, None] - diff[:, None] + sd * eb
        aa = norm.cdf(self.cap_a[self.aes] + asd * fa)
        ab = norm.cdf(self.cap_b[self.aes] + asd * fb)
        return Samples(skill, norm.cdf(za), norm.cdf(zb), aa, ab)

    # --- instruments -------------------------------------------------------------------------------------

    def judge(self, s: Samples, tag: str) -> tuple[np.ndarray, np.ndarray]:
        """A VLM judge scores each sample on its prompt's question. It sees part of the quality and likes beauty."""
        j = self.inst["judge"]
        rng = self._rng("judge", tag)
        b = self.sk.judge_sensitivity[s.skill][:, None]
        ja = b * s.qa + j["halo"] * s.aa + rng.normal(0, j["noise"], s.qa.shape)
        jb = b * s.qb + j["halo"] * s.ab + rng.normal(0, j["noise"], s.qb.shape)
        return ja, jb

    def clip(self, s: Samples, tag: str) -> tuple[np.ndarray, np.ndarray]:
        c = self.inst["clip"]
        rng = self._rng("clip", tag)
        b = self.sk.clip_sensitivity[s.skill][:, None]
        return (
            b * s.qa + c["halo"] * s.aa + rng.normal(0, c["noise"], s.qa.shape),
            b * s.qb + c["halo"] * s.ab + rng.normal(0, c["noise"], s.qb.shape),
        )

    def rubric(self, s: Samples, rows: np.ndarray, seed: int, tag: str) -> tuple[np.ndarray, np.ndarray]:
        """A human answers the prompt's rubric question about one sample of each checkpoint (one rater each)."""
        r = self.inst["rubric"]
        rng = self._rng("rubric", tag)
        n = rows.size
        bias_a, bias_b = rng.normal(0, r["rater_bias_sd"], n), rng.normal(0, r["rater_bias_sd"], n)
        ya = s.qa[rows, seed] + r["halo"] * (s.aa[rows, seed] - 0.5) + bias_a + rng.normal(0, r["noise"], n)
        yb = s.qb[rows, seed] + r["halo"] * (s.ab[rows, seed] - 0.5) + bias_b + rng.normal(0, r["noise"], n)
        return ya, yb

    def arena(self, s: Samples, tag: str) -> np.ndarray:
        """A human picks the better of the two samples (seed 0), shown in random order. True when B wins."""
        a = self.inst["arena"]
        rng = self._rng("arena", tag)
        n = s.prompts
        side = rng.choice([-1.0, 1.0], n)  # +1: B shown on the left
        perceived = (s.qb[:, 0] - s.qa[:, 0]) + a["halo"] * (s.ab[:, 0] - s.aa[:, 0]) + a["position_bias"] * side
        wins = rng.random(n) < norm.cdf(perceived / a["noise"])
        lazy = rng.random(n) < a["attention_fail"]
        return np.where(lazy, rng.random(n) < 0.5, wins)

    def fid(self, n: int, tag: str) -> tuple[float, float]:
        """A distribution distance to a reference set; lower is better, biased upward for small sets."""
        f = self.inst["fid"]
        rng = self._rng("fid", tag)
        from vel.world.world import expected_quality

        def one(cap: np.ndarray) -> float:
            qa = expected_quality(cap)
            core = (
                10
                + 30 * f["aesthetics"] * (1 - qa[self.aes])
                + 30 * f["photorealism"] * (1 - qa[self.sk.index("photorealism")])
            )
            return float(core + f["sample_bias"] / np.sqrt(max(n, 1)) + rng.normal(0, f["noise"]))

        return one(self.cap_a), one(self.cap_b)

    def generation_cost(self, skill: np.ndarray, seeds: int) -> float:
        c = config.world()["costs_eur"]
        video = self.sk.video[skill]
        per = np.where(video, c["video_sample"], c["image_sample"])
        return float(per.sum() * seeds * 2)
