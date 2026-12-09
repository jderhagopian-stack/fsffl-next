"""Regression for the single native counterparty picker in Trade Build."""

from pathlib import Path
import re
import shutil
import subprocess

import pytest


STATIC = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"


def test_partner_picker_uses_canonical_options_and_updates_the_existing_draft():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable")
    test = r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const ctx={console};ctx.window=ctx;
const nodes=new Map();
const node=()=>({value:'',textContent:'',innerHTML:'',children:[],handlers:{},
  addEventListener(e,fn){(this.handlers[e]??=[]).push(fn)},appendChild(n){this.children.push(n)},
  replaceChildren(...n){this.children=n},closest(s){return s==='.deal-partner'&&this.edition?{}:null}});
for(const key of ['#counterparty-select','#mf-active-package','#focal-trade-team','#counterparty-trade-team',
  '#counterparty-asset-filter','#analyze-trade','#trade-analysis-empty']) nodes.set(key,node());
Object.assign(ctx,{state:{context:{league_id:'l',team_id:'a',state_id:'s'}},fsfflMobile:{esc:v=>String(v??'')},
  fsfflStudioEnabled:true,dispatchEvent(){},Event:class{},qs:k=>nodes.get(k)||null,qsa:()=>[],
  document:{querySelector:k=>nodes.get(k)||null,createElement:node}});
vm.createContext(ctx);
const run=s=>vm.runInContext(s,ctx);
run(fs.readFileSync(process.argv[1],'utf8'));
run("tradeUiState.browserContextKey=tradeContextKey();"+
    "tradeUiState.browser={state_id:'s',focal_team:{team_id:'a',display_name:'My team',assets:[{asset_ref:'p1',label:'Starter'}]},"+
    "counterparties:[{team_id:'b',display_name:'Eligible B',assets:[]},{team_id:'c',display_name:'Eligible C',assets:[]}]};"+
    "tradeUiState.focalSelected.add('p1');renderTradeCounterparties();refreshMobilePackage();");
const select=nodes.get('#counterparty-select'),packageHost=nodes.get('#mf-active-package');
assert.equal(select.children[0].textContent,'Choose a team');
select.edition=true;
run('renderTradeCounterparties()');
assert.deepEqual(select.children.map(x=>[x.value,x.textContent]),[['','Select a partner'],['b','Eligible B'],['c','Eligible C']]);
assert.ok(!packageHost.innerHTML.includes('Select a partner'));
assert.ok(!packageHost.innerHTML.includes('<select'));
assert.equal(select.handlers.change.length,1);
select.handlers.change[0]({target:{value:'b'}});
assert.equal(run('tradeDraftPayload().counterparty_team_id'),'b');
assert.equal(run('tradeDraftPayload().focal_asset_refs.join()'),'p1');
assert.match(packageHost.innerHTML,/My team ⇄ Eligible B/);
assert.equal(select.children[1].selected,true);
assert.equal(select.handlers.change.length,1);
"""
    result = subprocess.run(
        [node, "-e", test, str(STATIC / "trade_center.js")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_experience_build_reaches_the_original_picker_from_empty_receive():
    executable = shutil.which("chromium")
    if executable is None:
        pytest.skip("Local Chromium unavailable")
    playwright = pytest.importorskip("playwright.sync_api")
    html = (STATIC / "index.html").read_text()
    html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S)

    def style(match):
        name = match.group(1).split("?", 1)[0].rsplit("/", 1)[-1]
        return "<style>" + (STATIC / name).read_text() + "</style>"

    html = re.sub(r'<link\b[^>]*href="(/static/[^"]+\.css[^"]*)"[^>]*>', style, html)
    shell = """
document.documentElement.classList.add('fsffl-experience');
document.querySelectorAll('.route-screen').forEach(n=>n.hidden=n.id!=='trade-center-screen');
const state={route:'trade_center',context:{league_id:'l',team_id:'a',state_id:'s',league_name:'Test League'}};
const qs=s=>document.querySelector(s),qsa=s=>[...document.querySelectorAll(s)],escapeHtml=s=>String(s??'');
window.fsfflStudioEnabled=true;
window.setRoute=route=>{state.route=route;};
"""
    fixture = """
tradeUiState.browserContextKey=tradeContextKey();
tradeUiState.browser={state_id:'s',focal_team:{team_id:'a',display_name:'My team',
  assets:[{asset_ref:'p1',label:'Starter',asset_kind:'player'}]},
counterparties:[{team_id:'b',display_name:'Eligible B',assets:[]},
  {team_id:'c',display_name:'Eligible C with a very long name to test narrow layouts',assets:[]}]};
tradeUiState.focalSelected.add('p1');
renderTradeCounterparties();
refreshMobilePackage();
window.existingTradePicker=document.querySelector('#counterparty-select');
"""
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=executable, headless=True, args=["--no-sandbox"])
        for width in (320, 390, 430, 1200):
            page = browser.new_page(
                viewport={"width": width, "height": 900}, is_mobile=width < 500, has_touch=width < 500
            )
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_content(html)
            page.add_script_tag(content=shell)
            for name in ("mobile_first.js", "consumer_edition.js", "trade_center.js", "market_trade_recomposition.js"):
                page.add_script_tag(content=(STATIC / name).read_text())
            picker = page.get_by_role("combobox", name="Trade counterparty")
            page.locator(".mf-trade-intro .deal-partner select").wait_for()
            page.evaluate(fixture)
            assert picker.count() == 1
            assert picker.locator("option").all_text_contents()[:2] == ["Select a partner", "Eligible B"]
            assert page.locator("[data-mf-build]").get_attribute("aria-pressed") == "true"
            assert picker.bounding_box()["height"] >= 44
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
            receive_add = page.locator('[data-deal-edit="counterparty"]')
            if width < 500:
                receive_add.tap()
            else:
                receive_add.focus()
                receive_add.press("Enter")
            assert picker.evaluate("(el) => el === document.activeElement")
            assert picker.input_value() == ""
            # Playwright selects a native option; it cannot verify a physical iOS picker sheet.
            picker.select_option("b")
            assert page.evaluate("tradeDraftPayload().counterparty_team_id") == "b"
            assert page.evaluate("tradeDraftPayload().focal_asset_refs") == ["p1"]
            assert "Eligible B" in page.locator("#mf-active-package header").inner_text()
            assert page.evaluate("document.querySelector('#counterparty-select') === existingTradePicker")
            receive_add.click()
            assert page.locator("#counterparty-asset-filter").evaluate("(el) => el === document.activeElement")
            assert not errors, errors
            page.close()
        browser.close()
