"""Run the actual scouting chart readers against bounded publication rows."""

import shutil
import subprocess
from pathlib import Path

import pytest


def test_player_discovery_and_comparison_respect_evidence_and_identity():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const assert=require('node:assert/strict');
    global.window={};
    require('./mobile_first.js');
    const {playerPlot,comparePlayers}=window.fsfflMobile;
    const row=(id,m,i)=>({player_id:id,full_name:'<'+id+'>',
      market_percentile:m,intrinsic_percentile:i});
    const field=[row('first',0,1),row('second',0.6,0.4),row('missing',null,0.9),row('invalid',-1,0)];
    const plot=playerPlot(field,'second');
    assert.match(plot,/2 of 4 matched/);
    assert.match(plot,/20 percentile points lower/);
    assert.match(plot,/&lt;second&gt;/);
    assert.doesNotMatch(plot,/data-mf-point="missing"|data-mf-point="invalid"|<second>/);
    assert.match(playerPlot(field.slice(2)),/unavailable/);
    assert.match(comparePlayers(field.slice(0,1),[]),/Choose two different players/);
    assert.match(comparePlayers(field,['second','second']),/Choose two different players/);
    const compare=comparePlayers(field.slice(2),['second','first'],undefined,field);
    assert.deepEqual([...compare.matchAll(/value="([^"]+)" selected/g)].map(m=>m[1]),['second','first']);
    assert.match(compare,/—/);
    assert.doesNotMatch(compare,/NaN|undefined|null/);
    require('./consumer_edition.js');
    const common={position:'TE',forecastModel:'same-model',forecastDate:'2026-11-25',forecast_status:'ready'};
    const reserve={...common,player_id:'r',full_name:'Reserve',owner_team_id:'club',role:'reserve',confirmedReserve:true,publishedProjection:105};
    const available={...common,free_identity:true,activity:'active',publishedProjection:120};
    const stale={...available,forecastDate:'2026-08-15'},different={...available,forecastModel:'second-model'};
    const rows=[reserve,{...reserve,player_id:'taxi',slot:'TAXI',publishedProjection:0},available,stale,different];
    window.fsfflEdition.attachFranchiseFits(rows,{strengths:[{team_id:'club',status:'ready',slot:'TE',league_rank:6,team_count:12}]},'club');
    assert.deepEqual(available.franchiseFit,{reserveId:'r',reserve:'Reserve',gain:15,rank:6,count:12});
    assert.equal(stale.franchiseFit,undefined);
    assert.equal(different.franchiseFit,undefined);
    const {annualComparison}=window.fsfflEdition;
    const production=annualComparison(['A','B'],[
      [{year:2026,basis:'Actual',points:0},{year:2027,basis:'Forecast median',points:null}],
      [{year:2026,basis:'Forecast median',points:125}]
    ]);
    assert.match(production,/2026<small>Actual/);
    assert.match(production,/2026<small>Forecast median/);
    assert.match(production,/<td>0<i/);
    assert.match(production,/<td>—<\/td>/);
    assert.doesNotMatch(production,/2027|NaN/);
    const {productionChart,seasonFraction}=window.fsfflEdition;
    assert.equal(seasonFraction(2022,2020,2028),.25);
    assert.equal(seasonFraction(2026,2026,2026),.5);
    const observations=[[{year:2023,basis:'Actual',points:12},{year:2025,basis:'Actual',points:0},
      {year:2027,basis:'Forecast median',points:20},{year:2028,basis:'Forecast expected',points:999}],
      [{year:2025,basis:'Actual',points:-1}]];
    const chart=productionChart(['A','B'],observations,'Forecast median');
    assert.match(chart,/class="actual" d="M[^"]+M/);
    const bridge=productionChart(['A','B'],[[
      {year:2025,basis:'Actual',points:10},
      {year:2026,basis:'Forecast expected',points:20},
      {year:2028,basis:'Forecast expected',points:24}
    ],[]],'Forecast expected');
    assert.match(bridge,/class="future" d="M[^"]+L[^"]+M/);
    assert.match(chart,/A · 2025 · Actual · 0 pts/);
    assert.match(chart,/B · 2025 · Actual · -1 pts/);
    assert.match(chart,/A · 2027 · Forecast median · 20 pts/);
    assert.doesNotMatch(chart,/NaN|999|2028/);

    """
    subprocess.run([node, "-e", script], cwd=static, check=True)


def test_landscape_pairs_only_verified_rights_and_complete_roster_ages():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = """
    const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
    global.window={addEventListener(){}};
    vm.runInThisContext(fs.readFileSync('league_comparison.js','utf8'));
    const field=fsfflLeagueStructureState;
    field.views=['a','b'].map((id,index)=>({team_id:id,display_name:id,players:[{}],
      known_age_count:index,roster_average_age:25}));
    const rights=['a','b'].map(id=>({season:2027,round:1,original_team_id:id,owner_team_id:'a'}));
    const inventory={seasons:[2027],rounds:[1],teams:[{team_id:'a',owned:rights},{team_id:'b',owned:[]}]};
    field.atlas={season:2026,pick_map:inventory,standings:[],
      simulation:{teams:[{team_id:'a',expected_wins:5},{team_id:'b',expected_wins:0}]}};
    assert.deepEqual(laLandscapeRows('capital').rows.map(t=>[t.x,t.wins]),[[2,5],[0,0]]);
    assert.deepEqual(laLandscapeRows('age').rows.map(t=>t.id),['b']);
    rights.pop();
    assert.equal(laLandscapeRows('capital').capability,false);
    assert.equal(laLandscapeRows('capital').mode,'points');
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)
