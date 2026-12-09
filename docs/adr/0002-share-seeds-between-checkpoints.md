# 2. Share seeds between the checkpoints being compared

## Context
Most of the variance in a sample's quality comes from the prompt and the seed, not from the model. Two nearby
checkpoints run from the same initial noise produce correlated samples.

## Decision
Every comparison generates both checkpoints on the same prompts with the same seeds and analyses per-prompt
differences averaged over seeds.

## Consequences
The `platform_unpaired` ablation measures what this is worth: more harmful ships and fewer right calls at the
same cost. Pairing needs deterministic seeding in the generation service.
