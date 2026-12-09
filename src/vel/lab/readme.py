"""Builds README.md and docs/charts from the results. Edit docs/README.template.md, not README.md."""

from __future__ import annotations

import json
import re
from typing import Any

from vel import config
from vel.config import repo_path
from vel.evals.estimators import wilson, z_value
from vel.lab import charts


def _load(name: str) -> Any:
    p = repo_path("results", name)
    return json.loads(p.read_text()) if p.exists() else None


def pct(v: float, digits: int = 1) -> str:
    return f"{100 * v:.{digits}f}%"


def pts(v: float) -> str:
    return f"{100 * v:+.1f} points".replace("-", "−")


def iv_pct(iv: dict[str, float]) -> str:
    return f"{pct(iv['mean'])} (95% interval {pct(iv['lo'])} to {pct(iv['hi'])})"


def iv_pts(iv: dict[str, float]) -> str:
    return f"{pts(iv['mean'])} (95% interval {pts(iv['lo'])} to {pts(iv['hi'])})"


def human(name: str) -> str:
    return name.replace("_", " ")


def design_table(r: dict[str, Any], proposed: str) -> str:
    head = (
        "| Design | Right calls | Harmful ships | Real wins held | Cost per decision | Human ratings |\n"
        "|---|---:|---:|---:|---:|---:|"
    )
    rows = []
    for d in r["designs"]:
        name = f"**{d['label']}**" if d["name"] == proposed else d["label"]
        rows.append(
            f"| {name} | {pct(d['right']['mean'])} | {d['harmful_ships']} | {d['missed_wins']} | "
            f"€{d['cost_eur']:,.0f} | {d['human_ratings']:,.0f} |"
        )
    return "\n".join([head, *rows])


def kind_table(r: dict[str, Any]) -> str:
    names = {
        "no_change": "No real change",
        "small_win": "Small win",
        "broad_win": "Broad win",
        "aesthetic_tradeoff": "Prettier, but a skill got worse",
        "hidden_regression": "Gains that hide a loss",
    }
    show = ["arena", "judge_ci", config.evals()["proposed"]]
    ds = {d["name"]: d for d in r["designs"]}
    head = "| Candidate | Count | " + " | ".join(ds[s]["label"] for s in show) + " |\n|---|---:|" + "---:|" * len(show)
    rows = [
        f"| {names.get(k, k)} | {n} | " + " | ".join(pct(ds[s]["by_kind"][k]) for s in show) + " |"
        for k, n in r["kinds"].items()
    ]
    return "\n".join([head, *rows])


def blind_table(r: dict[str, Any]) -> str:
    p = next(d for d in r["designs"] if d["name"] == config.evals()["proposed"])
    head = "| Skill | Judge sees (true) | Truly blind | Flagged blind by the platform |\n|---|---:|---|---:|"
    rows = [
        f"| {human(s)} | {r['judge_sensitivity'][s]:.2f} | {'yes' if s in r['truly_blind'] else ''} | "
        f"{pct(p['blind_flag_rate'][s], 0)} |"
        for s in r["skills"]
    ]
    return "\n".join([head, *rows])


def example_table(r: dict[str, Any]) -> str:
    ex = r.get("example")
    if not ex:
        return "_No example in these results._"
    head = (
        "| Skill | True change | Platform estimate (90% interval) | Human ratings | Judge-human agreement |\n"
        "|---|---:|---:|---:|---:|"
    )
    rows = []
    for s in ex["proposed"]["skills"]:
        mark = " (the hidden loss)" if s["skill"] == ex["hurt"] else ""
        corr = s["corr"]
        corr_text = f"{corr:.2f}" if isinstance(corr, float) else "—"
        if s["skill"] in ex["proposed"]["blind"]:
            corr_text += ", judge blind"
        rows.append(
            f"| {human(s['skill'])}{mark} | {_sg(100 * ex['true'][s['skill']])} | "
            f"{_sg(100 * s['est'])} ({_sg(100 * s['lo'])} to {_sg(100 * s['hi'])}) | {s['n_human']} | "
            f"{corr_text.replace('-', '−')} |"
        )
    return "\n".join([head, *rows])


