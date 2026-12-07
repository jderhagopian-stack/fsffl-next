"""Regression tests for the chart-first Experience 2 presentation."""

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fsffl.product.championship_routes import ChampionshipArchive, install_championship_routes


def test_read_only_record_book_league_scope_and_miss():
    league = SimpleNamespace(season=2026, provider_refs=[
        SimpleNamespace(provider="sleeper", external_id="123")])
    state = SimpleNamespace(state_id="right-state", league=league)
    runtime = SimpleNamespace(get=lambda user: SimpleNamespace(league_state=state))
    entries = {}
    requests = []
    def no_write(*args, **kwargs):
        pytest.fail("Record Book preload may not write or call a provider")
    def batch(keys, *, fields):
        requests.append((tuple(keys), tuple(fields)))
        return {key: {field: entries[key].payload[field] for field in fields
                      if field in entries[key].payload} for key in keys if key in entries}

    archive = SimpleNamespace(get_reusable_artifact=no_write, get_reusable_artifact_payloads=batch,
                              put_immutable_artifact=no_write)
    app = FastAPI()
    install_championship_routes(app, runtime, archive, lambda: "tester", source_factory=no_write)
    client = TestClient(app)
    url = "/api/reports/record-book/championship"
    assert client.get(url, params={"state_id": "old"}).status_code == 409
    assert requests == []
    assert client.get(url, params={"state_id": "right-state"}).json()["championship"] is None
    assert len(requests) == 1
    assert len(requests[0][0]) == 24 and len(set(requests[0][0])) == 24
    assert requests[0][1] == ChampionshipArchive._preview_fields
    requests.clear()

    def save(user, league, season, kind, payload):
        entries[ChampionshipArchive._key(user, league, season, kind)] = SimpleNamespace(payload=payload)

    save("tester", "123", 2026, "edition", {"season": 2026, "leagueId": "123", "champion": "Incomplete"})
    save("other", "123", 2025, "edition", {"season": 2025, "leagueId": "123", "champion": "Wrong owner",
                                           "runnerUp": "Other", "winningPoints": 130, "losingPoints": 129})
    save("tester", "123", 2024, "link", {"leagueId": "456"})
    save("tester", "456", 2024, "edition", {"season": 2024, "leagueId": "456", "champion": "Winner",
                                            "runnerUp": "Second", "winningPoints": 130, "losingPoints": 125})
    assert client.get(url, params={"state_id": "right-state"}).json()["championship"] == {
        "season": 2024, "champion": "Winner", "runner_up": "Second", "winning_points": 130, "losing_points": 125,
    }
    assert len(requests) == 2
    assert requests[1][0] == (ChampionshipArchive._key("tester", "456", 2024, "edition"),)

    requests.clear()
    save("tester", "123", 2025, "edition", {"season": 2025, "leagueId": "123", "champion": "Direct",
                                              "runnerUp": "Second", "winningPoints": 132, "losingPoints": 125})
    assert client.get(url, params={"state_id": "right-state"}).json()["championship"]["champion"] == "Direct"
    assert len(requests) == 1  # Older links do not cause additional reads.

    requests.clear()
    save("tester", "123", 2026, "link", {"leagueId": "111"})
    save("tester", "111", 2026, "edition", {"season": 2026, "leagueId": "111", "champion": "Blocked by direct",
                                              "runnerUp": "Second", "winningPoints": 132, "losingPoints": 125})
    assert client.get(url, params={"state_id": "right-state"}).json()["championship"]["champion"] == "Direct"
    assert len(requests) == 1



