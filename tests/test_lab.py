import pytest

from vel.lab.claims import evaluate
from vel.lab.monitor_run import run_monitor
from vel.lab.readme import render
from vel.lab.run import run_comparison
from vel.world.training import make_runs
from vel.world.world import make_comparisons


def test_one_replicate_end_to_end():
    comps = make_comparisons("dev", 1)[:40]
    designs = ["arena", "judge_ci", "platform", "oracle"]
    harm = dict.fromkeys(designs, 0)
    right = dict.fromkeys(designs, 0)
    for c in comps:
        t = c.truth()
        res = run_comparison(c, designs)
        for d in designs:
            right[d] += res[d].ship == t.ship
            harm[d] += res[d].ship and t.worst_delta < -0.03
    assert right["oracle"] == len(comps)
    assert harm["platform"] <= harm["arena"] and right["platform"] >= right["arena"]


def test_monitor_scores_a_run():
    run = next(r for r in make_runs("dev", 0) if r.regression)
    res = run_monitor(run, ["skill_cusum_judge", "platform"])
    for d in res.values():
        assert d["regression"]["skill"] and d["evals"] > 0 and d["cost_eur"] > 0


def _results():
    return {
        "designs": [{"name": "platform", "x": 3.0}, {"name": "arena", "x": 10.0}],
        "comparisons": {"arena": {"right": {"lo": 0.3}}},
        "monitor": {"designs": [{"name": "platform", "detection": {"mean": 0.8}}]},
    }


def test_claims_support_sums_and_products():
    claims = [
        {"id": "a", "text": "", "check": "design.arena.x >= design.platform.x * 3"},
        {"id": "b", "text": "", "check": "cmp.arena.right.lo > 0.25"},
        {"id": "c", "text": "", "check": "monitor.platform.detection.mean >= design.platform.x - 2.5"},
        {"id": "d", "text": "", "check": "design.platform.x + 1 < 3"},
    ]
    assert {r.id: r.holds for r in evaluate(_results(), claims)} == {"a": True, "b": True, "c": True, "d": False}


def test_render_refuses_missing_variables():
    assert render("x {{a}}", {"a": "1"}) == "x 1"
    with pytest.raises(KeyError):
        render("{{missing}}", {})
