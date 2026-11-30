from datetime import date, datetime, UTC
from types import SimpleNamespace as N

from fsffl.product.trade_report_story import side_story, trade_one_liner
from fsffl.product.trade_annual_voice import LINES, choose_punchline
from fsffl.providers.trade_report_results import read_results


def test_public_results_drop_unfinished_games_and_ambiguous_ids():
    games=[dict(game_id="g",season="2027",game_type="REG",gameday="2027-09-10",home_score="7",away_score="0")]
    row=dict(player_display_name="Some Receiver",player_id="one",season="2027",season_type="REG",
             week="1",game_id="g",position="WR",rushing_yards="0",receiving_yards="61",rushing_tds="0",receiving_tds="1")
    assert list(read_results(2027,games,[row]).values())==[((date(2027,9,10),1,61,1),)]
    assert not read_results(2027,games,[row,dict(row,player_id="two")])
    assert not read_results(2027,[dict(games[0],home_score="")],[row])


def test_story_never_spends_future_results_or_recredits_a_transferred_player():
    dt=lambda day: datetime(2027,10,day,tzinfo=UTC)
    player=N(asset_ref="p",kind="player")
    m=N(event=N(roster_id=1,acquired=(player,),occurred_at=dt(2)),completed_at=dt(3))
    index={"p":("WR",[(dt(d).date(),w,yards,1) for d,w,yards in [(3,4,12),(6,5,71),(13,6,120),(20,7,95)]])}
    def render(cutoff,week,exit_day=None):
        exits={(1,"p"):dt(exit_day)} if exit_day else {}
        return side_story(m,{1:"North"},2027,dt(cutoff),week,index,exits,lambda a:"Receiver")
    early=render(14,5)
    assert "71 scrimmage yards" in early[0] and "1 NFL game " in early[0]
    assert "191 scrimmage yards" in render(18,6)[0]
    assert "71 scrimmage yards" in render(23,7,13)[0]
    assert "286 scrimmage yards" in render(23,7)[0]


def test_ledger_summary_uses_post_trade_production_and_names_the_extra_pick():
    def when(day):
        return datetime(2027, 10, day, tzinfo=UTC)

    def move(roster_id, *assets):
        return N(event=N(roster_id=roster_id, acquired=assets, season=2027, occurred_at=when(1)),
                 completed_at=when(1))

    receiver = N(asset_ref="North Receiver", kind="player")
    other = N(asset_ref="South Receiver", kind="player")
    pick = N(asset_ref="future-second", kind="pick", pick_season=2028, pick_round=2)
    games = [(when(day).date(), week, yards, 0)
             for day, week, yards in ((4, 5, 60), (11, 6, 80), (18, 7, 100), (25, 8, 999))]
    index = {receiver.asset_ref: ("WR", games), other.asset_ref: ("WR", games)}
    moves = [move(1, receiver), move(2, other, pick)]
    def render(exits):
        return trade_one_liner(moves, {1: "North", 2: "South"}, lambda a: a.asset_ref,
                               when(25), 8, index, exits)

    assert render({}) == ("North Receiver put up 240 yards from scrimmage after the swap, "
                          "and South Receiver had 240. South also got a 2028 second.", "close_player_swap")
    assert render({(2, other.asset_ref): when(18)}) == (
        "North sent South Receiver and a 2028 second for North Receiver.", None)


def test_editorial_lines_are_stable_distinct_and_optional_when_exhausted():
    bank = [line for lines in LINES.values() for line in lines]
    assert len(bank) >= 160 and len(set(bank)) == len(bank)

    def edition(cue, trade_count):
        used = set()
        return [choose_punchline(cue, f"receipt-{i}", used) for i in range(trade_count)]

    for cue, lines in LINES.items():
        assert len(lines) >= 20
        longer = edition(cue, len(lines) + 2)
        assert longer[:3] == edition(cue, 3)
        assert set(longer[:-2]) == set(lines)
        assert longer[-2:] == [None, None]
    assert choose_punchline(None, "routine-trade", set()) is None


def test_injury_context_needs_public_prognosis_before_offer():
    player=N(asset_ref="sleeper:player:9226",kind="player")
    def story(day):
        dt=datetime(2026,9,day,tzinfo=UTC)
        m=N(event=N(roster_id=1,acquired=(player,),occurred_at=dt),completed_at=dt)
        return side_story(m,{1:"North"},2026,datetime(2026,11,1,tzinfo=UTC),8,{}, {},lambda a:"Achane")
    assert "ACL" not in story(27)[0]
    assert "ACL" in story(29)[0] and story(29)[1][0]=="OOF"


def test_reserve_history_is_generic_and_never_reads_an_unfinished_or_later_week():
    from fsffl.providers.trade_report_results import read_reserves
    games=[dict(season="2027",game_type="REG",week=str(w),gameday=f"2027-10-{d}",home_score="7",away_score=away)
           for w,d,away in [(4,10,"0"),(5,17,"")]]
    roster=[dict(season="2027",game_type="REG",week=w,sleeper_id="42",status="RES") for w in ("4","5")]
    weeks=read_reserves(2027,games,roster)
    assert len(weeks)==1
    dt=lambda d:datetime(2027,10,d,tzinfo=UTC)
    player=N(kind="player",asset_ref="sleeper:player:42")
    def mark(day):
        move=N(event=N(acquired=(player,),roster_id=1,occurred_at=dt(day)),completed_at=dt(day))
        return side_story(move,{1:"North"},2027,dt(28),6,{}, {},lambda a:"Some Receiver",weeks)
    assert "reserve list in Week 4" in mark(14)[0]
    assert "reserve list" not in mark(9)[0]
    assert "reserve list" not in mark(25)[0]


def test_report_uses_league_team_names_for_saved_roster_owners():
    from fsffl.product.trade_report_names import franchise_labels

    users = [
        {"user_id": "a", "display_name": "handle-a", "metadata": {"team_name": " North "}},
        {"user_id": "b", "display_name": "handle-b", "metadata": {"team_name": " "}},
        {"user_id": "c", "display_name": "handle-c", "metadata": {"team_name": "North"}},
        {"user_id": "d", "metadata": {"team_name": "Unattached"}},
    ]
    assert franchise_labels(users, {1: "a", 2: "b", 3: "c"}, [1, 2, 3]) == {
        1: "North (roster 1)", 2: "Team 2", 3: "North (roster 3)"
    }
