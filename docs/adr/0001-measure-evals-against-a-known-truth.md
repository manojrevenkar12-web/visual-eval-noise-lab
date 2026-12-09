# 1. Measure eval designs against a world whose truth is known

## Context
An eval is judged by the decisions it leads to. On real models nobody knows the true quality, so an eval can
only be compared with another eval, and two biased evals can agree with each other.

## Decision
Simulate checkpoints whose quality on each skill is known, and instruments with the biases labs report: a VLM
judge that likes beauty and cannot read small text or count well, arena voters who reward aesthetics and the
left side of the screen, inattentive raters, and metrics that see only part of a skill. Score every
ship-or-hold call and every training-run alarm against the truth.

## Consequences
The numbers compare designs under the biases written into `configs/world.yml`. The held-out split changes the
judge's blind spots to test whether the platform finds them from data rather than from configuration.
