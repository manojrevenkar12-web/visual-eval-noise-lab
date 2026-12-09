import numpy as np

from vel.evals import plan, skills
from vel.evals.estimators import Estimate


def test_allocate_respects_total_and_floor():
    c = skills.allocate(3000, skills.weights("product"), 150)
    assert c.sum() == 3000 and c.min() >= 150
    assert skills.allocate(100, skills.weights("eval")).sum() == 100


def test_anchor_rows_take_the_next_unrated_prompts():
    skill = np.array([0, 1, 0, 1, 0, 1])
    first = plan.anchor_rows(skill, {0: 2})
    assert first.tolist() == [0, 2]
    assert plan.anchor_rows(skill, {0: 2}, taken=first).tolist() == [4]


def test_extra_ratings_go_where_intervals_are_wide():
    per = {0: Estimate(0.0, 0.002, n_human=40), 1: Estimate(0.0, 0.03, n_human=40), 2: Estimate(0.0, 0.02, n_human=40)}
    extra = plan.extra_ratings(per, 100, {0: 500, 1: 500, 2: 500})
    assert 0 not in extra and extra[1] > extra[2] > 0 and sum(extra.values()) <= 100
    assert plan.extra_ratings(per, 0, {}) == {}
