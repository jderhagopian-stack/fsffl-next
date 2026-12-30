"""Championship reporting is driven by verified games, independently of forecast coverage."""
from types import SimpleNamespace

import pytest

from fsffl.product.weekly_report import build_weekly_report
from tests.browser.weekly_final_fixture import championship_fixture
from tests.test_postseason_continuity import rounds, saved_state, run


@pytest.mark.parametrize("superflex", [False, True])
def test_final_weekly_starters_and_fallbacks(superflex):
    state, evidence, prep = championship_fixture(saved_state(16, rounds()), superflex)
    context = SimpleNamespace(league_state_id=state.state_id)
    sim = SimpleNamespace(league_view=SimpleNamespace(context=context), scenario_preparation=prep,
                          simulation_result=run(state))

    def edition():
        return build_weekly_report(state, sim, forecast_evidence=evidence)

    issue = edition()
    playoff = issue["playoff"]
    assert playoff["title_race"] == {"simulations": 128, "provisional": False}
    assert len(playoff["final"]["meetings"]) == 2
    game = issue["matchups"][0]
    assert [playoff["final"]["seeds"][game[k]] for k in ("a", "b")] == [1, 2]
    slots = playoff["final"]["starters"]["slots"]
    assert ("SUPERFLEX" in slots) == superflex
    for i, side in enumerate(("a", "b")):
        assert sum(p["points"] for pair in slots.values() for p in pair[i]) == game[side+"_scoring"]["mean"]
        assert sum(playoff["final"]["all_play"][game[side]]) == 154
    assert sorted(row["team_id"] for row in issue["offseason"]) == playoff["eliminated"]
    assert sum(row["newly_out"] for row in issue["offseason"]) == 2
    context.warnings = (SimpleNamespace(code="provisional_bench_coverage"),)
    assert edition()["playoff"]["title_race"]["provisional"]
    evidence.simulation_source_state_id = "stale"
    assert edition()["playoff"]["final"]["starters"] is None
    evidence.simulation_source_state_id = state.state_id
    context.forecast_evaluation_as_of = state.as_of.replace(year=state.as_of.year + 1)
    assert edition()["playoff"]["final"]["starters"] is None
    context.forecast_evaluation_as_of = state.as_of
    context.as_of = state.as_of.replace(year=state.as_of.year - 1)
    assert edition()["playoff"]["title_race"] is None
    context.as_of = state.as_of
    panel = prep.forward_weekly_scoring
    prep.forward_weekly_scoring = tuple(r for r in panel if r.team_id != game["a"])
    assert edition()["playoff"]["final"]["starters"] is None
    assert edition()["playoff"]["title_race"] is not None
    prep.forward_weekly_scoring = panel
    prep.forecast_fingerprint = "wrong"
    assert edition()["playoff"]["final"]["starters"] is None
    sim.scenario_preparation = None
    assert edition()["playoff"]["title_race"] and not edition()["matchups"][0]["a_scoring"]
    context.league_state_id = "different"
    assert edition()["playoff"]["title_race"] is None


def test_title_preview_is_not_a_calendar_or_a_review():
    for week in (14, 15, 17):
        assert "final" not in build_weekly_report(saved_state(week, rounds()), None)["playoff"]
    state = saved_state(16, rounds())
    assert build_weekly_report(state.model_copy(update={"winners_bracket": ()}), None)["playoff"] is None
    partial = state.model_copy(update={"matchups": state.matchups[1:]})
    issue = build_weekly_report(partial, None)
    assert issue["playoff"]["final"]["all_play"] == {}
    assert issue["playoff"]["final"]["seeds"] == {}
    assert issue["playoff"]["final"]["starters"] is None


