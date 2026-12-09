from math import fsum

import pytest

from fsffl.forecast._qualified_y23_owned_2026 import load_qualified_parameters
from fsffl.forecast.native_y23_distribution import build_native_y23_distribution
from fsffl.value.weighted_support import WeightedSupport


def test_native_support_keeps_published_mean_inactive_mass_and_residual():
    _, nodes = load_qualified_parameters(2026)
    groups = list(nodes.values())[:3]
    role = (0.18, 0.27, 0.38)
    means = (63.7, 154.5, 231.4)
    correction = 0.088
    expected = fsum(w * (x + correction) for w, x in zip(role, means))
    forecast = build_native_y23_distribution(
        role_probabilities=role, conditional_means=means, ratio_nodes=groups,
        expected_points=expected, positive_residual=correction,
    )
    assert len(forecast.points) == 244
    assert forecast.points[0] == 0
    assert forecast.probabilities[0] == pytest.approx(0.17)
    assert fsum(forecast.probabilities) == pytest.approx(1)
    assert fsum(x * p for x, p in zip(forecast.points, forecast.probabilities)) == pytest.approx(expected)
    with pytest.raises(ValueError, match="published mean"):
        build_native_y23_distribution(
            role_probabilities=role, conditional_means=means, ratio_nodes=groups,
            expected_points=expected + 1, positive_residual=correction,
        )


def test_weighted_tail_gain_matches_direct_scenario_integration():
    _, ratio_nodes = load_qualified_parameters(2026)
    for nodes in list(ratio_nodes.values())[::4]:
        role, means = (0.15, 0.25, 0.5), (75, 140, 280)
        native = build_native_y23_distribution(
            role_probabilities=role, conditional_means=means,
            ratio_nodes=(nodes, nodes, nodes),
            expected_points=fsum(a * b for a, b in zip(role, means)),
        )
        support = WeightedSupport.from_forecast(native.points, native.probabilities)
        assert support.expectation == pytest.approx(native.expected_points, abs=1e-9)
        for replacement in (*range(0, 700, 17), *native.points[::23]):
            exact = fsum(p * (x - replacement) for x, p in zip(native.points, native.probabilities)
                         if x > replacement + 1e-12)
            assert support.expected_replacement_gain(replacement) == pytest.approx(exact, abs=1e-9)
    assert WeightedSupport.from_forecast([0, 200], [0.5, 0.5]).expected_replacement_gain(125) == 37.5
    assert WeightedSupport.from_forecast([100], [1.0]).expected_replacement_gain(125) == 0


def test_weighted_scenario_shapley_matches_direct_legacy_economy():
    from fsffl.value.shapley_intrinsic import monte_carlo_shapley_scenarios
    points = (0, 144, 320)
    probabilities = (0.3, 0.5, 0.2)
    support = WeightedSupport.from_forecast(points, probabilities)
    players = [('a', 'QB', support.expectation), ('b', 'QB', 115), ('c', 'QB', 185)]
    caps = (((0, 1, 2, 3), 1),)
    brute = monte_carlo_shapley_scenarios(
        players, {'a': (support.expectation, *points), 'b': (115,), 'c': (185,)},
        caps, permutations=50,
    )
    actual = monte_carlo_shapley_scenarios(
        players, {'a': (support.expectation, 0), 'b': (115,), 'c': (185,)},
        caps, permutations=50, weighted_outcomes={'a': support},
    )
    assert actual.estimates['a'][0] == brute.estimates['a'][0]
    assert actual.estimates['a'][1] == pytest.approx(
        fsum(x * p for x, p in zip(brute.estimates['a'][1:], probabilities)), abs=1e-9,
    )
    assert actual.estimates['b'] == brute.estimates['b']
    assert actual.estimates['c'] == brute.estimates['c']
    assert actual.full_value == brute.full_value
    with pytest.raises(ValueError, match='match the baseline'):
        monte_carlo_shapley_scenarios(
            [('a', 'QB', 20)], {'a': (20, 0)}, caps, permutations=2, weighted_outcomes={'a': support},
        )
