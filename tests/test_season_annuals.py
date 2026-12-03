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


def test_opening_inventory_tracks_origins_and_withholds_incomplete_pick_evidence():
    from datetime import UTC, datetime, timedelta
    from fsffl.product.season_annuals import opening_inventory

    cutoff = datetime(2026, 9, 1, tzinfo=UTC)
    teams = [NS(team_id=key, display_name=key) for key in ("buyer", "seller")]
    state = NS(league=NS(league_id="one", season=2026), as_of=cutoff,
               completed_through_week=0, matchups=[], teams=teams, players=[],
               team_states=[NS(team_id=t.team_id, roster=[]) for t in teams],
               draft_picks=[NS(pick_id="p", original_team_id="seller", season=2027, round=1)],
               pick_ownership=[NS(pick_id="p", owner_team_id="buyer")], rookie_pick_window=None)
    def read():
        return opening_inventory(state, "one", 2026, cutoff, {"seller":"Original franchise"})
    assert next(t for t in read()["teams"] if t["name"]=="buyer")["picks"] == [
        dict(year=2027, round=1, origin="Original franchise")]
    state.pick_ownership = []
    assert all(not t["picksKnown"] for t in read()["teams"])
    state.as_of += timedelta(seconds=1)
    assert read() is None
    state.as_of = cutoff
    state.league.league_id = "other"
    assert read() is None


def test_gm_file_counts_flex_as_a_starter_and_keeps_injured_and_taxi_players_off_the_bench():
    from fsffl.product.report_storylines import roster_decision

    slots = ["RB", "FLEX", "IR", "TAXI"]
    team = dict(name="Test club", picksKnown=False, picks=[], players=[
        dict(id=str(i), name=name, position="RB", slot=slot)
        for i, (name,slot) in enumerate(zip(("Alice","Bob","Casey","Devin"), slots))
    ])
    story = roster_decision(team)["body"]
    assert "Alice and Bob" in story and "Casey" not in story and "Devin" not in story
    team["players"][2]["slot"] = "BENCH"
    assert "Casey" in roster_decision(team)["body"]


def test_print_and_phone_roster_markup_orders_shuffled_slots_within_each_position():
    import json
    from pathlib import Path
    import subprocess

    script = Path(__file__).parents[1] / "src/fsffl/product/static/season_annual.js"
    team = dict(id="t", name="T", wins=8, title=.1, playoff=.5, players=[], picks=[])
    inventory = dict(name="T", picks=[], picksKnown=False, players=[
        dict(name=slot, id=slot, position="WR", slot=slot)
        for slot in ("TAXI", "IR", "FLEX", "BENCH", "WR")
    ])
    issue = dict(kind="preseason", season=2026, teams=[team], inventory=dict(asOf="2026-09-01",teams=[inventory]))
    program = """
        global.window={};global.reportEsc=String;global.reportNum=String;global.reportPct=String;
        require(process.argv[1]);
        const html=window.fsfflSeasonAnnual.edition(JSON.parse(process.argv[2]));
        console.log(html.split('class="sa-depth"')[1].split('</ul>')[0]);
    """
    html = subprocess.check_output(["node", "-e", program, str(script), json.dumps(issue)], text=True)
    labels = ["Starter · FLEX", "Starter · WR", "Bench", "IR", "Taxi"]
    offsets = [html.index(f"<small>{label}</small>") for label in labels]
    assert offsets == sorted(offsets)


def test_preseason_uses_all_four_frozen_outlooks_and_withholds_unknown():
    from datetime import UTC, datetime
    from fsffl.team_utility.utility import CalculatedCompetitiveState
    states = list(CalculatedCompetitiveState)
    teams = [NS(team_id=s.value, expected_wins=7, playoff_probability=.4, championship_probability=.1,
                playoff_unavailability_reason=None, championship_unavailability_reason=None,
                calculated_competitive_state=s) for s in states]
    baseline = NS(teams=teams, state_id="opening", league_id="league", season=2026,
                  state_as_of=datetime(2026,9,1,tzinfo=UTC))
    rows = preseason_issue(baseline, {}, {})["teams"]
    assert {r.get("competitiveState") for r in rows} == {None,"contender","competitive","developing","rebuilding"}
    assert len({r["outlookStory"]["headline"] for r in rows if "outlookStory" in r}) == 4
    teams[-1].playoff_unavailability_reason = "unverified field"
    assert all("outlookStory" not in r for r in preseason_issue(baseline,{}, {})["teams"] if r["id"]==teams[-1].team_id)


