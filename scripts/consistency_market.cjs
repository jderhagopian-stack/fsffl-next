const {chromium}=require('/tmp/next-browser/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root=process.env.STATIC_ROOT||'src/fsffl/product/static', build=process.env.AUDIT_BUILD||'revised';
const css=[...fs.readFileSync(root+'/index.html','utf8').matchAll(/href="\/static\/([^"?]+\.css)[^"]*"/g)].map(m=>m[1]);
const shared=async nav=>{const q=await nav.evaluate(n=>{const s=getComputedStyle(n),a=[...n.querySelectorAll('button:is(.active,[aria-selected=true],[aria-pressed=true])')],c=a[0]&&getComputedStyle(a[0]);return [n.previousElementSibling?.matches('.ed-mast'),s.borderTopWidth,s.borderTopLeftRadius,a.length,c?.backgroundColor,c?.color,c?.borderBottomColor,c?.boxShadow?.includes('rgb(24, 116, 173)'),n.scrollWidth<=n.clientWidth+1,[...n.querySelectorAll('button:not([hidden])')].every(b=>b.getBoundingClientRect().height>=44)]});assert.deepEqual(q,[true,'1px','8px',1,'rgb(230, 242, 237)','rgb(7, 88, 68)','rgb(17, 115, 90)',true,true,true]);};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_BIN||undefined,args:['--no-sandbox']});
 try {
 fs.mkdirSync('interface-audit/'+build,{recursive:true});
 for(const width of [390,320,430]){
  const page=await browser.newPage({viewport:{width,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2});
  const faults=[];page.on('pageerror',e=>faults.push(e.message));
  await page.setContent('<!doctype html><html class="fsffl-experience"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><main id="generic-screen" class="main-panel"><article class="panel"></article></main></body></html>');
  for(const f of [...css,'league_atlas.css'])await page.addStyleTag({path:root+'/'+f});
  await page.evaluate(()=>{
   window.fsfflStudioEnabled=true;
   window.state={route:'opportunities',context:{season:2026,league_name:'Sample league',league_id:'l',team_id:'a',state_id:'s',user_id:'u',publication_generation_id:'g'}};
   const raw=['A Receiver With A Very Long Full Name','Brisk Runner','Casey Quarterback','Drew Tight End','Five Free Agent'].map((full_name,i)=>({player_id:'p'+i,full_name,position:['WR','RB','QB','TE','WR'][i],nfl_team:'BUF',age_years:24+i,owner_team_id:i===4?null:(i%2?'b':'a'),owner_team_name:i===4?null:(i%2?'The Unreasonably Long Franchise Name with Trophies 🏆🏆':'Home Team'),roster_status:i===4?'available':'rostered',season_fantasy_points_projection:190+i*20,broad_market_value_index:5300+i*300,intrinsic_value_index:5800+i*400,broad_market_percentile:.75+i*.03,intrinsic_percentile:.69+i*.04}));
   window.api=async path=>{
    if(path.startsWith('/api/league/value-lenses'))return{league_state_id:'s',publication_generation_id:'g',status:'ready',players:raw};
    if(path==='/api/league/team-views')return{league_state_id:'s',publication_generation_id:'g',team_views:[]};
    const person=path.match(/^\/api\/player-intelligence\/(p\d)(\/history)?$/);
    if(person){const player=raw.find(v=>v.player_id===person[1]);if(person[2])return {status:'ready',league_state_id:'s',publication_generation_id:'g',player_id:player.player_id,seasons:[{season:2024,fantasy_points:170},{season:2025,fantasy_points:195}]};
      return {league_state_id:'s',publication_generation_id:'g',player,forecast:{future_freshness:{status:'current'},rows:[{target_season:2026,year_index:1,fantasy_points:player.season_fantasy_points_projection,uncertainty:{p50:200}},{target_season:2027,year_index:2,fantasy_points:225,uncertainty:{p50:224}}]}};
    }
    if(path==='/api/trade-center/browser')return {state_id:'s',focal_team:{team_id:'a',assets:[{asset_ref:'player:p0',label:raw[0].full_name,type:'player'}]},counterparties:[{team_id:'b',display_name:raw[1].owner_team_name,assets:[{asset_ref:'player:p1',label:raw[1].full_name,type:'player'}]}]};
    throw Error('Fixture has no '+path);
   };
  });
  for(const f of ['mobile_first.js','consumer_edition.js','visual_comparisons.js','studio_library.js','north_star_market.js','strategic_explore.js'])await page.addScriptTag({path:root+'/'+f});
  const cap=async (n,loc)=>{if(width!==390)return;await loc.screenshot({path:'interface-audit/'+build+'/'+n+'.png'});};
  const viewport=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1);
  const fit=async loc=>loc.evaluate(e=>{const q=e.getBoundingClientRect();return {w:q.width,scroll:e.scrollWidth,client:e.clientWidth,right:q.right,in:innerWidth};});
  const contained=async loc=>{const d=await fit(loc);assert(d.right<=d.in+1&&d.scroll<=d.client+1,JSON.stringify({width,d}));};
  await page.evaluate(()=>window.fsfflMarketNorthStar.bootReadOnly('player_board'));
  if(build==='revised'){await shared(page.locator('nav[aria-label="Player scouting"]'));if(width===390)await page.screenshot({path:'interface-audit/revised/Players - banner and tabs.png'});}
  const discover=page.locator('.mf-scout-filters');
  await discover.locator('summary').click();
  const long=discover.locator('[data-ed-owner]');
  assert(await long.isVisible());
  await contained(discover);
  if(build==='revised'){
    await long.dispatchEvent('pointerdown',{pointerType:'touch'});
    await long.selectOption('b');
    assert.equal(await long.inputValue(),'b');
    assert(!(await long.evaluate(el=>document.activeElement===el)),'Do not focus replacement franchise picker on touch');
    await long.selectOption('');
  }
  await page.locator('.board-search').fill('Receiver');
  const discoverStillOpen=await discover.evaluate(e=>e.open);
  if(build==='revised')assert(discoverStillOpen,'Discover filters should stay open during search');
  if(!discoverStillOpen)await discover.locator('summary').click();
  await cap('discover-filters',page.locator('.ed-searchbar'));
  await page.getByRole('button',{name:'Rankings',exact:true}).click();
  await page.locator('.market-ns-board-advanced summary').click();
  const ranks=page.locator('.market-ns-board-advanced');
  await contained(ranks);
  const board=page.locator('.ranking-list');
  assert(await board.locator('.field-player').count()>0);
  await contained(board);
  if(build==='revised'){
   const vals=await ranks.locator('select').evaluateAll(es=>es.map(e=>[parseFloat(getComputedStyle(e).fontSize),e.getBoundingClientRect().height]));
   assert(vals.every(([f,h])=>f>=16&&h>=44),JSON.stringify({width,vals}));
  }
  await cap('rankings-filters',ranks);
  await page.locator('input.board-search').fill('');
  await page.getByRole('button',{name:'Compare',exact:true}).click();
  await page.locator('[data-mf-compare="0"]').selectOption('p0');
  await page.locator('[data-mf-compare="1"]').selectOption('p1');
  await page.getByRole('button',{name:'Compare annual points'}).click();
  const production=page.locator('.ed-production');
  await production.locator('svg').waitFor({timeout:6000});
  await production.locator('.ed-line-choice select').first().selectOption('Forecast expected');
  await production.locator('[data-ed-year]').selectOption('2025');
  assert.match(await production.locator('.ed-pair-season').textContent(),/Actual · 195.0 pts/);
  assert(await viewport(),'Compare must not overflow viewport');
  await cap('compare-production',production);
  await page.getByRole('button',{name:'Free agents',exact:true}).click();
  assert(await viewport(),'Free agents must not overflow viewport');
  await page.evaluate(()=>{
   window.fsfflOpportunityState={payload:{status:'ready'}};
   window.fsfflMarketNorthStar.openTab('for_you');
  });
  if(build==='revised'){await shared(page.locator('nav[aria-label="Trade workspace"]'));
    assert.deepEqual(await page.locator('nav[aria-label="Trade workspace"] button:visible').allTextContents(),['Discover','Build','Evaluate']);if(width===390)await page.screenshot({path:'interface-audit/revised/Trade Discover - banner and tabs.png'});}
  const refinements=page.locator('.se-refine-fields');
  await page.locator('[data-ed-partner]').waitFor({state:'attached',timeout:6000});
  for(const details of ['.nx-applied-search','.search-instructions','.se-refine']) {
   const fold=page.locator(details).first(); if(await fold.count()&&!(await fold.evaluate(e=>e.open)))await fold.locator(':scope > summary').click();
  }
  assert(await refinements.isVisible());
  const partner=page.locator('[data-ed-partner]');
  await partner.dispatchEvent('pointerdown',{pointerType:'touch'});
  await partner.selectOption('b');
  if(build==='revised')assert(!(await partner.evaluate(el=>document.activeElement===el)),'Trade partner picker should not regain touch focus');
  assert.equal(await page.locator('[data-ed-partner]').inputValue(),'b');
  await contained(refinements);
  assert(await viewport(),'Trade filters must not overflow viewport');
  await cap('trade-filters',refinements);
  await page.evaluate(()=>{
   document.querySelector('#generic-screen .panel').innerHTML='<div class="table-wrap explorer-table-wrap"><table class="explorer-wide-table"><tr><td>Explorer table</td></tr></table></div><div class="table-wrap"><table id="other-audit-table"><tr><td>Unrelated app table</td></tr></table></div>';
  });
  assert.equal(Math.round((await fit(page.locator('.explorer-wide-table'))).w),720);
  const unrelated=(await fit(page.locator('#other-audit-table'))).w;
  if(build==='revised')assert(unrelated<=width+1,JSON.stringify({width,unrelated,reason:'Explorer width must not affect another tab'}));
  if(build==='revised'){
    await page.evaluate(()=>{
      state.route='trade_center';window.refreshMobilePackage=()=>{};
      document.body.innerHTML='<main class="main-panel"><section class="route-screen" id="trade-center-screen"><div class="trade-counterparty-row"><label>Trade partner<select id="counterparty-select"><option>Choose trade partner</option></select></label></div><div class="trade-builder-grid"></div></section></main>';
    });
    await page.addScriptTag({path:root+'/market_trade_recomposition.js'});
    const trade=page.locator('#trade-center-screen .mf-trade-intro');
    await trade.locator('[data-mf-build][aria-pressed=true]').waitFor();
    await shared(trade.locator('nav'));
    assert.deepEqual(await trade.locator('nav button:visible').allTextContents(),['Discover','Build','Evaluate']);
    assert(await trade.locator('nav [data-mf-negotiate]').isHidden());
    assert(await trade.locator('[data-mf-evaluate]').isDisabled());
    assert.equal(await trade.locator('[data-mf-evaluate]').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(245, 248, 249)');
    assert.equal(await trade.locator('nav + .deal-heading #counterparty-select').count(),1);
    if(width===390)await trade.screenshot({path:'interface-audit/revised/Trade Workspace - banner and tabs.png'});
    await page.evaluate(()=>{
      const room=document.createElement('article');room.id='ns2-trade-room';room.textContent='Before and after for both teams';
      document.querySelector('#trade-center-screen').append(room);
    });
    await trade.locator('[data-mf-evaluate][aria-pressed=true]').waitFor();
    assert(await trade.locator('[data-mf-evaluate]').isEnabled());
    assert(await trade.locator('[data-mf-negotiate]').isHidden());
    await page.evaluate(()=>{
      const terms=document.createElement('div');terms.dataset.edDealTerms='';terms.textContent='Counter terms';
      document.querySelector('#ns2-trade-room').append(terms);
    });
    await trade.locator('[data-mf-negotiate]').click();
    assert.equal(await trade.locator('[data-mf-negotiate]').getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('#ns2-trade-room [data-ed-deal-terms]').evaluate(e=>document.activeElement===e),true);
    await trade.locator('[data-mf-build]').click();
    assert.equal(await trade.locator('[data-mf-build]').getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('#ns2-trade-room').count(),1);
  }
  assert.deepEqual(faults,[]);
  console.log(build,width,JSON.stringify({discoverStillOpen,unrelated}));
  await page.close();
 }
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
