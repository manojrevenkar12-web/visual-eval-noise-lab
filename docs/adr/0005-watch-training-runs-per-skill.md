# 5. Watch training runs per skill, with humans where the judge is blind

## Context
A collapse in one skill barely moves an aggregate score, and a judge cannot raise an alarm on a skill it
cannot see. Every skill also improves while training goes well, which naive change detectors read as a jump.

## Decision
Compare each checkpoint with the one four evals earlier on the same prompts and seeds. Run a one-sided CUSUM
per skill and direction; the upward side is measured against the skill's own recent trend. Calibrate once with
humans; skills the judge cannot see get a small human panel at every eval.

## Consequences
About four times the cost per eval of the judge alone, in exchange for alarms on blind skills.
