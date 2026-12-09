"""Exercise the real Players evidence readers with staggered requests."""
from pathlib import Path
import shutil
import subprocess

import pytest


def test_players_scoped_scouting_and_forecast_first_comparison():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""

const assert=require('node:assert/strict'),fs=require('node:fs');
const flush=async()=>{for(let i=0;i<20;i++)await Promise.resolve();};
const window={addEventListener(){},fsfflStudioEnabled:true};
const state={context:{user_id:'u',league_id:'l',team_id:'home',state_id:'s',publication_generation_id:'g'}};
const row=(id,team,m,v,extra={})=>({player_id:id,full_name:'Player '+id,position:'QB',age_years:23,
  owner_team_id:team,broad_market_percentile:m,intrinsic_percentile:v,broad_market_status:'ready',
  intrinsic_status:'ready',roster_status:team?'rostered':'available',...extra});
const players=[
  row('a','other',.2,.6),row('b','home',.8,.5),row('c','other',.98,.1),row('d',null,.1,.95),
  row('e','home',.2,.9),row('f','ghost',.2,.9),row('g','other',0,.9,{intrinsic_status:'unavailable'}),
  row('h','other',.2,.20001),row('i','other',.2,.95),row('i','other',.1,.85),row('j','other',.2,.95),
  row('k','other',.2,.95,{asset_ref:'pick:any'})
];
const team=id=>({team_id:id,players:players.filter(p=>p.owner_team_id===id).map(({player_id})=>({player_id}))});
const home=team('home');home.players.push({player_id:'j'});
const reads=[];let holdB,failA,counterA=0;
const history=(id,year)=>({status:'ready',league_state_id:'s',player_id:id,seasons:[{season:year,fantasy_points:150}]});
async function api(path){
  reads.push(path);
  if(path.endsWith('?universe=all'))return {league_state_id:'s',publication_generation_id:'g',players};
  if(path.endsWith('/team-views'))return {league_state_id:'s',publication_generation_id:'g',team_views:[home,team('other')]};
  if(path.endsWith('/a/history')&&++counterA===1)return new Promise((_,reject)=>{failA=reject;});
  if(path.endsWith('/b/history'))return new Promise(resolve=>{holdB=resolve;});
  if(path.endsWith('/history'))return history(path.split('/').at(-2),2025);
  return {league_state_id:'s',publication_generation_id:'g',player:{player_id:path.split('/').at(-1)},
    forecast:{future_freshness:{status:'current'},rows:[
      {year_index:1,target_season:2026,fantasy_points:220},{year_index:2,target_season:2027,fantasy_points:210}]}};
}
// Minimal DOM adapter for the actual selector and async result rendering functions.
function makeSection(){
  const chart={innerHTML:'',querySelector(k){return k==='output'?this.output:k==='[data-ed-year]'?this.year:null;},output:{},year:{value:''}};
  const status={html:'',buttons:[],get innerHTML(){return this.html;},set innerHTML(value){
    this.html=value;this.buttons=[...value.matchAll(/data-compare-retry="([^"]+)"/g)].map(match=>({dataset:{compareRetry:match[1]}}));
  },querySelectorAll(){return this.buttons;}};
  const nodes={'select':{value:''},'[data-nx-compare-chart]':chart,'[data-nx-compare-status]':status,
    'details':{querySelector(){return this.body;},body:{}}};
  return {isConnected:true,querySelector:key=>nodes[key],chart,status};
}
const document={querySelector(){return null;},createElement(){return makeSection();}};
const run=code=>new Function('window','state','document','api',code)(window,state,document,api);
run(fs.readFileSync('mobile_first.js','utf8'));run(fs.readFileSync('consumer_edition.js','utf8'));
run(fs.readFileSync('north_star_market.js','utf8').replace('  window.fsfflMarketNorthStarV2=true;',
  '  window.qa={ensurePlayerUniverse,discoveryBoard,wireAnnualComparison,wireBoardFilterChips,boardFilterChips,boardRows,filters:market.boardFilters,freeFilters:market.freeFilters,rows:()=>market.playerRows};'));