def test_frozen_outlooks_join_on_team_id_even_when_league_order_differs():
    from fsffl.product.league_atlas_preseason import _team_rows
    from fsffl.team_utility.utility import CalculatedCompetitiveState as State

    outcome = dict(playoff_probability=.5, playoff_unavailability_reason=None,
                   championship_probability=.1, championship_unavailability_reason=None,
                   first_place_probability=.2, expected_wins=7)
    result = NS(outcomes=[NS(team_id=t, **outcome) for t in ("a","b")],finish_distributions=[])
    lineup = NS(assignments=[NS(expected_points=100)])
    simulation = NS(simulation_result=result, team_views=[NS(team_id=t,optimized_lineup=lineup) for t in ("a","b")],
                    league_view=NS(teams=[NS(team_id="b", calculated_competitive_state=State.DEVELOPING),
                                          NS(team_id="a", calculated_competitive_state=State.COMPETITIVE)]))
    assert [r.calculated_competitive_state for r in _team_rows(simulation)] == [State.COMPETITIVE,State.DEVELOPING]


def test_almanac_questions_follow_each_teams_evidence_and_repeat_on_restore():
    from collections import Counter
    from fsffl.product.report_storylines import almanac_question, narrative_bank

    bank = narrative_bank()
    basic = dict(team="North", wins="7.0", playoffs="50%", title="8%")
    for state in ("contender", "competitive", "developing", "rebuilding"):
        def select(facts, team="A", usage=None):
            result = almanac_question(bank,state,("league",2026,team),facts,
                                    Counter() if usage is None else usage)

            return result["headline"] + "\n" + result["body"]
        second = dict(basic, firsts=3, weak="TE", weakRank=11, strong="WR", strongRank=2)
        assert "TE" in select(second)
        assert "Player A" in select(dict(basic, flex="Player A"))
        assert "Player B" in select(dict(basic, sf="Player B"))
        assert select(second) == select(second)
        usage = Counter()
        assert select(basic,"A",usage) != select(basic,"B",usage)


def test_archived_scouting_spread_requires_an_original_matching_preseason_publication():
    from datetime import UTC, datetime, timedelta
    from fsffl.product.season_annuals import archived_preseason_issue

    as_of = datetime(2026,9,8,10,tzinfo=UTC)
    cutoff = as_of + timedelta(days=1)
    context = dict(schema_version="1",league_id="L",league_state_id="before",as_of=as_of.isoformat(),
                   generated_at=as_of.isoformat(),lineage=[])
    row = dict(team_id="a",player_count=1,draft_pick_count=0,expected_wins=7.1,
               playoff_probability=.4, championship_probability=0, calculated_competitive_state="developing")
    player = dict(player_id="x",full_name="Runner",position="RB",roster_slot="BENCH",projected_starter=True,
                  projected_lineup_slot="FLEX",season_fantasy_points_projection=120)
    view = dict(team_id="a",context=dict(context),position_strengths=[],players=[player],draft_picks=[],
                utility=dict(team_id="a",calculated_competitive_state="developing"))
    record = dict(computed_at=as_of, scope_id="before", trials=50000,
                  league_view=dict(context=context,teams=[row]),team_views=[view])

    def read():
        return archived_preseason_issue(record,"L",2026,cutoff,{"a":"North"})

    issue = read()
    assert issue["teams"][0]["title"] is None
    assert issue["teams"][0]["competitiveState"] == "developing"
    assert issue["teams"][0]["players"][0]["slot"] == "FLEX"
    assert issue["inventory"]["teams"][0]["players"][0]["slot"] == "BENCH"
    record["computed_at"] = cutoff
    assert read() is None
    record["computed_at"] = as_of
    view["context"]["league_state_id"] = "another"
    assert read() is None
    view["context"] = dict(context)
    view["utility"]["calculated_competitive_state"] = "competitive"
    assert read() is None


