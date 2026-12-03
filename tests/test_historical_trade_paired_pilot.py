"""Acceptance gates for one real, historical, anonymized frozen trade replay."""
import json
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT / "scripts/research/bo_nix_historical_counterfactual.py"))
load = MODULE["load_and_validate"]
build_request = MODULE["build_request"]
execute = MODULE["execute_paired_experiment"]


def test_frozen_real_source_parity_and_complete_league_schedule():
    case = load()
    assert case["source"]["forecast_artifact_id"] == 6642
    assert case["source"]["sim_pre_artifact_id"] == 6643
    assert case["source"]["sim_post_artifact_id"] == 6672
    assert case["validation"]["max_preteam_weekly_mean_error"] < 1e-8
    assert case["validation"]["max_postteam_weekly_mean_error"] < 1e-8
    assert len(case["completed_matchups"]) == 18
    assert len(case["remaining_matchups"]) == 66
    assert len(case["weekly_scoring"]) == 168
    assert case["market_snapshot"]["artifact_id"] == 6644
    assert len(case["market_snapshot"]["asset_quotes"]) == 6
    assert case["market_snapshot"]["ball_knower"]["net_after_cut"] == 80
    assert case["market_snapshot"]["bing_bong"]["net"] == -266
    assert all(
        item["slot_certainty"] == "generic_unknown_slot"
        for item in case["market_snapshot"]["asset_quotes"]
        if item["kind"] == "pick"
    )


def test_actual_executed_trade_deltas_are_source_based_not_current_forecasts():
    case = load()
    old = {z["team_id"]: z for z in case["weekly_scoring"] if z["week"] == 4}
    assert old["T11"]["scenario_mean"] - old["T11"]["baseline_mean"] == pytest.approx(
        54.6347257534828 / 17, abs=1e-9
    )
    assert old["T5"]["scenario_mean"] - old["T5"]["baseline_mean"] == pytest.approx(
        -70.090159569319 / 17, abs=1e-9
    )
    assert case["transaction"]["mandatory_cut"]["name"] == "Hunter Henry"


def test_fixture_rejects_future_score_and_changed_uninvolved_team(tmp_path):
    original = load()
    case = json.loads(json.dumps(original))
    case["remaining_matchups"][0]["home_points"] = 180
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(case), encoding="utf-8")
    with pytest.raises(ValueError, match="future score"):
        load(path)
    case = json.loads(json.dumps(original))
    case["weekly_scoring"][0]["scenario_mean"] += 10
    path.write_text(json.dumps(case), encoding="utf-8")
    with pytest.raises(ValueError, match="non-participant forecast"):
        load(path)


def test_older_model_seed_not_mistaken_for_common_world_without_exact_topology():
    case = load()
    before = build_request(case, executed_trade=False, trials=120)
    after = build_request(case, executed_trade=True, trials=120)
    assert before.seed == after.seed
    assert before.rng_protocol == after.rng_protocol
    assert len(before.weekly_scoring) == len(after.weekly_scoring) == 132
    assert len(before.playoff_weekly_scoring) == len(after.playoff_weekly_scoring) == 36


def test_actual_existing_next4_simulation_engine_handles_paired_frozen_trade():
    result = execute(trials=150)
    assert result["simulation_count_per_world"] == 150
    assert result["source_scoring_parity_max_error"]["no_trade"] < 1e-8
    assert result["historical_market_value"]["ball_knower"]["net_after_cut"] == 80
    assert not result["legacy_pre_factual_baseline_model_comparison"]["comparable_to_current_factual_week_model"]
    for row in result["teams"].values():
        assert row["competitive_delta"]["regular_season_common_worlds"]
        assert row["competitive_delta"]["regular_season_comparison"] == "common_random_numbers"


def test_shared_summary_keeps_all_teams_and_points_effects():
    result = execute(trials=150)
    rows = result["all_league_teams"]
    assert len(rows) == 12
    assert rows["T5"]["remaining_regular_season_points"]["delta"] == pytest.approx(-45.428769188659, abs=1e-8)
    assert rows["T11"]["remaining_regular_season_points"]["delta"] == pytest.approx(35.263459604075, abs=1e-8)
    for tid, row in rows.items():
        if tid not in ("T5", "T11"):
            assert row["remaining_regular_season_points"]["delta"] == 0
        assert row["conservative_approximate_95pct_monte_carlo_halfwidth_bound"]["playoff_probability"] >= 0
    assert sum(row["competitive_delta"]["playoff_probability"] for row in rows.values()) == pytest.approx(0, abs=1e-9)
    assert sum(row["competitive_delta"]["championship_probability"] for row in rows.values()) == pytest.approx(0, abs=1e-9)


def test_reusable_request_builder_accepts_alternate_standard_bracket():
    # Synthetic settings variation only; not a second real historical case.
    case = load()
    case["governance"]["playoff_teams"] = 4
    case["weekly_scoring"] = [r for r in case["weekly_scoring"] if r["week"] != 17]
    request = build_request(case, executed_trade=False, trials=150)
    assert request.playoff_team_count == 4
    assert request.playoff_rules.round_weeks == (15, 16)
    assert len(request.playoff_weekly_scoring) == 24


