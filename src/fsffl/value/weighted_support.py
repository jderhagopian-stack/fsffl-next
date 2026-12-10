"""Deterministic weighted marginal contributions for a supplied Forecast support."""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from math import fsum, isclose, isfinite
from collections.abc import Sequence


@dataclass(frozen=True)
class WeightedSupport:
    points: tuple[float, ...]
    tail_mass: tuple[float, ...]
    tail_first_moment: tuple[float, ...]

    @classmethod
    def from_forecast(cls, points: Sequence[float], probabilities: Sequence[float]):
        if not points or len(points) != len(probabilities):
            raise ValueError("Forecast support and probabilities must align")
        rows = sorted(zip(points, probabilities, strict=True))
        if (
            any(not isfinite(x) or x < 0 or not isfinite(p) or p < 0 for x, p in rows)
            or not isclose(fsum(probabilities), 1, rel_tol=0, abs_tol=1e-10)
        ):
            raise ValueError("Invalid weighted Forecast support")
        masses, moments = [0.0] * (len(rows) + 1), [0.0] * (len(rows) + 1)
        for index in range(len(rows) - 1, -1, -1):
            points_at_node, probability = rows[index]
            masses[index] = masses[index + 1] + probability
            moments[index] = moments[index + 1] + probability * points_at_node
        return cls(tuple(x for x, _ in rows), tuple(masses), tuple(moments))

    @property
    def expectation(self) -> float:
        return self.tail_first_moment[0]

    def expected_replacement_gain(self, incumbent_points: float) -> float:
        """Compute E[max(X-hurdle, 0)] without sampling or retuning the model."""
        if not isfinite(incumbent_points) or incumbent_points < 0:
            raise ValueError("Invalid replacement points")
        index = bisect_right(self.points, incumbent_points + 1e-12)
        return max(0.0, self.tail_first_moment[index] - incumbent_points * self.tail_mass[index])
