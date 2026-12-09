"""Forecast-owned exact point support for the qualified XIV/XVIII mixture.

The shipped annual mean and percentiles come from the same productive-role
weights and versioned ratio nodes. Downstream valuation must consume those
outcomes, not reverse-engineer probabilities from displayed percentiles.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import fsum, isclose, isfinite
from collections.abc import Sequence


@dataclass(frozen=True)
class NativeY23Distribution:
    points: tuple[float, ...]
    probabilities: tuple[float, ...]
    expected_points: float


def build_native_y23_distribution(
    *,
    role_probabilities: Sequence[float],
    conditional_means: Sequence[float],
    ratio_nodes: Sequence[Sequence[float]],
    expected_points: float,
    positive_residual: float = 0.0,
) -> NativeY23Distribution:
    """Return the real frozen quadrature and exact inactive probability."""
    if not (
        len(role_probabilities) == len(conditional_means) == len(ratio_nodes) == 3
        and isfinite(expected_points) and expected_points >= 0
        and isfinite(positive_residual) and positive_residual >= 0
        and all(isfinite(p) and 0 <= p <= 1 for p in role_probabilities)
    ):
        raise ValueError("Unqualified Y2/Y3 mixture inputs")
    positive_probability = fsum(role_probabilities)
    if positive_probability > 1 + 1e-12:
        raise ValueError("Y2/Y3 role probability exceeds one")
    outcomes = [(0.0, max(0.0, 1 - positive_probability))]
    for probability, mean, nodes in zip(
        role_probabilities, conditional_means, ratio_nodes, strict=True,
    ):
        if not (
            isfinite(mean) and mean >= 0
            and len(nodes) == 81
            and all(isfinite(node) and node > 0 for node in nodes)
            and isclose(fsum(nodes) / len(nodes), 1.0, abs_tol=1e-12, rel_tol=0)
        ):
            raise ValueError("Y2/Y3 mixture has invalid frozen support")
        outcomes.extend((mean * node + positive_residual, probability / len(nodes))
                        for node in nodes if probability)
    outcomes.sort()
    points, probabilities = zip(*outcomes, strict=True)
    if (
        not isclose(fsum(probabilities), 1.0, abs_tol=1e-12, rel_tol=0)
        or not isclose(fsum(x * p for x, p in outcomes), expected_points,
                       abs_tol=1e-8, rel_tol=0)
    ):
        raise ValueError("Y2/Y3 support does not reconcile to the published mean")
    return NativeY23Distribution(points, probabilities, expected_points)
