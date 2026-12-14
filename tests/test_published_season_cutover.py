from types import SimpleNamespace

import pytest

from fsffl.forecast.models import ForecastHorizon
from fsffl.product.analytics_studio import _lineup, published_lineups
from fsffl.product.current_position_depth import build_current_position_depth_from_outlook
from fsffl.product.current_season_reads import attach_season_measures, current_team_views, present_player_season
from fsffl.product.season_comparison_runtime import SeasonComparisonService
from fsffl.product.simulation_forecasts import current_forecast_coordinates
from fsffl.product.trade_analysis_runtime import _projected_starter_map
from fsffl.state.models import LineupRequirement, Position, RosterSlot
from tests.test_current_position_depth import NOW, _forecast, _state
from tests.test_season_comparison import Store, context, packet


def test_lineup_read_and_trade_cut_protection_change_with_outlook():
    state = _state()
    rules = state.league.rules.model_copy(update={"lineup": (LineupRequirement(slot=RosterSlot.WR, count=1),)})
    state = state.model_copy(update={"league": state.league.model_copy(update={"rules": rules}), "completed_through_week": 13})
    ids = ("b-wr1", "b-wr2")
    frozen = tuple(_forecast(pid, Position.WR, pts) for pid, pts in zip(ids, (214.1, 280.0)))
    view = dict(team_id="b", known_age_count=2, roster_average_age=26, known_starter_age_count=1,
                context={"league_state_id": state.state_id, "league_id": state.league.league_id},
                players=[dict(player_id=row.player_id, position="WR", full_name=name, age_years=age,
                              projected_starter=name=="Peer", season_fantasy_points_projection=row.distribution.mean)
                         for row, name, age in zip(frozen, ("Lamb", "Peer"), (27, 25))])
    for total, selected in ((230.0, "b-wr2"), (308.4, "b-wr1")):
        season = tuple(_forecast(pid, Position.WR, pts) for pid, pts in zip(ids, (total, 250.0)))
        depth = build_current_position_depth_from_outlook(state, season_outlook=season,
            evidence_basis="current_rest_of_season", completed_through_week=13)
        surface = dict(league_state_id=state.state_id, publication_generation_id="pub", team_views=[view],
                       current_position_depth=depth.model_dump(mode="json"))
        displayed, = current_team_views(surface)
        assert displayed["current_lineup_complete"]
        assert [p["player_id"] for p in displayed["players"] if p["projected_starter"]] == [selected]
        views, _ = published_lineups(surface, state.state_id, "pub", state.league.league_id)
        lineup = _lineup(views["b"])
        assert lineup["starters"][0]["points"] == max(total, 250.0)
        assert lineup["pointsAge"] == displayed["projected_points_age"] == (27 if selected==ids[0] else 25)

        # An acquired player brings future points only. Both have already scored 200.
        ros = tuple(_forecast(pid, Position.WR, pts-200).model_copy(update={"horizon": ForecastHorizon.REST_OF_SEASON})
                    for pid, pts in zip(ids, (total, 250.0)))
        evidence = SimpleNamespace(league_scored_forecasts=frozen, simulation_forward_forecasts=ros,
                                   simulation_source_state_id=state.state_id, simulation_evaluation_as_of=NOW)
        forecasts, horizon, cutoff = current_forecast_coordinates(state, evidence)
        protected = _projected_starter_map(state, forecasts, ("b",), horizon=horizon, forecast_as_of=cutoff)
        assert protected["b"] == {selected}
        evidence.simulation_forward_forecasts = None
        with pytest.raises(ValueError, match="published rest-of-season"):
            current_forecast_coordinates(state, evidence)
        assert [r.distribution.mean for r in frozen] == [214.1, 280.0]

    # A missing starter cannot make the other players look like 100% of production.
    depth = surface["current_position_depth"]
    depth["slots"][0]["configured_count"] += 1
    displayed, = current_team_views(surface)
    assert not displayed["current_lineup_complete"] and displayed["projected_points_age"] is None
    views, _ = published_lineups(surface, state.state_id, "pub", state.league.league_id)
    assert _lineup(views["b"])["starters"] == []
    depth["publication_generation_id"] = "newer"
    displayed, = current_team_views(surface)
    assert all(p["season_fantasy_points_projection"] is None for p in displayed["players"])


