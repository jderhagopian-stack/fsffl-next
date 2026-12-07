const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root='src/fsffl/product/static';
(async()=>{
 fs.mkdirSync('experience-captures',{recursive:true});
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
 for(const width of [320,390,430]){
  const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.setContent('<!doctype html><html class="fsffl-experience"><meta name="viewport" content="width=device-width,initial-scale=1"><body><section id="market-ns-body" class="mf-stack"></section></body></html>');
  for(const f of ['app.css','experience.css','north_star_market.css','mobile_first.css','consumer_edition.css'])
   await page.addStyleTag({path:path.join(root,f)});
  await page.addStyleTag({content:'body{margin:8px;font-family:system-ui} #market-ns-body{min-width:0}'});
  for(const f of ['mobile_first.js','consumer_edition.js'])await page.addScriptTag({path:path.join(root,f)});
  await page.evaluate(()=>{
   window.fsfflStudioEnabled=true;
   window.state={context:{team_id:'a',user_id:'owner',league_id:'l',state_id:'s',publication_generation_id:'p',season:2026}};
   window.requests=[];
   window.api=async url=>{
    requests.push(url);
    const id=url.split('/')[3];
    const a=id==='1',scale=a?1:.88;
    if(url.endsWith('/history')&&id==='2'&&innerWidth===390&&requests.filter(u=>u===url).length===1)throw Error('fixture transient history failure');
    if(url.endsWith('/history'))return {status:'ready',league_state_id:'s',publication_generation_id:'p',player_id:id,seasons:[{season:2022,fantasy_points:180*scale},{season:2024,fantasy_points:220*scale},{season:2025,fantasy_points:281*scale}]};
    return {league_state_id:'s',publication_generation_id:'p',player:{player_id:id},forecast:{future_freshness:{status:'current'},rows:[2026,2027,2028].map((year,i)=>({year_index:i+1,target_season:year,fantasy_points:[300,310,299][i]*scale}))}};
   };
  });
  const source=fs.readFileSync(path.join(root,'north_star_market.js'),'utf8').replace('  window.fsfflMarketNorthStarV2=true;',`
  window.fixture=(page)=>{
    scoutingPage=page;market.playerLoaded=true;
    market.playerRows=[['1','Lamar Jackson','QB','a'],['2','Dak Prescott','QB','b'],['3','Justin Jefferson','WR','b'],['4','CeeDee Lamb','WR','a']].map(([id,name,position,owner],i)=>({player_id:id,full_name:name,position,owner_team_id:owner,owner_team_name:owner==='a'?'Sample Franchise':'Harbor Hawks',roster_status:'rostered',market_index:9300-i*400,intrinsic_index:8500-i*400,career_index:9500-i*400,projection:304-i*20,age:26+i}));
    market.boardFilters.position='QB';
    renderPlayerBoard(document.querySelector('#market-ns-body'));
  };
  window.fsfflMarketNorthStarV2=true;`);
  await page.addScriptTag({content:source});
  await page.evaluate(()=>fixture('rankings'));
  const chips=page.locator('.nx-rank-positions button');
  assert.equal(await chips.count(),3);
  assert(await chips.evaluateAll(buttons=>buttons.every(b=>b.getBoundingClientRect().height>=44)));
  assert.equal(await page.locator('[data-nx-position="QB"]').getAttribute('aria-pressed'),'true');
  if(width===390)await page.locator('#market-ns-body').screenshot({path:'experience-captures/players-rankings.png'});
  await page.evaluate(()=>fixture('compare'));
  const toolbar=page.locator('.nx-compare-tools');
  assert.equal(await toolbar.locator('details').getAttribute('open'),null);
  assert((await toolbar.boundingBox()).height<=55,'compact collapsed Compare toolbar');
  const chart=page.locator('[data-compare-production] svg');
  await chart.waitFor();
  if(width===390){
   assert.equal(await chart.locator('[data-chart-year="2026"]').count(),2);
   assert.equal(await chart.locator('[data-chart-year="2025"]').count(),1);
   const retry=page.getByRole('button',{name:'Check historical seasons'});
   assert.match(await page.locator('[data-compare-production] ul').innerText(),/Dak Prescott/);
   await retry.click();
   await chart.locator('[data-chart-year="2025"]').nth(1).waitFor();
   assert.equal(await retry.count(),0);
  }
  assert.equal(await chart.locator('[data-forecast-bridge]').count(),2);
  assert.equal(await chart.locator('[data-chart-year="2026"]').count(),2);
  assert.equal(await chart.locator('[data-chart-year="2028"]').count(),2);
  assert.equal(await chart.locator('[data-chart-year="2025"]').count(),2);
  assert.equal(await page.locator('.ed-line-choice select:not([data-ed-year])').inputValue(),'Forecast expected');
  assert.equal(await page.evaluate(()=>requests.length),width===390?8:4);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert((await chart.boundingBox()).y<(await page.locator('.nx-compare-subhead').boundingBox()).y);
  if(width===390)await page.locator('#market-ns-body').screenshot({path:'experience-captures/players-compare.png'});
  await toolbar.locator('summary').click();
  assert.equal(await toolbar.locator('details').getAttribute('open'),'');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  assert.deepEqual(errors,[]);
  await page.close();
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
