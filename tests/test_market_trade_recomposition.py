from pathlib import Path

ROOT = Path("src/fsffl/product/static")
SCRIPT = ROOT / "market_trade_recomposition.js"
CSS = ROOT / "market_trade_recomposition.css"
INDEX = ROOT / "index.html"
RELEASE = "20261004-safari-restore380"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_recomposition_loads_last_with_current_release() -> None:
    source = _read(INDEX)
    assert f"market_trade_recomposition.css?v={RELEASE}" in source
    assert f"market_trade_recomposition.js?v={RELEASE}" in source
    assert source.index("north_star_trade_center.js") < source.index("market_trade_recomposition.js")


def test_market_removes_redundant_players_mode_and_keeps_waiver_workflow() -> None:
    source = _read(SCRIPT)
    assert 'nav.querySelector(\'[data-ns-mode="players"]\')?.remove()' in source
    assert "s.nsMode='waivers'" in source
    assert "s.tab='free_agents'" in source
    assert "Waiver / Add-Drop" in source


def test_market_focus_uses_touch_friendly_controls_without_new_scoring() -> None:
    source = _read(SCRIPT)
    css = _read(CSS)
    assert "ns-focus-choice" in source
    assert "select.dispatchEvent(new Event('change',{bubbles:true}))" in source
    assert "touch-action:manipulation" in css
    assert "applyServerPostureView" not in source
    assert "acceptance_probability" not in source


def test_market_discovery_does_not_auto_run_expensive_full_trade_evaluation() -> None:
    source = _read(SCRIPT)
    assert "installMarketEvaluationBoundary" in source
    assert "const suppressed=function(){return Promise.resolve(null)}" in source
    assert "Evaluate in Trade Center" in source
    assert "What Search already knows" in source


def test_analyze_trade_is_one_visible_flow_through_analysis_then_simulation() -> None:
    source = _read(SCRIPT)
    assert "async function runFullTradeEvaluation" in source
    assert "await analyze()" in source
    assert "await simulate()" in source
    assert "Running season impact" in source
    assert "Finishing the trade evaluation" in source


def test_single_trade_room_surfaces_useful_evidence_before_methods() -> None:
    source = _read(SCRIPT)
    css = _read(CSS)
    for phrase in (
        "What changes for each team", "Expected wins", "Playoff chances",
        "3-Year value", "Career value", "Find a counteroffer", "The Trade Read", "See More", "<summary>Definitions</summary>",
    ):
        assert phrase in source
    assert "#trade-center-screen.ns2-trade-center .ns-trade-legacy" in css
    assert "#trade-center-screen.ns2-trade-center .trade-preliminary-read" in css
    assert "#trade-center-screen.ns2-trade-center .authoritative-trade-decision" in css


def test_counter_result_stays_at_launch_point_and_recomposition_does_not_call_apis_directly() -> None:
    source = _read(SCRIPT)
    assert "id=\"ns2-counter-zone\"" in source
    assert "Searching nearby counter packages" in source
    assert "Counteroffers to consider" in source
    assert "await runner()" in source
    assert "fetch(" not in source
    assert "/api/" not in source


