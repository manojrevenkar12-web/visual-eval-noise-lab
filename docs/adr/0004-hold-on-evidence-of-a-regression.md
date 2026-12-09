# 4. Hold on evidence of a material regression, corrected for testing every skill

## Context
Requiring every one of ten skills to prove it lost less than the guard fails by chance on some skill almost
every time at affordable sample sizes. Requiring nothing ships prettier models that lost text rendering.

## Decision
Ship when the lower end of the product-weighted gain's 90% interval is above zero, and hold when any skill's
estimate is below half the guard and its upper bound, at a family-wise 10% shared across skills, is below zero.
Report skills measured too loosely to see a guard-sized loss as unresolved.

## Consequences
A few real small wins are held. A loss on a skill measured too loosely can still slip through; the unresolved
list says where, and the project lead decides whether to buy more ratings.
