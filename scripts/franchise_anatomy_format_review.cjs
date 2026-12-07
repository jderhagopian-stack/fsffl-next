const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const root='src/fsffl/product/static';
const stylePaths=[...fs.readFileSync(root+'/index.html','utf8').matchAll(/href="\/static\/([^"?]+\.css)[^"]*"/g)].map(x=>x[1]);
const names=['Quarterback with a long name Jr.','Runningback Longman II','A delightfully long Wide Receiver name III','Another Wide Receiver','Tightend Longman III','WideReceiverPracticallyUnbreakableLongName','Quarterback Two','IDP with no projection'];
const positions=['QB','RB','WR','WR','TE','WR','QB','DL'];
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 fs.mkdirSync('franchise-format-artifacts',{recursive:true});
 try{
  for(const width of [320,390,430]){
   const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:width===390?2:1,isMobile:true,hasTouch:true});
   let errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main class="main-panel" id="generic-screen"><article class="panel"><div class="nx-anatomy-layout"></div></article></main></body></html>');
   for(const p of stylePaths)await page.addStyleTag({path:root+'/'+p});
   await page.evaluate(()=>{history.replaceState(null,'',location.href.split('?')[0]);window.fsfflStudioHistory={titles:{}};});
   await page.addScriptTag({path:root+'/analytics_studio.js'});
   await page.evaluate(({names,positions})=>{
      window.fsfflStudioEnabled=true;document.documentElement.classList.add('fsffl-experience');
      const view={team_id:'a',display_name:'The Very Long Franchise Name',players:names.map((full_name,i)=>({player_id:'p'+i,full_name,position:positions[i],age_years:24+i,season_fantasy_points_projection:280-i*22,projected_starter:i<7}))};
      document.querySelector('.nx-anatomy-layout').innerHTML=window.fsfflFranchiseAnatomy(view,{inFranchise:true})+window.fsfflStudioFranchise(view,{inFranchise:true});
   },{names,positions});
   const depth=page.getByText('Roster depth by position',{exact:true}), starters=page.getByText('Inspect starter contributions',{exact:true});
   await depth.click();await starters.click();
   const table=page.locator('.nx-anatomy-evidence table');
   assert.equal(await table.locator('tbody tr').count(),5);
   const oldW=await table.evaluate(t=>Math.round(t.getBoundingClientRect().width));
   const prior=await table.evaluate(t=>({width:t.getBoundingClientRect().width,body:innerWidth}));
   assert(oldW>=720,JSON.stringify({width,prior}));
   if(width===390)await page.locator('.nx-anatomy-evidence').screenshot({path:'franchise-format-artifacts/anatomy-before.png'});
   await page.addStyleTag({path:'scripts/franchise-mobile-format-fix.css'});
   let fit=await table.evaluate(t=>({width:Math.round(t.getBoundingClientRect().width),card:Math.round(t.closest('.nx-anatomy-evidence').getBoundingClientRect().width),clipped:[...t.querySelectorAll('th,td')].filter(c=>c.scrollWidth>c.clientWidth+1).map(c=>c.textContent)}));
   assert(fit.width<width&&fit.width<fit.card,JSON.stringify({width,fit}));
   assert.deepEqual(fit.clipped,[]);
   assert.equal(await page.locator('.nx-anatomy-evidence .studio-players li').count(),7);
   assert.equal(await page.locator('.nx-anatomy-evidence .studio-players li button').evaluateAll(buttons=>buttons.every(b=>b.scrollWidth<=b.clientWidth+1&&b.getBoundingClientRect().height>=44)),true);
   const zoom=page.locator('[data-anatomy-focus]');
   await zoom.selectOption('WR');
   assert.match(await page.locator('.ed-anatomy-reading').textContent(),/projected starters/);
   assert(await page.locator('[data-nx-position=WR]').isVisible());
   assert(await page.locator('[data-nx-position=QB]').isHidden());
   if(width===390)await page.locator('.nx-anatomy-evidence').screenshot({path:'franchise-format-artifacts/anatomy-after.png'});
   assert.deepEqual(errors,[]);
   console.log(width,oldW,fit);
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
