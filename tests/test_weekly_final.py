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
    assert sum(row["newly_out"] for row in issue["offseason"]) == 2
