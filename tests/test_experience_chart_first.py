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
    def no_write(*args, **kwargs):
        pytest.fail("Record Book preload may not write or call a provider")
    archive = SimpleNamespace(get_reusable_artifact=entries.get, put_immutable_artifact=no_write)
    app = FastAPI()
    install_championship_routes(app, runtime, archive, lambda: "tester", source_factory=no_write)
    client = TestClient(app)
    url = "/api/reports/record-book/championship"
    assert client.get(url, params={"state_id": "old"}).status_code == 409
    assert client.get(url, params={"state_id": "right-state"}).json()["championship"] is None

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