(async()=>{
  await window.qa.ensurePlayerUniverse();
  const board=window.qa.discoveryBoard(window.qa.rows());
  assert.deepEqual([...board.matchAll(/data-player-intelligence-id="([^"]+)"/g)].map(m=>m[1]),['a','b']);
  assert.match(board,/Acquire[\s\S]+Player a[\s\S]+Consider selling[\s\S]+Player b/);
  const q=window.qa;
  Object.assign(q.filters,{position:'QB',age:'u24',roster:'managed'});
  q.freeFilters.position='WR';
  let filtered=q.discoveryBoard(q.boardRows());
  assert.match(filtered,/Remove QB filter[\s\S]+Remove Under 24 filter[\s\S]+Remove My roster filter/);
  assert.match(filtered,/only shows players you already own/);
  assert.doesNotMatch(filtered,/data-player-intelligence-id="a"/);
  let buttons=[],clear,lastFocus,rendered=0;
  const chipBody={querySelectorAll:()=>buttons,querySelector:key=>key==='[data-board-clear]'?clear:{focus(){lastFocus=key;}}};
  const renderChips=()=>{rendered++;buttons=[...q.boardFilterChips().matchAll(/data-board-remove="([^"]+)"/g)].map(([,key])=>({
      dataset:{boardRemove:key},focus(){lastFocus=key;}
    }));clear=buttons.length?{}:null;q.wireBoardFilterChips(chipBody,renderChips);};
  renderChips();buttons.find(b=>b.dataset.boardRemove==='roster').onclick();
  assert.equal(q.filters.position,'QB');assert.equal(q.filters.age,'u24');assert.equal(q.filters.roster,'');
  assert.equal(q.freeFilters.position,'WR');assert.equal(lastFocus,'age');assert.equal(rendered,2);
  filtered=q.discoveryBoard(q.boardRows());
  assert.match(filtered,/data-player-intelligence-id="a"/);
  assert.doesNotMatch(filtered,/only shows players you already own/);
  clear.onclick();assert.deepEqual(Object.values(q.filters),Array(7).fill(''));assert.equal(q.freeFilters.position,'WR');
  assert.equal(lastFocus,'.board-search');
  q.filters.roster='available';
  assert.match(q.discoveryBoard(q.boardRows()),/shows free agents, not trade targets/);
  q.filters.roster='';
  q.filters.query='<b>sample</b>';
  assert.match(q.boardFilterChips(),/&lt;b&gt;sample&lt;\/b&gt;/);
  q.filters.query='';
  const pair=window.qa.rows().slice(0,2);let latest;
  const body={append(node){if(latest)latest.isConnected=false;latest=node;}};
  window.qa.wireAnnualComparison(body,pair);await flush();
  assert.match(latest.chart.innerHTML,/Player a · 2026 · Forecast expected · 220 pts/);
  assert.match(latest.chart.innerHTML,/Player b · 2027 · Forecast expected · 210 pts/);
  assert.doesNotMatch(latest.chart.innerHTML,/2025 · Actual/);
  assert.match(latest.status.innerHTML,/Loading Player b/);
  window.qa.wireAnnualComparison(body,pair);await flush(); // Unchanged pair: no re-requests.
  assert.equal(reads.filter(path=>path.includes('player-intelligence')).length,4);
  failA(new Error('history unavailable'));await flush();
  latest.status.buttons.find(button=>button.dataset.compareRetry==='0:history').onclick();await flush();
  assert.equal(reads.filter(path=>path.endsWith('/a/history')).length,2);
  assert.equal(reads.filter(path=>path.endsWith('/b/history')).length,1);
  assert.equal(reads.filter(path=>path.endsWith('/a')).length,1);
  assert.equal(reads.filter(path=>path.endsWith('/b')).length,1);
  assert.match(latest.chart.innerHTML,/Player a · 2025 · Actual · 150 pts/);
  window.qa.wireAnnualComparison(body,[pair[0],window.qa.rows()[2]]);await flush();
  holdB(history('b',2024));await flush();
  assert.doesNotMatch(latest.chart.innerHTML,/Player b|2024 · Actual/);
  assert.match(latest.chart.innerHTML,/Player c · 2025 · Actual/);
  assert.equal(reads.filter(path=>path.endsWith('/a')).length,1);
  state.context.publication_generation_id='new-generation';
  window.qa.wireAnnualComparison(body,pair);await flush();
  assert.doesNotMatch(latest.chart.innerHTML,/Forecast expected · 220 pts/);
  await window.qa.ensurePlayerUniverse({refreshOptional:true});
  assert.doesNotMatch(window.qa.discoveryBoard(window.qa.rows()),/data-player-intelligence-id/);
})().catch(error=>{console.error(error);process.exitCode=1;});

    """
    subprocess.run([node, "-e", script], cwd=static, check=True, timeout=12)