def test_reusable_request_builder_rejects_missing_scoring_and_future_scores():
    case = load()
    case["weekly_scoring"].pop()
    with pytest.raises(ValueError, match="scoring panel coverage"):
        build_request(case, executed_trade=True, trials=150)
    case = load()
    case["remaining_matchups"][0]["away_points"] = 0
    with pytest.raises(ValueError, match="future scores"):
        build_request(case, executed_trade=False, trials=150)
    case = load()
    case["governance"]["playoff_teams"] = 12
    with pytest.raises(ValueError, match="unsupported historical"):
        build_request(case, executed_trade=False, trials=150)


def _canonical_scoring_case():
    from datetime import timedelta
    helpers = runpy.run_path(str(ROOT / 'tests/test_historical_trade_transition.py'))
    T0, T1, T2, SEASON, states, trade, roster_receipt = (helpers[k] for k in ('T0','T1','T2','SEASON','states','trade','roster_receipt'))
    from fsffl.state.models import LeagueState, LeagueRules, LineupRequirement, RosterSlot, NflTeamBye, Provenance, LeagueMatchup
    from fsffl.state.historical_coverage import HistoricalEvidenceKind as Kind, HistoricalEvidenceReceipt as Receipt
    from fsffl.forecast.models import ForecastObservation, ForecastDistribution, ForecastHorizon, ForecastMetric
    from fsffl.forecast.weekly_volatility import active_game_distribution
    before, after = states(2)
    prov = Provenance(source="synthetic", retrieved_at=T0, effective_at=T0)
    rules = LeagueRules(team_count=2, roster_size=1, lineup=(LineupRequirement(slot=RosterSlot.QB,count=1),),
                        scoring=(), playoff_team_count=2, fantasy_regular_season_end_week=1, playoff_start_week=2)
    updates = dict(league=before.league.model_copy(update={"rules":rules}),
                   completed_through_week=0,
                   nfl_team_byes=(NflTeamBye(season=2023,nfl_team="KC",week=3,provenance=prov),),
                   matchups=(LeagueMatchup(week=1,team_a_id="team-0",team_b_id="team-1",provenance=prov),),
                   player_states=tuple(p.model_copy(update={"provenance":prov}) for p in before.player_states))
    before = LeagueState.model_validate(before.model_copy(update=updates).model_dump())
    after = LeagueState.model_validate(after.model_copy(update=updates).model_dump())
    observations = tuple(ForecastObservation(
        player_id=p.player_id, position=p.position, horizon=ForecastHorizon.SEASON,
        metric=ForecastMetric.FANTASY_POINTS, period_start=T0, period_end=T0+timedelta(days=180),
        distribution=ForecastDistribution(mean=mean,stddev=50),
        source="synthetic",model_version="synthetic",as_of=T0,provenance=prov,
    ) for p,mean in zip(before.players,(340,170,100)))
    expected = {(w,team):active_game_distribution(season_mean=mean,position=before.players[0].position,games_per_team=17)
                for w in (1,2) for team,mean in (("team-0",340),("team-1",170))}
    tx = trade()
    def receipt(kind,id,at):
        return Receipt(season=SEASON,kind=kind,evidence_id=id,effective_at=at,available_at=at,
                       availability_basis="verified_archive",source="synthetic")
    return dict(season=SEASON,trade=tx,before=before,witness=after,
                before_receipt=roster_receipt(T0,"before"),after_receipt=roster_receipt(T2,"after"),
                transaction_receipt=receipt(Kind.TRANSACTIONS,tx.transaction_id,T1),
                forecast_receipt=receipt(Kind.FORECAST,"forecast",T0),forecast_state_id=before.state_id,
                forecasts=observations,effective_week=1,first_lineup_lock=T2,
                horizon=ForecastHorizon.SEASON,archived_baseline=expected)


def test_canonical_historical_scoring_reuses_trade_and_weekly_authorities():
    bridge = runpy.run_path(str(ROOT / "scripts/research/historical_trade_canonical_scoring.py"))
    case = _canonical_scoring_case()
    before, after = bridge["build_frozen_trade_scoring"](**case)
    b = {(r.week,r.team_id):r.mean_points for r in before}
    a = {(r.week,r.team_id):r.mean_points for r in after}
    assert b[(1,"team-0")] == pytest.approx(20)
    assert a[(1,"team-0")] == pytest.approx(10)
    assert a[(2,"team-1")] == pytest.approx(20)
    worlds = bridge["simulate_frozen_trade_worlds"](case["before"],(before,after),trials=150)
    assert len(worlds) == 2
    assert worlds[0].common_world_regular_season_coordinate == worlds[1].common_world_regular_season_coordinate


def test_canonical_historical_scoring_rejects_future_forecast_and_bad_baseline():
    bridge = runpy.run_path(str(ROOT / "scripts/research/historical_trade_canonical_scoring.py"))
    build = bridge["build_frozen_trade_scoring"]
    case = _canonical_scoring_case()
    case["forecast_receipt"] = case["forecast_receipt"].model_copy(update={"available_at":case["witness"].as_of})
    with pytest.raises(ValueError,match="Forecast unavailable"):
        build(**case)
    case = _canonical_scoring_case()
    case["archived_baseline"][(1,"team-0")] = (0,0)
    with pytest.raises(ValueError,match="parity failed"):
        build(**case)
    case = _canonical_scoring_case()
    case["first_lineup_lock"] = case["trade"].completed_at
    with pytest.raises(ValueError,match="lineup lock"):
        build(**case)
