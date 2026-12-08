"""Exercise the public Record Book entry and both History exit controls."""
import shutil
import subprocess

import pytest


def test_record_book_historical_exhibit_can_return_to_history():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the Reports navigation contract")
    script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
let markup='',focused=false;
const studio={isConnected:false},back={dataset:{reportKind:'history'}},history={dataset:{reportKind:'history'},getAttribute:()=>'',setAttribute(){}};
const chrome={setAttribute(){},querySelector:()=>null,querySelectorAll:()=>[history],contains:()=>true,
  addEventListener(type,handler){this.click=handler;}};
let attached=false;
const surface={setAttribute(){},querySelector:()=>attached?chrome:null};
const panel={closest:()=>surface,before(){attached=true;},
  set innerHTML(html){markup=html;studio.isConnected=html.includes('data-report-exhibit');},
  querySelector(sel){
    if(sel==='[data-report-exhibit]')return studio.isConnected?studio:null;
    if(sel==="[data-season-reader]")return {};
    if(sel==='.nx-report-section-heading h2')return markup.includes('tabindex="-1"')?{focus(){focused=true;}}:null;
    return null;
  },
  querySelectorAll(sel){return sel==='[data-report-kind]' && studio.isConnected?[back]:[];}
};
const ctx={document:{head:{appendChild(){}},querySelector:()=>panel,createElement:()=>chrome},state:{route:'reports',context:{league_name:'Fixture',season:2026}},
  window:{fsfflStudioEnabled:true,fsfflEdition:{masthead:()=>''},fsfflMobile:{esc:String,link:()=>''},
    fsfflOpenStudio:async(node,_context,history,exhibit)=>{assert.equal(node,studio);assert.equal(history,true);assert.equal(exhibit,'rise');}}
};
vm.createContext(ctx);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);
const run=code=>vm.runInContext(code,ctx);
(async()=>{
  await run("openReportExhibit('rise')");
  assert.match(markup,/Back to Record Book/);
  chrome.click({target:{closest:()=>history}});
  assert.match(markup,/<h2 tabindex="-1">Record Book<\/h2>/);
  assert.equal(studio.isConnected,false);assert.equal(focused,true);
  focused=false;
  await run("openReportExhibit('rise')");
  back.onclick();
  assert.match(markup,/Record Book/);assert.equal(studio.isConnected,false);assert.equal(focused,true);
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
    result = subprocess.run(
        [node, "-e", script, "src/fsffl/product/static/reports.js"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
