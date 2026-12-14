from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest
from fsffl.product.season_annuals import review_issue
from fsffl.product.year_in_review import _archives, _decision_candidates, _starter_tape
from tests.test_championship_magazine import finished


def test_editorial_is_opt_in_and_reuses_verified_scorecards(finished):
    legacy = review_issue(finished)
    magazine = review_issue(finished, magazine=True)
    assert magazine["editorial"]["version"] == "magazine-v5"
    assert len(magazine["editorial"]["profiles"]) == len(legacy["teams"])
    assert len(magazine["editorial"]["median"]) == legacy["weeks"]
    assert {k:v for k,v in magazine.items() if k != "editorial"} == legacy
    assert review_issue(finished,magazine=True) == magazine
    assert "editorial" not in review_issue(finished)
    finished["bracket"] = []
    assert "editorial" not in review_issue(finished,magazine=True)


def test_cover_and_features_respond_to_evidence_not_the_year(finished):
    other=deepcopy(finished)
    a=review_issue(finished,magazine=True)["editorial"]
    for rows in other["weeks"].values():
        for row in rows:
            if row["roster_id"]==2:
                row["points"]=row["points"]+1000
    # Only change regular scoring. The verified bracket must remain intact.
    for key in list(other["weeks"]):
        if int(key)>=other["league"]["settings"]["playoff_week_start"]:
            other["weeks"][key]=finished["weeks"][key]
    b=review_issue(other,magazine=True)["editorial"]
    assert (a["cover"]["kind"],a["feature"]["title"]) != (b["cover"]["kind"],b["feature"]["title"])


def stamps():
    d=datetime(2025,9,4,22,tzinfo=UTC)
    return {i:d+timedelta(days=7*(i-1)) for i in range(1,6)}


def tx(key,when,adds=None,drops=None, status="complete",type="trade"):
    return dict(transaction_id=key,status_updated=when.timestamp()*1000,status=status,type=type,
                adds=adds,drops=drops)


def test_exact_receipts_only_credit_start_after_acquisition_before_departure():
    k=stamps()
    first=tx("buy",k[1]-timedelta(days=3),{"p":1},{"p":2})
    second=tx("sell",k[3]-timedelta(days=1),{"p":2},{"p":1})
    later=tx("too-late",k[5],{"b":2})
    conflict=tx("failed",k[1],{"unexpected":2},status="failed")
    ledger=[first,dict(first),second,later,conflict]
    archive=_archives(dict(transactions=ledger),{1,2},k[5])
    assert [r["transaction_id"] for _,r in archive]==["buy","sell"]
    starts={1:[(w,"p",16.) for w in range(1,4)],2:[(3,"p",30.),(4,"p",14.)]}
    hits,outgoing=_decision_candidates(archive,starts,k,{"p":"Example"},{1:"North",2:"South"})
    # Week 2 is conservatively withheld: the departure is after its first
    # kickoff, but before the next week's kickoff.
    assert [(m["receipt"],m["points"],m["starts"]) for m in hits[1]]==[("buy",16.,1)]
    assert [(m["receipt"],m["points"]) for m in outgoing[1]]==[("sell",44.)]
    assert _archives(dict(transactions=[first,dict(first,adds={"p":2})]),{1,2},k[5]) is None


@pytest.mark.parametrize("starters,points",[
    (["p","p"],[3,4]),(["p"],[False]),(["p"],[float("nan")]),(["p"],[]),([],[]),
])
def test_incomplete_lineup_does_not_invent_mvp(starters,points):
    assert _starter_tape({"weeks":{"1":[dict(roster_id=1,starters=starters,starters_points=points)]}},1,1) is None


def test_missing_transaction_history_is_not_a_zero(finished):
    article=review_issue(finished,magazine=True,kickoffs={})
    assert article["editorial"]["transactionCoverage"]=="unavailable"
    assert all(not any("receipt" in card for card in f["desk"])
               for f in article["editorial"]["profiles"].values())


