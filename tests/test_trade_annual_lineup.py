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


def test_shortfalls_follow_players_before_and_after_the_legal_deal_only():
    before, _, legal, future = _fixture()
    for player in before.players:
        player.full_name = 'Name ' + player.player_id
    # A reserve on fantasy IR and a taxi player don't block the trade comparison.
    before.team_states[1].roster.extend([S(player_id='ir', slot=RosterSlot.IR),
                                         S(player_id='taxi', slot=RosterSlot.TAXI)])
    future.forecasts = [f for f in future.forecasts if f.year_index == 3 or f.player_id == 'partner']
    results = annual_trade_lineups(before, legal, future, ("a", "b"))
    for club in ("a", "b"):
        assert results[club][0]["delta"] is None
        assert "missing_forecasts" not in results[club][1]
    a, b = (results[club][0]["missing_forecasts"] for club in ("a", "b"))
    assert [(r["name"], r["before"], r["after"]) for r in a] == [
        ("Name cut", True, False), ("Name new", False, True),
        ("Name old", True, False), ("Name own", True, True),
    ]
    assert [(r["name"], r["before"], r["after"]) for r in b] == [
        ("Name new", True, False), ("Name old", False, True),
    ]
    assert results["b"][1]["delta"] == -15
