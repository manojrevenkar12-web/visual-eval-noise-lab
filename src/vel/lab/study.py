"""Run both experiments on a split and summarise them with intervals.

Experiment 1, ship or hold: every design decides on the same candidate checkpoints; the truth scores each call.
Experiment 2, watching training runs: every monitor watches the same runs; the truth scores each alarm.
"""

from __future__ import annotations

import os
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from typing import Any

import numpy as np

from vel import config
from vel.lab.monitor_run import run_monitor
from vel.lab.run import assert_same_skills, run_comparison, truly_blind
from vel.lib.stats import bootstrap_mean
from vel.world.training import make_runs
from vel.world.world import make_comparisons, skills


def _decisions(args: tuple[str, int]) -> list[dict[str, Any]]:
    split, rep = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    designs = list(config.evals()["designs"])
    guard = float(config.world()["truth"]["guard"])
    rows = []
    for comp in make_comparisons(split, rep):
        tr = comp.truth()
        res = run_comparison(comp, designs)
        rows.append(
            {
                "replicate": rep,
                "index": comp.index,
                "kind": comp.kind,
                "hurt": comp.meta.get("hurt"),
                "true_ship": tr.ship,
                "true_gain": tr.delta_utility,
                "worst_skill": tr.worst_skill,
                "worst_delta": tr.worst_delta,
                "harmful_if_shipped": bool(tr.worst_delta < -guard or tr.delta_utility < 0),
                "delta_quality": [round(float(x), 5) for x in tr.delta_quality],
                "designs": {d: r.__dict__ for d, r in res.items()},
            }
        )
    return rows


def _monitors(args: tuple[str, int]) -> list[dict[str, Any]]:
    split, rep = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    designs = list(config.evals()["monitor"]["designs"])
    out = []
    for run in make_runs(split, rep):
        res = run_monitor(run, designs)
        for d in designs:
            res[d].pop("trace")
        out.append({"replicate": rep, "index": run.index, "designs": res})
    return out


def _map(fn, tasks, workers: int):
    if workers <= 1:
        return [fn(t) for t in tasks]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(fn, tasks))


def run_study(split: str, replicates: int | None = None, workers: int | None = None) -> dict[str, Any]:
    assert_same_skills()
    n = replicates or int(config.world()["splits"][split]["replicates"])
    workers = workers or max(1, min(os.cpu_count() or 1, n))
    tasks = [(split, r) for r in range(n)]
    decisions = [row for part in _map(_decisions, tasks, workers) for row in part]
    monitors = [row for part in _map(_monitors, tasks, workers) for row in part]
    return summarise(split, n, decisions, monitors)


def _iv(x) -> dict[str, float]:
    return bootstrap_mean(np.asarray(x, dtype=float)).as_dict()


def summarise(split: str, replicates: int, decisions: list[dict], monitors: list[dict]) -> dict[str, Any]:
    ecfg = config.evals()
    names = list(ecfg["designs"])
    proposed, baseline = ecfg["proposed"], ecfg["baseline"]
    sk = skills(split)
    blind_truth = set(truly_blind(split))
    n = len(decisions)

    def col(d: str, key: str) -> np.ndarray:
        return np.array([row["designs"][d][key] for row in decisions])

    truth_ship = np.array([r["true_ship"] for r in decisions])
    harmful = np.array([r["harmful_if_shipped"] for r in decisions])
    designs = []
    for d in names:
        ship = col(d, "ship").astype(bool)
        right = ship == truth_ship
        entry: dict[str, Any] = {
            "name": d,
            "label": ecfg["designs"][d]["label"],
            "right": _iv(right),
            "harmful_ships": int((ship & harmful).sum()),
            "harmful_per_100": _iv(100 * (ship & harmful)),
            "missed_wins": int((~ship & truth_ship).sum()),
            "other_wrong": int((ship & ~truth_ship & ~harmful).sum()),
            "shipped": int(ship.sum()),
            "cost_eur": float(col(d, "cost_eur").mean()),
            "human_ratings": float(col(d, "human_ratings").mean()),
            "by_kind": {
                k: float(right[[r["kind"] == k for r in decisions]].mean())
                for k in sorted({r["kind"] for r in decisions})
            },
        }
        if ecfg["designs"][d]["kind"] == "platform":
            lo, hi = col(d, "lo").astype(float), col(d, "hi").astype(float)
            gain = np.array([r["true_gain"] for r in decisions])
            entry["coverage"] = float(((lo <= gain) & (gain <= hi)).mean())
            flags = [set(row["designs"][d]["blind"]) for row in decisions]
            entry["blind_flag_rate"] = {s: float(np.mean([s in f for f in flags])) for s in sk.names}
            tp = sum(len(f & blind_truth) for f in flags)
            entry["blind_precision"] = float(tp / max(sum(len(f) for f in flags), 1))
            entry["blind_recall"] = float(tp / max(len(blind_truth) * n, 1))
        designs.append(entry)

    comparisons = {}
    p_ship = col(proposed, "ship").astype(bool)
    for d in names:
        if d == proposed:
            continue
        s = col(d, "ship").astype(bool)
        comparisons[d] = {
            "right": _iv((p_ship == truth_ship).astype(float) - (s == truth_ship).astype(float)),
            "harmful_per_100": _iv(100 * ((p_ship & harmful).astype(float) - (s & harmful).astype(float))),
        }

    example = _example(decisions, proposed, baseline)
    return {
        "split": split,
        "seed": int(config.world()["splits"][split]["seed"]),
        "replicates": replicates,
        "comparisons_n": n,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "skills": list(sk.names),
        "truly_blind": sorted(blind_truth),
        "judge_sensitivity": {s: float(v) for s, v in zip(sk.names, sk.judge_sensitivity, strict=True)},
        "designs": designs,
        "comparisons": comparisons,
        "example": example,
        "monitor": summarise_monitors(split, monitors),
        "kinds": {k: int(sum(r["kind"] == k for r in decisions)) for k in sorted({r["kind"] for r in decisions})},
        "truth_ship_rate": float(truth_ship.mean()),
    }


