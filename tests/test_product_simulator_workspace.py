from pathlib import Path

from fastapi.testclient import TestClient

from fsffl.product.webapp import app


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "src/fsffl/product/what_if_runtime.py"
UI = ROOT / "src/fsffl/product/static/simulator.js"
SHELL = ROOT / "src/fsffl/product/static/product_shell.js"
NAV = ROOT / "src/fsffl/product/static/product_navigation.js"
INDEX = ROOT / "src/fsffl/product/static/index.html"


def test_simulator_runtime_builds_one_simultaneous_changed_state() -> None:
    source = RUNTIME.read_text(encoding="utf-8")
    assert "build_players_unavailable_scenario" in source
    assert '"scenario_kind": "players_unavailable"' in source
    assert "item.player_id in selected" in source
    assert '"slot": RosterSlot.IR' in source
    assert "run_progressive_scenario_simulation" in source
    assert '"scenario_computation"' in source
    assert '"scenario_cache_hit": cache_hit' in source
    assert '"competitive_outcomes": "NEXT-4 Simulation"' in source
    assert '"value": "unchanged; ownership is preserved"' in source
    assert '"presentation_calculation": False' in source


def test_simulator_transport_envelope_reuses_hosted_governed_endpoint() -> None:
    runtime = RUNTIME.read_text(encoding="utf-8")
    ui = UI.read_text(encoding="utf-8")
    assert '_SIMULATOR_ENVELOPE_PREFIX = "simulator:"' in runtime
    assert "encoded.split(\",\")" in runtime
    assert "build_players_unavailable_scenario" in runtime
    assert "/api/what-if/player-unavailable" in ui
    assert "simulator:${playerIds.join(',')}" in ui
    assert "50,000-run Simulation" in ui
    assert "scenario_cache_hit" in ui
    assert "Ownership and governed Value coordinates remain unchanged" in ui
    assert "acceptance_probability" not in ui


def test_simulator_uses_canonical_player_names_and_existing_context() -> None:
    ui = UI.read_text(encoding="utf-8")
    assert "row?.full_name" in ui
    assert "row?.age_years" in ui
    assert "row?.projected_starter" in ui
    assert "row.projected_lineup_slot" in ui
    assert "row?.season_fantasy_points_projection" in ui
    assert "NFL-season pts" in ui
    assert "simulatorPlayerName(row)" in ui
    assert "simulatorPlayerContext(row)" in ui


def test_simulator_compares_only_server_returned_scenarios_without_new_score() -> None:
    ui = UI.read_text(encoding="utf-8")
    assert "retainSimulatorScenario" in ui
    assert "history.slice(0,4)" in ui
    assert "Scenario comparison" in ui
    assert "server-returned deltas" in ui
    assert "browser does not create a winner score" in ui
    assert "no cross-scenario composite" in ui
    assert "team_delta?.competitive" in ui
    assert "composite_score" not in ui
    assert "master_score" not in ui


def test_simulator_remains_team_scoped_secondary_route_under_more() -> None:
    shell = SHELL.read_text(encoding="utf-8")
    navigation = NAV.read_text(encoding="utf-8")
    index = INDEX.read_text(encoding="utf-8")
    assert "{route:'simulator',label:'Simulator',teamScoped:true,navigation:false}" in shell
    scenarios = navigation.split("const SCENARIOS=[", 1)[1].split("];", 1)[0]
    assert "{route:'simulator',label:'Simulator',description:'Test multiple roster shocks together.',icon:'simulation',teamScoped:true}" in scenarios
    assert "const SECONDARY=[...LEAGUE_INTELLIGENCE,...SCENARIOS,...ANALYSIS]" in navigation
    assert "${SCENARIOS.map(moreRow).join('')}" in navigation
    assert "ensureSimulatorScript" in shell
    assert "'/static/simulator.js'" in shell
    assert "route==='simulator'" in shell
    assert "const fsfflStaticVersion=" in shell
    assert "script.src=`${path}?v=${fsfflStaticVersion}`" in shell
    assert '?v=' in index
    assert '/static/simulator.js?v=' not in index
    assert '/static/opportunities.js?v=' not in index
    assert '/static/opportunity_spotlights.js?v=' in index
    assert '/static/opportunity_posture_ui.js?v=' in index


def test_simulator_endpoint_fails_closed_without_runtime_context() -> None:
    response = TestClient(app).post(
        "/api/what-if/player-unavailable",
        json={"player_id": "simulator:player:a,player:b"},
    )
    assert response.status_code == 409
    assert "loaded league state" in response.json()["detail"]


def test_comparison_preserves_units_and_resets_on_publication_change() -> None:
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node unavailable")
    script = """
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const context = vm.createContext({
  window: {fsfflStudioEnabled: true}, document: {addEventListener() {}},
  state: {context: {league_id: 'league', team_id: 'home', publication_generation_id: 'one'}},
  escapeHtml: String, assert
});
for (const path of process.argv.slice(1)) vm.runInContext(fs.readFileSync(path, 'utf8'), context);
vm.runInContext(`
  prepareSimulatorScope();
  function scenario(id, wins, odds) {
    return {state_id_after: id, player_names: [id], team_delta: {competitive: {
      expected_wins: wins, playoff_probability: odds
    }}};
  }
  retainSimulatorScenario(scenario('first', 0, null));
  retainSimulatorScenario(scenario('second', -1.5, .03));
  const html = simulatorComparisonTable();
  assert.ok(html.includes('Unavailable') && html.includes('+3.0 pp'));
  assert.ok(html.includes('-1.50') && html.includes('0.00'));
  window.fsfflStudioEnabled = false;
  assert.ok(!simulatorComparisonTable().includes('visual-comparison'));
  fsfflSimulatorState.selected.add('player');
  state.context.publication_generation_id = 'two';
  prepareSimulatorScope();
  assert.equal(simulatorComparisonTable(), '');
  assert.equal(fsfflSimulatorState.selected.size, 0);
`, context);
"""
    subprocess.run(
        [node, "-e", script, str(UI.with_name("visual_comparisons.js")), str(UI)], check=True
    )
