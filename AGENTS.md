# AGENTS.md

How to work in this repository, for people and for coding agents (Claude Code reads this through CLAUDE.md;
Codex and Cursor read it directly).

## What this is

An eval toolbox for image and video generation models, and a lab that measures it. `src/vel/evals` is the
toolbox: estimators, allocation, decisions, blind-spot reports, training-run monitors. `src/vel/world` is a
simulated world whose true quality per skill is known, with instruments that see it imperfectly. `src/vel/lab`
runs both experiments and scores every call against the truth.

## Fast feedback

```bash
pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
pytest                              # under a minute
vel dev --replicates 1              # a quick study -> results/dev-sample.json
cd web && pnpm install && pnpm test && pnpm build
```

## Invariants (do not break these)

1. **The toolbox never imports `vel.world` or `vel.lab`.** It sees what instruments return: judge scores, human
   ratings, arena votes, metric values. `tests/test_invariants.py` enforces it.
2. **Every number that decides has an interval.** A design that ships on a point estimate is a baseline to beat,
   not a pattern to copy.
3. **Designs share the luck.** Random draws are keyed by (split, comparison, purpose, tag); designs that ask for
   the same samples see the same samples. Compare designs paired, by comparison.
4. **Code decides; every decision says why.** `decide.py` returns the reason in words with the numbers behind it.
5. **What the eval cannot see is reported, never hidden.** Blind and unresolved skills are part of every result.
6. **Settings live in config.** Weights, budgets, thresholds and designs are in `configs/`.
7. **Generated files are generated.** `README.md`, `docs/charts/*`, `results/*.json` and `web/public/data/*` come
   from `vel ...`. Edit `docs/README.template.md`.
8. **The held-out split runs once.** `vel heldout` writes `results/heldout.lock` and refuses to run again. Claims
   in `configs/claims.yml` are committed before it; `docs/HELDOUT_LOG.md` records what happened.

## Conventions

- Python 3.11+, numpy and scipy only in the toolbox, type hints, `ruff`, `pytest`.
- Small modules with one job; comments say why, not what.
- The dashboard (`web/`) is feature-first (`src/features/*`), tokens in `src/shared/theme.css`, and every view has
  loading, error and empty states.
