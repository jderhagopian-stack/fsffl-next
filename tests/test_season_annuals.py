from types import SimpleNamespace as NS

from fsffl.product.season_annuals import preseason_issue, review_issue
from tests.test_championship_magazine import finished


def test_preseason_excludes_modern_roster_and_withheld_odds():
    team = NS(team_id="north", expected_wins=7.5, playoff_probability=0., championship_probability=.35,
              playoff_unavailability_reason=None, championship_unavailability_reason="no bracket")
    from datetime import date
    baseline = NS(teams=[team],state_id="before",season=2026,state_as_of=NS(date=lambda:date(2026,8,31)),league_id="league")
    modern = NS(context=NS(league_state_id="after"))
    row = preseason_issue(baseline,{"north":"North"},{"north": modern})["teams"][0]
    assert row["playoff"] == 0 and row["title"] is None
    assert row["players"] == [] and row["picks"] is None
    view = NS(context=NS(league_state_id="before",league_id="league"),team_id="north",draft_picks=[],position_strengths=[],
              players=[NS(projected_starter=True,player_id="p",full_name="Player",projected_lineup_slot=NS(value="RB"),
                          season_fantasy_points_projection=0)])
    row = preseason_issue(baseline,{"north":"North"},{"north":view})["teams"][0]
    assert row["players"][0]["points"]==0 and row["picks"]==[]


def test_year_book_scoring_is_independent_of_bracket(finished):
    year = review_issue(finished)
    assert len(year["teams"])==len(finished["rosters"])
    assert all(len(t["weekly"])==year["weeks"] for t in year["teams"])
    assert year["final"]
    finished["bracket"]=[]
    incomplete=review_issue(finished)
    assert incomplete["final"] is None and incomplete["teams"]==year["teams"]


def test_offseason_receipts_stop_at_first_kickoff_and_skip_unbalanced_terms(finished,monkeypatch):
    from datetime import UTC, datetime
    from fsffl.product import season_annuals

    day=datetime(2025,9,1,tzinfo=UTC)
    first={"status":"complete","type":"trade","roster_ids":[1,2],"transaction_id":"one",
           "status_updated":day.timestamp()*1000-1,"adds":{"1":1,"2":2},"drops":{"1":2,"2":1}}
    later=dict(first,transaction_id="two",status_updated=day.timestamp()*1000)
    wrong=dict(first,transaction_id="three",drops={})
    source=NS(fetch_championship_evidence=lambda _,part: [first,later,wrong] if part=="transactions/1" else finished[part])
    monkeypatch.setattr(season_annuals,"_final_cutoff",lambda *args:day)
    captured=season_annuals.offseason_deals(source,finished["league"],day,{"1":"A","2":"B"})
    assert [(r["id"],r["incoming"],r["outgoing"]) for r in captured]==[("one",["A"],["B"])]
