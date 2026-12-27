"""Exercise the actual Franchise overview render with settled and unknown draft rights."""
from pathlib import Path
import shutil
import subprocess

import pytest


STATIC = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"


def test_franchise_overview_opens_with_settled_and_unsettled_rights():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the browser-script contract")
    subprocess.run(
        [node, "-e", r"""
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=process.argv[1];
const buttons=[];
let focusedYear=null;
const panel={innerHTML:'',
  querySelector(selector){
    const match=/^\[data-right-year="([0-9]+)"\]$/.exec(selector);
    if(match&&this.innerHTML.includes('data-right-year="'+match[1]+'"'))
      return {focus(){focusedYear=match[1];}};
    return null;
  },
  querySelectorAll(selector){
    if(selector!=='[data-mf-pick-year]')return [];
    buttons.length=0;
    for(const m of this.innerHTML.matchAll(/data-mf-pick-year="([0-9]+)"/g))
      buttons.push({dataset:{mfPickYear:m[1]}});
    return buttons;
  }
};
const ctx={
  document:{
    querySelector:selector=>selector==='#generic-screen .panel'?panel:{},
    createElement(){return {};},
    head:{appendChild(){}}
  },
  state:{route:'my_team',context:{team_id:'a',league_id:'league',state_id:'s',
    publication_generation_id:'pub',season:2026,capability_readiness:{simulation:{status:'full'}}}},
  window:{fsfflStudioEnabled:true,
    fsfflMobile:{esc:String,fmt:v=>v??'—',stats:JSON.stringify,
      link:(a,b,c,d)=>'<button type="button" data-'+a+'="'+b+'">'+c+'</button>'+(d?'<small>'+d+'</small>':'')},
    fsfflEdition:{masthead:({title})=>'<h1>'+title+'</h1>',positionRooms:()=>'<div>Position rooms</div>',
      positionTile:position=>'<span>'+position+'</span>'},
    fsfflLineupBrief:()=>'<p>Lineup brief</p>'}
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(src+'/my_team_dashboard.js','utf8'),ctx);
const run=s=>vm.runInContext(s,ctx);
run(`
const view={team_id:'a',display_name:'Example Team',
  players:[{player_id:'starter',position:'QB',full_name:'Starting QB',projected_starter:true,projected_lineup_slot:'QB'}],
  context:{league_id:'league',league_state_id:'s'},publication_generation_id:'pub',
  utility:{competitive_outcome:{expected_wins:8,playoff_probability:.5,championship_probability:.1,bye_probability:.2}}};
fsfflMyTeamState.franchisePublicationGenerationId='pub';
fsfflMyTeamState.currentPositionDepth={league_id:'league',league_state_id:'s',
  players:[{team_id:'a',player_id:'starter',season_outlook_points:123}],slot_order:['QB'],
  strengths:[{team_id:'a',slot:'QB',status:'ready',strength_index:100,team_count:12,league_rank:6}]};
const right=(round,status,slot,year=2027)=>({
  pick:{season:year,round,pick_id:'p'+round+year,original_team_id:'b'},
  position_status:status,settled_slot:slot
});
function renderOverview(draft_picks){
  fsfflMyTeamState.franchiseTab='overview';
  fsfflMyTeamState.view={...view,draft_picks};
  renderFranchiseNorthStar();
}
renderOverview([right(2,'settled',1),right(2,'unavailable',null),right(3,'official',4),right(1,'provisional',null,2028)]);
`);
const settled=panel.innerHTML;
assert.match(settled,/Your 2027 draft/);
assert.match(settled,/data-mf-pick-year="2027">2\.01 · 3\.04<\/button>/);
assert.match(settled,/Known selections · inspect all 3 picks and their origins/);
assert.match(settled,/Franchise Anatomy/);
assert.match(settled,/Draft flexibility/);
buttons[0].onclick();
assert.match(panel.innerHTML,/Draft capital/);
assert.match(panel.innerHTML,/data-right-year="2027"/);
assert.match(panel.innerHTML,/>2\.01<\/b>/);
assert.equal(focusedYear,'2027');
run("renderOverview([right(2,'provisional',null),right(3,'unavailable',null)])");
assert.doesNotMatch(panel.innerHTML,/Your 2027 draft/);
assert.match(panel.innerHTML,/Draft flexibility/);
assert.match(panel.innerHTML,/Franchise Anatomy/);
run("renderOverview([])");
assert.doesNotMatch(panel.innerHTML,/Your 2027 draft/);
assert.match(panel.innerHTML,/Inspect draft inventory/);
assert.match(panel.innerHTML,/Franchise Anatomy/);
""", str(STATIC)],
        check=True,
    )
