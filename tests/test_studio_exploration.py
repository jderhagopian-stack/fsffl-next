"""Boundaries for saved explorations, observational units and receipt custody."""
from types import SimpleNamespace as NS
import json
import shutil
import subprocess

import pytest
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient

from fsffl.product.championship_edition import _with_archived_activity
from fsffl.product.studio_collection import install_studio_collection
from fsffl.product.trade_receipt_branches import receipt_branches


def test_collection_scope_revision_and_retry():
    records = {}

    def replace(record, *, expected_revision):
        prior = records.get(record.key)
        if (prior.payload["revision"] if prior else None) != expected_revision:
            return False
        records[record.key] = record
        return True

    store = NS(get=lambda user: NS(league_state=NS(state_id="snapshot", league=NS(league_id="league"))))
    persistence = NS(get_reusable_artifact=records.get, replace_versioned_artifact=replace)
    app = FastAPI()

    def require_user(account: str = Header()):
        return account

    install_studio_collection(app, store, persistence, require_user)
    url = "/api/analytics/studio/collection?state_id=snapshot"
    with TestClient(app, headers={"account": "one"}) as client:
        assert client.get(url).json() == {"durable": True, "revision": None, "items": []}
        chart = dict(key="rank", x="allPlayRank", subject="season", type="Scatter",
                     week="11", archiveYear="2025", firstYear="2023", stateId="snapshot", overlay="median")
        first = {"items": [chart]}
        revision = client.put(url, json=first).json()["revision"]
        assert client.put(url, json=first).json()["revision"] == revision
        assert client.get(url, headers={"account": "two"}).json()["items"] == []
        second = {"items": [dict(chart, name="Playoff field", pinned=True)], "revision": revision}
        final = client.put(url, json=second).json()["revision"]
        assert final != revision
        assert client.put(url, json={"items": [], "revision": revision}).status_code == 409
        row = client.get(url).json()["items"][0]
        assert (row["pinned"], row["firstYear"], row["overlay"]) == (True, "2023", "median")
        assert client.put(url.replace("snapshot", "another"), json=second).status_code == 409
        assert client.put(url, json={"items": [chart] * 41}).status_code == 422
        assert client.put(url, json={"items": [dict(chart, results=[4])]}).status_code == 422
        assert len(records) == 1


def test_graph_joins_right_to_selected_player_and_separates_package_branches():
    def trade(receipt, parties, **assets):
        return dict(transaction_id=receipt, type="trade", roster_ids=parties, **assets)

    pick = dict(season="2024", round=1, roster_id=1, previous_owner_id=1, owner_id=2)
    right = "sleeper:pick:2024:1:1"
    player = "sleeper:player:7"
    moves = [(1, trade("start", [1, 2], draft_picks=[pick])),
             (5, trade("sale", [2, 3], adds={"7": 3, "8": 2}, drops={"7": 2, "8": 3})),
             (6, trade("resale", [3, 4], adds={"7": 4}, drops={"7": 3})),
             (7, trade("return", [2, 4], adds={"8": 4}, drops={"8": 2}))]
    draft = (2, 4, {right: (player, "1.01")})
    family = receipt_branches(moves, draft, {player: 2}, {"7": "Seven"}, 8)
    selection = "draft:" + right
    edges = {(e["source"], e["target"], e["roster"], e["receivedBy"]) for e in family["branches"]}
    assert edges == {("start", selection, 2, None), (selection, "sale", 2, 3),
                     ("sale", "resale", 3, 4), ("sale", "return", 2, 4)}
    assert family["drafts"][selection]["name"] == "Seven"
    assert not receipt_branches(moves[:1], draft, {player: 2}, {}, 3)["branches"]
    waiver = dict(type="waiver", transaction_id="lost", adds={}, drops={"7": 3})
    for interrupt in [(5.5, waiver), (6, trade("ambiguous", [3, 4], adds={"7": 4}, drops={"7": 3}))]:
        broken = receipt_branches(moves+[interrupt], draft, {player: 2}, {}, 8)["branches"]
        assert not any(e["target"] == "resale" for e in broken)
        assert any(e["target"] == "return" for e in broken)


