
import pytest

from fsffl.forecast.future_contract import (
    CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE as POINTS,
    FutureForecastContract, FuturePlayerHorizonForecast,
)
from fsffl.forecast.native_y23_distribution import NativeY23Distribution
from fsffl.product.qualified_y23_authority import VERSION, select_annual_forecast


def row(player, year, *, model="previous", points=80.0, path=None, position="QB"):
    return FuturePlayerHorizonForecast(
        player_id=player, position=position, evaluation_season=2026,
        year_index=year, target_season=2025+year, central_expectation=points,
        scoring_coordinate=POINTS, model_version=model, source="fixture",
        evidence_path=path,
    )


def contract(rows, model="previous"):
    return FutureForecastContract(
        evaluation_season=2026, scoring_coordinate=POINTS,
        forecast_model_version=model, forecast_source="fixture", forecasts=tuple(rows),
    )


def native(points, risk=0.2):
    return NativeY23Distribution((0.0, points/(1-risk)), (risk, 1-risk), points)


def test_one_selection_preserves_exact_approved_forecasts_and_all_other_horizons():
    incumbent = contract([row(name, y) for name in ("A", "B", "C") for y in (2, 3, 4)])
    qualified = contract(
        [row("A", y, model=VERSION, points=100.0+y) for y in (2, 3)]
        + [row("B", y, points=65.0+y, path="y23:retained-incumbent:verified") for y in (2, 3)],
        VERSION,
    )
    support = {("A", y): native(100.0+y) for y in (2, 3)}
    got = select_annual_forecast(incumbent, qualified, native_support=support, exact_source_identity="snapshot")
    assert got.mode == "qualified"
    assert got.source_for("A", 2) == "qualified"
    assert got.source_for("B", 2) == got.source_for("C", 3) == "unavailable"
    assert got.source_for("No data", 3) == "unavailable"
    assert got.source_for("A", 4) is None
    by_id = {(r.player_id, r.year_index): r for r in got.contract.forecasts}
    assert by_id["A", 2] == qualified.forecasts[0]
    assert ("B", 3) not in by_id and ("C", 2) not in by_id
    assert got.for_valuation(frozenset({"A", "B", "C"})).contract.player_ids == ("A",)
    assert all(by_id[r.player_id, 4] == r for r in incumbent.forecasts if r.year_index == 4)
    # The same point means with different risk cannot reuse valuation caches.
    changed = {**support, ("A", 2): native(102.0, 0.4)}
    assert got.fingerprint != select_annual_forecast(
        incumbent, qualified, native_support=changed, exact_source_identity="snapshot",
    ).fingerprint
    assert got.fingerprint == select_annual_forecast(
        incumbent, qualified, native_support=dict(reversed(list(support.items()))),
        exact_source_identity="snapshot",
    ).fingerprint


def test_unqualified_snapshot_does_not_reactivate_previous_model():
    incumbent = contract([row("A", y) for y in (2, 3)])
    with pytest.raises(ValueError, match="No canonical"):
        select_annual_forecast(incumbent, None, native_support={}, exact_source_identity=None)
    with pytest.raises(ValueError, match="no owned Forecast"):
        select_annual_forecast(incumbent, None, native_support={}, exact_source_identity="stale")


def test_mismatched_or_incomplete_candidate_pair_fails_before_publication():
    incumbent = contract([row("A", y) for y in (2, 3)])
    q = contract([row("A", y, model=VERSION) for y in (2, 3)], VERSION)
    support = {(r.player_id, r.year_index): native(r.central_expectation) for r in q.forecasts}
    with pytest.raises(ValueError, match="matching native support"):
        select_annual_forecast(incumbent, q, native_support={}, exact_source_identity="valid")
    with pytest.raises(ValueError, match="coherent player"):
        select_annual_forecast(incumbent, contract(q.forecasts[:1], VERSION),
                               native_support={("A", 2): support["A", 2]}, exact_source_identity="partial")
    with pytest.raises(ValueError, match="Forecast mean"):
        select_annual_forecast(incumbent, q, native_support={**support, ("A", 3): native(81)},
                               exact_source_identity="mismatch")
    with pytest.raises(ValueError, match="position"):
        located_elsewhere = contract([row("A", y, model=VERSION, position="WR") for y in (2, 3)], VERSION)
        select_annual_forecast(incumbent, located_elsewhere, native_support=support, exact_source_identity="wrong-id")


def test_annual_coverage_counts_do_not_mix_gaps_with_approved_zero_or_leak_ids():
    from types import SimpleNamespace as NS
    from fsffl.product.qualified_y23_authority import annual_coverage_counts
    from fsffl.state.models import Position

    players = tuple(NS(player_id=pid, position=Position.WR) for pid in ("a", "b", "c", "d", "e"))
    state = NS(players=players, team_states=(NS(roster=players[:4]),), completed_through_week=15)
    rows = [NS(player_id=p.player_id, year_index=y, position=p.position)
            for p in players for y in (2, 3)]
    rows[1].position = Position.QB
    del rows[2]
    forecast = NS(forecasts=rows, provenance={"completed_week": 13})
    lenses = [{"player_id": "c", "intrinsic_value_index": 0, "career_intrinsic_index": None}]
    assert annual_coverage_counts(state, forecast, lenses) == dict(
        state_week=15, forecast_week=13, rostered=4, missing_pair=2, unrostered_pairs=1,
        paired_missing_three_year=1, paired_missing_career=2,
    )