def test_exact_trade_visual_and_lineup_do_not_invent_inputs():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const assert=require('node:assert/strict');
    global.window={};require('./mobile_first.js');require('./consumer_edition.js');
    const {tradeImpact,lineupField}=window.fsfflEdition;
    const teams=[{id:'a',label:'<Managed>'},{id:'b',label:'Partner'}];
    assert.equal(tradeImpact({team_deltas:[{team_id:'a',competitive:{expected_wins:2}}]},teams),'');
    const art={competitive_snapshots_by_team:{
      a:{baseline:{expected_wins:9.8,playoff_probability:.94,championship_probability:.2},
         scenario:{expected_wins:10.5,playoff_probability:.96,championship_probability:.23}},
      b:{baseline:{expected_wins:10.1,playoff_probability:.92,championship_probability:null},
         scenario:{expected_wins:9.8,playoff_probability:.91,championship_probability:.17}}
    }};
    const html=tradeImpact(art,teams);
    assert.match(html,/&lt;Managed&gt;/);
    assert.match(html,/9\.8<\/td><td>10\.5<\/td>.*?\+0\.7/);
    assert.match(html,/\+2 pp/);
    assert.match(html,/-1 pp/);
    assert.match(html,/Title odds<\/th><td>—<\/td><td>17%<\/td><td data-nx-tone="flat">—<\/td>/);
    assert.match(html,/data-nx-tone="loss".*?nx-impact-bar/);
    assert.doesNotMatch(html,/NaN|null|undefined/);
    const rows=Array.from({length:9},(_,i)=>({p:{projected_starter:true, full_name:'Starter '+i,
      player_id:'p'+i,position:'WR',projected_lineup_slot:i===8?'SF':'WR'},value:i===7?null:i}));
    const lineup=lineupField({team_id:'a'},rows,'production','Season points',true,'starters');
    assert.match(lineup,/nx-lineup-grid/);assert.match(lineup,/Starter · SF/);
    assert.equal([...lineup.matchAll(/data-player-intelligence-id=/g)].length,9);
    assert.doesNotMatch(lineup,/NaN|null|undefined/);
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)

