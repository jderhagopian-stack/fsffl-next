"""Exercise the Experience 2.0 Franchise renderers against one exact-state fixture."""

import shutil
import subprocess
from pathlib import Path

import pytest


def test_franchise_depth_modes_share_tiles_and_roster_wide_scale():
    _run_renderer(
        r"""
        const scale = (html, id) => html.match(new RegExp(
          'data-player-intelligence-id="' + id + '"[^]*?style="width:([0-9.]+)%"'
        ))?.[1];
        assert.equal(scale(render('starters'), 'qb'), '100');
        const bench = render('bench');
        assert.match(bench, /<h3>Reserve depth<\/h3>/);
        assert.match(bench, /nx-lineup-grid/);
        assert.match(bench, /Actuals through Week 13/);
        assert.doesNotMatch(bench, /ed-field-room|data-player-intelligence-id="qb"/);
        assert.match(bench, /Bench · WR/);
        assert.match(bench, /TAXI · RB/);
        assert.match(bench, /IR · WR/);
        assert.equal(scale(bench, 'bench'), '25');
        const all = render('all');
        assert.match(all, /Starter · SUPERFLEX/);
        assert.match(all, /nx-lineup-grid/);
        assert.equal(scale(all, 'bench'), '25');
        const filtered = render('all','WR');
        assert.match(filtered, /<option selected>WR<\/option>/);
        assert.equal(scale(filtered, 'bench'), '25');
        assert.equal(scale(filtered, 'ir'), '0');
        assert.doesNotMatch(filtered, /data-player-intelligence-id="qb"|data-player-intelligence-id="taxi"/);
        assert.match(render('starters','WR'), /No players in this group/);
        assert.match(render('bench','QB'), /No players in this group/);
        assert.match(render('all','RB','career'), /900\+.*width:75%/);
        assert.match(render('bench','RB','career'), /900\+.*width:75%/);
        const unsupported = {...view, players: view.players.map(p=>({...p, projected_starter:false}))};
        assert.match(render('starters','','production',unsupported), /Starter assignments unavailable; showing the roster/);
        """
    )


def test_franchise_anatomy_keeps_chart_and_uses_semantic_compact_evidence():
    _run_renderer(
        r"""
        const tree = evaluate('window.fsfflFranchiseAnatomy(view,{inFranchise:true})');
        const analysis = evaluate('window.fsfflStudioFranchise(view,{inFranchise:true})');
        assert.match(tree, /studio-treemap/);
        assert.match(analysis, /Age of Your Points/);
        assert.match(analysis, /Production by Age Band/);
        assert.match(analysis, /<table class="nx-evidence-table nx-depth-ledger" aria-label="Roster depth by position">/);
        assert.match(analysis, /<th scope="col" aria-label="Projected points">Proj\. pts<\/th>/);
        assert.match(analysis, /scope="row"><span class="nx-evidence-pos pos-wr">WR<\/span><\/th><td>2<\/td><td>0<\/td><td>0<\/td>/);
        assert.match(analysis, /data-player-intelligence-id="qb" data-pi-owner-team-id="team:a"/);
        assert.match(analysis, /&lt;Quarterback&gt;WithAnUnusuallyLongFullName<\/span><\/button><\/th><td>320<\/td><td>61\.5%/);
        assert.doesNotMatch(analysis, /studio-table|studio-players/);
        assert.doesNotMatch(evaluate('window.fsfflStudioFranchise(view)'), /nx-evidence-table/);
        """
    )


def _run_renderer(assertions):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is unavailable")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    script = r"""
    const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
    const context=vm.createContext({
      window:{fsfflStudioHistory:{titles:{}},fsfflStudioLibrary:{}},
      location:{search:'?experience=2'}, URLSearchParams,
      document:{querySelector:s=>s.endsWith('-style')?{}:null,getElementById:()=>null,
        addEventListener:()=>{},documentElement:{classList:{add(){}}}},
    });
    const evaluate=source=>vm.runInContext(source,context);
    for(const file of ['mobile_first.js','consumer_edition.js','analytics_studio.js','my_team_dashboard.js']){
      evaluate(fs.readFileSync(file,'utf8'));
    }
    const player=(player_id,position,roster_slot,season_fantasy_points_projection,full_name,projected_lineup_slot)=>
      ({player_id,position,roster_slot,season_fantasy_points_projection,full_name,
        projected_lineup_slot,projected_starter:Boolean(projected_lineup_slot),age_years:25});
    const view={team_id:'team:a',display_name:'Sample Team', context:{league_id:'league-a',league_state_id:'state-a'},
      publication_generation_id:'pub-a',players:[
        player('qb','QB','QB',320,'<Quarterback>WithAnUnusuallyLongFullName','QB'),
        player('flex','RB','SF',200,'Running Back','SUPERFLEX'),
        player('bench','WR','BENCH',80,'Reserve WR'),
        player('taxi','RB','TAXI',100,'Taxi RB'),
        player('ir','WR','IR',null,'Injured WR'),
      ]};
    context.view=view;
    context.currentDepth={
      league_id:'league-a',league_state_id:'state-a',evidence_basis:'current_rest_of_season',completed_through_week:13,
      players:Object.entries({qb:320,flex:200,bench:80,taxi:100,ir:null}).map(([player_id,season_outlook_points])=>
        ({player_id,team_id:'team:a',season_outlook_points}))
    };
    const render=(group,position='',lens='production',selectedView=view)=>{
      Object.assign(context,{group,position,lens,selectedView});
      return evaluate([
        'fsfflMyTeamState.view=selectedView;',
        'fsfflMyTeamState.franchisePublicationGenerationId=selectedView.publication_generation_id;',
        'fsfflMyTeamState.currentPositionDepth=currentDepth;',
        'fsfflMyTeamState.franchiseRosterFilter=group;',
        'fsfflMyTeamState.rosterPosition=position;',
        'fsfflMyTeamState.rosterLens=lens;',
        "fsfflMyTeamState.valueLenses={league_state_id:'state-a',publication_generation_id:'pub-a',",
        "players:[{player_id:'qb',career_status:'ready',career_intrinsic_index:1200},",
        "{player_id:'taxi',career_status:'ready',career_intrinsic_index:900,career_index_overflow:true}]};",
        'franchiseTalentBoard(selectedView,false)'
      ].join('\n'));
    };
    """
    subprocess.run([node, "-e", script + assertions], cwd=static, check=True)
