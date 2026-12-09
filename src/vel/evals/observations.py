"""What instruments return. The eval toolbox works only on these."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class PairedScores:
    """A score for each sample of checkpoints A and B on the same prompts; arrays are (prompts, seeds)."""

    skill: np.ndarray
    a: np.ndarray
    b: np.ndarray

    def prompt_diff(self) -> np.ndarray:
        """Per-prompt difference B minus A, averaged over seeds."""
        return (self.b - self.a).mean(axis=1)


@dataclass(frozen=True)
class Ratings:
    """Human rubric ratings of seed-0 samples of A and B, for the listed prompt rows of a PairedScores set."""

    rows: np.ndarray
    a: np.ndarray
    b: np.ndarray

    @property
    def diff(self) -> np.ndarray:
        return self.b - self.a

    @staticmethod
    def empty() -> Ratings:
        z = np.zeros(0)
        return Ratings(z.astype(int), z, z)

    def merge(self, other: Ratings) -> Ratings:
        return Ratings(
            np.concatenate([self.rows, other.rows]),
            np.concatenate([self.a, other.a]),
            np.concatenate([self.b, other.b]),
        )
