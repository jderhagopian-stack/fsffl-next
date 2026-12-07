const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root='src/fsffl/product/static';
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 fs.mkdirSync('experience-captures',{recursive:true});
 try{for(const width of [320,390,430]){
  const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true});
  const faults=[];page.on('pageerror',e=>faults.push(e.message));
  await page.setContent('<!doctype html><html class="fsffl-experience"><meta name="viewport" content="width=device-width,initial-scale=1"><body><section class="mf-trade-intro"><div class="deal-heading"><h2>Trade workspace</h2><label class="deal-partner">Partner<select id="counterparty-select"></select></label></div><div id="mf-active-package"></div></section><span id="focal-trade-team" hidden></span><span id="counterparty-trade-team" hidden></span></body></html>');
  for(const f of ['app.css','experience.css','mobile_first.css','consumer_edition.css'])await page.addStyleTag({path:path.join(root,f)});
  await page.addStyleTag({content:'body{margin:10px;font-family:system-ui}'});
  await page.addScriptTag({path:path.join(root,'mobile_first.js')});
  await page.evaluate(()=>{window.state={context:{league_id:'l',team_id:'a',state_id:'s',publication_generation_id:'p'}};window.fsfflStudioEnabled=true;
   window.qs=s=>document.querySelector(s);window.qsa=s=>document.querySelectorAll(s);});
  await page.addScriptTag({path:path.join(root,'trade_center.js')});
  await page.evaluate(()=>{
   tradeUiState.browser={state_id:'s',focal_team:{team_id:'a',display_name:'Hurts So Good',assets:[{asset_ref:'player:1',label:'Example player',asset_kind:'player'}]},counterparties:[{team_id:'b',display_name:'Harbor Hawks',assets:[]},{team_id:'c',display_name:'Another long franchise name',assets:[]}]};
   tradeUiState.browserContextKey=tradeContextKey();tradeUiState.focalSelected.add('player:1');refreshMobilePackage();
  });
  const ticket=page.locator('.deal-ticket'),picker=ticket.getByRole('combobox',{name:'Select a trade partner'});
  assert.equal(await picker.locator('option').count(),3);
  assert.equal(await picker.locator('option:checked').innerText(),'Select a partner');
  assert.equal(await page.locator('#counterparty-select').isVisible(),false);
  assert((await picker.boundingBox()).height>=44);
  if(width===390)await ticket.screenshot({path:'experience-captures/trade-partner-prompt.png'});
  await picker.selectOption('c');
  assert.equal(await picker.inputValue(),'c');
  assert.equal(await page.locator('#counterparty-select').inputValue(),'c');
  assert(await page.evaluate(()=>tradeUiState.focalSelected.has('player:1')&&document.activeElement?.matches('[data-deal-partner]')));
  assert(await ticket.evaluate(el=>el.scrollWidth<=el.clientWidth));
  assert.deepEqual(faults,[]);
  await page.close();
 }}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
