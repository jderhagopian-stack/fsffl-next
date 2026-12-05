"""Keep old editions readable and prevent comparisons across incompatible rules."""
import json
import shutil
import subprocess

import pytest


def render(edition, dimension, year):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = """
        global.window = {};
        require('./src/fsffl/product/static/studio_history.js');
        const [edition,dimension,championYear]=JSON.parse(process.argv[1]);
        let plotted;const charts=[];
        const html=window.fsfflStudioHistory.render('fingerprint',{edition},{
          esc:String,num:String,table:()=>'',bars:(rows,unit)=>{plotted=rows;charts.push({rows,unit});return '';},dimension,championYear
        });
        console.log(JSON.stringify({html,plotted,charts}));
    """
    result = subprocess.run([node, "-e", script, json.dumps([edition, dimension, year])],
                            check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def test_champion_cohort_respects_point_basis_and_missing_legacy_fields():
    edition = dict(season=2025, leagueName="League", winningPoints=110,
                   leagueChampions=[
                       dict(year=2021, name="Red", allPlay=0.8, finalScore=120),
                       dict(year=2022, name="Blue", allPlay=0.7, finalScore=115),
                       dict(year=2025, name="Green", allPlay=0.9),
                   ], scoringRanks=[dict(year=year, basis=basis) for year, basis in
                                    [(2021, "prior-rules"), (2022, "current"), (2025, "current")]])
    assert render(edition, "final", 2025)["plotted"] == [["2022 · Blue", 115], ["2025 · Green", 110]]
    assert len(render(edition, "allPlay", 2025)["plotted"]) == 3
    assert render(edition, "ppg", 2025)["plotted"] == []
    del edition["scoringRanks"]
    assert render(edition, "final", 2021)["plotted"] == [["2021 · Red", 120]]


def test_branching_graph_uses_only_the_canonical_rights_return_package():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = """
      global.window = {};
      require('./src/fsffl/product/static/studio_history.js');
      const side = {franchise:'North', incoming:['2027 first'], outgoing:['A receiver'],
        rights:[{right:'r1',label:'Own first'}, {right:'r2',label:'Other first'}],
        firsts:[{right:'r1', package:{id:'linked', players:['Back A','End B']}}]};
      const payload={season:2025,trades:[{id:'start',completed:'2025-10-01',sides:[side]}]};
      const draw=asset=>window.fsfflStudioHistory.render('genealogy',payload,{
        esc:String,num:String,focus:{asset},assetType:'picks'});
      const assert=require('node:assert/strict');
      const unavailable=window.fsfflStudioHistory.render('genealogy',payload,{
        esc:String,num:String,assetType:'picks',focus:{requestedRight:{id:'missing',label:'Third-round right'}}
      });
      assert.match(unavailable,/No acquisition receipt for Third-round right/);
      assert.doesNotMatch(unavailable,/Package return/);
      global.document={querySelector:()=>({})};
      require('node:vm').runInThisContext(require('node:fs').readFileSync(
        './src/fsffl/product/static/my_team_dashboard.js','utf8'));
      const pick={pick_id:'sleeper:123:pick:2027:2:4',league_id:'sleeper:123',season:2027,
        round:2,original_team_id:'sleeper:123:team:4'};
      const right=myTeamArchiveRight(pick);
      assert.equal(right,'sleeper:pick:2027:2:4');
      assert.equal(myTeamArchiveRight({...pick,league_id:'sleeper:999'}),pick.pick_id);
      assert.equal(myTeamArchiveRight({...pick,original_team_id:'sleeper:123:team:2'}),pick.pick_id);
      assert.equal(myTeamArchiveRight({...pick,pick_id:'historical:right:5'}),'historical:right:5');
      side.rights.push({right,label:'Acquired second'});
      const linked=window.fsfflStudioHistory.render('genealogy',payload,{
        esc:String,num:String,assetType:'picks',focus:{asset:right,requestedRight:{id:right,label:'Acquired second'}}
      });
      assert.match(linked,/value="sleeper:pick:2027:2:4" selected/);
      assert.doesNotMatch(linked,/No acquisition receipt/);
      assert.match(draw('r1'),/flow-edges/);
      assert.match(draw('r1'),/Package return/);
      assert.match(draw('r1'),/Back A/);
      assert.doesNotMatch(draw('r2'),/Back A|Package return|Transaction linked/);
    """
    subprocess.run([node, "-e", script], check=True)


def test_within_season_ranks_follow_linked_slots_across_rule_changes_and_allow_owner_view():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = """
      global.window = {};
      require('./src/fsffl/product/static/studio_history.js');
      const assert=require('node:assert/strict');
      const first={year:2023, league:'a', basis:'SF', teams:[
        {slot:1,owner:'mgr',name:'North',rank:1,points:150}]};
      function chart(change={},teamChange={},focus={}) {
        const next={...first,year:2024,league:'b',previous:'a',...change,
          teams:[{...first.teams[0],rank:2,...teamChange}]};
        return window.fsfflStudioHistory.render('rise',{edition:{scoringRanks:[first,next]}},
          {esc:String,num:String,table:()=>'',focus}).split('</figure>')[0];
      }
      assert.match(chart(),/<line /);
      assert.match(chart({basis:'PPR'}),/<line /);
      assert.match(chart({},{owner:'new'}),/<line /);
      assert.ok(chart().includes('Regular season (year)'));
      assert.match(chart(),/League rank/);
      for(const change of [{previous:'other'},{year:2025}]) {
        assert.doesNotMatch(chart(change),/<line /);
      }
      assert.doesNotMatch(chart({},{owner:'new'},{track:'owner'}),/<line /);
    """
    subprocess.run([node, "-e", script], check=True)


def test_title_game_comparison_requires_two_finalists_from_selected_season():
    edition = dict(season=2025, leagueName="League", leagueChampions=[
        dict(year=2024, name="Old champion"), dict(year=2025, name="Home")],
        finalists=[dict(name="Home", finalScore=120), dict(name="Away", finalScore=95)])
    assert "Home vs Away" in render(edition, "final", 2025)["html"]
    assert "Home vs Away" not in render(edition, "final", 2024)["html"]
    edition["finalists"].pop()
    assert 'class="final-match"' not in render(edition, "final", 2025)["html"]

def test_fingerprint_uses_games_for_finalist_wins_and_preserves_champion_rate():
    edition = dict(season=2025, leagueName="League",
                   leagueChampions=[dict(year=2025, name="Home", regularGames=14, allPlay=.75)],
                   finalists=[dict(name="Home", allPlay=10.5), dict(name="Away", allPlay=7)])
    def percentages():
        return [c["rows"] for c in render(edition, "allPlay", 2025)["charts"] if c["unit"] == "%"]
    assert percentages() == [[["Home", 75], ["Away", 50]], [["2025 · Home", 75]]]
    del edition["leagueChampions"][0]["regularGames"]
    assert percentages() == [[["2025 · Home", 75]]]
    edition["weekly"] = [dict(week=i + 1) for i in range(14)]
    assert percentages()[0] == [["Home", 75], ["Away", 50]]
    edition["finalists"][1]["allPlay"] = 15
    assert percentages() == [[["2025 · Home", 75]]]


def test_old_finalist_rounding_preserves_the_published_champion_rate():
    edition = dict(season=2025, leagueName="League",
                   leagueChampions=[dict(year=2025, name="Home", regularGames=14, allPlay=125/154)],
                   finalists=[dict(name="Home", allPlay=11.36),
                              dict(name="Away", allPlay=6.91, allPlayRate=76/154)])
    charts = render(edition, "allPlay", 2025)["charts"]
    rates = next(chart["rows"] for chart in charts if chart["rows"][0][0] == "Home")
    assert [value for _, value in rates] == pytest.approx([100*125/154, 100*76/154])

    # Archived finalist order is champion, then runner-up. Franchise names can repeat.
    edition["finalists"][1] = dict(name="Home", allPlay=7)
    charts = render(edition, "allPlay", 2025)["charts"]
    rates = next(chart["rows"] for chart in charts if chart["rows"][0][0] == "Home")
    assert [value for _, value in rates] == pytest.approx([100*125/154, 50])
