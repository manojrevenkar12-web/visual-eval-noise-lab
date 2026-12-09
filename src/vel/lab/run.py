"""One comparison: every design evaluates the same two checkpoints and decides ship or hold; the truth scores it."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from vel import config
from vel.evals import plan
from vel.evals.decide import (
    Decision,
    decide_arena,
    decide_auto,
    decide_judge_ci,
    decide_judge_mean,
    decide_platform,
    skill_estimates,
)
from vel.evals.observations import PairedScores, Ratings
from vel.evals.skills import names as skill_names
from vel.world.instruments import Bench
from vel.world.world import Comparison, skills


@dataclass
class Row:
    design: str
    ship: bool
    reason: str
    cost_eur: float
    human_ratings: int
    estimate: float | None
    lo: float | None
    hi: float | None
    blind: list[str] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)
    skills: list[dict] = field(default_factory=list)


def _counts_eval(total: int) -> np.ndarray:
    return plan.prompt_counts({"prompts": total})


def _cost(
    bench: Bench,
    skill: np.ndarray,
    seeds: int,
    judge: bool = False,
    clip: bool = False,
    ratings: int = 0,
    votes: int = 0,
) -> float:
    c = config.world()["costs_eur"]
    gen = bench.generation_cost(skill, seeds)
    calls = skill.size * seeds * 2
    return float(
        gen
        + (c["judge_call"] * calls if judge else 0.0)
        + (0.0005 * calls if clip else 0.0)
        + c["rubric_rating"] * ratings
        + c["arena_vote"] * votes
    )


def _platform(bench: Bench, d: dict, name: str) -> tuple[Decision, float, int]:
    counts = plan.prompt_counts(d)
    tag = f"main-{'paired' if d['paired'] else 'free'}-{d.get('allocation', 'eval')}"
    skill = bench.prompt_skills(counts, tag)
    s = bench.sample(skill, int(d["seeds"]), bool(d["paired"]), tag)
    ja, jb = bench.judge(s, tag)
    judge = PairedScores(skill, ja, jb)
    ratings = Ratings.empty()
    per_anchor = int(d.get("anchor_per_skill", 0))
    if per_anchor > 0:
        rows = plan.anchor_rows(skill, {k: per_anchor for k in range(len(counts))})
        ya, yb = bench.rubric(s, rows, 0, tag + "-stage1")
        ratings = Ratings(rows, ya, yb)
        budget = int(d.get("adaptive_prompts", 0))
        if budget > 0:
            per = skill_estimates(judge, ratings)
            free = {
                k: int((skill == k).sum()) - int(np.isin(ratings.rows, np.flatnonzero(skill == k)).sum())
                for k in range(len(counts))
            }
            extra = plan.extra_ratings(per, budget, free)
            if extra:
                rows2 = plan.anchor_rows(skill, extra, taken=ratings.rows)
                ya2, yb2 = bench.rubric(s, rows2, 0, tag + "-stage2")
                ratings = ratings.merge(Ratings(rows2, ya2, yb2))
    dec = decide_platform(judge, ratings, d)
    n_ratings = 2 * ratings.rows.size
    return dec, _cost(bench, skill, int(d["seeds"]), judge=True, ratings=n_ratings), n_ratings


def run_comparison(comp: Comparison, designs: list[str]) -> dict[str, Row]:
    truth = comp.truth()
    bench = Bench(comp.split, ("cmp", comp.replicate, comp.index), comp.base, comp.candidate)
    out: dict[str, Row] = {}
    for name in designs:
        d = config.design(name)
        kind = d["kind"]
        ratings = 0
        if kind == "oracle":
            dec, cost = Decision(truth.ship, "true quality"), 0.0
        elif kind == "auto":
            skill = bench.prompt_skills(_counts_eval(int(d["prompts"])), "auto")
            s = bench.sample(skill, 1, False, "auto")
            ca, cb = bench.clip(s, "auto")
            fa, fb = bench.fid(skill.size, "auto")
            dec, cost = decide_auto(PairedScores(skill, ca, cb), fa, fb), _cost(bench, skill, 1, clip=True)
        elif kind == "arena":
            skill = bench.prompt_skills(_counts_eval(int(d["votes"])), "arena")
            s = bench.sample(skill, 1, False, "arena")
            dec = decide_arena(bench.arena(s, "arena"))
            cost = _cost(bench, skill, 1, votes=int(d["votes"]))
        elif kind == "judge_mean":
            skill = bench.prompt_skills(_counts_eval(int(d["prompts"])), "judge1")
            s = bench.sample(skill, int(d["seeds"]), bool(d["paired"]), "judge1")
            ja, jb = bench.judge(s, "judge1")
            dec, cost = decide_judge_mean(PairedScores(skill, ja, jb)), _cost(bench, skill, int(d["seeds"]), True)
        elif kind == "judge_ci":
            tag = "main-paired-eval"
            skill = bench.prompt_skills(_counts_eval(int(d["prompts"])), tag)
            s = bench.sample(skill, int(d["seeds"]), bool(d["paired"]), tag)
            ja, jb = bench.judge(s, tag)
            dec, cost = decide_judge_ci(PairedScores(skill, ja, jb)), _cost(bench, skill, int(d["seeds"]), True)
        elif kind == "platform":
            dec, cost, ratings = _platform(bench, d, name)
        else:
            raise ValueError(f"unknown design kind {kind}")
        out[name] = Row(
            name,
            bool(dec.ship),
            dec.reason,
            cost,
            ratings,
            dec.estimate,
            dec.lo,
            dec.hi,
            dec.blind,
            dec.unresolved,
            [r.as_dict() for r in dec.skills],
        )
    return out


def truly_blind(split: str) -> list[str]:
    sk = skills(split)
    return [n for n, b in zip(sk.names, sk.blind, strict=True) if b]


def assert_same_skills() -> None:
    """The lab's skill list and the world's must agree, or estimates would be attached to the wrong skill."""
    if tuple(skill_names()) != skills("dev").names:
        raise RuntimeError("configs/evals.yml and configs/world.yml list different skills")
