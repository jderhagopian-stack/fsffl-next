from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest
from fsffl.product.season_annuals import review_issue
from fsffl.product.year_in_review import _archives, _decision_candidates, _starter_tape
from tests.test_championship_magazine import finished


def test_editorial_is_opt_in_and_reuses_verified_scorecards(finished):
    legacy = review_issue(finished)
    magazine = review_issue(finished, magazine=True)
    assert magazine["editorial"]["version"] == "magazine-v1"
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
    archive=dict(finished,league=league,transactions=[])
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
    routes.install_season_annuals(app,NS(get=lambda _:NS(league_state=state)),Store(),lambda:"test-account",
                                  source_factory=lambda **_:object())
    c=TestClient(app)
    route=f"/api/reports/annual/review/{year}"
    original=c.post(route)
    assert original.status_code==200
    assert "editorial" not in original.json()
    first=c.post(route+"?edition=magazine")
    assert first.status_code==200
    assert first.json()["editorial"]["version"]=="magazine-v1"
    assert c.post(route).json()==original.json()
    assert c.post(route+"?edition=magazine").json()==first.json()
    assert calls==[False,True]