def test_rebuilding_pick_illustration_preserves_origins_and_uses_the_recorded_superflex():
    from fsffl.product.almanac_features import scouting_feature

    def player(name, position, slot):
        return NS(full_name=name,position=NS(value=position),roster_slot=NS(value=slot),projected_starter=False)

    view = NS(players=[player("Quarterback","QB","QB"),player("Receiver","WR","SUPERFLEX")],
              position_strengths=[NS(position=NS(value="RB"),league_rank=12,team_count=12)],
              draft_picks=[NS(pick=NS(round=1,season=2027,original_team_id=origin)) for origin in ("me","other")])
    team = dict(id="me",wins=3,competitiveState="rebuilding")
    feature = scouting_feature(team,view)
    assert feature["chart"]["rows"] == [dict(label="2027",value=2,own=1)]
    assert "Receiver" in feature["lead"]
    team["competitiveState"] = "unknown"
    assert scouting_feature(team,view) is None


def test_schedule_warning_requires_an_unambiguous_opening_franchise():
    from fsffl.product.almanac_features import opening_chapters

    warning = dict(code="bye_week_unfilled_lineup_slots",
                   message="Bye-week availability leaves at least one legal starter slot unfilled for: Same W4; Known W11. Those week-specific slots contribute zero points.")
    result = opening_chapters({}, {"a":"Same", "b":"Same", "c":"Known"}, [warning])
    assert result["byes"] == {"c":[11]}
    assert result["leaders"] == {}


def test_cash_only_offseason_receipt_keeps_both_sides(finished,monkeypatch):
    from datetime import UTC, datetime
    from fsffl.product import season_annuals

    cutoff=datetime(2026,9,8,tzinfo=UTC)
    receipt=dict(status="complete",type="trade",roster_ids=[1,2],transaction_id="cash",
                 status_updated=cutoff.timestamp()*1000-1000,waiver_budget=[dict(sender=1,receiver=2,amount=20)])
    source=NS(fetch_championship_evidence=lambda _,part:[receipt] if part=="transactions/1" else finished[part])
    monkeypatch.setattr(season_annuals,"_final_cutoff",lambda *args:cutoff)
    tape=season_annuals.offseason_deals(source,finished["league"],cutoff,{},ledger=True)
    assert [(p["incoming"],p["outgoing"]) for p in tape[0]["parties"]]==[([],["$20 FAAB"]),(["$20 FAAB"],[])]


def test_age_comparison_counts_bench_only_in_roster_age_and_preserves_missing_projections():
    from fsffl.product.almanac_features import age_of_production

    def player(age, points, starts, pos="WR"):
        return NS(full_name=str(age), age_years=age, projected_starter=starts, position=NS(value=pos),
                  season_fantasy_points_projection=points)

    players = [player(33, 150, True), player(23, 50, True), player(20, 100, False)]
    profile = age_of_production(NS(players=players))
    assert profile["rosterAge"] == 76/3
    assert profile["pointsAge"] == 30.5
    assert profile["wr30Share"] == .75
    players.append(player(28,None,True,"QB"))
    profile = age_of_production(NS(players=players))
    assert "pointsAge" not in profile and profile["missing"] == ["28"]
    assert profile["wr30Share"] == .75


