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
        if lid=="11" and not part:
            assert not part
            return {"league_id":"11", "season":"2026", "previous_league_id":"10"}
        assert lid in ("10","11")
        if not part:
            return self.year
        if part=="rosters":
            return [{"roster_id":i,"owner_id":str(i)} for i in (1,2)]
        if part=="users":
            return [{"user_id":str(i),"metadata":{"team_name":n}} for i,n in [(1,"Foxes"),(2,"Bears")]]
        if part.startswith("transactions/"):
            return self.moves if lid=="10" and part.endswith("/1") else []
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


def test_preseason_context_and_missing_later_scorecard():
    from fsffl.product.owner_trade_results import compile_season
    from datetime import date
    rosters = [{"roster_id": i, "owner_id": str(i)} for i in (1, 2)]
    source = Source()
    moves = deepcopy(source.moves)
    moves[0]["status_updated"] = instant(2)
    games = {w: {r: {"roster_id": r, "matchup_id": 1, "points": r} for r in (1, 2)} for w in (1, 2)}
    games[3] = {}
    dates = {w: (date(2025,9,w*7), date(2025,9,w*7)) for w in (1,2,3)}
    old = {1: (date(2025,1,5), {"season":2024,"record":"9–5"})}
    data = compile_season(source.year, rosters, [], moves, games, dates, {}, (None,None,{}),
                          datetime(2026,1,1,tzinfo=UTC), prior_standings=old)
    early = data["trades"][1]["sides"][0]
    assert early["priorWeeks"] == 0 and early["priorRecord"] is None
    assert early["priorStanding"] == {"season":2024,"record":"9–5"}
    late = data["trades"][0]["sides"][0]
    assert (late["priorWeeks"],late["priorRecord"],late["recordWeeks"]) == (3,"0–2",2)


def test_previous_finish_needs_verified_predecessor_and_same_owner_and_roster():
    from fsffl.product.owner_trade_results import _prior_standings
    league = {"league_id":"11","season":"2026","previous_league_id":"10"}
    rosters = [{"roster_id":i,"owner_id":str(i)} for i in (1,2)]
    old = [dict(r,settings={"wins":8,"losses":6,"ties":0}) for r in rosters]
    old[1]["owner_id"] = "other"
    source = SimpleNamespace(
        fetch_championship_evidence=lambda lid,part=None: old if part else {"league_id":lid,"season":"2025","status":"complete"},
        fetch_nfl_regular_season_schedule=lambda **kw:[{"week":18,"date":"2026-01-05"}])
    prior, _, ready = _prior_standings(source,league,rosters)
    assert ready and set(prior) == {1} and prior[1][1]["record"] == "8–6"
    old.append(old[0])
    assert not _prior_standings(source,league,rosters)[0]
    source.fetch_nfl_regular_season_schedule = lambda **kw: []
    assert not _prior_standings(source,league,rosters)[2]


def test_findings_count_only_checked_playoff_trades_and_link_receipts():
    from datetime import date
    from fsffl.product.owner_trade_findings import owner_trade_findings

    def trade(receipt, games, starts, checked, firsts):
        return dict(id=receipt, completed="2025-11-05T00:00:00+00:00", sides=[dict(
            owner="owner", priorWeeks=9, playoffGames=games, firsts=firsts,
            players=[dict(name=receipt, playoffStarts=starts, playoffChecked=checked)],
        )])

    dates = {week: (date(2025,11,week), date(2025,11,week)) for week in range(1, 13)}
    trades = [trade("Starter", 2, 1, 1, [dict(reused=True, selected=False)]),
              trade("Bench", 1, 0, 1, [dict(reused=False, selected=False)]),
              trade("Missing", None, 0, 0, [])]
    findings = owner_trade_findings(trades, dates, 12, datetime(2026,9,1,tzinfo=UTC), 2026)["owner"]
    assert "1 of 2 checked" in findings[0]["text"] and "1 other late trade has incomplete" in findings[0]["text"]
    assert findings[0]["tradeIds"] == ["Starter", "Bench"]
    assert "traded away 1 of the 2 firsts" in findings[1]["text"]
    assert findings[1]["tradeIds"] == ["Starter", "Bench"]


def test_reacquired_first_counts_once_in_later_package():
    from fsffl.product.owner_trade_findings import owner_trade_findings

    package = dict(id="later", players=["Receiver"])
    right = dict(right="sleeper:pick:2027:1:2", reused=True, selected=False, package=package)
    trades = [dict(id=tid, sides=[dict(owner="owner", firsts=[right])]) for tid in ("a", "b")]
    findings = owner_trade_findings(trades, {}, None, datetime(2026,9,1,tzinfo=UTC), 2026)["owner"]
    assert "went into the same later deal" not in findings[0]["text"]
    assert findings[0]["tradeIds"] == ["a", "b"]