def test_trade_read_does_not_oversell_small_movements() -> None:
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node required for Trade Read contract")
    script = r"""
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[1],'utf8');
const context={tradeUiState:{},window:{addEventListener(){},fsfflTradeEvidenceStatus:()=>({recommendation:'Review before acting'})},
  document:{addEventListener(){}},MutationObserver:class{observe(){}},requestAnimationFrame(){}};
vm.createContext(context);
vm.runInContext(source.replace(/\}\)\(\);\s*$/, 'window.testTradeRead=tradeRead;})();'),context);
const r={focal_team_id:'a',counterparty_team_id:'b',competitive_snapshots_by_team:{a:{baseline:{championship_probability:.2},scenario:{championship_probability:.2009}}},trade_annual_lineups:{a:[{year:2027,delta:-20}]}};
const read=()=>context.window.testTradeRead(r,{final:true,ready:true,status:{}});
assert.match(read(),/<h2>Review before acting<\/h2>/);
r.competitive_snapshots_by_team.a.scenario.championship_probability=.205;
r.trade_annual_lineups.a[0].delta=-.9;
assert.match(read(),/<h2>Review before acting<\/h2>/);
r.trade_annual_lineups.a[0].delta=-5;
assert.match(read(),/<h2>Better title odds now\. Fewer starter points in 2027\.<\/h2>/);
r.trade_annual_lineups.a=[{year:2027,delta:-8},{year:2028,delta:60}];
assert.match(read(),/<h2>Better title odds now\. Mixed future lineup impact\.<\/h2>/);
r.competitive_snapshots_by_team.a.scenario.championship_probability=.194;
r.trade_annual_lineups.a=[{year:2028,delta:-60},{year:2027,delta:8}];
assert.match(read(),/<h2>Lower title odds now\. Mixed future lineup impact\.<\/h2>/);
r.trade_annual_lineups.a=[{year:2028,delta:8},{year:2027,delta:null,reason:'lineup_coverage_incomplete'}];
assert.match(read(),/<h2>Lower title odds now\. More starter points in 2028\.<\/h2>/);
r.competitive_snapshots_by_team.a.scenario.championship_probability=.206;
r.trade_annual_lineups.a=[];
r.roster_legality=[{team_id:'a',status:'not_required',required_cut_count:0,cuts:[]}];
const intrinsic=delta=>({roster_adjusted:{side_a:{team_id:'a',status:'complete',roster_adjusted_intrinsic_delta:delta}}});
r.horizon_asset_economics={three_year:intrinsic(14),career:intrinsic(-9)};
assert.match(read(),/<h2>Better title odds now\. Mixed Intrinsic value changes\.<\/h2>/);
r.horizon_asset_economics.three_year=intrinsic(.2);
assert.match(read(),/<h2>Better title odds now\. Less Career Intrinsic value\.<\/h2>/);
r.competitive_snapshots_by_team.a.scenario.championship_probability=null;
assert.match(read(),/<h2>Review before acting<\/h2>/);
"""
    result = subprocess.run([node, "-e", script, str(SCRIPT)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_failed_season_impact_replaces_the_visible_loading_panel():
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Node required for Trade Center rendering")
    script = r"""
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const root={querySelector:()=>null,prepend(section){this.section=section}};
const panel={querySelector:()=>root};
const document={addEventListener(){},querySelector:id=>id==='#trade-analysis-empty'?panel:null,
  createElement:()=>({classList:{add(){}},querySelector:()=>null,querySelectorAll:()=>[]})};
const context={document,window:{fsfflStudioEnabled:true,addEventListener(){}},
  MutationObserver:class{observe(){}},requestAnimationFrame(){},state:{context:{}},qs:()=>null,qsa:()=>[],
  api:async()=>{throw new Error('Rest-of-season evidence unavailable for <team>')}};
vm.createContext(context);
vm.runInContext(fs.readFileSync('trade_center.js','utf8'),context);
const source=fs.readFileSync('market_trade_recomposition.js','utf8');
vm.runInContext(source.replace(/\}\)\(\);\s*$/, 'window.run=runFullTradeEvaluation;window.receive=r=>tradeAnalysis=r;})();'),context);
context.window.analyzeTradeDraft=async()=>context.window.receive({warnings:[]});
context.window.run().then(()=>{
  const html=root.section.innerHTML;
  assert.match(html,/Season impact unavailable/);
  assert.match(html,/Rest-of-season evidence unavailable for &lt;team&gt;/);
  assert.doesNotMatch(html,/Running season impact|Before \/ After|Calculating wins/);
  assert.match(html,/Adjust package/);
}).catch(error=>{console.error(error);process.exitCode=1});
"""
    subprocess.run([node, "-e", script], cwd=ROOT, check=True)
