import pytest
from scripts.research.historical_trade_outcomes import season_panel, within_group_slope


def panel(games=None, events=None):
    return season_panel(season=2022, franchises={1:"a",2:"b",3:"c",4:"d"},
                        games=games if games is not None else [(1,1,2,0,0),(1,3,4,1,2)],
                        events=events if events is not None else [("t",(1,2))], through_week=1)


def test_panel_keeps_zero_activity_scores_and_ties():
    a,b,c,d = panel()
    assert a["win_pct"] == b["win_pct"] == 0.5
    assert a["all_play"] == pytest.approx(1/6)
    assert c["trades"] == d["trades"] == 0
    assert within_group_slope(panel(),"ppg","season") == -1.5


@pytest.mark.parametrize("games", [[(1,1,2,0,0)], [(1,1,2,0,None)], [(1,1,2,0,1)] * 2])
def test_incomplete_panel_is_never_a_zero(games):
    with pytest.raises(ValueError):
        panel(games=games)


def test_cannot_count_a_duplicate_or_invent_a_franchise():
    for events in ([("x",(1,2)),("x",(1,2))],[("x",(1,5))]):
        with pytest.raises(ValueError):
            panel(events=events)


def test_second_sale_keeps_bundle_and_flags_chain_break():
    from scripts.research.historical_trade_outcomes import trace_pick_returns
    pick = "sleeper:pick:2026:1:2"
    def trade(day, seller, buyer, assets):
        return {"transaction":str(day),"legs":[
            {"team":seller,"gets":["p"],"sends":assets,"completed":f"2025-01-0{day}T00:00Z"},
            {"team":buyer,"gets":assets,"sends":["p"],"completed":f"2025-01-0{day}T00:00Z"}]}
    path = trace_pick_returns([trade(2,3,4,[pick,"q"]),trade(1,2,3,[pick]),trade(3,5,6,[pick])])[pick]
    assert path[1]["continues_prior_holder"] and path[1]["seller_disposed"] == [pick,"q"]
    assert path[1]["attribution"] == "package" and not path[2]["continues_prior_holder"]


def test_owner_exhibit_keeps_partial_seasons_and_escapes_names():
    from scripts.research.historical_trade_owner_view import owner_exhibit
    row = dict(panel()[0],franchise="<owner>",complete_season=False)
    html = owner_exhibit(dict(version="historical-realized-panel-v1",franchises=[row]))
    assert "&lt;owner&gt;" in html and "2022 · W1" in html
    with pytest.raises(ValueError):
        owner_exhibit({"version":"old"})