def _sg(v: float) -> str:
    return f"{v:+.1f}".replace("-", "−")


def monitor_table(r: dict[str, Any]) -> str:
    head = (
        "| Monitor | Losses caught | On judge-blind skills | Median delay (evals) | False alarms per 100 evals | "
        "New capabilities caught | Cost per eval |\n|---|---:|---:|---:|---:|---:|---:|"
    )
    rows = []
    for m in r["monitor"]["designs"]:
        name = f"**{m['label']}**" if m["name"] == "platform" else m["label"]
        delay = f"{m['median_delay']:.0f}" if m["median_delay"] is not None else "—"
        emer = f"{m['emergence_detected']}/{m['emergences']}" if m["name"] != "aggregate_drop" else "not tracked"
        rows.append(
            f"| {name} | {m['detected']}/{m['regressions']} | {m['blind_detected']}/{m['blind_regressions']} "
            f"| {delay} | {m['false_down_per_100']:.2f} | {emer} | €{m['cost_per_eval']:.0f} |"
        )
    return "\n".join([head, *rows])


def claims_table(claims: list[dict[str, Any]] | None) -> str:
    if not claims:
        return "_The held-out split has not been run yet._"
    rows = []
    for c in claims:
        op = (re.search(r"(<=|>=|==|<|>)", c["check"]) or [None, "?"])[1].replace("<=", "≤").replace(">=", "≥")
        rows.append(f"| {'holds' if c['holds'] else '**fails**'} | {c['text']} | {c['lhs']:.4g} {op} {c['rhs']:.4g} |")
    held = sum(c["holds"] for c in claims)
    return "\n".join(
        [
            f"**{held} of {len(claims)} pre-registered claims hold on the held-out split.**",
            "",
            "| | Claim | Both sides, measured |",
            "|---|---|---:|",
            *rows,
        ]
    )