def test_compact_dynasty_rank_explains_partial_lineup_coverage():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const assert=require('node:assert/strict');
    const fs=require('node:fs');
    (async()=> {

    let tag;
    const window={fsfflStudioEnabled:true};
    const state={context:{user_id:'u',state_id:'s',league_id:'l',publication_generation_id:'p',team_id:'1'}};
    const HTMLElement=class {constructor(){this.dataset={layout:'hq'};this.isConnected=true;}closest(){return null;}};
    const customElements={define:(name,klass)=>tag=klass};
    const teams=Array.from({length:12},(_,i)=>({team_id:String(i+1),current:{label:'Contender'},
        dynasty:{label:'Incomplete comparison',provisional:true,years:[
        {year:2027,rank:2,comparable:10,starters:[]},{year:2028,rank:3,comparable:12,starters:[]}]}}));
    const profile={status:'ready',as_of:'2026-12-06',league_id:'l',league_state_id:'s',
        publication_generation_id:'p',managed_team_id:'1',teams};
    const fetch=async()=>({ok:true,json:async()=>profile});

    eval(fs.readFileSync('./franchise_profile.js','utf8'));

    const host=new tag();await host.connectedCallback();
    const html=host.innerHTML;
    assert(html.includes('#2 of 10</strong><small class="fp-coverage">10 of 12 teams ranked'));
    assert(html.includes('#3 of 12'));
    assert(!html.includes('12 of 12 teams ranked'));
    assert(html.includes('does not mean every rostered player'));

    })().catch(error=>{console.error(error);process.exitCode=1;});
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_depth_filters_and_anatomy_evidence_are_consistent():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for browser-script contract")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
    global.window={fsfflStudioHistory:{titles:{}}, fsfflMobile:{
      esc:v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;'),
      fmt:(v,d)=>Number.isFinite(v)?v.toFixed(d):'—'
    }};
    global.location={search:'?experience=2'};
    global.document={documentElement:{classList:{add(){}}},addEventListener(){},getElementById(){return {};},querySelector(){return null;},createElement(){return {};},head:{appendChild(){}}};
    vm.runInThisContext(fs.readFileSync('consumer_edition.js','utf8'));
    vm.runInThisContext(fs.readFileSync('analytics_studio.js','utf8'));
    global.document.getElementById=()=>true;
    vm.runInThisContext(fs.readFileSync('my_team_dashboard.js','utf8'));
    const players=[
      {player_id:'q',full_name:'Starter <QB>',position:'QB',projected_starter:true,projected_lineup_slot:'QB',season_fantasy_points_projection:200},
      {player_id:'w',full_name:'Flex WR',position:'WR',projected_starter:true,projected_lineup_slot:'FLEX',season_fantasy_points_projection:100},
      {player_id:'b',full_name:'Reserve WR',position:'WR',projected_starter:false,roster_slot:'BN',season_fantasy_points_projection:50},
      {player_id:'i',full_name:'IR back',position:'RB',projected_starter:false,roster_slot:'IR',season_fantasy_points_projection:null}
    ];
    const team={team_id:'t',display_name:'Sample Franchise',players};
    for(const group of ['starters','bench','all'])for(const pos of ['','QB','WR','RB'])for(const lens of ['production','market','intrinsic','career']){
      Object.assign(fsfflMyTeamState,{franchiseRosterFilter:group,rosterPosition:pos,rosterLens:lens});
      const html=franchiseTalentBoard(team,false);
      assert.match(html,/ed-field nx-lineup/);
      assert.doesNotMatch(html,/ed-field-room/);
      const ids=[...html.matchAll(/data-player-intelligence-id="([^"]+)"/g)].map(r=>r[1]).sort();
      const expected=players.filter(p=>(!pos||p.position===pos)&&(group==='all'||p.projected_starter===(group==='starters')));
      assert.deepEqual(ids,expected.map(p=>p.player_id).sort());
      if(expected.length)assert.match(html,/nx-lineup-grid/);
      else assert.match(html,/No players in this group/);
    }
    const html=window.fsfflStudioFranchise(team,{inFranchise:true});
    assert.match(html,/nx-evidence-table nx-depth-ledger/);
    assert.match(html,/nx-evidence-table nx-starter-ledger/);
    assert.doesNotMatch(html,/studio-table|studio-players/);
    assert.match(html,/Starter &lt;QB&gt;<\/span><\/button><\/th><td>200<\/td><td>66.7%/);
    assert.match(html,/data-player-intelligence-id="w" data-pi-owner-team-id="t"/);
    assert.doesNotMatch(html,/Reserve WR|IR back/);
    assert.match(html,/>RB<\/span><\/th><td>1<\/td><td>0<\/td><td>0<\/td>/);
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_scouting_spotlights_positive_acquisitions_and_own_roster_sell_signals():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for browser-script contract")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const fs=require('node:fs'),assert=require('node:assert/strict');
    const src=fs.readFileSync('north_star_market.js','utf8');
    const shortlist=Function('finite',src.slice(src.indexOf('  function scoutingGapShortlists('),src.indexOf('  function scoutingBody('))+';return scoutingGapShortlists;')(Number.isFinite);
    const row=(id,owner,m,i,status='rostered')=>({player_id:id,owner_team_id:owner,market_percentile:m,intrinsic_percentile:i,
      value_gap:m==null||i==null?null:100*(i-m),roster_status:status});
    const rows=[row('wrong-direction','other',.99,.01),row('buy-second','other',.2,.5),
      row('buy-first','other',0,.8),row('owned-buy','mine',0,.99),row('sell','mine',.9,.4),
      row('free',null,.1,.2,'available'),row('even','other',.4,.4),row('missing','other',null,.9),
      row('unknown-owner',null,0,.9),row('invalid','other',-.1,.9)];
    const ids=xs=>xs.map(x=>x.player_id);
    const x=shortlist(rows,'mine');
    assert.deepEqual(ids(x.buy),['buy-first','buy-second','free']);
    assert.deepEqual(ids(x.sell),['sell']);
    assert.deepEqual(ids(shortlist(rows,null).buy),['free']);
    assert.deepEqual(shortlist(rows,null).sell,[]);
    assert.deepEqual(shortlist(rows.filter(r=>r.owner_team_id==='mine'),'mine').buy,[]);
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_compare_chart_marks_actual_forecast_transition_without_inventing_years():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for browser-script contract")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
    global.window={fsfflMobile:{esc:String,fmt:(n,d)=>Number.isFinite(n)?n.toFixed(d):'—'}};
    vm.runInThisContext(fs.readFileSync('consumer_edition.js','utf8'));
    const basis='Forecast expected',actual=(year,points)=>({year,points,basis:'Actual'}),expected=(year,points)=>({year,points,basis});
    const series=[[actual(2022,140),actual(2024,190),expected(2026,270),expected(2027,280),expected(2029,225)],
      [actual(2025,220),expected(2026,249),expected(2027,265)]];
    const chart=window.fsfflEdition.productionChart(['Player A','Player B'],series,basis);
    assert.equal([...chart.matchAll(/data-forecast-bridge=""/g)].length,2);
    assert.match(chart,/data-chart-year="2026".*?Forecast expected/);
    assert.match(chart,/data-chart-year="2027".*?Forecast expected/);
    assert.doesNotMatch(chart,/data-chart-year="2023"|data-chart-year="2028"/);
    assert.match(chart,/Years without data have no point/);
    assert.match(chart,/<path class="future" d="M[^"]+ L[^"]+ M[^"]+"/);
    assert.doesNotMatch(window.fsfflEdition.productionChart(['Rookie'],[[expected(2027,120)]],basis),/data-forecast-bridge/);
    const src=fs.readFileSync('north_star_market.js','utf8');
    const payload={league_state_id:'state',publication_generation_id:'pub',player:{player_id:'p'},forecast:{
      future_freshness:{status:'current'},rows:[{year_index:1,target_season:2026,fantasy_points:250},
        {year_index:2,target_season:2027,fantasy_points:230},{year_index:3,target_season:2028,fantasy_points:214}]}};
    const hist={status:'ready',league_state_id:'state',publication_generation_id:'pub',player_id:'p',seasons:[{season:2025,fantasy_points:220}]};
    let historyResponse=hist,historyFailure=false;
    window.fsfflEdition.forecastVintages=()=>'';
    const read=Function('api','finite',src.slice(src.indexOf('  async function readPlayerSeasons('),src.indexOf('  function wireProduction('))+';return readPlayerSeasons;')(async endpoint=>{if(!endpoint.endsWith('/history'))return payload;if(historyFailure)throw Error('temporary failure');return historyResponse;},Number.isFinite);
    (async()=>{
      const snapshot={state_id:'state',publication_generation_id:'pub'};
      historyFailure=true;
      const failed=await read({player_id:'p'},snapshot);
      assert.equal(failed.historyState,'unavailable');
      assert.deepEqual(failed.rows.filter(p=>Number.isFinite(p.points)).map(p=>p.year),[2026,2027,2028]);
      historyFailure=false;historyResponse={...hist,publication_generation_id:'superseded'};
      assert.equal((await read({player_id:'p'},snapshot)).historyState,'unavailable');
      historyResponse={status:'loading'};assert.equal((await read({player_id:'p'},snapshot)).historyState,'loading');
      historyResponse={...hist,seasons:[]};assert.equal((await read({player_id:'p'},snapshot)).historyState,'empty');
      historyResponse=hist;
      const first=await read({player_id:'p'},snapshot);
      assert.equal(first.historyState,'ready');
      assert.deepEqual(first.rows.filter(p=>Number.isFinite(p.points)).map(p=>[p.year,p.basis]),[[2025,'Actual'],[2026,basis],[2027,basis],[2028,basis]]);
      payload.forecast.future_freshness.status='stale';
      assert.deepEqual((await read({player_id:'p'},snapshot)).rows.filter(p=>Number.isFinite(p.points)).map(p=>p.year),[2025,2026]);
      await assert.rejects(read({player_id:'p'},{...snapshot,publication_generation_id:'old'}),/publication changed/);
    })().catch(e=>{console.error(e);process.exitCode=1;});
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_compact_trade_search_keeps_all_refinements_and_request_contract():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for browser-script contract")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const fs=require('node:fs'),assert=require('node:assert/strict');
    const source=fs.readFileSync('strategic_explore.js','utf8');
    const cut=(a,b)=>source.slice(source.indexOf('  function '+a+'('),source.indexOf('  function '+b+'('));
    const GOALS={current_competitiveness:'Win now',three_year_contribution:'3-Year',career_contribution:'Career'};
    const view={partner:'b',position:'WR',target:'player:1',offer:'player:2',young:true,picks:true,protected:['2'],
      mode:'custom',goals:['career_contribution','current_competitiveness'],
      browser:{counterparties:[{team_id:'b',display_name:'Other team',assets:[{asset_kind:'player',asset_ref:'player:1',label:'Target player',detail:'WR',age_years:24}]}],focal_team:{assets:[{player_id:'2',asset_ref:'player:2',label:'Own player'}]}}};
    const evaluate=Function('view','host','GOALS','esc','finite','option','stateNames',cut('instructions','priorities')+cut('compactSearchFields','metric')+';return [compactSearchFields(),requestBody()];');
    const [html,body]=evaluate(view,{querySelector:()=>null},GOALS,String,Number.isFinite,(id,text,chosen)=>'<option '+(id===chosen?'selected':'')+'>'+text+'</option>',{});
    for(const key of ['young','picks','position','target','offer','priority','protect','mode'])assert(html.includes('data-se-'+key));
    assert(!html.includes('data-se-partner'));
    assert.match(html,/Target player · Other team/);
    assert.match(html,/Protect players · 1/);
    assert.deepEqual(body,{max_candidates:80,evaluation_budget:8,search_instructions:{objectives:['career_contribution','current_competitiveness'],protected_player_ids:['2']},
      counterparty_team_id:'b',target_position:'WR',target_asset_ref:'player:1',offered_asset_ref:'player:2',
      target_asset_kinds:['player','pick'],target_player_max_age:26});
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_trade_ticket_partner_picker_uses_visible_franchises_and_preserves_focal_assets():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for browser-script contract")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
    const slot={innerHTML:'',querySelector(){return this.picker;}};
    slot.picker={value:'b',focus(){}};
    const ctx={state:{context:{league_id:'l',state_id:'s',team_id:'a',publication_generation_id:'p'}},
      qs:()=>null,qsa:()=>[], document:{querySelector:()=>slot},
      Event:class{},window:{fsfflStudioEnabled:true,fsfflMobile:{esc:v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')},dispatchEvent(){}}};
    vm.createContext(ctx);
    vm.runInContext(fs.readFileSync('trade_center.js','utf8'),ctx);
    const run=s=>vm.runInContext(s,ctx);
    run(`
      tradeUiState.browser={state_id:'s',focal_team:{team_id:'a',display_name:'Your team',assets:[{asset_ref:'player:1',label:'Your player'}]},
        counterparties:[{team_id:'b',display_name:'A & B',assets:[]},{team_id:'c',display_name:'Other team',assets:[]}]};
      tradeUiState.browserContextKey=tradeContextKey();tradeUiState.focalSelected.add('player:1');
      refreshMobilePackage();
    `);
    assert.match(slot.innerHTML,/data-deal-partner/);
    assert.match(slot.innerHTML,/<option value="">Select a partner<\/option>/);
    assert.match(slot.innerHTML,/<option value="b">A &amp; B<\/option>/);
    assert.doesNotMatch(slot.innerHTML,/<option value="a">/);
    assert.doesNotMatch(run('mobileTradePackage(false)'),/data-deal-partner/);
    slot.picker.onchange();
    assert.equal(run('tradeUiState.counterpartyTeamId'),'b');
    assert.equal(run('tradeUiState.focalSelected.has("player:1")'),true);
    assert.match(slot.innerHTML,/<option value="b" selected>/);
    slot.picker.value='stale-partner';slot.picker.onchange();
    assert.equal(run('tradeUiState.counterpartyTeamId'),'b');
    run('state.context.publication_generation_id="other";refreshMobilePackage()');
    assert.equal(slot.innerHTML,'');
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)