def test_pick_plot_uses_a_single_odds_measure_and_requires_known_holdings():
    import json
    import subprocess
    from pathlib import Path

    script = Path(__file__).parents[1] / "src/fsffl/product/static/season_annual.js"
    teams = [dict(id=t,name=t,wins=7,title=.2,playoff=.6,players=[],picks=[]) for t in ("A","B")]
    issue = dict(kind="preseason",season=2026,teams=teams,inventory=dict(teams=[
        dict(id=t,name=t,picksKnown=True,picks=[],players=[]) for t in ("A","B")]),
        chapters=dict(superflex={},leaders={},byes={}))
    program = r"""
        global.window={};global.reportEsc=String;global.reportNum=String;global.reportPct=String;
        require(process.argv[1]);
        const issue=JSON.parse(process.argv[2]);
        const chart=()=>window.fsfflSeasonAnnual.edition(issue).match(/First-round picks × (\w+) chance/)?.[1];
        const result=[chart()];
        issue.teams[0].title=null;result.push(chart());
        issue.inventory.teams[0].picksKnown=false;result.push(chart());
        console.log(JSON.stringify(result));
    """
    result = subprocess.check_output(["node","-e",program,str(script),json.dumps(issue)],text=True)
    assert json.loads(result)==["championship","playoff",None]


def test_almanac_depth_uses_the_last_dedicated_starter_and_an_unused_active_player():
    from fsffl.product.almanac_depth import depth_board

    def player(name, saved, lineup, points):
        return NS(player_id=name, full_name=name, projected_starter=bool(lineup),
                  position=NS(value="WR"), roster_slot=NS(value=saved),
                  projected_lineup_slot=NS(value=lineup), age_years=25,
                  season_fantasy_points_projection=points)

    players = [player("First", "WR", "WR", 190), player("Second", "BENCH", "WR", 160),
               player("Already starting", "BENCH", "FLEX", 180),
               player("Saved starter", "WR", None, 151), player("Bench", "BENCH", None, 150),
               player("Unavailable", "IR", None, 195), player("Taxi", "TAXI", None, 192)]
    room = depth_board(NS(players=players))["WR"]
    assert (room["count"], room["starter"]["name"], room["reserve"]["name"]) == (2, "Second", "Saved starter")
    players[-3].season_fantasy_points_projection = None
    assert depth_board(NS(players=players)) == {}
    assert depth_board(NS(players=players[:2]))["WR"]["reserve"] is None


def test_almanac_receiver_succession_needs_complete_share_and_a_known_alternative():
    from fsffl.product.almanac_depth import depth_board, edit_franchise

    def player(name, slot, pos, age, points):
        return NS(full_name=name, player_id=name, projected_lineup_slot=NS(value=slot),
                  projected_starter=slot!="BENCH", roster_slot=NS(value=slot),
                  position=NS(value=pos), age_years=age, season_fantasy_points_projection=points)

    players = [player("Quarterback", "QB", "QB", 29, 280), player("Flex QB", "SUPERFLEX", "QB", 28, 205),
               player("Veteran", "WR", "WR", 31, 130), player("Young receiver","BENCH","WR",22,75)]
    view = NS(players=players, position_strengths=[], draft_picks=[])
    feature = dict(chart=dict(kind="rank"), lead="The veterans carry the receiver room.")
    team = dict(competitiveState="developing")
    def read():
        return edit_franchise(feature,team,view,depth_board(view),[],dict(wr30Share=1))
    story = read()
    assert story["chart"]["rows"][0]["value"] == 100
    assert "Young receiver" in story["turn"] and "Veteran" in story["turn"]
    players[-1].season_fantasy_points_projection = None
    assert read() == feature


