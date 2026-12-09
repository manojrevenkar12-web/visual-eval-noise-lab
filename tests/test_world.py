import numpy as np

from vel import config
from vel.world.instruments import Bench
from vel.world.training import make_runs
from vel.world.world import expected_quality, make_comparisons, skills


def test_expected_quality_matches_sampling():
    cap = np.array([0.3] * 10)
    b = Bench("dev", ("t",), cap, cap + 0.2)
    s = b.sample(np.repeat(np.arange(10), 4000), 1, False, "mc")
    assert abs(s.qa.mean() - expected_quality(cap).mean()) < 0.01
    assert abs((s.qb - s.qa).mean() - (expected_quality(cap + 0.2) - expected_quality(cap)).mean()) < 0.01


def test_shared_seeds_cancel_generation_noise():
    cap = np.zeros(10)
    b = Bench("dev", ("t",), cap, cap + 0.1)
    skill = np.repeat(np.arange(10), 300)
    paired = b.sample(skill, 1, True, "p")
    free = b.sample(skill, 1, False, "f")
    assert (paired.qb - paired.qa).std() < 0.7 * (free.qb - free.qa).std()


def test_same_tag_same_luck():
    cap = np.zeros(10)
    one = Bench("dev", ("x",), cap, cap).sample(np.arange(10), 2, True, "tag")
    two = Bench("dev", ("x",), cap, cap).sample(np.arange(10), 2, True, "tag")
    assert np.array_equal(one.qa, two.qa)


def test_comparisons_follow_the_configured_mix_and_truth_is_consistent():
    comps = make_comparisons("dev", 0)
    assert len(comps) == config.world()["comparisons"]["per_replicate"]
    kinds = {c.kind for c in comps}
    assert kinds == set(config.world()["comparisons"]["kinds"])
    for c in comps:
        t = c.truth()
        if c.kind == "hidden_regression":
            assert not t.ship and t.worst_delta < -config.world()["truth"]["guard"]
        if c.kind == "no_change":
            assert not t.ship and abs(t.delta_utility) < 1e-12


def test_heldout_judge_is_blind_to_different_skills():
    dev, held = skills("dev"), skills("heldout")
    assert set(np.array(dev.names)[dev.blind]) != set(np.array(held.names)[held.blind])


def test_training_runs_have_events_where_configured():
    runs = make_runs("dev", 0)
    assert any(r.regression for r in runs) and any(r.emergence for r in runs)
    r = next(r for r in runs if r.regression)
    k, t0 = r.regression.skill, r.regression.onset
    assert r.caps[t0 + r.regression.over, k] < r.caps[t0 - 1, k]