def test_activity_counts_whole_receipts_once_and_withholds_conflicting_feed():
    def panel():
        return {"teams": [dict(slot=i, ranks={}, values={}) for i in (1, 2, 3)]}

    trade = dict(status="complete", type="trade", transaction_id="t", roster_ids=[1, 2],
                 draft_picks=[dict(round=1, previous_owner_id=1, owner_id=2)])
    rows = _with_archived_activity(panel(), [trade, trade])["teams"]
    assert rows[0]["values"] == dict(deals=1, firstsIn=0, firstsOut=1)
    assert rows[1]["ranks"]["firstsIn"] == 1
    assert rows[2]["ranks"]["deals"] == 3
    assert _with_archived_activity(panel(), [trade, dict(trade, roster_ids=[1, 3])]) == panel()


def test_discovery_population_gaps_and_ties():
    if not shutil.which("node"):
        pytest.skip("Node required for browser-side analytical contracts")
    script = """
    global.window={};
    require('./src/fsffl/product/static/studio_library.js');
    const {discoveries,frame}=window.fsfflStudioLibrary;
    const league={weeks:[1,2,3,4,5,6],missingWeeks:[],teams:[4,0,1,-1,0,0]};
    const ranks=()=>discoveries(league,(t,k)=>k==='scheduleGap'?t:null,6).length;
    const states=[ranks()];
    league.missingWeeks=[2];states.push(ranks());
    league.missingWeeks=[];league.teams[1]=-4;states.push(ranks());
    league.teams[1]=null;states.push(ranks());
    league.teams.splice(1,1);states.push(ranks());
    const vals=frame('player',{players:[{broad_market_percentile:.75,intrinsic_percentile:.5} ]})[0].values;
    console.log(JSON.stringify([states,vals.gap]));
    """
    result = subprocess.run(["node", "-e", script], check=True, text=True, capture_output=True)
    assert json.loads(result.stdout) == [[1, 0, 0, 0, 0], -25]


def test_archive_discoveries_require_complete_unique_population_matches():
    if not shutil.which("node"):
        pytest.skip("Node required for browser-side analytical contracts")
    script = """
    global.window={};require('./src/fsffl/product/static/studio_library.js');
    const {historicalPeer,ownerShift}=window.fsfflStudioLibrary;
    const panel=(year,id)=>({year,league:id,teams:Array.from({length:8},(_,i)=>({slot:i+1,
      ranks:{points:i+1,wins:i+1,deals:i+1}}))});
    const prior=panel(2024,'a'),current=panel(2025,'b');current.previous='a';
    const peer=()=>historicalPeer(current,prior,1)?.peer.slot??null,first=peer();
    prior.teams[3].ranks={...prior.teams[1].ranks};const tie=peer();
    delete prior.teams[1].ranks.wins;const gap=peer();
    const participants=Array.from({length:8},(_,i)=>({owner:String(i),franchise:'Club '+i}));
    const season=(year,extra)=>({season:year,participants,trades:[
      ...Array.from({length:16},(_,i)=>[i%8,(i+1)%8]),
      ...Array.from({length:extra},(_,i)=>[0,1+i%7])].map(([a,b],id)=>({
        id,completed:year+'-05-01',sides:[a,b].map(i=>({...participants[i],incoming:['player']}))}))});
    const later=season(2025,7),earlier=season(2024,0);
    const shift=ownerShift(later,earlier);
    earlier.participants=earlier.participants.map((p,i)=>i===0?{...p,owner:null}:p);
    console.log(JSON.stringify([first,tie,gap,shift.row.values.tradeChange,shift.count,ownerShift(later,earlier)]));
    """
    result = subprocess.run(["node", "-e", script], check=True, text=True, capture_output=True)
    assert json.loads(result.stdout) == [2, None, None, 7, 8, None]


