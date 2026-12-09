"""Command line.

vel dev [--replicates N]   both experiments on the dev split -> results/dev.json
vel heldout                once, on the held-out split (refuses a second run)
vel claims                 check configs/claims.yml against the dev results (practice)
vel readme                 regenerate README.md and docs/charts
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys

from vel.config import repo_path


def _write(name: str, data: object) -> str:
    path = repo_path("results", name)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=1, default=str)
    path.write_text(text)
    return text


def _web_copy(name: str, data: object) -> None:
    out = repo_path("web", "public", "data")
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(json.dumps(data, separators=(",", ":"), default=str))


def _with_trace(res: dict, split: str) -> dict:
    from vel.lab.study import example_trace

    res["trace"] = example_trace(split)
    return res


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vel")
    sub = parser.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dev")
    d.add_argument("--replicates", type=int)
    d.add_argument("--workers", type=int)
    h = sub.add_parser("heldout")
    h.add_argument("--workers", type=int)
    sub.add_parser("claims")
    sub.add_parser("readme")
    args = parser.parse_args(argv)

    if args.cmd == "dev":
        from vel.lab.study import run_study

        res = _with_trace(run_study("dev", args.replicates, workers=args.workers), "dev")
        name = "dev.json" if args.replicates is None else "dev-sample.json"
        _write(name, res)
        if args.replicates is None:
            _web_copy("dev.json", res)
        _print(res)
    elif args.cmd == "heldout":
        lock = repo_path("results", "heldout.lock")
        if lock.exists():
            print("The held-out split has already been run once; see results/heldout.lock.", file=sys.stderr)
            return 2
        from vel.lab.claims import as_dicts, evaluate
        from vel.lab.study import run_study

        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=repo_path()
        ).stdout.strip()
        res = _with_trace(run_study("heldout", workers=args.workers), "heldout")
        text = _write("heldout.json", res)
        _web_copy("heldout.json", res)
        claims = as_dicts(evaluate(res))
        _write("claims-heldout.json", claims)
        _web_copy("claims-heldout.json", claims)
        lock.write_text(
            f"claims_commit: {commit}\nresults_sha256_16: {hashlib.sha256(text.encode()).hexdigest()[:16]}\n"
        )
        _print(res)
        print(f"{sum(c['holds'] for c in claims)} of {len(claims)} claims hold")
    elif args.cmd == "claims":
        from vel.lab.claims import as_dicts, evaluate

        res = json.loads(repo_path("results", "dev.json").read_text())
        out = as_dicts(evaluate(res))
        _write("claims-dev.json", out)
        for c in out:
            print(f"{'holds' if c['holds'] else 'FAILS'}  {c['id']}: {c['lhs']:.4g} vs {c['rhs']:.4g}")
        return 0 if all(c["holds"] for c in out) else 1
    elif args.cmd == "readme":
        from vel.lab.readme import build

        build()
        print("README.md and docs/charts written")
    return 0


def _print(res: dict) -> None:
    for d in res["designs"]:
        print(
            f"{d['name']:28s} right {d['right']['mean']:.3f}  harmful {d['harmful_ships']:4d}  "
            f"missed {d['missed_wins']:4d}  cost €{d['cost_eur']:.0f}"
        )
    for m in res["monitor"]["designs"]:
        print(
            f"monitor {m['name']:18s} caught {m['detected']}/{m['regressions']} "
            f"(blind {m['blind_detected']}/{m['blind_regressions']})  false {m['false_down_per_100']:.2f}/100 evals"
        )


if __name__ == "__main__":
    raise SystemExit(main())
