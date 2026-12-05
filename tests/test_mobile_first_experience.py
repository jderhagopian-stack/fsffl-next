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
    script = """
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
    assert.match(comparePlayers(field.slice(0,1),[]),/Two players are needed/);
    const compare=comparePlayers(field,['second','second']);
    assert.deepEqual([...compare.matchAll(/value="([^"]+)" selected/g)].map(m=>m[1]),['second','first']);
    assert.match(compare,/—/);
    assert.doesNotMatch(compare,/NaN|undefined|null/);
    """
    subprocess.run([node, "-e", script], cwd=static, check=True)