def test_frozen_chart_supports_old_bookmarks_and_validates_bounded_axes():
    from pydantic import ValidationError
    from fsffl.product.studio_collection import StudioBookmark

    item = dict(key="expectedWins", type="Scatter", x="firstPlaceOdds", stateId="state",
                week="10", archiveYear="2025", generation="generation")
    assert StudioBookmark.model_validate(item).frozen is None
    snapshot = dict(as_of="2026-11-01T12:00:00Z", labels=["Franchise", "Odds", "Wins"],
                    rows=[["One", 65, 8], ["Two", 0, None]])
    saved = StudioBookmark.model_validate({**item, "frozen": snapshot})
    assert saved.frozen.rows[1] == ("Two", 0, None)
    for changes in ({"rows": [["One", 8]]}, {"rows": [["One", 1, 1]]*33},
                    {"rows": [["One", float("inf"), 1]]}):
        with pytest.raises(ValidationError):
            StudioBookmark.model_validate({**item, "frozen": {**snapshot, **changes}})
    with pytest.raises(ValidationError):
        StudioBookmark.model_validate({**item, "type": "Bars", "frozen": snapshot})


def test_trade_returns_require_covered_stints_and_player_horizons_keep_their_authority():
    if not shutil.which("node"):
        pytest.skip("Node required for browser-side analytical contracts")
    script = """
    global.window={};
    require('./src/fsffl/product/static/studio_library.js');
    const {frame}=window.fsfflStudioLibrary;
    const player={checked:3,missing:0,starts:0,points:0};
    const side={franchise:'A',incoming:[],rights:[],players:[player]};
    const trades=[{id:'r',completed:'2025-09-10',sides:[side,{...side,players:[],rights:[{}]}]}];
    const trade=()=>frame('trade',{trades})[0].values;
    const result=[trade().acquiredPoints,trade().draftRights];
    player.missing=1;result.push(trade().acquiredStarts);
    delete side.rights;result.push(trade().draftRights);
    const subject={intrinsic_status:'ready',three_year_source:'career_current_y1_y3_components',
      three_year_raw_intrinsic_value:0,career_status:'ready',raw_career_forward_reference:350};
    const row=()=>frame('player',{players:[subject]})[0].values;
    result.push(row().threeYearContribution,row().careerContribution);
    subject.three_year_source='current_only';subject.career_status='unavailable';
    result.push(row().threeYearContribution,row().careerContribution);
    console.log(JSON.stringify(result));
    """
    output = subprocess.run(["node", "-e", script], check=True, capture_output=True, text=True)
    assert json.loads(output.stdout) == [0, 1, None, None, 0, 350, None, None]