def test_magazine_archive_is_independent_and_warm_open_does_not_read_provider(finished, monkeypatch):
    from types import SimpleNamespace as NS
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from fsffl.product import season_annuals as routes

    year=int(finished["league"]["season"])
    league=dict(finished["league"],league_id="60",status="complete")
    final_week=review_issue(finished)["final"]["week"]
    archive=deepcopy(dict(finished,league=league,transactions=[]))
    # All teams need provable starter coverage before a completed file freezes.
    for week,rows in archive["weeks"].items():
        for r in rows:
            r["starters"]=[f'archived-{r["roster_id"]}']
            r["starters_points"]=[r["points"]]
    state=NS(league=NS(season=year,provider_refs=[NS(provider="sleeper",external_id="60")]),players=[])
    app=FastAPI()
    saved={}
    class Store:
        def get_reusable_artifact(self,key):
            return saved.get(key)
        def put_immutable_artifact(self,record):
            return saved.setdefault(record.key,record)
    calls=[]
    def read(source, league, *, scoreboard, transactions):
        calls.append(transactions)
        return archive
    monkeypatch.setattr(routes,"_read_season",read)
    monkeypatch.setattr(routes,"_linked_league",lambda *_:league)
    monkeypatch.setattr(routes,"_review_kickoffs",lambda *_:{final_week:datetime(year,12,30,tzinfo=UTC)})
    catalog=[]
    def historic_sources():
        catalog.append(True)
        return {f"archived-{r['roster_id']}":dict(full_name="Retired Player "+str(r["roster_id"]))
                for r in archive["rosters"]}
    routes.install_season_annuals(app,NS(get=lambda _:NS(league_state=state)),Store(),lambda:"test-account",
                                  source_factory=lambda **_:NS(fetch_nfl_player_universe=historic_sources))
    c=TestClient(app)
    route=f"/api/reports/annual/review/{year}"
    original=c.post(route)
    assert original.status_code==200
    assert "editorial" not in original.json()
    first=c.post(route+"?edition=magazine")
    assert first.status_code==200
    assert first.json()["editorial"]["version"]=="magazine-v5"
    assert c.post(route).json()==original.json()
    assert c.post(route+"?edition=magazine").json()==first.json()
    assert calls==[False,True]
    assert len(catalog)==1
    editor=first.json()["editorial"]
    assert editor["transactionCoverage"]=="empty"
    assert editor["starterCoverage"]==editor["identityCoverage"]=="verified"
    assert all(p["mvp"]["name"].startswith("Retired Player") for p in editor["profiles"].values())


def test_catalogue_resolves_exact_retired_id_and_rejects_conflicting_provider_ref(finished):
    from types import SimpleNamespace as NS
    from fsffl.product.year_in_review import review_player_names,review_starter_ids

    ids=sorted(review_starter_ids(finished,1))
    assert len(ids)>=2
    exact, conflict=ids[:2]
    source=NS(fetch_nfl_player_universe=lambda: {
        exact:dict(full_name="Archive-only starter",player_id=exact),
        conflict:dict(full_name="Wrong player",player_id="someone-else")})
    resolved=review_player_names(source,finished,1,{})
    assert resolved[exact]=="Archive-only starter"
    assert conflict not in resolved


def test_unresolved_historical_identity_prevents_freezing_after_valid_transaction_archive(finished,monkeypatch):
    from types import SimpleNamespace as NS
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from fsffl.product import season_annuals as routes
    year=int(finished["league"]["season"])
    league=finished["league"]
    state=NS(league=NS(season=year,provider_refs=[NS(provider="sleeper",external_id=league["league_id"])]),players=[])
    app=FastAPI()
    saved=[]
    class Store:
        def get_reusable_artifact(self,key): return None
        def put_immutable_artifact(self,record): saved.append(record);return record
    empty=deepcopy(finished)
    empty["transactions"]=[]
    monkeypatch.setattr(routes,"_read_season",lambda *a,**kw:empty)
    monkeypatch.setattr(routes,"_linked_league",lambda *_:league)
    monkeypatch.setattr(routes,"_review_kickoffs",lambda *_:{review_issue(finished)["final"]["week"]:datetime(year,12,31,tzinfo=UTC)})
    routes.install_season_annuals(app,NS(get=lambda _:NS(league_state=state)),Store(),lambda:"verified-user",
                                  source_factory=lambda **_:NS(fetch_nfl_player_universe=lambda:{}))
    res=TestClient(app).post(f"/api/reports/annual/review/{year}?edition=magazine")
    assert res.status_code==200
    assert res.json()["editorial"]["transactionCoverage"]=="empty"
    assert res.json()["editorial"]["identityCoverage"]=="partial"
    assert saved==[]


