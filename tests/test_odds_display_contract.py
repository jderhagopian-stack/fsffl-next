"""Keep the same simulated chances and units in HQ, Atlas, and Trades."""

from pathlib import Path
import shutil
import subprocess

import pytest


STATIC = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"


def test_odds_and_percentage_points_share_the_same_presentation_contract():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the browser-script contract")
    subprocess.run(
        [node, "-e", r"""
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const folder=process.argv[1];
const scope={user_id:'user',league_id:'league',team_id:'a',state_id:'s',publication_generation_id:'p'};
const current={label:'Contender',clinched:false,berth:.0002,title:.9998,bye:null,trials:50_000};
const team={team_id:'a',current,dynasty:{label:'Ascending',years:[]}};
const payload={status:'ready',league_id:'league',league_state_id:'s',managed_team_id:'a',publication_generation_id:'p',
  as_of:'2026-12-07',teams:[team]};
let Profile;
const document={querySelector:()=>null,getElementById:()=>({}),addEventListener(){},createElement:()=>({}),head:{appendChild(){}}};
const globals={document,HTMLElement:class{},customElements:{define(_,Component){Profile=Component}},
  URLSearchParams,fetch:async()=>({ok:true,json:async()=>payload}),window:{fsfflStudioEnabled:true,addEventListener(){}},
  state:{context:scope},qs:()=>null,qsa:()=>[]};
vm.createContext(globals);
for(const file of ['mobile_first.js','consumer_edition.js','visual_comparisons.js','league_comparison.js',
  'my_team_dashboard.js','franchise_profile.js','trade_center.js']){
  vm.runInContext(fs.readFileSync(folder+'/'+file,'utf8'),globals,{filename:file});
}
const run=s=>vm.runInContext(s,globals);
const f=globals.window.fsfflMobile;
assert.equal(f.oddsCoverage(scope),'');
assert.equal(f.oddsCoverage({...scope,simulation_provisional_bench:true,simulation_ready:false}),'');
const provisional=f.oddsCoverage({...scope,simulation_provisional_bench:true,simulation_ready:true,
  simulation_checked_reserves:['A <reserve>']});
assert.match(provisional,/A &lt;reserve&gt;/);
assert.match(provisional,/Provisional odds/);
assert.match(provisional,/twice/);
assert.match(provisional,/last four recorded weeks/);
for(const [input,label] of [[0,'0%'],[.0002,'<0.1%'],[.001,'0.1%'],[.18,'18%'],
  [.999,'99.9%'],[.9998,'>99.9%'],[1,'100%'],[null,'—'],[1.01,'—'],[-.01,'—'],[NaN,'—']]){
  assert.equal(f.formatOdds(input),label);
  const value=input===null?'null':String(input);
  assert.equal(run('laRaceOdds('+value+')'),label);
  assert.equal(run('myTeamPct('+value+')'),label);
}
for(const [before,after,text] of [[.18,.20,'+2 pp'],[.20,.18,'-2 pp'],[.18,.18,'0 pp'],[null,0,'—']]){
  assert.equal(run(`laProbDelta(${before},${after})`),text);
  assert.equal(run(`signedTradePercentPoints(${before===null?'null':after-before})`),text);
}
assert.equal(run("laRaceOdds(laRaceProbability({playoff_probability:0,playoff_unavailability_reason:'unknown'},'playoff_probability'))"),'—');
const race=globals.window.fsfflVisuals.leagueRace([{team_id:'a',team_name:'A',points_for:200},{team_id:'b',team_name:'B',points_for:195}],
  {status:'ready',teams:[{team_id:'a',playoff_probability:.0002},{team_id:'b',playoff_probability:.9998}]},'a');
assert.match(race,/&lt;0\.1%/);
assert.match(race,/&gt;99\.9%/);
const trade=globals.window.fsfflEdition.tradeImpact({competitive_snapshots_by_team:{a:{baseline:{playoff_probability:.18,
  championship_probability:.0002},scenario:{playoff_probability:.20,championship_probability:.9998}}}},[{id:'a',label:'A'}]);
assert.match(trade,/18%<\/td><td>20%<\/td><td data-nx-tone="gain">\+2 pp/);
assert.match(trade,/&lt;0\.1%<\/td><td>&gt;99\.9%/);
const render=async()=>{
  const atlas=new Profile();
  Object.assign(atlas,{dataset:{layout:'atlas'},isConnected:true,hidden:true});
  await atlas.connectedCallback();
  assert.match(atlas.innerHTML,/&lt;0\.1%/);
  assert.match(atlas.innerHTML,/&gt;99\.9%/);
  assert.match(atlas.innerHTML,/Unavailable/);
  assert.doesNotMatch(atlas.innerHTML,/Playoff berth clinched/);
  const hq=new Profile(),stats=[{},{},{}],heading={};
  Object.assign(hq,{dataset:{layout:'hq'},isConnected:true,hidden:true,querySelector:()=>null,closest:()=>({querySelector:()=>({
      querySelector:()=>heading,querySelectorAll:()=>stats})})});
  await hq.connectedCallback();
  assert.deepEqual(stats.map(n=>n.textContent),['<0.1%','>99.9%','Unavailable']);
  assert.equal(heading.textContent,'This season: Contender');
  current.clinched=true;
  await hq.connectedCallback();
  assert.match(heading.textContent,/Playoff berth clinched/);
  Object.assign(current,{label:'Playoff outlook unavailable',berth:null,title:null,trials:null});
  payload.future_source={status:'qualified',completed_week:13};
  await hq.connectedCallback();
  assert.equal(heading.textContent,'This season: Playoff berth clinched');
  assert.match(hq.innerHTML,/Roster as of 2026-12-07/);
  assert.match(hq.innerHTML,/Projections use data through NFL Week 13/);
  current.postseason='Week 15 win 135.00–133.00 · Week 16 semifinal';
  await hq.connectedCallback();
  await atlas.connectedCallback();
  assert.equal(heading.textContent,current.postseason);
  assert.deepEqual(stats.map(n=>n.textContent),['Unavailable','Unavailable','Unavailable']);
  assert.ok(atlas.innerHTML.includes(current.postseason));
  assert.doesNotMatch(atlas.innerHTML,/Playoff outlook unavailable|Playoff berth clinched/);
  assert.match(atlas.innerHTML,/Simulation unavailable/);
  payload.future_source={status:'previous_forecast',label:'Previous Years 2–3 forecast'};
  await hq.connectedCallback();
  assert.match(hq.innerHTML,/Previous Years 2–3 forecast/);
};
render().catch(error=>{console.error(error);process.exitCode=1});
""", str(STATIC)],
        check=True,
    )
