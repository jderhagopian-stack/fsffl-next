const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=process.env.REPORTS_STATIC||'src/fsffl/product/static',out=process.env.REPORTS_OUT||'reports-proof';
const strict=process.env.REPORTS_ASSERT==='1';
const css=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/href="\/static\/([^"?]+\.css)[^"]*"/g)].map(m=>m[1]);
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
  for(const width of [320,390,430,1280]){
   const page=await browser.newPage({viewport:{width,height:844},isMobile:width<600,hasTouch:width<600,deviceScaleFactor:2});
   const errors=[];page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
   page.setDefaultTimeout(8000);
   await page.route('https://reports-review.invalid/**',route=>route.fulfill({body:'<!doctype html><title>Reports review</title>',contentType:'text/html'}));
   await page.goto('https://reports-review.invalid/?experience=2');
   await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main id="generic-screen"><article class="panel"></article></main></body></html>');
   for(const f of new Set(css))await page.addStyleTag({path:path.join(root,f)});
   await page.addStyleTag({content:'#generic-screen{margin:12px auto;width:min(calc(100% - 24px),1180px);min-width:0}'});
   await page.evaluate(()=>{
    window.fsfflStudioEnabled=true;window.calls=[];
    const ctx={state_id:'s',league_id:'l',team_id:'a',user_id:'u',publication_generation_id:'p',season:2026,league_name:'FSFFL Dynasty · sample'};
    window.state={context:ctx,route:'reports'};
    const lineup={rosterAge:26.5,starterAge:27.2,pointsAge:26.7,starters:[{id:'p1',name:'Avery West',position:'QB',points:240,age:27},{id:'p2',name:'Cal Rivers',position:'RB',points:180,age:23}],positions:[]};
    const metrics=Object.fromEntries(['pointsAge','starterAge','rosterAge','wins','allPlay','expectedWins','titleOdds','firsts','topThree','starterPoints','pointsFor','perGame','scheduleGap','ageGap','playoffOdds'].map(k=>[k,{label:({pointsAge:'Points-weighted age',starterAge:'Starter age',rosterAge:'Roster age'})[k]||k,unit:'points'}]));
    const data={stateId:'s',leagueId:'l',generation:'p',league:ctx.league_name,season:2026,cutoff:4,asOf:'2026-12-06',metrics,missingWeeks:[],weeks:[1,2,3,4],picks:[],teams:['Hurts So Good','Harbor Hawks','Lake City Blitz','Mocha Smev'].map((name,i)=>({name,id:String.fromCharCode(97+i),lineup,outlook:{expectedWins:10-i/2},weeks:[1,2,3,4].map(week=>({week,result:(week+i)%3?'W':'L',points:112+i*3+week*5,credit:(week+i)%6}))}))};
    window.api=async (url,options)=>{
     calls.push([url,options?.method||'GET']);
     if(url.startsWith('/api/analytics/studio/collection'))return {durable:true,revision:1,items:[]};
     if(url.startsWith('/api/analytics/studio'))return data;
     if(url.startsWith('/api/reports/record-book/championship'))return {state_id:'s',championship:{season:2025,champion:'Harbor Hawks',runner_up:'Hurts So Good',winning_points:141.25,losing_points:136.4}};
     if(url.startsWith('/api/intelligence/status'))return {stages:[]};
     throw Error('No fixture for '+url);
    };
   });
   for(const f of ['mobile_first.js','consumer_edition.js','visual_comparisons.js','studio_library.js','studio_history.js','analytics_studio.js','reports.js'])await page.addScriptTag({path:path.join(root,f)});
   await page.evaluate(()=>window.renderFsfflReports());
   const nav=page.getByRole('navigation',{name:'Reports and Analytics',exact:true});
   await nav.waitFor();
   const measure=async name=>{
    await page.evaluate(()=>scrollTo(0,0));
    await page.evaluate(()=>document.fonts.ready);
    const navRect=await nav.boundingBox();
    const d=await page.evaluate(()=>{
     const e=document.querySelector('.nx-reports-chrome .ed-mast,#generic-screen .ed-mast'),r=e.getBoundingClientRect();
     const anchor=document.querySelector('.press-spread>.mf-weekly,.nx-record-preview:not([hidden]),.studio-gallery');
     return {bannerTop:r.top,bannerHeight:r.height,firstContent:anchor?.getBoundingClientRect().top??null,overflow:document.documentElement.scrollWidth-innerWidth};
    });
    assert(d.overflow<=1,JSON.stringify({width,name,d}));
    return {...d,navTop:navRect.y,navHeight:navRect.height};
   };
   const stats={publications:await measure('Publications')};
   if(strict){
    await page.evaluate(()=>window.initialReportsNav=document.querySelector('.nx-reports-chrome nav'));
    assert.equal(await page.locator('#generic-screen .ed-mast').count(),1);
   }
   if(width===390)await page.locator('#generic-screen').screenshot({path:out+'/Publications.png'});
   await nav.getByRole('button',{name:'Analytics'}).click();
   await page.locator('.studio-gallery').waitFor();
   stats.analytics=await measure('Analytics');
   if(width===390)await page.locator('#generic-screen').screenshot({path:out+'/Analytics.png'});
   if(strict){
    await page.getByRole('navigation',{name:'Studio views'}).getByRole('button',{name:'Explore'}).click();
    await page.locator('.ed-exhibit-canvas').waitFor();
    assert(await page.evaluate(()=>window.initialReportsNav===document.querySelector('.nx-reports-chrome nav')));
    const inner=await measure('Analytics Explore');
    assert.equal(inner.navTop,stats.analytics.navTop);
   }
   await nav.getByRole('button',{name:'History'}).click();
   await page.getByText('Latest saved championship',{exact:true}).waitFor();
   stats.history=await measure('History');
   if(width===390)await page.locator('#generic-screen').screenshot({path:out+'/History.png'});
   if(strict){
    for(const v of [stats.analytics,stats.history])assert.deepEqual([v.bannerTop,v.bannerHeight,v.navTop,v.navHeight],[stats.publications.bannerTop,stats.publications.bannerHeight,stats.publications.navTop,stats.publications.navHeight]);
    assert.equal(await nav.getByRole('button',{name:'History'}).getAttribute('aria-pressed'),'true');
    assert(await nav.getByRole('button',{name:'History'}).boundingBox().then(r=>r.height>=44));
    await nav.getByRole('button',{name:'Publications'}).click();
    assert(await page.evaluate(()=>window.initialReportsNav===document.querySelector('.nx-reports-chrome nav')));
    assert.equal(await page.locator('#generic-screen .ed-mast').count(),1);
    await page.getByText('Team reports, rankings and sources',{exact:true}).click();
    await page.getByRole('button',{name:'Evidence & Sources',exact:true}).click();
    await page.getByRole('heading',{name:'What is powering this beta'}).waitFor();
    assert.equal(await nav.getByRole('button',{name:'Publications'}).getAttribute('aria-pressed'),'true');
    assert.equal(await nav.evaluate(el=>el.getBoundingClientRect().y+window.scrollY),stats.publications.navTop);
    assert(await page.evaluate(()=>!calls.some(v=>v[0].includes('/record-book/championship')&&v[1]==='POST')));
   }
   fs.writeFileSync(out+'/'+width+'.json',JSON.stringify(stats,null,2));
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