def test_move_can_lead_the_cover_and_bracket_win_can_beat_the_scoring_high():
    from types import SimpleNamespace as NS
    from fsffl.product.year_in_review import compose_review
    # Two independently verified rounds as handed to the producer by the
    # existing bracket authority. Team's weekly high is 170; its upset is 102.
    dates=stamps()
    dates[6]=dates[5]+timedelta(days=7)
    names={"x":"Archive-only player"}
    def game(week,opp,pts,others):
        return dict(week=week,opponent=opp,points=pts,opposingPoints=others,won=pts>others,tied=pts==others)
    north=[game(1,"South",170,150),game(2,"West",90,157),game(3,"South",100,149)]
    south=[game(1,"North",150,170),game(2,"North",150,90),game(3,"North",149,100)]
    west=[game(1,"North",130,170),game(2,"North",157,90),game(3,"North",158,100)]
    teams=[]
    for rid, label, tape in (("1","North",north),("2","South",south),("3","West",west)):
        teams.append(dict(id=rid,name=label,weekly=[g["points"] for g in tape],wins=sum(g["won"] for g in tape),
                          ties=0,points=sum(g["points"] for g in tape),allPlay=1.5,record="1–2",
                          best=max(tape,key=lambda g:g["points"]),loss=None))
    teams.sort(key=lambda t:-t["points"])
    path=[NS(week=4,left="1",right="2",winner="1",loser="2",left_points=102.,right_points=95.),
          NS(week=5,left="1",right="3",winner="1",loser="3",left_points=140.,right_points=129.)]
    issue=dict(teams=teams,weeks=3,final=dict(week=5),closest=None)
    season=dict(rosters=[dict(roster_id=i) for i in (1,2,3)],weeks={
        str(w):[dict(roster_id=1,starters=["x"],starters_points=[p])] for w,p in ((1,0),(2,17),(3,19),(4,26),(5,33))},
        transactions=[tx("chapter",dates[2]-timedelta(days=1),{"x":1},{"x":2})])
    g={"1":north,"2":south,"3":west}
    result=compose_review(issue,season,g,names,dates,path=path)
    assert result["cover"]["kind"]=="move_led" and result["cover"]["points"]==59
    assert result["profiles"]["1"]["definingGame"]["week"]==5
    assert result["profiles"]["2"]["definingGame"]["week"]==4
    draft=compose_review(issue,season,g,names,dates,path=())
    assert draft["cover"]["kind"]!="move_led"
    assert draft["profiles"]["1"]["definingGame"]["week"]==1


def test_archived_sleeper_dates_give_conservative_same_day_cutoff():
    from types import SimpleNamespace as NS
    from fsffl.product.season_annuals import _review_kickoffs
    raw=[dict(week=1,date="2025-09-07"),dict(week=1,date="2025-09-04"),
         dict(week=2,date="2025-09-11"),dict(week=3,date="2025-09-11")]
    k=_review_kickoffs(NS(fetch_nfl_regular_season_schedule=lambda **_:raw),2025)
    assert k=={1:datetime(2025,9,4,tzinfo=UTC),2:datetime(2025,9,11,tzinfo=UTC)}
    same_day=tx("not attributed",k[1]+timedelta(hours=1),{"p":1},{"p":2})
    moves,_=_decision_candidates([(k[1]+timedelta(hours=1),same_day)],
                                {1:[(1,"p",60.0)]},k,{"p":"Player"},{1:"North",2:"South"})
    assert not moves


def test_trade_package_retains_assets_and_compares_only_proven_replacements():
    dates = {w: datetime(2025,9,1,tzinfo=UTC)+timedelta(weeks=w-1) for w in range(1,7)}
    def tx(key, w, **kwargs):
        return dict(transaction_id=key,type="trade",status="complete",
                    status_updated=(dates[w]-timedelta(days=2)).timestamp()*1000,**kwargs)
    deal = tx("two",3,adds={"out":2,"a":1,"b":1},drops={"out":1,"a":2,"b":2},
              draft_picks=[dict(season="2027", round=1, roster_id=2, previous_owner_id=2, owner_id=1)],
              waiver_budget=[dict(sender=1,receiver=2,amount=20)])
    # In week 3 the retained WR shifts indices; never treat him as the replacement.
    # In week 4 both spots turn over; no slot-level comparison. Week 5 has a named fill.
    raw = dict(league={"roster_positions":["WR","WR","BN"]},weeks={
     "1":[dict(roster_id=1,starters=["out","peer"],starters_points=[8,9])],
     "2":[dict(roster_id=1,starters=["out","peer"],starters_points=[8,9])],
     "3":[dict(roster_id=1,starters=["peer","a"],starters_points=[6,11])],
     "4":[dict(roster_id=1,starters=["a","b"],starters_points=[12,8])],
     "5":[dict(roster_id=1,starters=["b","peer"],starters_points=[9,7])],
    })
    teams={1:"North",2:"South"}
    names={p:p.upper() for p in ["out","a","b","peer"]}
    starts={1:_starter_tape(raw,1,5),2:[(3,"out",20),(4,"out",14),(5,"out",18)]}
    archive=_archives({"transactions":[deal]},set(teams),dates[6])
    hits,cost=_decision_candidates(archive,starts,dates,names,teams,raw,5)
    assert len(hits[1]) == 1
    card=hits[1][0]
    assert card["points"] == 40
    assert card["received"] == ["A","B","2027 Round 1 pick (South)"]
    assert card["sent"] == ["OUT","$20 waiver budget"]
    assert card["outgoingPoints"] == 52
    assert card["replacements"] == [dict(slot="WR",weeks=[3,5],players=[
        dict(name="A",points=11,weeks=[3]),dict(name="B",points=9,weeks=[5])],
        points=20,outgoingPoints=38,departed="OUT")]
    assert cost[1][0]["body"] == card["body"]
    assert "grade" not in card["body"] and "Weeks 3, 5" in card["body"]



