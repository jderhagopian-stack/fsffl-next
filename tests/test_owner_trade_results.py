from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from fsffl.product.owner_trade_results import install_owner_trade_results


def instant(day):
    return int(datetime(2025, 9, day, tzinfo=UTC).timestamp() * 1000)


class Source:
    def __init__(self):
        self.calls = 0
        self.year = {"league_id":"10", "season":"2025", "status":"complete", "settings":{}}
        self.moves = [
            dict(transaction_id="t1", type="trade", status="complete", status_updated=instant(9),
                 roster_ids=[1,2], adds={"p":2}, drops={"p":1},
                 draft_picks=[dict(season="2027",round=2,roster_id=2,owner_id=1,previous_owner_id=2)]),
            dict(transaction_id="t2", type="trade", status="complete", status_updated=instant(22),
                 roster_ids=[1,2], adds={"p":1}, drops={"p":2},
                 draft_picks=[dict(season="2027",round=2,roster_id=2,owner_id=2,previous_owner_id=1)]),
        ]

    def fetch_championship_evidence(self, lid, part=""):
        self.calls += 1
        if lid=="11":
            assert not part
            return {"league_id":"11", "season":"2026", "previous_league_id":"10"}
        assert lid=="10"
        if not part:
            return self.year
        if part=="rosters":
            return [{"roster_id":i,"owner_id":str(i)} for i in (1,2)]
        if part=="users":
            return [{"user_id":str(i),"metadata":{"team_name":n}} for i,n in [(1,"Foxes"),(2,"Bears")]]
        if part.startswith("transactions/"):
            return self.moves if part.endswith("/1") else []
        week = int(part.split("/")[-1])
        rid = 1 if week in (1,4) else 2
        return [dict(roster_id=i, players=["p"] if i==rid else ["x"], starters=["p"] if i==rid else ["x"],
                     starters_points=[week*10], players_points={"p":week*10}) for i in (1,2)]

    def fetch_nfl_regular_season_schedule(self, *, season):
        return [dict(week=i,date=f"2025-09-{day:02}") for i,day in enumerate([7,14,21,28],1)]

    def fetch_rookie_draft_report(self, lid, year):
        return None


def harness():
    source = Source()
    app = FastAPI()
    current = {"account":"a"}
    state = SimpleNamespace(state_id="s1",completed_through_week=0,as_of=datetime(2026,1,5,tzinfo=UTC),
        players=[],league=SimpleNamespace(season=2026,provider_refs=[SimpleNamespace(provider="sleeper",external_id="11")],
                                         rules=SimpleNamespace(fantasy_regular_season_end_week=4)))
    store = SimpleNamespace(get=lambda user: SimpleNamespace(league_state=current.get("state")))
    records = {}
    persist = SimpleNamespace(get_reusable_artifact=records.get,
                              put_immutable_artifact=lambda row:records.setdefault(row.key,row))
    install_owner_trade_results(app,store,persist,lambda:current["account"],source_factory=lambda **kw:source)
    return TestClient(app), current, state, source


def test_connected_owner_results_reuse_and_isolation():
    client,current,state,source=harness()
    url="/api/behavioral/trade-results/2025"
    assert client.post(url).status_code==409
    current["state"]=state
    r=client.post(url)
    assert r.status_code==200,r.text
    data=r.json()
    assert data["assumptions"]
    received=data["trades"][1]["sides"][1]["players"][0]
    assert (received["points"],received["starts"],received["priorStarts"])==(50,2,1)
    trail=data["trades"][1]["sides"][0]["pickTrail"]
    assert "Moved to Bears" in trail[1] and "future pick" in trail[-1]
    count=source.calls
    assert client.post(url).json()==data and source.calls==count
    current["account"]="b"
    assert client.post(url).json()==data and source.calls>count
    assert client.post("/api/behavioral/trade-results/2020").status_code==409
    assert client.post("/api/behavioral/trade-results/2027").status_code==404


def test_missing_score_is_unknown_and_conflicting_receipt_is_retryable():
    client,current,state,source=harness()
    current["state"]=state
    conflict=deepcopy(source.moves[0])
    conflict["drops"]={}
    source.moves.append(conflict)
    url="/api/behavioral/trade-results/2025"
    assert client.post(url).status_code==409
    source.moves.pop()
    source.moves.append(deepcopy(source.moves[0]))
    original=source.fetch_championship_evidence
    def missing(lid,part=""):
        rows=original(lid,part)
        if part=="matchups/3":
            rows[1]["starters_points"]=[None]
        return rows
    source.fetch_championship_evidence=missing
    result=client.post(url).json()
    assert len(result["trades"])==2
    player=result["trades"][1]["sides"][1]["players"][0]
    assert (player["starts"],player["points"],player["checked"],player["missing"])==(1,20,1,1)