def test_empty_bracket_leaves_trade_receipts_retryable(monkeypatch):
    from fsffl.product import owner_trade_results

    client, current, state, source = harness()
    current["state"] = state
    source.year["settings"]["playoff_week_start"] = 4
    monkeypatch.setattr(owner_trade_results, "playoff_rules", lambda league: SimpleNamespace(round_weeks=(4,)))
    original = source.fetch_championship_evidence
    attempts = []
    def fetch(lid, part=""):
        if part == "winners_bracket":
            attempts.append(lid)
            return []
        return original(lid, part)

    monkeypatch.setattr(source, "fetch_championship_evidence", fetch)
    monkeypatch.setattr(owner_trade_results, "_path", lambda season, rules: ())
    url = "/api/behavioral/trade-results/2025"
    for _ in range(2):
        result = client.post(url)
        assert result.is_success and result.json()["trades"]
        assert not result.json()["priorArchiveReady"]
    assert attempts == ["10", "10"]


def test_indexed_pick_path_reuses_trade_evidence_and_rejects_old_context():
    client, current, state, source = harness()
    current["state"] = state
    url = "/api/behavioral/trade-results/2025"
    assert client.post(url, params={"state_id": "other"}).status_code == 409
    assert source.calls == 0
    payload = client.post(url, params={"state_id": state.state_id}).json()
    side = next(s for s in payload["trades"][1]["sides"] if s["rights"])
    right = side["rights"][0]
    assert right["right"] == "sleeper:pick:2027:2:2"
    assert side["pickTrail"][right["start"]:right["start"] + right["length"]] == side["pickTrail"]
    acquired = [(side["roster"], player["asset"], player["sender"])
                for trade in payload["trades"] for side in trade["sides"] for player in side["players"]]
    labels = {row["roster"]: row["franchise"] for row in payload["participants"]}
    assert sorted(acquired) == [(1, "sleeper:player:p", labels[2]), (2, "sleeper:player:p", labels[1])]


def test_successor_receipts_require_ordered_transfers_by_verified_participants():
    for ambiguous, unknown_party in ((False, False), (True, False), (False, True)):
        client, current, state, source = harness()
        current["state"] = state
        original = source.fetch_championship_evidence
        transfer = dict(transaction_id="next", type="trade", status="complete",
                        status_updated=int(datetime(2026, 1, 2, tzinfo=UTC).timestamp() * 1000),
                        roster_ids=[1, 3] if unknown_party else [1, 2], adds={"q": 2}, drops={"q": 1},
                        draft_picks=[dict(season="2027", round=2, roster_id=2, owner_id=1, previous_owner_id=2)])
        reverse = deepcopy(transfer)
        reverse.update(transaction_id="tied", draft_picks=[dict(transfer["draft_picks"][0], owner_id=2, previous_owner_id=1)])

        def evidence(lid, part=""):
            if lid == "11" and part == "transactions/1":
                return [transfer, reverse] if ambiguous else [transfer]
            return original(lid, part)

        source.fetch_championship_evidence = evidence
        result = client.post("/api/behavioral/trade-results/2025")
        assert result.status_code == 200, result.text
        data = result.json()
        rights = [right for trade in data["trades"] for side in trade["sides"] for right in side["rights"]]
        if ambiguous or unknown_party:
            assert data["successorReceipts"] == {}
            assert all(right["successorTransfers"] == [] for right in rights)
        else:
            assert all(right["successorTransfers"] == ["next"] for right in rights)
            assert list(data["successorReceipts"]) == ["next"]
            receipt = data["successorReceipts"]["next"]
            assert receipt["season"] == 2026
            foxes, bears = receipt["sides"]
            assert foxes["outgoing"] == bears["incoming"] == ["Archived player q"]
            assert foxes["incoming"] == bears["outgoing"] == ["Bears · 2027 Round 2"]


def test_drafted_player_original_stint_requires_complete_scores_and_ends_at_first_departure():
    from fsffl.product.owner_trade_results import compile_season

    source = Source()
    dates = {w: (datetime(2025, 9, day).date(),) * 2 for w, day in enumerate([7, 14, 21, 28], 1)}
    player = "sleeper:player:p"
    draft = (datetime(2025, 8, 1, tzinfo=UTC), datetime(2025, 8, 2, tzinfo=UTC),
             {"sleeper:pick:2025:1:1": (player, "1.01")})
    boxes = {w: {r["roster_id"]: r for r in source.fetch_championship_evidence("10", f"matchups/{w}")}
             for w in dates}

    def selected(holders):
        return compile_season(source.year, source.fetch_championship_evidence("10", "rosters"),
                              source.fetch_championship_evidence("10", "users"), source.moves, boxes, dates,
                              {"p": "Player P"}, draft, datetime(2025, 10, 1, tzinfo=UTC),
                              regular_end=4, draft_holders=holders)["selections"][0]

    first = selected({player: 1})
    assert (first["draftingFranchise"], first["checkedWeeks"], first["originalStarts"], first["originalStarterPoints"]) == (
        "Foxes", 1, 1, 10)
    boxes[1][1].update(starters=["x"], starters_points=[4], players_points={"p": 0})
    assert selected({player: 1})["originalStarterPoints"] == 0
    boxes[1][1]["players_points"].clear()
    assert "originalStarts" not in selected({player: 1})
    assert "draftingFranchise" not in selected({})