def variables(r: dict[str, Any], dev: dict[str, Any] | None, claims: list[dict] | None) -> dict[str, str]:
    ecfg = config.evals()
    proposed, baseline = ecfg["proposed"], ecfg["baseline"]
    ds = {d["name"]: d for d in r["designs"]}
    p, b, jc = ds[proposed], ds[baseline], ds["judge_ci"]
    cmp = r["comparisons"]
    mon = {m["name"]: m for m in r["monitor"]["designs"]}
    z = z_value()
    lo52, hi52 = wilson(832, 1600, z)
    v = {
        "split_label": "held-out" if r["split"] == "heldout" else r["split"],
        "n": f"{r['comparisons_n']:,}",
        "runs": str(r["monitor"]["runs"]),
        "evals_per_run": str(r["monitor"]["evals_per_run"]),
        "design_table": design_table(r, proposed),
        "kind_table": kind_table(r),
        "blind_table": blind_table(r),
        "example_table": example_table(r),
        "monitor_table": monitor_table(r),
        "claims_table": claims_table(claims),
        "p_right": pct(p["right"]["mean"]),
        "b_right": pct(b["right"]["mean"]),
        "jc_right": pct(jc["right"]["mean"]),
        "p_harm": str(p["harmful_ships"]),
        "b_harm": str(b["harmful_ships"]),
        "jc_harm": str(jc["harmful_ships"]),
        "p_missed": str(p["missed_wins"]),
        "p_cost": f"€{p['cost_eur']:,.0f}",
        "b_cost": f"€{b['cost_eur']:,.0f}",
        "vs_arena": iv_pts(cmp[baseline]["right"]),
        "vs_judge_ci": iv_pts(cmp["judge_ci"]["right"]),
        "vs_unpaired": iv_pts(cmp["platform_unpaired"]["right"]),
        "vs_fixed": iv_pts(cmp["platform_fixed_anchor"]["right"]),
        "unpaired_harm": str(ds["platform_unpaired"]["harmful_ships"]),
        "judge_only_harm": str(ds["platform_judge_only"]["harmful_ships"]),
        "coverage": pct(p["coverage"]),
        "fixed_coverage": pct(ds["platform_fixed_anchor"]["coverage"]),
        "bench_coverage": pct(ds["platform_benchmark_weights"]["coverage"]),
        "judge_only_coverage": pct(ds["platform_judge_only"]["coverage"]),
        "blind_recall": pct(p["blind_recall"], 0),
        "blind_precision": pct(p["blind_precision"], 0),
        "truly_blind": ", ".join(human(s) for s in r["truly_blind"]),
        "m_p": f"{mon['platform']['detected']}/{mon['platform']['regressions']}",
        "m_j": f"{mon['skill_cusum_judge']['detected']}/{mon['skill_cusum_judge']['regressions']}",
        "m_a": f"{mon['aggregate_drop']['detected']}/{mon['aggregate_drop']['regressions']}",
        "m_pb": f"{mon['platform']['blind_detected']}/{mon['platform']['blind_regressions']}",
        "m_jb": f"{mon['skill_cusum_judge']['blind_detected']}/{mon['skill_cusum_judge']['blind_regressions']}",
        "m_p_false": f"{mon['platform']['false_down_per_100']:.2f}",
        "m_p_cost": f"€{mon['platform']['cost_per_eval']:.0f}",
        "m_j_cost": f"€{mon['skill_cusum_judge']['cost_per_eval']:.0f}",
        "win52": f"{pct(lo52)} to {pct(hi52)}",
        "ex_hurt": human(r["example"]["hurt"]) if r.get("example") else "—",
        "ex_arena": r["example"]["baseline"]["reason"] if r.get("example") else "—",
        "ex_platform": r["example"]["proposed"]["reason"] if r.get("example") else "—",
        "truth_ship": pct(r["truth_ship_rate"], 0),
    }
    if dev:
        dd = {d["name"]: d for d in dev["designs"]}
        dm = {m["name"]: m for m in dev["monitor"]["designs"]}
        v["dev_table"] = "\n".join(
            [
                "| | Dev | Held-out |",
                "|---|---:|---:|",
                f"| Platform right calls | {pct(dd[proposed]['right']['mean'])} | {pct(p['right']['mean'])} |",
                f"| Human arena right calls | {pct(dd[baseline]['right']['mean'])} | {pct(b['right']['mean'])} |",
                f"| Platform harmful ships | {dd[proposed]['harmful_ships']} | {p['harmful_ships']} |",
                f"| Blind skills found (recall / precision) | {pct(dd[proposed]['blind_recall'], 0)} / "
                f"{pct(dd[proposed]['blind_precision'], 0)} | {v['blind_recall']} / {v['blind_precision']} |",
                f"| Monitor: losses caught | {dm['platform']['detected']}/{dm['platform']['regressions']} | {v['m_p']} |",
                f"| Monitor: losses caught on judge-blind skills | {dm['platform']['blind_detected']}/"
                f"{dm['platform']['blind_regressions']} | {v['m_pb']} |",
            ]
        )
    else:
        v["dev_table"] = ""
    return v


def render(template: str, values: dict[str, str]) -> str:
    def sub(m: re.Match[str]) -> str:
        key = m.group(1)
        if key not in values:
            raise KeyError(f"template variable {key} has no value")
        return values[key]

    return re.sub(r"\{\{(\w+)\}\}", sub, template)


def build() -> str:
    held, dev = _load("heldout.json"), _load("dev.json")
    r = held or dev
    if r is None:
        raise SystemExit("run `vel dev` first")
    claims = _load("claims-heldout.json") if held else None
    ecfg = config.evals()
    label = "held-out" if held else "dev"
    out = repo_path("docs", "charts")
    out.mkdir(parents=True, exist_ok=True)
    (out / "right-calls.svg").write_text(
        charts.right_calls(r["designs"], ecfg["proposed"], ecfg["baseline"], f"Right ship-or-hold calls, {label} split")
    )
    (out / "harm.svg").write_text(
        charts.harm_vs_right(
            r["designs"], ecfg["proposed"], ecfg["baseline"], f"Right calls against harmful ships, {label} split"
        )
    )
    (out / "monitor.svg").write_text(charts.monitor_bars(r["monitor"], f"Watching training runs, {label} split"))
    text = render(repo_path("docs", "README.template.md").read_text(), variables(r, dev if held else None, claims))
    repo_path("README.md").write_text(text)
    return text
