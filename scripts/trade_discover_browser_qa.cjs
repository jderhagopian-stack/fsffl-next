const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root='src/fsffl/product/static';
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 fs.mkdirSync('experience-captures',{recursive:true});
 try{for(const width of [320,390,430]){
  const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.setContent('<!doctype html><html class="fsffl-experience"><meta name="viewport" content="width=device-width,initial-scale=1"><body><div id="market-ns-body"></div></body></html>');
  for(const f of ['app.css','experience.css','strategic_explore.css','mobile_first.css','consumer_edition.css'])await page.addStyleTag({path:path.join(root,f)});
  await page.addStyleTag({content:'body{margin:10px;font-family:system-ui}'});
  for(const f of ['mobile_first.js','consumer_edition.js'])await page.addScriptTag({path:path.join(root,f)});
  await page.evaluate(()=>{window.state={route:'opportunities',context:{user_id:'owner',league_id:'l',team_id:'a',state_id:'s',publication_generation_id:'p'}};
   window.fsfflStudioEnabled=true; window.fsfflMarketNorthStar={activeTab:()=> 'for_you'};});
  const source=fs.readFileSync(path.join(root,'strategic_explore.js'),'utf8').replace(/\}\)\(\);\s*$/,`
  window.proof={
   setup(){host=document.querySelector('#market-ns-body');view=fresh();
   view.browser={counterparties:[{team_id:'b',display_name:'Harbor Hawks',assets:[
    {asset_kind:'player',asset_ref:'player:1',label:'CeeDee Lamb',detail:'WR',age_years:25},
    {asset_kind:'pick',asset_ref:'pick:1',label:'2027 Round 1'}
   ]}],focal_team:{assets:[{player_id:'2',asset_ref:'player:2',label:'Zay Flowers'},{player_id:'3',asset_ref:'player:3',label:'Lamar Jackson'}]}};
   paint();}, request:requestBody
  };
 })();`);
  await page.addScriptTag({content:source});
  await page.evaluate(()=>proof.setup());
  const card=page.locator('.nx-trade-search');
  const fit=()=>card.evaluate(c=>c.scrollWidth<=c.clientWidth&&[...c.querySelectorAll('select,button,summary')].filter(x=>x.getClientRects().length).every(x=>x.getBoundingClientRect().right<=c.getBoundingClientRect().right+1));
  assert((await card.boundingBox()).height<330,'collapsed card is compact');
  assert(await fit());
  assert.equal(await card.locator('[data-ed-partner], [data-se-partner]').count(),1);
  if(width===390)await card.screenshot({path:'experience-captures/trade-discover-closed.png'});
  await card.locator('[data-ed-partner]').selectOption('b');
  await card.locator('.nx-trade-filters>summary').click();
  await card.locator('[data-se-young]').check();
  await card.locator('[data-se-picks]').check();
  await card.locator('[data-se-position]').selectOption('WR');
  await card.locator('[data-se-target]').selectOption('player:1');
  await card.locator('[data-se-offer]').selectOption('player:2');
  await card.locator('[data-se-mode="custom"]').click();
  await card.locator('[data-se-priority="career_contribution"]').check();
  await card.locator('[data-search-group="protected"]>summary').click();
  await card.locator('[data-se-protect="3"]').check();
  assert(await fit());
  assert.equal(await card.locator('[data-search-group="protected"]').getAttribute('open'),'');
  const payload=await page.evaluate(()=>proof.request());
  assert.deepEqual(payload,{max_candidates:80,evaluation_budget:8,search_instructions:{objectives:['current_competitiveness','career_contribution'],protected_player_ids:['3']},
   counterparty_team_id:'b',target_position:'WR',target_asset_ref:'player:1',offered_asset_ref:'player:2',target_asset_kinds:['player','pick'],target_player_max_age:26});
  if(width===390)await card.screenshot({path:'experience-captures/trade-discover-open.png'});
  assert.deepEqual(errors,[]);
  await page.close();
 }}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