def test_blockbuster_followup_keeps_entire_seller_receipt_together():
    import json
    import subprocess
    from pathlib import Path

    def side(name, incoming, outgoing):
        return dict(name=name, incoming=incoming, outgoing=outgoing)

    def deal(id_, month, parties):
        date = f"2026-{month}-01"
        return dict(id=id_, date=date, closed=date+"T12:00:00Z", parties=parties)

    teams = [dict(id=t, name=t, wins=5, playoff=.4, title=None, picks=[], players=[]) for t in ("A","B","C")]
    teams[1]["players"] = [dict(name=n, slot="RB", points=90) for n in ("Runner","Receiver")]
    issue = dict(kind="preseason",season=2026,teams=teams,inventory=dict(teams=[
        dict(id=t["id"],name=t["name"],picksKnown=True,picks=[],players=[]) for t in teams]),
        chapters=dict(superflex={},leaders={},byes={}),tradeTape=[
            deal("march","03",[side("A",["Runner","Receiver"],["Original"]),side("B",[],["Runner"]),
                               side("C",["Original"],["Receiver"])]),
            deal("july","07",[side("A",["Replacement","B · 2027 Round 1","$5 FAAB"],["Runner","Receiver","A · 2029 Round 2"]),
                              side("B",["Runner","Receiver","A · 2029 Round 2"],["Replacement","B · 2027 Round 1","$5 FAAB"])])])
    script = Path(__file__).parents[1] / "src/fsffl/product/static/season_annual.js"
    program = """
        global.window={};global.reportEsc=String;global.reportNum=String;global.reportPct=String;
        require(process.argv[1]); const issue=JSON.parse(process.argv[2]);
        const story=()=>window.fsfflSeasonAnnual.edition(issue).match(/<section class="sa-receipt[^"]*">.*?<\\/section>/gs)||[];
        const good=story();issue.tradeTape[1].parties[0].name='C';
        console.log(JSON.stringify([good,story()]));
    """
    good, broken = json.loads(subprocess.check_output(["node","-e",program,str(script),json.dumps(issue)],text=True))
    assert len(good)==1 and not broken
    assert "Runner and Receiver" in good[0] and "2029 pick" in good[0] and "Originally A" in good[0]
    assert all(term in good[0] for term in ("Replacement","Originally B","2027 pick","$5 FAAB","R1","R2"))


def test_cover_requires_a_mirrored_receipt_and_confirmed_opening_jobs():
    import json
    import subprocess
    from pathlib import Path

    picks=["A · 2028 Round 1","A · 2029 Round 2"]
    assets=["One","Two",*picks]
    teams=[dict(id=n,name=n,wins=7,playoff=.5,title=None,picks=[],players=[
        dict(id=p,name=p,slot="WR",points=100) for p in names]) for n,names in [("A",["Solo"]),("B",["One","Two"])]]
    issue=dict(kind="preseason",season=2026,teams=teams,chapters=dict(superflex={},leaders={},byes={}),
               tradeTape=[dict(id="x",closed="2026-05-01T12:00:00Z",date="2026-05-01",parties=[
                   dict(name="B",incoming=assets,outgoing=["Solo"]),dict(name="A",incoming=["Solo"],outgoing=assets)])])
    script=Path(__file__).parents[1]/"src/fsffl/product/static/season_annual.js"
    program="""
        global.window={};global.reportEsc=String;global.reportNum=String;global.reportPct=String;
        require(process.argv[1]);const issue=JSON.parse(process.argv[2]);
        const cover=()=>window.fsfflSeasonAnnual.edition(issue).includes('sa-swap-cover');
        const results=[cover()];
        const buyer=issue.tradeTape[0].parties[1], pick=buyer.outgoing.pop();
        results.push(cover());buyer.outgoing.push(pick);
        issue.teams[1].players.pop();results.push(cover());
        console.log(JSON.stringify(results));
    """
    assert json.loads(subprocess.check_output(["node","-e",program,str(script),json.dumps(issue)],text=True))==[True,False,False]


def test_opening_scouting_board_keeps_unavailable_forecasts_and_zero_separate():
    from fsffl.product.almanac_features import opening_scouting_board

    def row(name, points):
        return NS(player_id=name, full_name=name, position=NS(value="QB"),
                  roster_slot=NS(value="BENCH"), season_fantasy_points_projection=points)
    result=opening_scouting_board({"team": NS(players=[row("One", None),row("Two", 0)])})
    assert [(p["team"],p["id"],p["points"]) for p in result]==[("team","One",None),("team","Two",0)]
