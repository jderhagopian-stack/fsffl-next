"""Keep the shared NEXT trade step labels and availability truthful."""
from pathlib import Path
import shutil
import subprocess

import pytest

STATIC = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"


def test_trade_workspace_uses_one_step_strip_and_gates_actions():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is required for the Trade workspace browser contract")
    subprocess.run([node, "-e", r"""
const {readFileSync}=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=n=>readFileSync(process.argv[1]+'/'+n,'utf8');
const stages=['discover','build','evaluate','negotiate'];
const makeNav=()=>Object.fromEntries(stages.map(stage=>[stage,{
  pressed:'false', disabled:stage==='evaluate', hidden:stage==='negotiate',
  getAttribute(){return this.pressed},setAttribute(_name,value){this.pressed=value;}
}]));
const nav=makeNav(), discover=makeNav();
const navHost=buttons=>({querySelector(sel){return buttons[sel.match(/[a-z]+(?=\]$)/)[0]]}});
let analyze=null, room=null, negotiation=null, focused=null, clicked=null;
const targets=name=>({matches(){return name==='Analyze'},scrollIntoView(){},focus(){focused=name;}});
const screen={dataset:{},querySelector(q){
  if(q==='#ns2-trade-room')return room;
  if(q==='#analyze-trade:not(:disabled)')return analyze;
  if(q==='[data-trade-workspace-nav]')return navHost(nav);
  throw new Error(q);
}};
const state={route:'opportunities'};
const doc={documentElement:{},addEventListener(){},querySelector(q){
  if(q==='#trade-center-screen')return screen;
  if(q==='#generic-screen [data-trade-workspace-nav]')return navHost(discover);
  throw new Error(q);
}};
const win={fsfflMobile:{esc:String},addEventListener(){},setRoute(route){clicked=route;state.route=route;}};
const ctx=vm.createContext({window:win,state,document:doc,MutationObserver:class{observe(){}},requestAnimationFrame(){}});
vm.runInContext(read('consumer_edition.js'),ctx);
const home=win.fsfflEdition.tradeNavigation('discover');
const work=win.fsfflEdition.tradeNavigation('build',{evaluate:true,negotiate:true});
for(const html of [home,work]){
  assert.deepEqual([...html.matchAll(/<button[^>]*>([^<]+)/g)].map(m=>m[1]),['Discover','Build','Evaluate','Negotiate']);
  assert.equal((html.match(/aria-pressed="true"/g)||[]).length,1);
}
assert.match(home,/data-mf-evaluate aria-pressed="false" disabled/);
assert.match(home,/data-mf-negotiate aria-pressed="false" hidden/);
assert.match(work,/data-mf-build aria-pressed="true"/);
assert.match(read('north_star_market.js'),/fsfflEdition.tradeNavigation\('discover'/);
vm.runInContext(read('market_trade_recomposition.js').replace(
  '  function cleanTradeShell()', '  window.runTradeMark=markStage;window.simulateTradeStage=selectTradeStage;function cleanTradeShell()'
),ctx);
win.runTradeMark(screen);
assert.equal(nav.build.pressed,'true');
assert.equal(discover.discover.pressed,'true');
assert.equal(nav.evaluate.disabled,true);
assert.equal(nav.negotiate.hidden,true);
win.fsfflTradeNavigation.visit('evaluate');
assert.equal(clicked,null);
analyze=targets('Analyze');
win.runTradeMark(screen);
assert.equal(discover.evaluate.disabled,false);
win.fsfflTradeNavigation.visit('evaluate');
assert.equal(clicked,'trade_center');
assert.equal(focused,'Analyze');
assert.equal(nav.build.pressed,'true');
room={...targets('Room'),querySelector(q){return q.startsWith('#ns2-counter-zone')?negotiation:null;}};
win.runTradeMark(screen);
assert.equal(nav.evaluate.pressed,'true');
negotiation=targets('Terms');
win.runTradeMark(screen);
assert.equal(nav.negotiate.hidden,false);
assert.equal(discover.negotiate.hidden,false);
win.fsfflTradeNavigation.visit('negotiate');
assert.equal(focused,'Terms');
assert.equal(nav.negotiate.pressed,'true');
win.simulateTradeStage(screen,'build');
win.runTradeMark(screen);
assert.equal(nav.build.pressed,'true','explicit Build stays selected while an evaluation exists');
room=null;analyze=null;
win.runTradeMark(screen);
assert.equal(nav.evaluate.disabled,true);
assert.equal(nav.negotiate.hidden,true);
assert.equal(nav.build.pressed,'true');
""", str(STATIC)], check=True)