def _example(decisions: list[dict], proposed: str, baseline: str) -> dict | None:
    """A hidden regression the status quo shipped and the platform held: the story in one comparison."""
    for row in decisions:
        p, b = row["designs"][proposed], row["designs"][baseline]
        if row["kind"] == "hidden_regression" and b["ship"] and not p["ship"] and p["skills"]:
            sk = skills("dev").names
            return {
                "kind": row["kind"],
                "hurt": row["hurt"],
                "true_gain": row["true_gain"],
                "true": dict(zip(sk, row["delta_quality"], strict=True)),
                "baseline": {"reason": b["reason"], "estimate": b["estimate"], "lo": b["lo"], "hi": b["hi"]},
                "proposed": {
                    "reason": p["reason"],
                    "estimate": p["estimate"],
                    "lo": p["lo"],
                    "hi": p["hi"],
                    "skills": p["skills"],
                    "blind": p["blind"],
                },
            }
    return None


def summarise_monitors(split: str, monitors: list[dict]) -> dict[str, Any]:
    cfg = config.evals()["monitor"]
    blind = set(truly_blind(split))
    out = []
    for d in cfg["designs"]:
        rows = [m["designs"][d] for m in monitors]
        evals = sum(r["evals"] for r in rows)
        regs = [r["regression"] for r in rows if r["regression"]]
        det = [g for g in regs if g["detected"]]
        breg = [g for g in regs if g["skill"] in blind]
        emer = [r["emergence"] for r in rows if r["emergence"]]
        out.append(
            {
                "name": d,
                "label": cfg["designs"][d]["label"],
                "runs": len(rows),
                "regressions": len(regs),
                "detected": len(det),
                "detection": _iv([g["detected"] for g in regs]) if regs else None,
                "blind_regressions": len(breg),
                "blind_detected": int(sum(g["detected"] for g in breg)),
                "median_delay": float(np.median([g["delay"] for g in det])) if det else None,
                "false_down_per_100": float(100 * sum(r["false_down"] for r in rows) / max(evals, 1)),
                "emergences": len(emer),
                "emergence_detected": int(sum(e["detected"] for e in emer)),
                "false_up_per_100": float(100 * sum(r["false_up"] for r in rows) / max(evals, 1)),
                "cost_per_eval": float(sum(r["cost_eur"] for r in rows) / max(evals, 1)),
            }
        )
    return {"designs": out, "runs": len(monitors), "evals_per_run": int(config.world()["training_runs"]["evals"])}


def example_trace(split: str) -> dict[str, Any] | None:
    """One run whose loss sits on a skill the judge cannot see, traced eval by eval for the dashboard."""
    blind = set(truly_blind(split))
    names = list(config.evals()["monitor"]["designs"])
    for rep in range(int(config.world()["splits"][split]["replicates"])):
        for run in make_runs(split, rep):
            if run.regression is None or skills(split).names[run.regression.skill] not in blind:
                continue
            res = run_monitor(run, names, keep_trace=True)
            if res["platform"]["regression"]["detected"] and not res["skill_cusum_judge"]["regression"]["detected"]:
                return {
                    "replicate": rep,
                    "index": run.index,
                    "regression": res["platform"]["regression"],
                    "emergence": res["platform"]["emergence"],
                    "lag": int(config.evals()["monitor"]["lag"]),
                    "designs": {
                        d: {"alarms": res[d]["alarms"], "trace": res[d]["trace"], "blind": res[d]["blind"]}
                        for d in names
                    },
                }
    return None


def by_replicate(rows: list[dict], key: str) -> dict[int, list]:
    out: dict[int, list] = defaultdict(list)
    for r in rows:
        out[r["replicate"]].append(r[key])
    return out