@pytest.mark.parametrize("size", [4, 8])
def test_other_brackets_follow_the_tree_without_byes(size):
    from fsffl.state.postseason import BracketGame

    state = saved_state(16, rounds())
    start = 16 if size == 4 else 15
    if size == 4:
        # Complete the extra regular-season week so the recap uses season comparisons.
        extra = tuple(g.model_copy(update={"week": 15}) for g in state.matchups if g.week == 14)
        state = state.model_copy(update={"matchups": state.matchups + extra})
    rules = state.league.rules.model_copy(update=dict(playoff_team_count=size, playoff_start_week=start,
                                                     fantasy_regular_season_end_week=start-1, playoff_rules=None))
    teams = [(team.team_id, None) for team in state.teams[:size]]
    games = []
    for week in range(start, 18):
        winners = []
        for (left, a), (right, b) in zip(teams[::2], teams[1::2]):
            pending = week == 17
            games.append(BracketGame(game=len(games)+1, week=week, left=left, right=right,
                left_from=a, right_from=b, left_points=None if pending else 112, right_points=None if pending else 108,
                winner=None if pending else left, loser=None if pending else right))
            winners.append((left, len(games)))
        teams = winners
    state = state.model_copy(update=dict(league=state.league.model_copy(update=dict(rules=rules)),
                                         winners_bracket=tuple(games)))
    issue = build_weekly_report(state, None)
    assert issue["playoff"]["final"]["starters"] is None
    assert len(issue["recap"]) == 2 and len(issue["offseason"]) == 10
    exits = [row["analysis"] for row in issue["offseason"] if row["newly_out"]]
    assert len(exits) == 2
    assert all("bye" not in text.lower() for text in exits)
    if size == 4:
        assert all(text.startswith("In the semifinal") for text in exits)


def test_complete_finalists_when_only_an_eliminated_bench_is_missing():
    from fsffl.forecast.models import ForecastHorizon
    from fsffl.state.models import RosterSlot
    from fsffl.team_utility import optimize_team_lineup

    state, evidence, _ = championship_fixture(saved_state(16, rounds()))
    title = state.winners_bracket[-1]
    ids = (title.left, title.right)
    out = next(t for t in state.team_states if t.team_id not in ids)
    bench = out.roster[-1].model_copy(update={"slot": RosterSlot.BENCH})
    changed = out.model_copy(update={"roster": (*out.roster[:-1], bench)})
    state = state.model_copy(update={"team_states": tuple(
        changed if t == out else t for t in state.team_states)})
    evidence.simulation_source_state_id = state.state_id
    evidence.simulation_missing_player_ids = (bench.player_id,)
    evidence.uncertainty_ready = True
    evidence.simulation_forward_forecasts = tuple(
        r for r in evidence.simulation_forward_forecasts if r.player_id != bench.player_id)
    context = SimpleNamespace(league_state_id=state.state_id, forecast_evaluation_as_of=state.as_of,
                              warnings=[SimpleNamespace(code="postseason_bench_coverage"),
                                        SimpleNamespace(code="weekly_mean_decomposition_provisional")])
    views = [SimpleNamespace(team_id=tid, optimized_lineup=optimize_team_lineup(
        state, evidence.simulation_forward_forecasts, team_id=tid, as_of=state.as_of,
        horizon=ForecastHorizon.REST_OF_SEASON, allow_unfilled_slots=True)) for tid in ids]
    sim = SimpleNamespace(league_view=SimpleNamespace(context=context), scenario_preparation=None,
                          team_views=views, simulation_result=run(state))

    def final():
        return build_weekly_report(state, sim, forecast_evidence=evidence)["playoff"]["final"]

    assert final()["starters"]["slots"]["QB"] and final()["weekly_bridge"]
    context.warnings = []
    assert not final()["starters"]
    context.warnings = [SimpleNamespace(code="postseason_bench_coverage")]
    views[0].optimized_lineup = views[1].optimized_lineup
    assert not final()["starters"]


def test_half_win_qualifies_the_bye_but_an_unresolved_standings_tie_does_not():
    from fsffl.product.weekly_final import confirmed_seeds

    rules = SimpleNamespace(seeding_policy="overall_standings", bye_seeds=(1, 2),
                            standings_tiebreak_policy="wins_then_points_for_then_team_id_v1",
                            playoff_team_count=6)
    teams = [dict(id=i, record=[wins, 14-wins-ties, ties], history=[dict(points=points)])
             for i, (wins, ties, points) in enumerate(
                 [(12, 0, 110), (9, 1, 100), (9, 0, 120), (8, 0, 97), (7, 0, 92), (6, 0, 90)])]
    playoff = dict(knocked_out=[1, 2, 3, 4], rounds=[{}, dict(games=[
        dict(left=i, right=i+2, left_from=None, right_from=i+1) for i in (0, 1)]),
        dict(games=[dict(left=0, right=5)])])
    assert confirmed_seeds(teams, rules, playoff)[1] == 2
    teams[2].update(record=[9, 4, 1], history=[dict(points=100)])
    assert not confirmed_seeds(teams, rules, playoff)


