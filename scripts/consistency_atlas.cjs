const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root=process.env.ATLAS_STATIC||'src/fsffl/product/static';
const build=process.env.ATLAS_BUILD||'revised';
const css=[...fs.readFileSync(root+'/index.html','utf8').matchAll(/href="\/static\/([^"?]+\.css)[^"]*"/g)].map(m=>m[1]);
const names=['Hurts So Good','The Shish Kebob Boys','The Bodini Blitzers 🏆🏆','Trash Incessant Talkers','Mocha Smev','Bing Bong 🍎','Hungry Dawgs','Chef Niners','The Associate','All Points No Playoffs','The Unreasonably Long Franchise Name','Stinks'];
const shared=async nav=>{const q=await nav.evaluate(n=>{const s=getComputedStyle(n),a=[...n.querySelectorAll('button:is(.active,[aria-selected=true],[aria-pressed=true])')],c=a[0]&&getComputedStyle(a[0]);return [n.previousElementSibling?.matches('.ed-mast'),s.borderTopWidth,s.borderTopLeftRadius,a.length,c?.backgroundColor,c?.color,c?.borderBottomColor,c?.boxShadow?.includes('rgb(24, 116, 173)'),n.scrollWidth<=n.clientWidth+1,[...n.querySelectorAll('button:not([hidden])')].every(b=>b.getBoundingClientRect().height>=44)]});assert.deepEqual(q,[true,'1px','8px',1,'rgb(230, 242, 237)','rgb(7, 88, 68)','rgb(17, 115, 90)',true,true,true]);};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try{
 fs.mkdirSync('atlas-format-captures/'+build,{recursive:true});
 for(const width of [390,320,430]){
  const page=await browser.newPage({viewport:{width,height:844},deviceScaleFactor:width===390?2:1,isMobile:true,hasTouch:true});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main class="main-panel" id="generic-screen"><article class="panel"></article></main></body></html>');
  for(const f of [...css,'league_atlas.css'])await page.addStyleTag({path:root+'/'+f});
  for(const f of ['mobile_first.js','consumer_edition.js','visual_comparisons.js','studio_library.js','league_comparison.js'])await page.addScriptTag({path:root+'/'+f});
  await page.evaluate(names=>{
   window.fsfflStudioEnabled=true;
   window.state={route:'league_comparison',context:{state_id:'s',team_id:'a',league_id:'l',user_id:'demo',publication_generation_id:'g',league_name:'Sample league',season:2026}};
   const views=names.map((display_name,i)=>({team_id:String.fromCharCode(97+i),display_name,players:i===0?['A long Wide Receiver Name','Receiver Two','Slot Receiver'].map((full_name,j)=>({player_id:'wr'+j,position:'WR',full_name,age_years:25+j,roster_slot:'BENCH'})):[]}));
   const standings=views.map((v,i)=>({team_id:v.team_id,team_name:v.display_name,rank:i+1,wins:10-i%6,losses:2+i%6,ties:i===1?1:0,points_for:2000-i*15,points_against:1700+i*12,max_points_for:2300-i*28}));
   const sim=views.map((v,i)=>({team_id:v.team_id,expected_wins:11-i*.6,playoff_probability:i===2?.0002:Math.max(0,.99-i*.086),bye_probability:.22,championship_probability:.088}));
   const seasons=[2027,2028,2029];
   const pick_map={rounds:[1,2,3],seasons,complete_ownership:true,teams:views.map((v,i)=>({team_id:v.team_id,team_name:v.display_name,total_owned_picks:9,first_round_count:3,by_year:seasons.map(season=>({season,total_picks:3,round_counts:{1:1,2:1,3:1}})),owned:seasons.flatMap(season=>[1,2,3].map(round=>({season,round,owner_team_id:v.team_id,original_team_id:v.team_id,original_team_name:v.display_name,status:'retained'})))}))};
   const slots=['QB','RB','WR','TE','FLEX','SUPERFLEX'];
   Object.assign(fsfflLeagueStructureState,{views,managedTeamId:'a',activeTab:'overview',pickYear:2027,
    currentPositionDepth:{status:'ready',slot_order:slots,slots:slots.map(slot=>({slot,eligible_positions:[slot]})),strengths:views.flatMap((v,i)=>slots.map(slot=>({team_id:v.team_id,slot,status:'ready',league_rank:i+1,team_count:12,strength_index:123-i*4,expected_points:742-i*15})))},
    valueStatus:'ready',valueLenses:{broad_market:{status:'ready'},fsffl_intrinsic:{status:'ready'},players:views[0].players.map((p,i)=>({...p,owner_team_id:'a',intrinsic_value_index:4550-i*130,broad_market_value_index:4820-i*130,broad_market_percentile:i===0?0:.57,intrinsic_percentile:i===0?null:.64,career_intrinsic_index:i===0?8130:null}))},
    atlas:{league_state_id:'s',publication_generation_id:'g',season:2026,as_of:'2026-12-07',last_completed_week:12,preseason_expectation:{status:'ready',teams:standings.map(t=>({team_id:t.team_id,rank:t.rank,playoff_probability:.55,championship_probability:.10}))},simulation:{status:'ready',teams:sim},standings,pick_map}});
   renderLeagueComparison();
  },names);
  const capture=async (loc,name)=>{
   if(width!==390)return;
   if(!name.includes('drawer'))await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
   await loc.screenshot({path:'atlas-format-captures/'+build+'/'+name+'.png',timeout:10000});
  };
  const tableFit=async loc=>loc.evaluate(t=>{
   const content=t.closest('.ed-race-board,.atlas-plot-table').getBoundingClientRect();
   const cols=[...t.querySelectorAll('th,td')];
   return {outer:Math.round(t.getBoundingClientRect().width),card:Math.round(content.width),
    out:cols.filter(e=>e.getBoundingClientRect().right>content.right+1||e.scrollWidth>e.clientWidth+1).map(e=>e.textContent.trim())};
  });
  const assertLeagueOrder=async()=>assert(await page.locator('.league-atlas-north-star').evaluate(e=>{
    const banner=e.querySelector(':scope > .ed-mast'),tabs=e.querySelector(':scope > nav.league-atlas-tabs');
    return banner?.nextElementSibling===tabs;
  }),'League tabs must follow the banner');
  if(build==='revised'){await assertLeagueOrder();await shared(page.locator('nav.league-atlas-tabs'));}
  if(width===390) await page.screenshot({path:'atlas-format-captures/'+build+'/League - banner and tabs.png'});
  const race=page.locator('.ed-race-standings');
  assert.equal(await race.locator('tbody tr').count(),12);
  const raceFit=await tableFit(race);
  if(build==='revised')assert.deepEqual(raceFit.out,[],JSON.stringify({width,raceFit}));
  await capture(page.locator('.ed-race-board'),'race');
  if(build==='revised'){
    const team=page.locator('[data-atlas-race-focus]');
    await team.dispatchEvent('pointerdown',{pointerType:'touch'});
    await team.selectOption('b');
    assert.equal(await team.inputValue(),'b');
    assert(!(await team.evaluate(el=>document.activeElement===el)),'Do not refocus the replaced native team picker');
    const metric=page.locator('[data-race-view]');
    await metric.dispatchEvent('pointerdown',{pointerType:'touch'});
    await metric.selectOption('points_for');
    assert.equal(await metric.inputValue(),'points_for');
    assert(!(await metric.evaluate(el=>document.activeElement===el)),'Do not refocus the replaced native metric picker');
    await page.evaluate(()=>document.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true})));
    await metric.selectOption('standings');
    assert(await metric.evaluate(el=>document.activeElement===el),'Keep replacement select focused for keyboard users');
  }
  await page.getByText('Standings & evidence',{exact:true}).click();
  await page.getByText('Preseason expectations',{exact:true}).click();
  const pRows=page.locator('.atlas-preseason-row');assert.equal(await pRows.count(),12);
  if(build==='revised'){
    assert(await pRows.evaluateAll(rows=>rows.every(e=>e.scrollWidth<=e.clientWidth+1&&parseInt(getComputedStyle(e).backgroundColor.match(/\d+/)[0],10)>215)));
  }

  await page.getByRole('button',{name:'Map',exact:true}).click();
  if(build==='revised'){await assertLeagueOrder();await shared(page.locator('nav.league-atlas-tabs'));}
  if(build==='revised'){
    const mode=page.locator('[data-map-mode]');
    await mode.dispatchEvent('pointerdown',{pointerType:'touch'});
    await mode.selectOption('points');
    assert.equal(await mode.inputValue(),'points');
    assert(!(await mode.evaluate(el=>document.activeElement===el)),'Do not refocus the replaced Map picker');
    await mode.selectOption('capital');
  }
  await page.locator('.atlas-plot-table summary').click();
  const map=page.locator('.atlas-plot-table table'),mapFit=await tableFit(map);
  assert.equal(await map.locator('tbody tr').count(),12);
  if(build==='revised')assert.deepEqual(mapFit.out,[],JSON.stringify({width,mapFit}));
  await capture(page.locator('.atlas-plot-table'),'map-expanded');
  await page.getByRole('button',{name:'Positions',exact:true}).click();
  await page.getByRole('button',{name:'Values',exact:true}).click();
  await page.locator('[data-atlas-value-player]').selectOption('wr0');
  assert.deepEqual(await page.locator('.nx-value-feature .league-value-modes button').allTextContents(),['Paired','Broad Market','3-Year Intrinsic','Difference']);
  const lenses=page.locator('.nx-value-feature .nx-value-line');
  assert.deepEqual(await lenses.locator('div > span').allTextContents(),['Broad Market percentile','3-Year Intrinsic percentile','Career Intrinsic · 0–10,000 index']);
  assert.deepEqual(await lenses.locator('strong').allTextContents(),['0 / 100','Unavailable','8,130']);
  await page.locator('[data-atlas-value-player]').selectOption('wr1');
  assert.equal(await lenses.locator('strong').last().textContent(),'Unavailable');
  await page.locator('[data-atlas-value-player]').selectOption('wr0');
  await capture(page.locator('.nx-value-feature'),'values-aligned');
  await page.getByRole('button',{name:'Positions',exact:true}).click();
  await page.locator('[data-room-team="a"][data-room-position="WR"]').click();
  const drawer=page.locator('.atlas-drawer');
  assert.equal(await drawer.locator('[data-player-intelligence-id]').count(),3);
  const background=async selector=>page.locator(selector).first().evaluate(el=>getComputedStyle(el).backgroundColor.match(/\d+/g).slice(0,3).map(Number));
  for(const selector of ['.atlas-room-summary > span','.atlas-depth-summary > span','.atlas-player-room > button']){
   const bg=await background(selector);
   if(build==='revised')assert(bg.every(x=>x>215),JSON.stringify({width,selector,bg}));
  }
  await capture(drawer,'positions-drawer');
  await drawer.locator('[data-atlas-close]').click();
  await page.getByRole('button',{name:'Capital',exact:true}).click();
  await page.getByText('Full pick map',{exact:true}).click();
  const ledger=page.locator('.atlas-pick-table');
  assert.equal(await ledger.locator('button.atlas-pick-row').count(),12);
  if(build==='revised'){
   for(const selector of ['.atlas-year-tabs button.active','.atlas-pick-table button.atlas-pick-row'])assert((await background(selector)).every(x=>x>215));
   assert(await ledger.evaluate(t=>t.scrollWidth <= t.clientWidth+1));
  }
  await capture(ledger.locator('..'),'capital-expanded');
  assert.deepEqual(errors,[]);
  console.log(build,width,JSON.stringify({raceFit,mapFit}));
  await page.close();
 }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
