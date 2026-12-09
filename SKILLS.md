# SKILLS.md

Repeatable tasks in this repository.

## Add a skill to evaluate
1. Add it to `configs/evals.yml` (product weight, benchmark share) and `configs/world.yml` (how the judge and
   metrics see it). Keep the two lists in the same order; a test checks it.
2. Run `vel dev --replicates 1`. If the platform flags it blind, the human anchor carries it; check its interval
   width in the skill table before trusting a decision that hinges on it.

## Add an eval design or ablation
1. Add a line under `designs:` in `configs/evals.yml` that differs from `platform` in one setting.
2. If it needs new behaviour, add the rule in `src/vel/evals/decide.py` and route it in `src/vel/lab/run.py`.
3. Run `vel dev`; the paired comparison with the platform appears under `comparisons`.

## Swap in a new judge version
1. Rate the calibration set (`monitor.calibration_per_skill` prompts per skill) with humans and the new judge.
2. Compare the blind-spot report with the old judge's. A skill that turns blind needs a human panel in the run
   monitor before the new judge replaces the old one.

## Plan a human-rating budget
1. Run the platform on the candidate once with the stage-1 anchor.
2. `plan.extra_ratings` says how many more prompts each skill needs to see a guard-sized loss; if that exceeds the
   budget, report the skill as unresolved rather than spreading the budget thinner.

## Connect a real eval run
1. Export, per prompt and seed, the judge score for both checkpoints, and the human rubric ratings you have.
2. Build `PairedScores` and `Ratings` (`src/vel/evals/observations.py`) and call `decide_platform`.