def test_bulk_and_player_read_the_same_bound_rows_on_warm_and_restored_reads():
    state = _state()
    runtime = context(state)
    store = Store()
    def comparison(s, **kwargs):
        base = dict(season=s.league.season, completed_through_week=13, status="ready")
        return {**packet(s), "season": s.league.season, "players": {
            "lamb": dict(base, preseason_points=214.1, actual_points=220, ros_points=88.4, outlook_points=308.4),
            "lamar": dict(base, actual_points=81.08, ros_points=0, outlook_points=81.08, participation_assumption=True),
            "free": dict(base, actual_points=50, ros_points=30, outlook_points=80, ros_basis="fsffl:preseason_remaining_prior"),
            "only-preseason": dict(base, status="partial", preseason_points=212, ros_points=None, outlook_points=None),
            "final": dict(base, completed_through_week=18, actual_points=94, ros_points=0, outlook_points=94)}}
    service = SeasonComparisonService(persistence_store=store, builder=comparison)
    service.prepare(runtime)
    restarted = SeasonComparisonService(persistence_store=store, builder=lambda *a, **kw: pytest.fail("GET rebuilt Forecast"))
    specs = [dict(player_id=p, season_fantasy_points_projection=999, roster_status="available" if p=="free" else "rostered")
             for p in ("lamb", "lamar", "free", "only-preseason", "unknown", "final")]
    before = store.reads
    published = restarted.published_comparison(runtime)
    board = attach_season_measures({"players": specs}, published)
    assert store.reads == before+1
    assert board["all_player_forecast"]["covered_players"] == 4
    future = dict(year_index=2, fantasy_points=333)
    for indexed in board["players"]:
        pid = indexed["player_id"]
        current = restarted.player(runtime, pid)
        shown = present_player_season({"rows": [dict(year_index=1, fantasy_points=999), future]}, current)
        assert shown["rows"][-1] == future
        assert shown["current_projected_stats"]["fantasy_points"] == indexed["season_fantasy_points_projection"]
        if indexed["season_forecast_status"] == "ready":
            y1 = shown["rows"][0]
            assert y1["projected_games"] is None and y1["uncertainty"] == {}
            assert shown["current_projected_stats"]["stats"] == {}
            assert y1["fantasy_ppg"] == indexed["season_ppg_17"] == y1["fantasy_points"]/17
        else:
            assert shown["rows"] == [future]
    lamb, lamar, free, prior, unknown, final = board["players"]
    assert (lamb["preseason_points"], lamb["season_fantasy_points_projection"]) == (214.1, 308.4)
    assert lamar["season_fantasy_points_projection"] == 81.08 and "no additional" in lamar["season_forecast_reason"]
    assert free["season_fantasy_points_projection"] == 80 and "prior-based" in free["season_forecast_reason"]
    assert prior["season_fantasy_points_projection"] is unknown["season_fantasy_points_projection"] is None
    assert final["season_fantasy_points_projection"] == 94 and final["season_forecast_reason"] == "Final season actuals"
    assert store.reads == before+1 and store.writes == 1
    runtime.forecast_evidence.simulation_source_state_id = "different"
    assert restarted.published_comparison(runtime) is None
    assert restarted.player(runtime, "lamb").get("outlook_points") is None


def test_publication_receipt_survives_restart_and_rejects_unpublished_same_state_replacement():
    state = _state()
    runtime = context(state)
    store = Store()
    prepared = SeasonComparisonService(persistence_store=store, builder=lambda s, **kw: packet(s))
    prepared.prepare(runtime)
    receipt = prepared.published_comparison(runtime, preparing=True)["prepared_at"]
    calls = []
    surface = {"league_state_id": state.state_id, "publication_generation_id": runtime.publication_generation_id,
               "season_comparison_prepared_at": receipt, "current_position_depth": {
                   "league_state_id": state.state_id, "league_id": state.league.league_id, "players": []}}
    restored = SeasonComparisonService(persistence_store=store, builder=lambda s, **kw: packet(s),
        published_depth_loader=lambda ctx: calls.append(ctx.publication_generation_id) or surface)
    runtime.forecast_evidence = None
    assert restored.published_comparison(runtime)["prepared_at"] == receipt
    restored.prepare(runtime, force=True)
    assert not restored.published_comparison(runtime)["players"]
    assert calls == ["generation-1"]
    runtime.publication_generation_id = "different-publication"
    assert restored.published_comparison(runtime) is None


def test_expected_retains_only_quantiles_from_the_published_season_distribution():
    comparison = dict(status="ready", season=2026, outlook_points=308.4,
                      outlook_distribution={"mean": 308.4, "p10": 287.0, "p90": 324.0})
    y1, = present_player_season({"rows": []}, comparison)["rows"]
    assert y1["uncertainty"] == {"p10": 287.0, "p90": 324.0}
    assert y1["projected_games"] is None
    comparison["outlook_distribution"]["mean"] = 214.1
    y1, = present_player_season({"rows": []}, comparison)["rows"]
    assert y1["uncertainty"] == {}


def test_pre_receipt_generation_rejects_newer_roster_total_with_same_forward_cutoff():
    state = _state()
    runtime = context(state)
    store = Store()
    published = {"publication_generation_id": runtime.publication_generation_id, "league_state_id": state.state_id,
                 "current_position_depth": {"league_state_id": state.state_id, "league_id": state.league.league_id,
                    "completed_through_week": 13, "players": [{"player_id": "wr", "season_outlook_points": 250.0}]}}
    def prepared(s, **kwargs):
        return {**packet(s), "completed_through_week": 13, "players": {
            "wr": {"outlook_points": 280.0, "status": "ready"},
            "unrostered": {"outlook_points": 160, "status": "ready"}}}
    service = SeasonComparisonService(persistence_store=store, builder=prepared, published_depth_loader=lambda _: published)
    service.prepare(runtime)
    assert service.player(runtime, "wr")["outlook_points"] == 250.0
    assert service.player(runtime, "unrostered")["status"] == "unavailable"