def test_franchise_hardware_uses_actual_comparable_starts():
    from fsffl.product.year_in_review import _franchise_hardware
    names = dict(b="Breakout",d="Decline",p="Peak",missing="Missed",m="MVP")
    tape = [
        (w, p, pts)
        for w in range(1, 15)
        for p, pts in (
            ("b", 7 if w <= 7 else 16), ("d", 16 if w <= 7 else 6),
            ("p", 24 if w == 10 else 9), ("m", 33)
        )
    ] + [(w, "missing", 40) for w in range(1, 4)]
    awards = _franchise_hardware(tape,names,14,{"name":"MVP"})
    assert [(a["kind"],a["player"]) for a in awards] == [
        ("breakout","Breakout"),("bust","Decline"),("peak","Missed")
    ]
    assert awards[0]["before"] == 7 and awards[0]["after"] == 16
    assert awards[1]["label"] == "Biggest Drop-Off"
    # One real high score qualifies without a full-season sample.
    assert awards[2]["week"] == 3 and awards[2]["points"] == 40
    assert not _franchise_hardware(None,names,14,None)


def test_awards_rank_eligible_changes_before_selecting_winners():
    from fsffl.product.year_in_review import _franchise_hardware
    changes = {"raw_rise": (30, 36), "qualifies_rise": (10, 15),
               "raw_drop": (40, 33), "qualifies_drop": (10, 4)}
    starts = [(week, player, values[week > 7])
              for week in range(1, 15) for player, values in changes.items()]
    awards = _franchise_hardware(starts, {player: player for player in changes}, 14, None)
    assert {row["kind"]: row["player"] for row in awards if row["kind"] in {"breakout", "bust"}} == {
        "breakout": "qualifies_rise", "bust": "qualifies_drop",
    }


def test_offseason_variety_breaks_ties_but_cannot_displace_stronger_evidence():
    from fsffl.product.year_in_review import _pick_offseason_question
    stronger = (60, "vacancy", "Review the open slot", "Five matched weeks")
    different = (54, "close", "Review close games", "Two close losses")
    tied = (60, *different[1:])
    assert _pick_offseason_question([stronger, different], {"vacancy": 3}) == stronger
    assert _pick_offseason_question([stronger, tied], {"vacancy": 3}) == tied


def test_editorial_ledger_uses_the_actual_league_scores(finished):
    issue = review_issue(finished, magazine=True)
    ledger = issue["editorial"]["ledger"]
    weekly = [sum(t["weekly"][i] for t in issue["teams"]) for i in range(issue["weeks"])]
    assert ledger[0]["title"] == f"Week {weekly.index(max(weekly))+1}"
    assert f"{max(weekly):,.2f}" in ledger[0]["detail"]
    assert len(issue["editorial"]["spotlight"]) == 3


def test_offseason_slot_receipt_beats_generic_trade_credit():
    from fsffl.product.year_in_review import _offseason_desk, _pick_offseason_question
    team = {"name": "Home", "record": "8–6", "wins": 8, "ties": 0, "allPlay": 8,
            "best": {"week": 2, "points": 145, "opponent": "Visitors"}}
    best = {"kind": "trade", "leadPlayer": "New Starter", "points": 400, "playersStarted": 1,
            "starts": 12, "received": ["New Starter"], "sent": ["2026 Round 1 pick"]}
    cost = {"kind": "cost", "received": ["New Back"],
            "replacements": [{"slot": "WR", "departed":"Departed", "points": 38.4,
                             "outgoingPoints": 53.9, "weeks": [8, 9, 10, 11, 12]}]}
    options = _offseason_desk(team, [], 100, 100, 0, None, best, cost, [], None, 4)
    _, kind, question, why = _pick_offseason_question(options, {"vacancy": 3})
    assert kind == "vacancy"
    assert "WR" in question and "Departed" in question
    assert all(item in why for item in ("5 matched weeks", "38.40", "53.90", "New Back"))
