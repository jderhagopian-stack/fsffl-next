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
        let plotted;
        const html=window.fsfflStudioHistory.render('fingerprint',{edition},{
          esc:String,num:String,table:()=>'',bars:rows=>{plotted=rows;return '';},dimension,championYear
        });
        console.log(JSON.stringify({html,plotted}));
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
