# Held-out log

The held-out split (seed 907, 6 replicates) is run once, after the claims in `configs/claims.yml` are
committed. Its judge is a different version: blind to spatial relations and motion coherence, no longer blind
to counting. Nothing in `configs/` told the platform which skills changed.

## 2026-12-09

- Claims committed in `835bb90` before the run; `results/heldout.lock` records that commit and a hash of
  `results/heldout.json`.
- Command: `vel heldout --workers 2`. Nothing in `configs/` or `src/` changed between the commit and the run.
- **15 of 15 claims hold.**
- Ship or hold, 720 comparisons:
  - The platform made 90.1% right calls; the human arena made 48.5%.
  - The platform shipped 2 harmful candidates; the arena shipped 227 and the VLM judge with intervals 228.
- The new judge's blind spots were found from data:
  - Text rendering, spatial relations, motion coherence and audio sync are truly blind; the platform flagged
    them in 88%, 62%, 78% and 95% of comparisons.
  - Counting, now visible to the judge at 0.45, was still flagged 25% of the time. That is the main source of
    false flags (precision 89%, recall 81%).
- The narrowest claim was `monitor-catches-more`: 78.9% of losses caught against a required 78.0%. The
  judge-only monitor did better on held-out than on dev because counting became visible to the new judge.
- Spreading the human budget evenly again matched adaptive allocation on right calls (−0.7 points, interval
  −3.1 to +1.7).

No claim, threshold or setting is changed after this run.
