---
name: add-an-eval
description: Add a new evaluation (a skill to measure or an eval design) to this repository and prove it measures what it claims. Use when asked to add, change or compare an eval.
---

1. Read AGENTS.md. The toolbox in `src/vel/evals` must not import `vel.world` or `vel.lab`.
2. Put every new number in `configs/`, not in code.
3. Write the decision rule so it returns its reason in words and its interval.
4. Add a test with synthetic observations where the right answer is known (see `tests/test_decide.py`): one case
   where the eval should ship, one where it must hold, one where the judge is blind.
5. Run `ruff check src tests && pytest`, then `vel dev --replicates 1`, and report right calls, harmful ships,
   interval coverage and cost against the platform, paired by comparison.
6. Do not touch `results/heldout.*` or rerun `vel heldout`.
