import numpy as np

from vel import config
from vel.evals import skills
from vel.evals.decide import decide_arena, decide_judge_ci, decide_platform
from vel.evals.observations import PairedScores, Ratings


def _world(deltas, judge_sees, n=300, seeds=4, n_h=80, seed=0):
    """Synthetic observations: per-skill true deltas, a judge that sees some skills, humans that see all."""
    rng = np.random.default_rng(seed)
    k_all = len(skills.names())
    skill = np.repeat(np.arange(k_all), n)
    q = rng.normal(0.5, 0.15, (skill.size, seeds))
    qb = q + np.asarray(deltas)[skill][:, None] + rng.normal(0, 0.05, q.shape)
    sees = np.asarray(judge_sees)[skill][:, None]
    ja = sees * q + rng.normal(0, 0.03, q.shape)
    jb = sees * qb + rng.normal(0, 0.03, q.shape)
    rows = np.concatenate([np.flatnonzero(skill == k)[:n_h] for k in range(k_all)])
    ya = q[rows, 0] + rng.normal(0, 0.05, rows.size)
    yb = qb[rows, 0] + rng.normal(0, 0.05, rows.size)
    return PairedScores(skill, ja, jb), Ratings(rows, ya, yb)


def test_platform_ships_a_clear_gain():
    k = len(skills.names())
    judge, ratings = _world([0.04] * k, [0.9] * k)
    d = decide_platform(judge, ratings, config.design("platform"))
    assert d.ship and d.lo > 0


def test_platform_holds_a_loss_the_judge_cannot_see():
    names = skills.names()
    deltas = [0.04] * len(names)
    sees = [0.9] * len(names)
    i = names.index("text_rendering")
    deltas[i], sees[i] = -0.08, 0.0
    judge, ratings = _world(deltas, sees)
    d = decide_platform(judge, ratings, config.design("platform"))
    assert not d.ship and "text_rendering" in d.regressed and "text_rendering" in d.blind
    blind_judge = decide_judge_ci(judge)
    assert blind_judge.ship, "a judge that cannot see the loss ships it"


def test_arena_rule_and_reason():
    d = decide_arena(np.array([True] * 520 + [False] * 480))
    assert d.ship and "52.0%" in d.reason
