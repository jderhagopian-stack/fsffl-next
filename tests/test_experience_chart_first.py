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
    const panel={hidden:true,innerHTML:''};
    const buttons=Array.from({length:2},()=>({attrs:{},addEventListener(event,cb){assert.equal(event,'click');this.click=cb;},setAttribute(name,value){this.attrs[name]=value;}}));
    const HTMLElement=class {
      constructor(){this.dataset={layout:'hq'};this.isConnected=true;}
      closest(){return null;}
      querySelector(selector){return selector==='.fp-lineup-panel'?panel:null;}
      querySelectorAll(selector){return selector==='[data-fp-year]'?buttons:[];}
    };
    const customElements={define:(name,klass)=>tag=klass};
    const teams=Array.from({length:12},(_,i)=>({team_id:String(i+1),current:{label:'Contender'},
        dynasty:{label:'Incomplete comparison',provisional:true,years:[
        {year:2027,rank:2,comparable:10,forecasts_missing:1,starters:[{name:'Miller',slot:'QB',slot_index:1,points:20}],
          bench:[{name:'Hart',position:'QB',points:10}]},
        {year:2028,rank:3,comparable:12,starters:[{name:'Hart',slot:'QB',slot_index:1,points:30}],
          bench:[{name:'Miller',position:'QB',points:18}]}]}}));
    const profile={status:'ready',as_of:'2026-12-06',league_id:'l',league_state_id:'s',
        publication_generation_id:'p',managed_team_id:'1',teams};
    const fetch=async()=>({ok:true,json:async()=>profile});

    eval(fs.readFileSync('./franchise_profile.js','utf8'));

    const host=new tag();await host.connectedCallback();
    const html=host.innerHTML;
    assert(html.includes('#2 of 10'));
    assert(html.includes('10 of 12 teams ranked'));
    assert(html.includes('#3 of 12'));
    assert(html.includes('Incomplete comparison'));
    assert(!html.includes('Provisional'));
    assert(!html.includes('12 of 12 teams ranked'));
    assert(!html.includes('projected lineup'));
    assert.equal((html.match(/aria-expanded="false"/g)||[]).length,2);
    assert(panel.hidden);
    buttons[0].click();
    assert(!panel.hidden);
    assert.equal(buttons[0].attrs['aria-expanded'],'true');
    assert(panel.innerHTML.includes('2027 projected lineup'));
    assert(panel.innerHTML.includes('1 rostered player has no forecast.'));
    assert(panel.innerHTML.indexOf('See Bench')<panel.innerHTML.indexOf('Coverage details'));
    assert(!panel.innerHTML.includes('could change the outlook label'));
    assert.match(panel.innerHTML,/<details class="fp-lineup-disclosure fp-bench"><summary><span>See Bench<\/span>/);
    assert(panel.innerHTML.indexOf('Miller')<panel.innerHTML.indexOf('See Bench'));
    assert(panel.innerHTML.indexOf('Hart')>panel.innerHTML.indexOf('See Bench'));
    buttons[1].click();
    assert.equal(buttons[0].attrs['aria-expanded'],'false');
    assert(panel.innerHTML.includes('2028 projected lineup'));
    assert(panel.innerHTML.indexOf('Hart')<panel.innerHTML.indexOf('See Bench'));
    assert(panel.innerHTML.indexOf('Miller')>panel.innerHTML.indexOf('See Bench'));
    buttons[1].click();
    assert(panel.hidden);
    assert.equal(panel.innerHTML,'');
    assert(buttons.every(button=>button.attrs['aria-expanded']==='false'));

    // Coverage can matter even if this team's roster is fully forecasted.
    const dynasty=teams[0].dynasty;
    dynasty.label='Sustained Contender';
    Object.assign(dynasty.years[1],{forecasts_missing:0,rank_from:3,rank_to:6});
    const other=new tag();await other.connectedCallback();
    assert(!other.innerHTML.includes('Provisional'));
    buttons[1].click();
    assert(panel.innerHTML.includes('All rostered players covered.'));
    assert(panel.innerHTML.includes('Rank range: #3–#6 in the coverage test.'));
    assert(panel.innerHTML.includes('elsewhere in the league could change the outlook label'));
    state.context.teams=[{team_id:'2',display_name:'Stars & Stripes'}];
    dynasty.coverage={own_rank_moves:false,rival_rank_moves:true,has_gaps:true,limited:false};
    const y=dynasty.years[1];
    Object.assign(y,{rank_to:4,coverage:{league_missing:1,league_untested:0,gaps:[],passing_team_ids:['2']}});
    teams[1].dynasty.years[1].coverage={gaps:[{player_id:'p"1',position:'WR',name:'<Receiver>',
      test:'starter',test_slot:'FLEX'}]};
    const hq=new tag();await hq.connectedCallback();
    assert(hq.innerHTML.includes('Missing forecasts on rival rosters could change this outlook.'));
    buttons[1].click();
    assert(panel.innerHTML.includes('All rostered players covered.'));
    assert(panel.innerHTML.includes('Stars &amp; Stripes'));
    assert(panel.innerHTML.includes('data-pi-managed="false"'));
    assert(panel.innerHTML.includes('data-player-intelligence-id="p&quot;1"'));
    assert(panel.innerHTML.includes('&lt;Receiver&gt;'));
    assert(panel.innerHTML.includes('Test · FLEX'));
    assert(!panel.innerHTML.includes('<Receiver>'));
    profile.annual_coverage={years:[2027,2028],groups:{
      STARTER:{covered:12,total:12},BENCH:{covered:8,total:9},IR:{covered:0,total:0},
      TAXI:{covered:1,total:1},UNROSTERED:{covered:4,total:40}}};
    const atlas=new tag();atlas.dataset.layout='atlas';await atlas.connectedCallback();
    assert(atlas.innerHTML.includes('21 of 22 rostered'));
    assert(atlas.innerHTML.includes('4 / 40'));
    assert(!atlas.innerHTML.includes('NaN'));
    assert(atlas.innerHTML.includes('Stars &amp; Stripes'));
    dynasty.provisional=false;
    const holds=new tag();await holds.connectedCallback();
    assert(holds.innerHTML.includes('The outlook holds in this test.'));
    state.context={...state.context,publication_generation_id:'changed'};
    const stale=new tag();await stale.connectedCallback();
    assert(!stale.innerHTML);


    })().catch(error=>{console.error(error);process.exitCode=1;});
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_franchise_production_reads_aligned_actuals_plus_ros_without_preseason_fallback():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    subprocess.run([node, "-e", r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const window={fsfflMobile:{esc:String}};
const document={querySelector:()=>null,createElement:()=>({}),head:{appendChild(){}}};
const state={context:{state_id:'state',team_id:'team'}};
const global={window,document,state};
vm.createContext(global);
vm.runInContext(fs.readFileSync('my_team_dashboard.js','utf8'),global);
vm.runInContext(`
const lamb={player_id:'lamb',full_name:'CeeDee Lamb',position:'WR',roster_slot:'WR',projected_starter:true,
  season_fantasy_points_projection:214.1,forecasts:[{metric:'fantasy_points',horizon:'season',distribution:{mean:214.1}}]};
const peer={...lamb,player_id:'peer',full_name:'Same-slot peer',season_fantasy_points_projection:280,forecasts:[{metric:'fantasy_points',horizon:'season',distribution:{mean:280}}]};
const lamar={player_id:'lamar',full_name:'Lamar Jackson',position:'QB',roster_slot:'IR',projected_starter:false,
  season_fantasy_points_projection:328.1,forecasts:[{metric:'fantasy_points',horizon:'season',distribution:{mean:328.1}}]};
const view={team_id:'team',display_name:'Hurts So Good',publication_generation_id:'pub',context:{league_id:'league',league_state_id:'state'},players:[peer,lamb,lamar]};
Object.assign(fsfflMyTeamState,{view,franchisePublicationGenerationId:'pub',franchiseRosterFilter:'all',rosterLens:'production',
  currentPositionDepth:{league_id:'league',league_state_id:'state',evidence_basis:'current_rest_of_season',completed_through_week:13,players:[
    {team_id:'team',player_id:'lamb',season_outlook_points:308.40165847107005},
    {team_id:'team',player_id:'peer',season_outlook_points:250},
    {team_id:'team',player_id:'lamar',season_outlook_points:81.08,participation_assumption:true},
    {team_id:'other',player_id:'other',season_outlook_points:420},
  ]}});
const good=fsfflMyTeamState.currentPositionDepth;
window.fsfflEdition={lineupField:(_view,rows,_key,metric)=>JSON.stringify({rows,metric})};
`,global);
const run=expr=>vm.runInContext(expr,global);
assert.equal(run('myTeamProjectionNumber(lamb)'),214.1,'separate preseason observation must remain unchanged');
assert.equal(run('franchiseNSSeasonProjection(lamb)'),308.40165847107005);
assert.equal(run('franchiseNSSeasonProjection(lamar)'),81.08);
assert.match(run('franchiseTalentBoard(view,false)'),/"value":308\.40165847107005/);
const board=run('franchiseTalentBoard(view,false)');
assert.ok(board.indexOf('CeeDee Lamb')<board.indexOf('Same-slot peer'));
assert.match(board,/ROS assumed 0/);
assert.match(run('franchiseNSRoster()'),/308\.4/);
assert.match(run('franchiseNSRoster()'),/Actuals through Week 13/);
assert.equal(run('franchiseNSSeasonProjection({player_id:"other"})'),null);
run('fsfflMyTeamState.currentPositionDepth={...good,league_state_id:"other-state"}');
assert.equal(run('franchiseNSSeasonProjection(lamb)'),null);
run('fsfflMyTeamState.currentPositionDepth={...good,evidence_basis:"preseason_remaining_prior"}');
assert.match(run('franchiseNSSeasonProjectionCaption()'),/prior-based/);
run('fsfflMyTeamState.currentPositionDepth=good;fsfflMyTeamState.franchisePublicationGenerationId="other-pub"');
assert.equal(run('franchiseNSSeasonProjection(lamb)'),null);
"""], cwd=static, check=True)