def test_saved_bench_move_requires_a_complete_weekly_projection():
    from fsffl.state.models import RosterSlot

    state, evidence, _ = championship_fixture(saved_state(16, rounds()))
    finalist = state.winners_bracket[-1].left
    team = next(t for t in state.team_states if t.team_id == finalist)
    current = next(r for r in team.roster if r.slot == RosterSlot.WR)
    replacement = current.model_copy(update={"player_id": "reserve"})
    player = next(p for p in state.players if p.player_id == current.player_id)
    ps = next(p for p in state.player_states if p.player_id == current.player_id)
    roster = tuple(r if r != current else r.model_copy(update={"slot": RosterSlot.BENCH})
                   for r in team.roster) + (replacement,)
    state = state.model_copy(update={
        "players": (*state.players, player.model_copy(update={"player_id": "reserve", "full_name": "Reserve"})),
        "player_states": (*state.player_states, ps.model_copy(update={"player_id": "reserve"})),
        "team_states": tuple(t if t != team else t.model_copy(update={"roster": roster}) for t in state.team_states),
    })
    rows = evidence.simulation_forward_forecasts
    original = next(f for f in rows if f.player_id == current.player_id)
    rows = (*rows, original.model_copy(update={"player_id": "reserve",
                                              "distribution": original.distribution.model_copy(update={"mean": 1})}))
    evidence.simulation_forward_forecasts = rows
    evidence.simulation_source_state_id = state.state_id
    from fsffl.product.simulation_runtime import simulation_forecast_dependency_fingerprint
    from fsffl.product.weekly_final import starter_comparison
    from fsffl.team_utility.scoring import build_bye_aware_weekly_team_scoring_panel

    ids = (finalist, state.winners_bracket[-1].right)
    prep = SimpleNamespace(forecast_fingerprint=simulation_forecast_dependency_fingerprint(
        rows, forecast_model_version=evidence.model_version))
    panel = {r.team_id: r for r in build_bye_aware_weekly_team_scoring_panel(
        state, rows, team_ids=ids, weeks=(17,), as_of=state.as_of, horizon=original.horizon)}
    result = starter_comparison(state, prep, evidence, 17, ids, panel, None)
    assert result["decisions"] == {finalist: {"incoming": [player.full_name], "outgoing": ["Reserve"]}}
    panel.pop(finalist)
    assert starter_comparison(state, prep, evidence, 17, ids, panel, None) is None


@pytest.mark.parametrize("slot", ["BENCH", "IR", "TAXI"])
def test_offseason_does_not_mistake_an_older_fill_in_for_a_qb_vacancy(slot):
    from datetime import timedelta
    from fsffl.product.weekly_final import final_offseason, offseason_rosters
    from fsffl.state.models import RosterEntry, RosterSlot

    state, _, _ = championship_fixture(saved_state(16, rounds()))
    team = state.team_states[0]
    qb = next(r for r in team.roster if r.slot == RosterSlot.QB)
    old = next(p for p in state.players if p.player_id == qb.player_id)
    status = next(p for p in state.player_states if p.player_id == qb.player_id)
    star = old.model_copy(update={"player_id": "star", "full_name": "Younger Star"})
    extra = RosterEntry(player_id="star", slot=RosterSlot(slot))
    roster = team.model_copy(update={"roster": (*team.roster, extra)})
    others = tuple(p for p in state.player_states if p.player_id != qb.player_id)
    state = state.model_copy(update={
        "team_states": (roster, *state.team_states[1:]),
        "players": (*state.players, star),
        "player_states": (*others, status.model_copy(update={"age_years": 37}),
                          status.model_copy(update={"player_id": "star", "age_years": 24,
                                                    "nfl_injured_reserve": slot == "IR"})),
    })
    prices = [SimpleNamespace(asset_id=p.player_id, asset_kind="player", market_context_id="dynasty",
                              score=8000 if p == star else 500, as_of=state.as_of,
                              authority_status="authoritative_market_cardinal")
              for p in state.players if p.position.value == "QB"]
    values = SimpleNamespace(league_state_id=state.state_id, market_context_id="dynasty",
                             fsffl_cardinal_values=prices)
    def report():
        rooms = offseason_rosters(state, None, values)[team.team_id]
        assert sum(map(len, rooms.values())) == len(roster.roster)
        row = {}
        final_offseason(row, state, {"id": team.team_id}, None, {}, [(2, {})], True, False, rooms, opening_week=15)
        return row["question"]

    assert "Younger Star" in report()
    assert {"BENCH": "bench", "IR": "on IR", "TAXI": "taxi squad"}[slot] in report()
    assert "succession" not in report()
    values.league_state_id = "different"
    assert "trade value" not in report()
    values.league_state_id = state.state_id
    prices[-1].as_of = state.as_of + timedelta(days=1)
    assert "trade value" not in report()
