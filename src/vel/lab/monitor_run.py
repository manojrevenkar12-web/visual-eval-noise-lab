"""Watch one simulated training run with each monitoring design and score the alarms against what truly happened."""

from __future__ import annotations

from typing import Any

import numpy as np

from vel import config
from vel.evals import plan
from vel.evals import skills as lab_skills
from vel.evals.monitor import Alarm, Cusum, aggregate_change, human_change, skill_changes
from vel.evals.observations import PairedScores, Ratings
from vel.world.instruments import Bench
from vel.world.training import TrainingRun


def _calibrate(bench: Bench, per_skill: int) -> tuple[list[int], float]:
    """Rate a few prompts per skill once and find the skills where judge and human disagree."""
    cfg = config.evals()
    k_all = len(lab_skills.names())
    skill = bench.prompt_skills(np.full(k_all, per_skill), "calibration")
    s = bench.sample(skill, 1, True, "calibration")
    ja, jb = bench.judge(s, "calibration")
    ya, yb = bench.rubric(s, np.arange(skill.size), 0, "calibration")
    blind = []
    for k in range(k_all):
        m = skill == k
        h, j = (yb - ya)[m], (jb - ja)[m, 0]
        corr = float(np.corrcoef(h, j)[0, 1]) if h.std() > 0 and j.std() > 0 else 0.0
        if corr < float(cfg["blind"]["min_correlation"]):
            blind.append(k)
    return blind, float(config.world()["costs_eur"]["rubric_rating"] * 2 * skill.size)


def run_monitor(run: TrainingRun, designs: list[str], keep_trace: bool = False) -> dict[str, dict[str, Any]]:
    cfg = config.evals()["monitor"]
    costs = config.world()["costs_eur"]
    names = lab_skills.names()
    k_all = len(names)
    lag = int(cfg["lag"])
    counts = plan.prompt_counts({"prompts": int(cfg["prompts"])})
    w_eval = lab_skills.weights("eval")
    ck, ch = float(cfg["cusum"]["k"]), float(cfg["cusum"]["h"])
    sig = float(cfg["aggregate_sigmas"])
    state = {
        d: {"alarms": [], "cost": 0.0, "cusum": [Cusum(ck, ch) for _ in range(k_all)], "trace": []} for d in designs
    }
    blind: list[int] = []
    last = run.caps.shape[0] - 1
    for t in range(lag, last + 1):
        bench = Bench(run.split, ("run", run.replicate, run.index, t), run.caps[t - lag], run.caps[t])
        skill = bench.prompt_skills(counts, "monitor")
        s = bench.sample(skill, int(cfg["seeds"]), True, "monitor")
        ja, jb = bench.judge(s, "monitor")
        judge = PairedScores(skill, ja, jb)
        zj = skill_changes(judge, k_all)
        base_cost = (
            bench.generation_cost(skill, int(cfg["seeds"])) + costs["judge_call"] * skill.size * int(cfg["seeds"]) * 2
        )
        for d in designs:
            st = state[d]
            st["cost"] += base_cost
            if d == "aggregate_drop":
                z = aggregate_change(judge, w_eval)
                if z < -sig:
                    st["alarms"].append(Alarm(t, "any", "down", "aggregate"))
                if keep_trace:
                    st["trace"].append({"eval": t, "aggregate": round(z, 3)})
                continue
            z_use = zj.copy()
            source = ["judge"] * k_all
            if d == "platform":
                if t == lag:
                    blind, c = _calibrate(bench, int(cfg["calibration_per_skill"]))
                    st["cost"] += c
                    st["blind"] = [names[k] for k in blind]
                if blind:
                    n_h = int(cfg["human_per_skill"])
                    hs = bench.prompt_skills(np.array([n_h if k in blind else 0 for k in range(k_all)]), "human")
                    hsamp = bench.sample(hs, 1, True, "human")
                    ya, yb = bench.rubric(hsamp, np.arange(hs.size), 0, "human")
                    st["cost"] += costs["rubric_rating"] * 2 * hs.size + bench.generation_cost(hs, 1)
                    for k in blind:
                        m = hs == k
                        z_use[k] = human_change(Ratings(np.flatnonzero(m), ya[m], yb[m]))
                        source[k] = "human"
            for k in range(k_all):
                down, up = st["cusum"][k].update(float(z_use[k]))
                if down:
                    st["alarms"].append(Alarm(t, names[k], "down", source[k]))
                if up:
                    st["alarms"].append(Alarm(t, names[k], "up", source[k]))
            if keep_trace:
                st["trace"].append({"eval": t, **{names[k]: round(float(z_use[k]), 3) for k in range(k_all)}})
    return {d: score(run, state[d], lag, names, last - lag + 1) for d in designs}


def score(run: TrainingRun, st: dict, lag: int, names: tuple[str, ...], watched: int) -> dict[str, Any]:
    alarms: list[Alarm] = st["alarms"]
    out: dict[str, Any] = {
        "evals": watched,
        "cost_eur": st["cost"],
        "blind": st.get("blind", []),
        "alarms": [a.__dict__ for a in alarms],
        "trace": st["trace"],
    }
    reg, emer = run.regression, run.emergence
    reg_window = (reg.onset, reg.onset + reg.over + lag) if reg else None
    emer_window = (emer.onset, emer.onset + emer.over + lag) if emer else None

    def in_window(a: Alarm, ev, window) -> bool:
        return ev is not None and window[0] <= a.eval <= window[1] and a.skill in (names[ev.skill], "any")

    downs = [a for a in alarms if a.direction == "down"]
    ups = [a for a in alarms if a.direction == "up"]
    hits = [a for a in downs if in_window(a, reg, reg_window)]
    out["regression"] = (
        None
        if reg is None
        else {
            "skill": names[reg.skill],
            "onset": reg.onset,
            "detected": bool(hits),
            "delay": (min(a.eval for a in hits) - reg.onset) if hits else None,
        }
    )
    out["false_down"] = len(downs) - len(hits)
    ehits = [a for a in ups if in_window(a, emer, emer_window)]
    out["emergence"] = (
        None
        if emer is None
        else {
            "skill": names[emer.skill],
            "onset": emer.onset,
            "detected": bool(ehits),
            "delay": (min(a.eval for a in ehits) - emer.onset) if ehits else None,
        }
    )
    out["false_up"] = len(ups) - len(ehits)
    return out
