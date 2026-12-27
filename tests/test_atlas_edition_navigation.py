"""Exercise the actual Atlas presentation with saved-publication-shaped input."""
from pathlib import Path
import shutil
import subprocess

import pytest

STATIC = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"


def test_atlas_edition_routes_and_completed_trade_receipts():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the browser-script contract")
    subprocess.run(
        [node, "-e", r"""
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const src=process.argv[1];
let rosterOpen=false;
const capitalDisclosures={'.atlas-capital-more':false,'.atlas-capital-estimates':false};
const ctx={document:{querySelector(selector){
  assert.equal(selector,'#generic-screen .panel');
  return {querySelector(key){
    if(key==='.nx-value-roster') return {open:rosterOpen};
    assert.ok(Object.hasOwn(capitalDisclosures,key),key);
    return {open:capitalDisclosures[key]};
  }};
}},state:{route:'league_comparison',context:{user_id:'owner',league_id:'league',team_id:'a',state_id:'s',publication_generation_id:'pub',season:2026}},
  window:{fsfflStudioEnabled:true,addEventListener(){},fsfflEdition:{choices:(_,attr,choices)=>choices.map(([k,label])=>'<button data-'+attr+'="'+k+'">'+label+'</button>').join('')},
    fsfflMobile:{esc:String,fmt:(v,d)=>Number.isFinite(v)?v.toFixed(d):'—',stats:r=>JSON.stringify(r),link:(a,b,c)=>'<button data-'+a+'="'+b+'">'+c+'</button>'},
    fsfflStudioLibrary:{rankRelationship:()=>null},fsfflVisuals:{positionRace:()=>{throw new Error('Race should not build the Positions heat map');},leagueRace:()=>'<p>Current chart</p>'}}};
vm.createContext(ctx);
for(const file of ['league_comparison.js','studio_history.js'])vm.runInContext(fs.readFileSync(src+'/'+file,'utf8'),ctx);
const run=s=>vm.runInContext(s,ctx);
run(`
const f=fsfflLeagueStructureState;
f.managedTeamId='a';
f.views=[{team_id:'a',display_name:'Hurts So Good'},{team_id:'b',display_name:'B'}];
f.atlas={league_state_id:'s',publication_generation_id:'pub',season:2026,last_completed_week:12,
  standings:[{team_id:'a',team_name:'Hurts So Good',rank:1,wins:8,losses:4,points_for:300},{team_id:'b',team_name:'B',rank:2,wins:6,losses:6,points_for:250}],
  simulation:{status:'ready',teams:[{team_id:'a',expected_wins:9,playoff_probability:.9,bye_probability:.2,championship_probability:.3},
  {team_id:'b',expected_wins:7,playoff_probability:.3,bye_probability:.02,championship_probability:.07}]},
  pick_map:{seasons:[2027],rounds:[1],complete_ownership:true,teams:[{team_id:'a',owned:[{season:2027,round:1,original_team_id:'a',owner_team_id:'a'}]},{team_id:'b',owned:[{season:2027,round:1,original_team_id:'b',owner_team_id:'b'}]}]}};
`);
const race=run('laActiveTab()');
assert.match(race,/This season/);
assert.equal(run("f.raceBoard.metric"),'standings');
assert.match(race,/<table class="ed-race-standings"/);
assert.match(race,/<td>8-4<\/td><td>90%<\/td><td>30%<\/td>/);
assert.ok(race.indexOf('ed-race-standings')<race.indexOf('Standings &amp; evidence'));
assert.match(run("f.raceBoard.metric='points_for'; laActiveTab()"),/actual fantasy points/);
assert.match(run("f.raceBoard.metric='playoff_probability';laActiveTab()"),/simulated odds/);
run("f.atlas.simulation.teams[0].playoff_unavailability_reason='unavailable';f.raceBoard.metric='standings';");
const unavailable=run("laActiveTab()");
assert.match(unavailable,/<td>8-4<\/td><td>—<\/td><td>30%<\/td>/);
assert.match(unavailable,/<dt>Playoff odds<\/dt><dd>—<\/dd>/);
assert.doesNotMatch(run("f.raceBoard.metric='playoff_probability';laActiveTab()"),/data-ed-race-team="a"/);
assert.equal(run("laRaceOdds(0)"),'0%');
assert.equal(run("laRaceOdds(.0002)"),'<0.1%');
assert.equal(run("laRaceOdds(.9998)"),'>99.9%');
assert.equal(run("laRaceOdds(1)"),'100%');
assert.equal(run("laRaceOdds(1.01)"),'—');
run("delete f.atlas.simulation.teams[0].playoff_unavailability_reason;f.raceBoard.metric='standings';");
assert.match(race,/Standings &amp; evidence/);
assert.match(race,/value="bye_probability"/);
assert.doesNotMatch(race,/fsffl-franchise-profile|First-Round Picks|Competitive groups|Positional landscape|Inspect draft rights/);
const other=run("f.raceBoard.id='b'; laActiveTab()");
assert.match(other,/This season<\/small><h3>B<\/h3>/);
const map=run("f.activeTab='map';laActiveTab()");
assert.match(map,/<option value="capital" selected>First-Round Picks<\/option>/);
assert.match(map,/>First-Round Picks<\/text>/);
assert.match(run("laEvidenceDetail()"),/Picks the team owns in the displayed draft classes/);
assert.doesNotMatch(run("laEvidenceDetail()"),/Technical evidence|Value lenses|Max PF.*Position strength/);
assert.doesNotMatch(map,/confirmed first-round rights/i);
assert.match(map,/atlas-map-median/);
assert.match(map,/data-team="a" data-source-state="s" data-generation="pub"/);
assert.match(map,/Compare all chart values/);
assert.doesNotMatch(map,/Competitive shape/);
const exact=run("f.atlas.simulation.teams[1].expected_wins=9; f.plot={scope:laAtlasScope(),page:'capital',mode:'capital',id:'b',group:'a'};laActiveTab()");
assert.match(exact,/data-map-group="a"/);
assert.match(exact,/2 teams share this point/);
assert.match(exact,/<button type="button" data-map-team="a"/);
assert.match(exact,/<button type="button" data-map-team="b"/);
run("f.atlas.simulation.teams[1].expected_wins=7; f.plot=null; f.atlas.standings[0].points_against=290;");
const actual=JSON.parse(run("JSON.stringify(laLandscapeRows('against','actual'))"));
assert.equal(actual.rows[0].wins,8);
assert.equal(actual.rows[0].x,290);
assert.equal(actual.rows.length,1);
const odds=JSON.parse(run("JSON.stringify(laLandscapeRows('title'))"));
assert.equal(odds.rows[0].x,30);
assert.ok(race.indexOf('atlas-season-focus')<race.indexOf('ed-race-standings'));
assert.doesNotMatch(race,/atlas-race-table-wrap/);
const moved=run("f.plot={scope:laAtlasScope(),page:'capital',mode:'capital',id:'b'};laActiveTab()");
assert.match(moved,/data-team="b" data-source-state="s" data-generation="pub"/);
const partial=run("f.atlas.simulation.teams[0].expected_wins=null; f.plot=null; laActiveTab()");
assert.match(partial,/Showing 1 of 2 franchises with both measures/);
assert.match(partial,/atlas-map-median/);
assert.doesNotMatch(partial,/league medians/);
assert.match(partial,/data-team="a" data-source-state="s" data-generation="pub"/);
assert.match(partial,/<option value="a" selected>Hurts So Good<\/option>/);
assert.match(partial,/not plotted because one of the measures is unavailable/);
assert.match(partial,/\["First-Round Picks","1"\]/);
assert.doesNotMatch(partial,/data-map-team="a"/);
const noChart=run("f.atlas.simulation.teams[1].expected_wins=null; laActiveTab()");
assert.match(noChart,/No franchises have both measures in this snapshot/);
assert.match(noChart,/data-team="a" data-source-state="s" data-generation="pub"/);
assert.doesNotMatch(noChart,/<svg|NaN|Infinity|atlas-map-median/);
assert.match(run("f.plot={scope:laAtlasScope(),page:'capital',id:'b'};laActiveTab()"),/data-team="b"/);
assert.match(run("f.atlas.publication_generation_id='other';laActiveTab()"),/data-team="a" data-source-state="s" data-generation="other"/);
run("f.atlas.publication_generation_id='pub';f.atlas.simulation.teams[0].expected_wins=9;f.atlas.simulation.teams[1].expected_wins=7;");

const fallback=run("f.atlas.pick_map.complete_ownership=false;laActiveTab()");
assert.doesNotMatch(fallback,/atlas-map-median/);
assert.match(fallback,/Points scored/);
assert.match(fallback,/First-round pick counts are unavailable/);
const roll=JSON.parse(run(`
f.atlas.season=2027;f.atlas.pick_map.seasons=[2027,2028,2029];f.atlas.pick_map.complete_ownership=true;
f.atlas.pick_map.teams.forEach((t,i)=>{
 t.team_name=t.team_id.toUpperCase();
 t.owned=[2028,2029].map(season=>({season,round:1,original_team_id:t.team_id,owner_team_id:t.team_id}));
 if(i===0)t.owned.push(...['a','b'].map(original_team_id=>({season:2027,round:1,original_team_id,owner_team_id:'a'})));
});
f.pickYear=2027;
JSON.stringify({map:laLandscapeRows('capital'),mapMarkup:laActiveTab(),capital:laGraphicCapital()});
`));
assert.deepEqual(roll.map.future,[2027,2028,2029]);
assert.deepEqual(roll.map.measures.map(({x})=>x),[4,2]);
assert.match(roll.mapMarkup,/2027 \/ 2028 \/ 2029/);
assert.match(roll.capital,/data-pick-team="a"><b>A<\/b><span><i class="round-1">1<\/i><i class="round-1">1<\/i><\/span><strong>2<\/strong>/);
const capital=run(`f.atlas.pick_map.teams[0].traded_away_original_picks=[{season:2027,round:1,original_team_id:'a',owner_team_id:'b'}];laGraphicCapital()`);
assert.match(capital,/class="mf-details atlas-capital-more atlas-capital-outgoing">/);
assert.match(capital,/class="mf-details atlas-capital-estimates">/);
capitalDisclosures['.atlas-capital-more']=true;
const draft=run(`
  f.draftRound=2;
  laRookieBoard(2027,[{owned:[
    {season:2027,round:1,position_status:'official',settled_slot:3,owner_team_id:'b',owner_team_name:'Other round'},
    {season:2027,round:2,position_status:'conflict',original_team_id:'b',owner_team_id:'b',owner_team_name:'B'},
    {season:2027,round:2,position_status:'settled',settled_slot:3,original_team_id:'b',original_team_name:'B',owner_team_id:'a',owner_team_name:'A'},
    {season:2027,round:3,position_status:'provisional',owner_team_id:'a',owner_team_name:'Other round'}
  ]}], {team_id:'a'})
`);
assert.match(draft,/1 of 2 positions known/);
assert.match(draft,/data-draft-round="2" aria-pressed="true"/);
assert.match(draft,/data-pick-team="a" class="rookie-entry held"><b>2.03<\/b><span>A<small>From B/);
assert.ok(draft.indexOf('Settled') < draft.indexOf('Disputed'));
assert.doesNotMatch(draft,/Other round/);
assert.match(run('laGraphicCapital()'),/class="mf-details atlas-capital-more atlas-capital-outgoing" open>/);
assert.match(run('laGraphicCapital()'),/class="mf-details atlas-capital-estimates">/);
capitalDisclosures['.atlas-capital-more']=false;
capitalDisclosures['.atlas-capital-estimates']=true;
assert.match(run('laGraphicCapital()'),/class="mf-details atlas-capital-estimates" open>/);
assert.match(run('laGraphicCapital()'),/class="mf-details atlas-capital-more atlas-capital-outgoing">/);
assert.match(run("f.activeTab='owners';laActiveTab()"),/Owner directory/);
assert.match(run("laActiveTab()"),/data-mf-owner-team="a"/);
assert.doesNotMatch(run("laActiveTab()"),/data-atlas-open-trades/);
const owners=run("f.ownersView={scope:laAtlasScope(),mode:'network'};laActiveTab()");
assert.match(owners,/<h2>Trade Network<\/h2>/);assert.match(owners,/data-atlas-open-trades/);assert.doesNotMatch(owners,/Owner directory/);
const values=run(`f.activeTab='value';f.valueLenses={players:[{owner_team_id:'a',player_id:'player:1',full_name:'Example <Player>',position:'QB',broad_market_percentile:0, intrinsic_percentile:null}]};laActiveTab()`);
assert.match(values,/Franchise comparison · player values/);
assert.match(values,/Broad Market percentile<\/span><strong>0 \/ 100/);
assert.match(values,/3-Year Intrinsic percentile<\/span><strong>Unavailable/);
assert.doesNotMatch(values,/<details class="nx-value-roster" open/);
rosterOpen=true;
assert.match(run("laActiveTab()"),/<details class="nx-value-roster" open/);
rosterOpen=false;
assert.match(values,/<td>0<\/td><td>—<\/td>/);
assert.match(values,/Career Intrinsic <small>· 0–10,000 index<\/small><\/span><strong>Unavailable/);
assert.match(values,/Broad Market percentile[\s\S]*3-Year Intrinsic percentile[\s\S]*Career Intrinsic/);
const zeroCareer=run("f.valueLenses.players[0].career_intrinsic_index=0; laActiveTab()");
assert.match(zeroCareer,/Career Intrinsic <small>· 0–10,000 index<\/small><\/span><strong>0<\/strong>/);
const cappedCareer=run("f.valueLenses.players[0].career_intrinsic_index=10000; f.valueLenses.players[0].career_index_overflow=true;laActiveTab()");
assert.match(cappedCareer,/Career Intrinsic <small>· 0–10,000 index<\/small><\/span><strong>10,000\+<\/strong>/);
assert.match(values,/Example &lt;Player&gt;/);
assert.match(values,/<strong>Unavailable<\/strong><\/div><span class="nx-value-track" aria-hidden="true"><\/span>/);
assert.match(run("f.editionValueMode='difference';laActiveTab()"),/league-value-grid/);
run("f.activeTab='owners'");

const fake=()=>({textContent:'',disabled:false,value:'2026',replaceChildren(){},querySelector(){return this.child;}});
function setup(){
  const nodes=Object.fromEntries(['open-trades','trade-year','trade-exhibit','trade-status'].map(k=>['[data-atlas-'+k+']',fake()]));
  const host={isConnected:true,querySelector:s=>nodes[s]};
  ctx.panel={querySelector:()=>host};
  run('laBindOwnerTradeNetwork(panel)');
  return nodes;
}
const sales={season:2026,trades:[{id:'t1',completed:'2026-10-01',sides:[
  {owner:'owner',franchise:'Hurts So Good',outgoing:['Player 1'],incoming:['2027 2nd']},
  {owner:'other',franchise:'B',outgoing:['2027 2nd'],incoming:['Player 1']}]}]};
let called=0,attached=0;
ctx.api=async (url,opts)=>{called++;assert.match(url,/trade-results\/2026\?state_id=s$/);assert.equal(opts.method,'POST');return sales;};
ctx.window.fsfflAttachArchiveExhibits=(host,payload,ids)=>{
  attached++;assert.equal(ids[0],'trading');
  const html=ctx.window.fsfflStudioHistory.render('trading',payload,{esc:String,networkMode:'owner'});
  assert.match(html,/Who trades together\?/);
  assert.match(html,/1 shared deal</);
  assert.match(html,/data-studio-evidence="studio-deals-/);
  assert.match(html,/<dt>Sent<\/dt><dd><ul><li>Player 1<\/li>/);
  host.child={open:false};
};
(async()=>{
  let nodes=setup();
  assert.equal(called,0);
  await nodes['[data-atlas-open-trades]'].onclick();
  assert.equal(attached,1);assert.equal(nodes['[data-atlas-trade-exhibit]'].child.open,true);
  let settle;
  ctx.api=()=>new Promise(resolve=>{settle=resolve;});
  nodes=setup();
  const pending=nodes['[data-atlas-open-trades]'].onclick();
  run("state.context.publication_generation_id='new'");
  settle(sales);
  await pending;
  assert.equal(attached,1,'a stale publication must not display its receipts');
})().catch(e=>{console.error(e);process.exitCode=1;});
""", str(STATIC)],
        check=True,
    )