def test_contextual_discoveries_and_cross_date_observations():
    if not shutil.which("node"):
        pytest.skip("Node required for browser-side analytical contracts")
    subprocess.run(["node", "-e", """
      const assert=require('node:assert/strict');
      global.window={};
      require('./src/fsffl/product/static/studio_library.js');
      const {scoringMovement,selectFindings,rankRelationship,frozenChange,partnerConcentration}=window.fsfflStudioLibrary;
      for(const size of [8,14]){
        const teams=Array.from({length:size},(_,i)=>({id:'t'+i,name:'Team '+i,weeks:
          Array.from({length:6},(_,j)=>({week:j+1,credit:j<3?i:i===0?size-1:i-1}))}));
        const change=scoringMovement({teams},6);
        assert.equal(change.subject,'t0'); assert.equal(change.after-change.before,100);
        assert.equal(scoringMovement({teams,missingWeeks:[3]},6),null);
        teams[1].weeks=teams[0].weeks;
        assert.equal(scoringMovement({teams},6),null);
      }
      const rows=Array.from({length:8},(_,i)=>({id:'team'+i,x:Math.floor(i/2),y:-Math.floor(i/2)}));
      assert.equal(rankRelationship(rows,'X','Y').rho,-1);
      assert.equal(rankRelationship(rows.slice(1),'X','Y'),null);
      assert.equal(rankRelationship([{...rows[0],y:null},...rows.slice(1)],'X','Y'),null);
      assert.deepEqual(selectFindings([{family:'a',priority:2},{family:'a',priority:3},
        {family:'b',subject:'mine',priority:1}], 'mine').map(f=>f.family),['b','a']);
      const receipts=['A','A','A','B'].map((p,i)=>({id:'r'+i,sides:[{owner:'O'},{owner:p,franchise:p}]}));
      assert.deepEqual(partnerConcentration([...receipts,receipts[0]],'O').ids,['r0','r1','r2']);
      const base={subject:'franchise',type:'Bars',key:'wins',subset:'all',group:'all',week:'8',
        frozen:{as_of:'2026-11-01T00:00:00Z',comparison_basis:'contract',labels:['Team','Wins'],
        entity_ids:['a','b'],rows:[['First A',2],['B',4]]}};
      const later={...base,week:'9',frozen:{...base.frozen,as_of:'2026-11-08T00:00:00Z',
        entity_ids:['b','a'],rows:[['B',5],['Renamed A',2.5]]}};
      assert.deepEqual(frozenChange(later,[later,base]).rows,[['B',1],['Renamed A',0.5]]);
      assert.equal(frozenChange(later,[{...base,frozen:{...base.frozen,comparison_basis:'different rules'}}]),null);
      assert.equal(frozenChange(later,[base,{...base}]),null);
      assert.equal(frozenChange(later,[{...base,frozen:{...base.frozen,entity_ids:['x','b']}}]),null);
    """], check=True)


def test_free_agent_flexibility_requires_multiple_eligible_reserves_with_comparable_production_and_career():
    if not shutil.which("node"):
        pytest.skip("Node required for browser-side analytical contracts")
    subprocess.run(["node", "-e", """
      const assert=require('node:assert/strict');
      global.window={fsfflMobile:{}};
      require('./src/fsffl/product/static/consumer_edition.js');
      const veteran={position:'WR',role:'reserve',confirmedReserve:true,owner_team_id:'team',slot:'BENCH',
        forecast_status:'ready',forecastModel:'m',forecastDate:'2026-10-01',publishedProjection:100,
        career_status:'ready',career_raw:40,age:30};
      const reserve=(id,extra={})=>({...veteran,player_id:id,full_name:id,...extra});
      const waiver={...veteran,owner_team_id:null,confirmedReserve:false,role:'available',free_identity:true,
        activity:'active',age:25,player_id:'waiver',full_name:'Waiver',publishedProjection:105,career_raw:45};
      const rows=[reserve('one'),reserve('two',{publishedProjection:101,career_raw:45}),
        reserve('ir',{slot:'IR'}),reserve('stale',{forecastDate:'old'}),reserve('career loss',{career_raw:100}),
        reserve('tied season',{publishedProjection:105}),reserve('other owner',{owner_team_id:'else'}),waiver];
      window.fsfflEdition.attachFranchiseFits(rows,null,'team');
      assert.deepEqual(waiver.reserveFits.flexibility.reserveOptions,['one','two']);
      assert.equal(waiver.reserveFits.flexibility.reserveId,'one');
      assert.equal(waiver.reserveFits.flexibility.gain,5);
      const developmental={...waiver,reserveFits:undefined};
      window.fsfflEdition.attachFranchiseFits([reserve('younger',{age:22,career_raw:10}),
        reserve('older',{age:30,career_raw:20}),developmental],null,'team');
      assert.equal(developmental.reserveFits.career.reserveId,'younger');
      assert.deepEqual(developmental.reserveFits.development,{reserveId:'older',reserve:'older',
        gain:25,unit:'Career marginal pts',years:5});
      const onePeer={...waiver,reserveFits:undefined,career_raw:42};
      window.fsfflEdition.attachFranchiseFits([...rows.slice(0,-1),onePeer],null,'team');
      assert.equal(onePeer.reserveFits?.flexibility,undefined);
    """], check=True)
