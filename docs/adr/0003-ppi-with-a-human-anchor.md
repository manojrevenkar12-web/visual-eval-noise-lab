# 3. Combine a small human anchor with the judge by prediction-powered inference

## Context
Human rubric ratings are the reference but cost about €0.35 each. A VLM judge is cheap but biased, and on some
skills nearly blind. Using the judge alone gives tight, wrong intervals; using humans alone gives wide ones.

## Decision
Per skill, estimate the human-scale difference with PPI++ (Angelopoulos et al., 2023): the mean human
difference on a rated anchor, corrected by the judge's mean on the rest, weighted by how much judge and humans
agree. A skill where they barely agree is reported as a judge blind spot. Extra human ratings go to skills
whose intervals are too wide to see a guard-sized loss.

## Consequences
The estimate inherits the raters' small biases, not the judge's. An even split of the same human budget makes
about as many right calls but gives intervals that cover the truth less often; the README reports both.
