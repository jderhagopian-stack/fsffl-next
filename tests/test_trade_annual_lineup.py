from datetime import datetime, timezone
from types import SimpleNamespace as S

from fsffl.forecast.future_contract import CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
from fsffl.product.trade_annual_lineup import annual_trade_lineups
from fsffl.team_utility.lineup import Position, RosterSlot


def _fixture():
    values = {"old": 270, "cut": 205, "new": 285, "own": 150, "partner": 160}
    players = [S(player_id=p, position=Position.QB) for p in values]
    rules = S(lineup=[S(slot=RosterSlot.QB, count=2)])
    state = S(league=S(season=2026, rules=rules), players=players,
              as_of=datetime(2026, 12, 7, tzinfo=timezone.utc))

    def with_roster(a, b):
        def roster(team, ids):
            return S(team_id=team, roster=[S(player_id=p, slot=RosterSlot.BENCH) for p in ids])
        return S(**vars(state), team_states=[roster("a", a), roster("b", b)])

    before = with_roster(["old", "cut", "own"], ["new", "partner"])
    after_trade = with_roster(["new", "cut", "own"], ["old", "partner"])
    legal = with_roster(["new", "own"], ["old", "partner"])
    forecasts = [S(player_id=p, position=Position.QB, year_index=i, central_expectation=v)
                 for i in (2, 3) for p, v in values.items()]
    future = S(evaluation_season=2026, scoring_coordinate=CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE,
               forecasts=forecasts)
    return before, after_trade, legal, future


def test_annual_projection_uses_exact_roster_after_cuts_for_both_teams():
    before, after_trade, legal, future = _fixture()
    actual = annual_trade_lineups(before, legal, future, ("a", "b"))
    gross = annual_trade_lineups(before, after_trade, future, ("a", "b"))
    assert gross["a"][0]["delta"] == 15
    assert actual["a"][0] == dict(year=2027, before=475, after=435, delta=-40, reason=None)
    assert actual["b"][0] == dict(year=2027, before=445, after=430, delta=-15, reason=None)
    assert actual["a"][1]["year"] == 2028


def test_fixed_rosters_can_have_zero_lineup_change_while_only_picks_move():
    before, _, _, future = _fixture()
    assert annual_trade_lineups(before, before, future, ("a", "b"))["a"][0]["delta"] == 0


def test_unavailable_forecast_and_incomplete_lineup_are_never_zero():
    before, _, legal, future = _fixture()
    future.forecasts = [r for r in future.forecasts if r.player_id != "own" or r.year_index != 3]
    result = annual_trade_lineups(before, legal, future, ("a", "b"))
    assert result["a"][0]["delta"] == -40
    assert result["a"][1]["delta"] is None
    assert result["b"][1]["delta"] == -15
    assert annual_trade_lineups(before, legal, None, ("a", "b"))["a"][0]["reason"] == "forecast_unavailable"


def test_unknown_bench_keeps_only_the_proven_change_and_never_a_total():
    before, after, _, future = _fixture()
    future.forecasts = [r for r in future.forecasts if r.player_id != "own"]
    result = annual_trade_lineups(before, after, future, ("a", "b"))
    # Even an elite unknown QB displaces the same second starter in both lineups.
    assert result["a"][0] == dict(year=2027, before=None, after=None, delta=15,
                                  reason=None, change_only=True)
    assert result["b"][0]["delta"] == -15
    assert annual_trade_lineups(before, before, future, ("a",))["a"][0]["delta"] == 0
    for score in (-50, 0, 205, 275, 500):
        full = S(**{**vars(future), "forecasts": [*future.forecasts,
                 S(player_id="own", position=Position.QB, year_index=2, central_expectation=score)]})
        assert annual_trade_lineups(before, after, full, ("a",))["a"][0]["delta"] == 15


def test_marginal_starter_can_be_displaced_and_trade_of_unknown_cannot_cancel():
    before, after, _, future = _fixture()
    for row in future.forecasts:
        if row.player_id == "cut":
            row.central_expectation = 320
    future.forecasts = [r for r in future.forecasts if r.player_id != "own"]
    actual = annual_trade_lineups(before, after, future, ("a",))["a"][0]
    assert actual["delta"] is None and actual["reason"] == "lineup_coverage_incomplete"
    # A roster transfer is a different unknown even at the same position.
    after.team_states[0].roster[-1].player_id = "partner"
    future.forecasts = [r for r in future.forecasts if r.player_id != "partner"]
    assert annual_trade_lineups(before, after, future, ("a",))["a"][0]["delta"] is None
    after.team_states[0].roster[-1].slot = RosterSlot.IR
    actual = annual_trade_lineups(before, after, future, ("a",))["a"][0]
    assert actual["after"] == 605 and actual["before"] is None and actual["delta"] is None


def test_two_missing_superflex_candidates_must_also_cancel_together():
    before, after, _, future = _fixture()
    before.league.rules.lineup = [S(slot=RosterSlot.QB, count=1), S(slot=RosterSlot.SUPERFLEX, count=1)]
    before.players.append(S(player_id="extra", position=Position.QB))
    for state in (before, after):
        state.team_states[0].roster.append(S(player_id="extra", slot=RosterSlot.BENCH))
    future.forecasts = [r for r in future.forecasts if r.player_id != "own"]
    # Either QB alone replaces "cut". Both together erase the trade's gain.
    assert annual_trade_lineups(before, after, future, ("a",))["a"][0]["delta"] is None
    before.team_states[0].roster[-1].slot = after.team_states[0].roster[-1].slot = RosterSlot.TAXI
    assert annual_trade_lineups(before, after, future, ("a",))["a"][0]["delta"] == 15
