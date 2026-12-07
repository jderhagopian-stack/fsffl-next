const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root=process.env.ATLAS_STATIC||'src/fsffl/product/static';
const build=process.env.ATLAS_BUILD||'revised';
const names=['An especially long franchise name with several words','Short Franchise','VeryLongUnbreakableFranchiseIdentity01234567890123456789','Franchise D','Franchise E','Franchise F'];
const shared=async nav=>{const q=await nav.evaluate(n=>{const s=getComputedStyle(n),a=[...n.querySelectorAll('button:is(.active,[aria-selected=true],[aria-pressed=true])')],c=a[0]&&getComputedStyle(a[0]);return [n.previousElementSibling?.matches('.ed-mast'),s.borderTopWidth,s.borderTopLeftRadius,a.length,c?.backgroundColor,c?.color,c?.borderBottomColor,c?.boxShadow?.includes('rgb(24, 116, 173)'),n.scrollWidth<=n.clientWidth+1,[...n.querySelectorAll('button:not([hidden])')].every(b=>b.getBoundingClientRect().height>=44)]});assert.deepEqual(q,[true,'1px','8px',1,'rgb(230, 242, 237)','rgb(7, 88, 68)','rgb(17, 115, 90)',true,true,true]);};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
  const css=[...fs.readFileSync(root+'/index.html','utf8').matchAll(/href="\/static\/([^"?]+\.css)[^"]*"/g)].map(m=>m[1]);
  const output='report-phone-captures/'+build;
  fs.mkdirSync(output,{recursive:true});
  for(const width of [320,390,430]){
   const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:width===390?2:1,isMobile:true,hasTouch:true});
   const errors=[];page.on('pageerror',err=>errors.push(err.message));
   await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main class="main-panel" id="generic-screen"><div class="panel"></div></main></body></html>');
   for(const f of css) {
    if(build==='revised'&&f==='explorer.css'){
     // Exercise the more targeted shared rule planned by the broader mobile audit.
     const scoped=fs.readFileSync(root+'/'+f,'utf8').replaceAll('#generic-screen table{','#generic-screen table[data-explorer-only]{');
     await page.addStyleTag({content:scoped});
    }else await page.addStyleTag({path:root+'/'+f});
   }
   await page.evaluate(names=>{
    const context={user_id:'fixture',league_id:'league',league_name:'Mobile fixture',team_id:'a',state_id:'state',publication_generation_id:'generation',season:2026};
    window.state={route:'reports',context};
    window.managedTeamId=()=>context.team_id;
    const teams=names.map((name,i)=>({id:String.fromCharCode(97+i),name,lineup:{pointsAge:25+i,rosterAge:24+i,starterAge:25.5+i,starters:[]},weeks:[],outlook:{expectedWins:6+i,titleOdds:(i+1)*.02}}));
    const metrics=Object.fromEntries([['pointsAge','Production-weighted age','yr'],['rosterAge','Overall roster age','yr'],['starterAge','Starting lineup age','yr'],['expectedWins','Expected wins','wins'],['titleOdds','Championship odds','%']].map(([id,label,unit])=>[id,{label,unit,basis:'Fixture',definition:'Published metric.'}]));
    const studio={teams,metrics,stateId:'state',leagueId:'league',generation:'generation',league:'Mobile fixture',season:2026,cutoff:0,weeks:[],missingWeeks:[],picks:[],asOf:'2026-12-07T00:00:00Z'};
    window.api=async url=>{
     if(url.startsWith('/api/analytics/studio?'))return studio;
     if(url.startsWith('/api/reports/record-book/championship'))return {state_id:'state',championship:null};
     if(url.startsWith('/api/behavioral/trade-results/'))return {season:2025,family:{},trades:[{completed:'2025-11-30T12:00:00Z',sides:teams.slice(0,2).map((t,i)=>({franchise:t.name,incoming:[names.at(2)],outgoing:['Draft right '+i]}))}],selections:[]};
     throw Error('Unexpected fixture call: '+url);
    };
   },names);
   for(const f of ['mobile_first.js','consumer_edition.js','studio_library.js','studio_history.js','analytics_studio.js','reports.js','my_team_dashboard.js']) await page.addScriptTag({path:root+'/'+f});
   await page.evaluate(async()=>{
    window.fsfflStudioEnabled=true;
    const order=['overview','roster','assets','anatomy'].map(tab=>{
      fsfflMyTeamState.franchiseTab=tab;
      const temp=document.createElement('div');
      temp.innerHTML=mobileFranchiseHeader({display_name:'Long Franchise Name for Navigation'},'Contender');
      return temp.firstElementChild.matches('.ed-mast')&&temp.firstElementChild.nextElementSibling.matches('nav.franchise-ns-tabs');
    });
    if(order.some(x=>!x))throw Error('Franchise secondary tabs must follow the masthead');
    window.fsfflWeeklyCover=()=>Promise.resolve();
    fsfflReportState.kind='library';
    await loadReportKind();
    if(!document.querySelector('.edition-library > .ed-mast + nav.studio-destinations'))throw Error('Publications tabs must follow its banner');
    fsfflReportState.kind='history';
    await loadReportKind();
   });
   await shared(page.locator('nav.studio-destinations'));
   {
    if(width===390)await page.screenshot({path:output+'/Reports - banner and tabs.png'});
    await page.evaluate(()=>{
      const panel=document.querySelector('#generic-screen .panel'),saved=panel.innerHTML;
      window.__savedReportsForNav=saved;
      fsfflMyTeamState.franchiseTab='overview';
      panel.innerHTML='<div class="franchise-ns-shell">'+mobileFranchiseHeader({display_name:'Hurts So Good'},'Contender')+'</div>';
    });
    await shared(page.locator('nav.franchise-ns-tabs'));
    if(width===390)await page.locator('.franchise-ns-shell').screenshot({path:output+'/Franchise - banner and tabs.png'});
    await page.evaluate(async()=>{
      document.querySelector('#generic-screen .panel').innerHTML=window.__savedReportsForNav;
      await loadReportKind();
    });
   }
   const chooser=page.locator('.nx-record-season');
   assert.equal(await page.locator('.record-library > .ed-mast + nav.studio-destinations').count(),1);
   await chooser.locator('summary').click();
   await chooser.locator('select').selectOption('transactions');
   await chooser.locator('button[type=submit]').click();
   await chooser.locator('.ed-receipt summary').click();
   const info=await chooser.evaluate(node=>[...node.querySelectorAll('select,input,.ed-receipt')].map(n=>[n.tagName,n.getBoundingClientRect().width,n.getBoundingClientRect().height,getComputedStyle(n).fontSize,n.scrollWidth,n.clientWidth]));
   if(build==='revised'){assert(info.every(([,w,, ,s,c])=>w<=width&&s<=c+1),JSON.stringify(info));assert.equal(info[0][3],'16px');assert(info.slice(0,2).every(r=>r[2]>=44));}
   if(width===390)await chooser.screenshot({path:output+'/record-book.png'});
   await page.getByRole('button',{name:'Analytics',exact:true}).click();
   await page.locator('.studio > .ed-mast + nav.studio-destinations').waitFor();
   await shared(page.locator('nav.studio-destinations'));
   await page.getByRole('button',{name:'Create',exact:true}).click();
   assert.equal(await page.locator('.studio > .ed-mast + nav.studio-destinations').count(),1);
   assert.equal(await page.locator('nav.studio-destinations').count(),1);
   await page.locator('[data-choice=type]').selectOption('Scatter');
   await page.locator('.studio-advanced summary').click();
   await page.getByText('View chart data',{exact:true}).click();
   const td=page.locator('.builder-result .studio-table');
   assert.equal(await td.locator('tbody tr').count(),names.length);
   const measure=await td.evaluate(e=>[e.clientWidth,e.scrollWidth,e.querySelector('table').getBoundingClientRect().width]);
   if(build==='current')assert(measure[1]>=720&&measure[1]>measure[0],JSON.stringify(measure));
   else{
    assert(measure[1]<=measure[0]+1&&measure[2]<=measure[0]+1,JSON.stringify(measure));
    const controls=await page.locator('.chart-settings select').evaluateAll(els=>els.map(e=>[e.getBoundingClientRect().right,e.getBoundingClientRect().height,getComputedStyle(e).fontSize]));
    assert(controls.every(([right,h,f])=>right<=width+1&&h>=44&&f==='16px'),JSON.stringify(controls));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   }
   if(width===390){await td.screenshot({path:output+'/chart-data.png'});await page.locator('.chart-settings').screenshot({path:output+'/chart-filters.png'});}
   await page.evaluate(names=>{
    fsfflReportState.kind='league';
    fsfflReportState.leagueSpecs={expected_wins:{series:[{points:names.map((label,i)=>({label,y:5+i}))}]}};
    fsfflReportState.teamViews={team_views:[]};
    renderLeagueReport();
   },names);
   const wide=page.locator('#generic-screen .table-wrap');
   assert.equal(await wide.locator('th').count(),8);
   const local=await wide.evaluate(e=>[e.clientWidth,e.scrollWidth]);
   assert(local[1]>local[0],JSON.stringify(local));
   if(build==='revised'){await wide.focus();assert(await wide.evaluate(e=>document.activeElement===e&&e.getAttribute('role')==='region'));assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));}
   assert.deepEqual(errors,[]);
   console.log(build,width,'chart '+measure.join('/'),'report '+local.join('/'),'record '+JSON.stringify(info));
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});